"""
The one entry point every agent uses to call an LLM: `await gateway.chat(role, request)`.

A role (router, subagent, composer, judge) is a chain of `provider:model` links that
always ends with `template`. For each link:
- rate limit or spent quota on a key: try the provider's other keys;
- overload or network error: wait (what the provider asks, otherwise exponential backoff)
  and retry, within `max_wait_s` for the whole request;
- no answer in time: do not ask the same model again, the user already waited the whole
  timeout;
- a network failure that persists: skip the other links on the same host;
- an answer that is not valid against `response_schema`: ask once more, then move on;
- still failing: next link;
- `request.deadline` close: no new call, no new wait; each call's timeout is cut to the
  time left. A call cut short this way does not count against the provider's circuit.
When the daily budget is used up, or LLM_DISABLED is set, the result is the template:
`ChatResult.message is None` and the caller answers from its own data.

The gateway never raises because of a provider. It raises only for a programming error
(an unknown role).
"""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

from alune.llm.providers.failures import Failure, FailureKind, backoff_delay, classify, status_code
from alune.llm.providers.keypool import CircuitBreaker, KeyPool
from alune.llm.providers.openai_compat import BadResponse, OpenAICompatAdapter
from alune.llm.providers.pricing import BudgetExceeded, DailyBudget, Price
from alune.llm.providers.types import ChatRequest, ChatResult

logger = logging.getLogger("alune.llm")

TEMPLATE = "template"

# Below this many seconds before the deadline a new call is not started: it would almost
# surely be cut off, and the template answers at once.
MIN_CALL_S = 1.0


@dataclass(frozen=True)
class Link:
    provider: str
    model: str = ""

    @classmethod
    def parse(cls, text: str) -> "Link":
        """'anthropic:claude-haiku-5-5', 'local:llama3.1:8b' (first colon) or 'template'."""
        text = text.strip()
        if text == TEMPLATE:
            return cls(TEMPLATE)
        provider, sep, model = text.partition(":")
        if not sep or not provider or not model:
            raise ValueError(f"expected provider:model or 'template', got {text!r}")
        return cls(provider, model)

    @property
    def label(self) -> str:
        return TEMPLATE if self.provider == TEMPLATE else f"{self.provider}:{self.model}"


@dataclass
class Provider:
    adapter: OpenAICompatAdapter
    keys: KeyPool
    breaker: CircuitBreaker  # settings; each model gets its own copy
    breakers: dict[str, CircuitBreaker] = field(default_factory=dict)

    def breaker_for(self, model: str) -> CircuitBreaker:
        """An overloaded model must not shut out the fallback to another model."""
        if model not in self.breakers:
            self.breakers[model] = self.breaker.fresh()
        return self.breakers[model]

    @property
    def name(self) -> str:
        return self.adapter.config.name

    @property
    def host(self) -> str:
        return self.adapter.config.host


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def parse_json_answer(schema: type[BaseModel], content: str) -> BaseModel:
    """Validates the answer, tolerating the ```json fence some models add anyway."""
    match = _FENCE.match(content)
    return schema.model_validate_json(match.group(1) if match else content)


