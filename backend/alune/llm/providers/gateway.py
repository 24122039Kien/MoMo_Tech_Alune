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


@dataclass
class _Run:
    """What one chat() call carries from link to link."""

    role: str
    request: ChatRequest
    started: float
    skipped: list[str] = field(default_factory=list)
    wait_left: float = 0.0  # LLM_MAX_RETRY_WAIT_S, shared by every link
    dead_hosts: set[str] = field(default_factory=set)


@dataclass
class _Try:
    """The calls made to one link: attempts, retries, the current key."""

    link: Link
    provider: Provider
    retries: int = 0
    attempt: int = 0
    schema_retry_used: bool = False
    key_index: int = 0
    call_started: float = 0.0
    timeout: float = 0.0
    cut_short_possible: bool = False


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
        run = _Run(role, request, time.monotonic(), wait_left=self.max_wait_s)
        if self.disabled:
            return self._template(run, "LLM_DISABLED")

        for link in self.roles[role]:
            if link.provider == TEMPLATE:
                return self._template(run)
            provider = self._usable(run, link)
            if provider is None:
                continue
            result = await self._try_link(run, _Try(link, provider))
            if result is not None:
                return result

        # A chain without `template` at the end is a configuration mistake; stay safe
        return self._template(run)

    def _usable(self, run: "_Run", link: Link) -> "Provider | None":
        """The link's provider, or None (and why) when calling it now would be pointless."""
        provider = self.providers.get(link.provider)
        if provider is None:
            run.skipped.append(f"{link.label} not configured")
        elif provider.host in run.dead_hosts:
            run.skipped.append(f"{link.label} host unreachable")
        elif not provider.breaker_for(link.model).allow():
            run.skipped.append(f"{link.label} circuit open")
        else:
            return provider
        return None

    async def _try_link(self, run: "_Run", t: "_Try") -> ChatResult | None:
        """Calls one link until it answers. None: go on with the next link."""
        while True:
            stop = self._must_stop(run.request)
            if stop:
                return self._template(run, stop)
            remaining = run.request.remaining_s(time.monotonic())
            full_timeout = t.provider.adapter.config.timeout_s
            t.timeout = full_timeout if remaining is None else min(full_timeout, remaining)
            t.cut_short_possible = t.timeout < full_timeout

            key = t.provider.keys.acquire(t.link.model)
            if key is None:
                run.skipped.append(f"{t.link.label} no usable key")
                return None
            t.key_index, api_key = key
            t.attempt += 1
            t.call_started = time.monotonic()

            try:
                message, tokens_in, tokens_out = await t.provider.adapter.complete(
                    t.link.model, run.request, api_key, timeout_s=t.timeout
                )
            except Exception as error:
                if await self._after_error(run, t, error) == "next_link":
                    return None
                continue  # another key, or a retry after the wait

            answer = self._accept(run, t, message, tokens_in, tokens_out)
            if answer == "next_link":
                return None
            if answer == "again":
                continue
            return answer

    def _must_stop(self, request: ChatRequest) -> str | None:
        """'budget' or 'deadline' when no call may start now: the template answers."""
        if self.budget is not None:
            try:
                self.budget.check()
            except BudgetExceeded:
                return "budget"
        remaining = request.remaining_s(time.monotonic())
        if remaining is not None and remaining < MIN_CALL_S:
            return "deadline"
        return None

    async def _after_error(self, run: "_Run", t: "_Try", error: Exception) -> str:
        """What to do after a failed call: 'next_key', 'retry' or 'next_link'."""
        failure = classify(error)
        self._log(
            run.role, run.request, t.link, t.key_index, t.attempt, t.call_started,
            outcome=failure.kind.value if failure else type(error).__name__,
            code=status_code(error),
        )  # fmt: skip
        if failure is None:
            if not isinstance(error, BadResponse) and status_code(error) is None:
                raise error  # a bug in our code, not the provider's answer
            # Rejected request (wrong model name, bad body) or garbage: another link may
            # accept it
            run.skipped.append(f"{t.link.label} rejected ({status_code(error) or 'bad body'})")
            return "next_link"

        cut_short = failure.kind is FailureKind.TIMEOUT and t.cut_short_possible
        if not cut_short:  # our deadline, not the provider's slowness
            t.provider.breaker_for(t.link.model).record_failure(failure)
        if failure.kind in (FailureKind.QUOTA, FailureKind.RATE_LIMIT, FailureKind.AUTH):
            t.provider.keys.report(t.key_index, failure, t.link.model)
            return "next_key"  # the next key, or "no usable key"
        if failure.kind is FailureKind.TIMEOUT:
            run.skipped.append(f"{t.link.label} timeout")
            return "next_link"

        t.retries += 1
        delay = failure.retry_after or backoff_delay(t.retries)
        # Measured again: the failed call itself may have used most of the time
        remaining = run.request.remaining_s(time.monotonic())
        after_wait = None if remaining is None else remaining - delay
        no_time = after_wait is not None and after_wait < MIN_CALL_S
        if t.retries >= self.retries or delay > run.wait_left or no_time:
            run.skipped.append(f"{t.link.label} {failure.kind.value}")
            if failure.kind is FailureKind.NETWORK:
                run.dead_hosts.add(t.provider.host)
            return "next_link"
        run.wait_left -= delay
        await self._sleep(delay)
        return "retry"

    def _accept(
        self, run: "_Run", t: "_Try", message: dict, tokens_in: int, tokens_out: int
    ) -> ChatResult | str:
        """The answer of a successful call, or 'again' / 'next_link' when its JSON is invalid."""
        t.provider.breaker_for(t.link.model).record_success()
        cost = self._cost(t.link, tokens_in, tokens_out)
        if self.budget is not None:
            self.budget.add(cost)

        parsed = None
        if run.request.response_schema is not None:
            try:
                parsed = parse_json_answer(
                    run.request.response_schema, message.get("content") or ""
                )
            except (ValidationError, ValueError):
                self._log(
                    run.role, run.request, t.link, t.key_index, t.attempt, t.call_started,
                    outcome="invalid_json", tokens=(tokens_in, tokens_out), cost=cost,
                )  # fmt: skip
                if not t.schema_retry_used:
                    t.schema_retry_used = True
                    return "again"
                run.skipped.append(f"{t.link.label} invalid json")
                return "next_link"

        latency = self._log(
            run.role, run.request, t.link, t.key_index, t.attempt, t.call_started,
            outcome="ok", tokens=(tokens_in, tokens_out), cost=cost,
        )  # fmt: skip
        return ChatResult(
            message=message,
            provider=t.link.provider,
            model=t.link.model,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            cost_usd=cost,
            latency_ms=latency,
            parsed=parsed,
            skipped=run.skipped,
        )

    async def aclose(self) -> None:
        """Closes the providers' HTTP connections (app shutdown)."""
        for provider in self.providers.values():
            await provider.adapter.aclose()

    # ----- helpers ----- #

    def _cost(self, link: Link, tokens_in: int, tokens_out: int) -> float:
        price = self.prices.get(link.label)
        return price.cost(tokens_in, tokens_out) if price else 0.0

    def _template(self, run: "_Run", reason: str | None = None) -> ChatResult:
        skipped = [*run.skipped, reason] if reason else run.skipped
        logger.warning(
            "llm_template role=%s operation=%s skipped=%s",
            run.role,
            run.request.operation,
            "|".join(skipped) or "-",
        )
        return ChatResult(
            message=None,
            provider=TEMPLATE,
            model="",
            latency_ms=int((time.monotonic() - run.started) * 1000),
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
