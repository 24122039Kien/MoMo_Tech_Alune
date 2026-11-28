"""
Builds the gateway from llm_providers.yaml (no keys in it) and the environment (keys).

Changing a model or a provider is configuration only:
- edit the yaml, or
- override one role from the environment: LLM_ROLE_COMPOSER=openai:gpt-x,template
Keys: each provider lists the environment variables that may hold one of its keys
(ANTHROPIC_API_KEY_1, ANTHROPIC_API_KEY_2...). Empty ones are ignored, and a provider
without any key is left out, so its links are skipped instead of failing every time.
"""

import asyncio
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from dotenv import dotenv_values
from pydantic import BaseModel, Field, field_validator

from alune.config import get_settings
from alune.llm.providers.gateway import TEMPLATE, Gateway, Link, Provider
from alune.llm.providers.keypool import CircuitBreaker, KeyPool
from alune.llm.providers.openai_compat import OpenAICompatAdapter, ProviderConfig
from alune.llm.providers.pricing import DailyBudget, Price

logger = logging.getLogger("alune.llm")

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "llm_providers.yaml"


class ProviderSpec(BaseModel):
    # Only the OpenAI-compatible protocol is implemented. Claude goes through Anthropic's
    # compatible endpoint (json_schema_strict, no temperature); a native adapter can be
    # added behind the same interface if a missing feature is needed.
    kind: Literal["openai_compat"] = "openai_compat"
    base_url: str
    api_key_envs: list[str] = Field(default_factory=list)
    structured_output: Literal["json_schema_strict", "json_schema", "json_object"] = "json_schema"
    send_temperature: bool = True
    keeps_tool_call_extra: bool = False
    requires_key: bool = True
    timeout_s: float | None = None


class PriceSpec(BaseModel):
    input: float = Field(alias="in", ge=0)
    output: float = Field(alias="out", ge=0)


class ProvidersFile(BaseModel):
    providers: dict[str, ProviderSpec]
    roles: dict[str, list[str]]
    pricing_usd_per_1m: dict[str, PriceSpec] = Field(default_factory=dict)

    @field_validator("roles")
    @classmethod
    def chains_end_with_template(cls, roles: dict[str, list[str]]) -> dict[str, list[str]]:
        for role, chain in roles.items():
            if not chain or chain[-1].strip() != TEMPLATE:
                raise ValueError(f"role {role!r} must end with 'template'")
            for text in chain:
                Link.parse(text)
        return roles


def _environment(env_file: str | Path | None) -> dict[str, str]:
    values = {k: v for k, v in dotenv_values(env_file).items() if v} if env_file else {}
    values.update({k: v for k, v in os.environ.items() if v})
    return values


# The app's spend of the day lives outside the gateway: reloading the gateway (new yaml,
# new keys) must not give the day a fresh budget.
_app_budget: DailyBudget | None = None


def app_budget(limit_usd: float) -> DailyBudget:
    global _app_budget
    if _app_budget is None:
        _app_budget = DailyBudget(limit_usd)
    _app_budget.limit_usd = limit_usd  # a new DAILY_BUDGET_USD applies on reload
    return _app_budget


def build_gateway(
    path: str | Path = DEFAULT_FILE,
    env: dict[str, str] | None = None,
    transport=None,
    budget: DailyBudget | None = None,
) -> Gateway:
    """`budget`: the spend to count against; None = a new one (tests, scripts)."""
    settings = get_settings()
    env = _environment(".env") if env is None else env
    spec = ProvidersFile.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    providers: dict[str, Provider] = {}
    for name, p in spec.providers.items():
        keys = [env[var].strip() for var in p.api_key_envs if env.get(var, "").strip()]
        if p.requires_key and not keys:
            logger.info("llm provider %s has no key in the environment: skipped", name)
            continue
        config = ProviderConfig(
            name=name,
            base_url=p.base_url,
            api_keys=keys,
            structured_output=p.structured_output,
            send_temperature=p.send_temperature,
            keeps_tool_call_extra=p.keeps_tool_call_extra,
            timeout_s=p.timeout_s or settings.llm_timeout_s,
            requires_key=p.requires_key,
        )
        providers[name] = Provider(
            adapter=OpenAICompatAdapter(config, transport=transport),
            keys=KeyPool(keys or [""]),
            breaker=CircuitBreaker(),
        )

    roles: dict[str, list[Link]] = {}
    for role, chain in spec.roles.items():
        override = [part.strip() for part in env.get(f"LLM_ROLE_{role.upper()}", "").split(",")]
        override = [part for part in override if part]
        if override:
            chain = override
            if chain[-1] != TEMPLATE:
                chain.append(TEMPLATE)  # the app must never be left without an answer
        roles[role] = [Link.parse(text) for text in chain]

    prices = {label: Price(p.input, p.output) for label, p in spec.pricing_usd_per_1m.items()}
    for role, chain in roles.items():
        for link in chain:
            if link.provider != TEMPLATE and link.label not in prices:
                logger.warning(
                    "llm role %s uses %s without a price: its cost counts as 0 "
                    "against DAILY_BUDGET_USD",
                    role,
                    link.label,
                )

    return Gateway(
        providers=providers,
        roles=roles,
        prices=prices,
        budget=budget or DailyBudget(settings.daily_budget_usd),
        disabled=settings.llm_disabled,
        retries=settings.llm_retries,
        max_wait_s=settings.llm_max_retry_wait_s,
    )


@lru_cache
def get_gateway() -> Gateway:
    """
    The app's gateway. Reload the yaml and the keys with `await reload_gateway()`, not
    `cache_clear()` alone, which leaves the old gateway's connections open. The day's
    spend is kept either way (app_budget).
    """
    settings = get_settings()
    return build_gateway(
        settings.llm_providers_file or DEFAULT_FILE,
        budget=app_budget(settings.daily_budget_usd),
    )


# Requests already running on the old gateway keep its connections until they finish.
# Every turn ends within TURN_DEADLINE_S (25 s), so a minute is enough.
RELOAD_GRACE_S = 60.0
_closing: set[asyncio.Task] = set()  # keeps the closing tasks from being garbage collected


async def reload_gateway(grace_s: float = RELOAD_GRACE_S) -> Gateway:
    """
    A new gateway from the yaml and the environment (POST /api/admin/llm/reload). The old
    one is closed after `grace_s`, so a reload neither cuts a running request nor leaks
    the old connections.
    """
    old = get_gateway() if get_gateway.cache_info().currsize else None
    get_gateway.cache_clear()
    new = get_gateway()
    if old is not None:

        async def close_later() -> None:
            await asyncio.sleep(grace_s)
            await old.aclose()

        task = asyncio.create_task(close_later())
        _closing.add(task)
        task.add_done_callback(_closing.discard)
    return new