class Gateway:
    def __init__(
        self,
        providers: dict[str, Provider],
        roles: dict[str, list[Link]],
        prices: dict[str, Price] | None = None,
        budget: DailyBudget | None = None,
        disabled: bool = False,
        retries: int = 3,
        max_wait_s: float = 8.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.providers = providers
        self.roles = roles
        self.prices = prices or {}
        self.budget = budget
        self.disabled = disabled
        self.retries = retries
        self.max_wait_s = max_wait_s
        self._sleep = sleep

    async def chat(self, role: str, request: ChatRequest) -> ChatResult:
        if role not in self.roles:
            raise ValueError(f"unknown LLM role {role!r}; known: {sorted(self.roles)}")
        started = time.monotonic()
        skipped: list[str] = []

        if self.disabled:
            return self._template(role, request, started, skipped + ["LLM_DISABLED"])

        wait_left = self.max_wait_s
        dead_hosts: set[str] = set()

        for link in self.roles[role]:
            if link.provider == TEMPLATE:
                return self._template(role, request, started, skipped)

            provider = self.providers.get(link.provider)
            if provider is None:
                skipped.append(f"{link.label} not configured")
                continue
            if provider.host in dead_hosts:
                skipped.append(f"{link.label} host unreachable")
                continue
            breaker = provider.breaker_for(link.model)
            if not breaker.allow():
                skipped.append(f"{link.label} circuit open")
                continue

            retries = 0
            schema_retry_used = False
            attempt = 0
            while True:
                if self.budget is not None:
                    try:
                        self.budget.check()
                    except BudgetExceeded:
                        return self._template(role, request, started, skipped + ["budget"])

                remaining = request.remaining_s(time.monotonic())
                if remaining is not None and remaining < MIN_CALL_S:
                    return self._template(role, request, started, skipped + ["deadline"])
                full_timeout = provider.adapter.config.timeout_s
                timeout = full_timeout if remaining is None else min(full_timeout, remaining)

                key = provider.keys.acquire(link.model)
                if key is None:
                    skipped.append(f"{link.label} no usable key")
                    break
                key_index, api_key = key
                attempt += 1
                call_started = time.monotonic()

                try:
                    message, tokens_in, tokens_out = await provider.adapter.complete(
                        link.model, request, api_key, timeout_s=timeout
                    )
                except Exception as error:
                    failure = classify(error)
                    self._log(
                        role, request, link, key_index, attempt, call_started,
                        outcome=failure.kind.value if failure else type(error).__name__,
                        code=status_code(error),
                    )  # fmt: skip
                    if failure is None:
                        if not isinstance(error, BadResponse) and status_code(error) is None:
                            raise  # a bug in our code, not the provider's answer
                        # Rejected request (wrong model name, bad body) or garbage: another
                        # link may accept it
                        skipped.append(
                            f"{link.label} rejected ({status_code(error) or 'bad body'})"
                        )
                        break

                    cut_short = failure.kind is FailureKind.TIMEOUT and timeout < full_timeout
                    if not cut_short:  # our deadline, not the provider's slowness
                        breaker.record_failure(failure)
                    if failure.kind in (
                        FailureKind.QUOTA,
                        FailureKind.RATE_LIMIT,
                        FailureKind.AUTH,
                    ):
                        provider.keys.report(key_index, failure, link.model)
                        continue  # the next key, or "no usable key"

                    if failure.kind is FailureKind.TIMEOUT:
                        skipped.append(f"{link.label} timeout")
                        break

                    retries += 1
                    delay = failure.retry_after or backoff_delay(retries)
                    # Measured again: the failed call itself may have used most of the time
                    remaining = request.remaining_s(time.monotonic())
                    after_wait = None if remaining is None else remaining - delay
                    no_time = after_wait is not None and after_wait < MIN_CALL_S
                    if retries >= self.retries or delay > wait_left or no_time:
                        skipped.append(f"{link.label} {failure.kind.value}")
                        if failure.kind is FailureKind.NETWORK:
                            dead_hosts.add(provider.host)
                        break
                    wait_left -= delay
                    await self._sleep(delay)
                    continue

                breaker.record_success()
                cost = self._cost(link, tokens_in, tokens_out)
                if self.budget is not None:
                    self.budget.add(cost)

                parsed = None
                if request.response_schema is not None:
                    try:
                        parsed = parse_json_answer(
                            request.response_schema, message.get("content") or ""
                        )
                    except (ValidationError, ValueError):
                        self._log(
                            role, request, link, key_index, attempt, call_started,
                            outcome="invalid_json", tokens=(tokens_in, tokens_out), cost=cost,
                        )  # fmt: skip
                        if not schema_retry_used:
                            schema_retry_used = True
                            continue
                        skipped.append(f"{link.label} invalid json")
                        break

                latency = self._log(
                    role, request, link, key_index, attempt, call_started,
                    outcome="ok", tokens=(tokens_in, tokens_out), cost=cost,
                )  # fmt: skip
                return ChatResult(
                    message=message,
                    provider=link.provider,
                    model=link.model,
                    input_tokens=tokens_in,
                    output_tokens=tokens_out,
                    cost_usd=cost,
                    latency_ms=latency,
                    parsed=parsed,
                    skipped=skipped,
                )

        # A chain without `template` at the end is a configuration mistake; stay safe
        return self._template(role, request, started, skipped)

    async def aclose(self) -> None:
        """Closes the providers' HTTP connections (app shutdown)."""
        for provider in self.providers.values():
            await provider.adapter.aclose()

    # ----- helpers ----- #

    def _cost(self, link: Link, tokens_in: int, tokens_out: int) -> float:
        price = self.prices.get(link.label)
        return price.cost(tokens_in, tokens_out) if price else 0.0

    def _template(
        self, role: str, request: ChatRequest, started: float, skipped: list[str]
    ) -> ChatResult:
        logger.warning(
            "llm_template role=%s operation=%s skipped=%s",
            role,
            request.operation,
            "|".join(skipped) or "-",
        )
        return ChatResult(
            message=None,
            provider=TEMPLATE,
            model="",
            latency_ms=int((time.monotonic() - started) * 1000),
            skipped=skipped,
        )

    def _log(
        self,
        role: str,
        request: ChatRequest,
        link: Link,
        key_index: int,
        attempt: int,
        started: float,
        outcome: str,
        code: int | None = None,
        tokens: tuple[int, int] = (0, 0),
        cost: float = 0.0,
    ) -> int:
        """
        One line per request, enough to add up the cost of each role. Never the prompt,
        the answer, the key or the provider's error text: they can hold what users wrote.
        """
        elapsed = int((time.monotonic() - started) * 1000)
        logger.log(
            logging.INFO if outcome == "ok" else logging.WARNING,
            "llm_call role=%s operation=%s provider=%s model=%s key=%d attempt=%d "
            "outcome=%s code=%s elapsed_ms=%d input_tokens=%d output_tokens=%d cost_usd=%.6f",
            role,
            request.operation,
            link.provider,
            link.model,
            key_index,
            attempt,
            outcome,
            code,
            elapsed,
            tokens[0],
            tokens[1],
            cost,
        )
        return elapsed


__all__ = ["Gateway", "Link", "Provider", "Failure", "TEMPLATE", "parse_json_answer"]
