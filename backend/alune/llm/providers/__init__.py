"""LLM gateway (implementation_plan.md 13.5): many providers, many keys, OpenAI format,
every chain ends with a template. Owner: Kiên."""

from alune.llm.providers.gateway import TEMPLATE, Gateway, Link
from alune.llm.providers.registry import build_gateway, get_gateway
from alune.llm.providers.types import ChatRequest, ChatResult

__all__ = [
    "TEMPLATE",
    "ChatRequest",
    "ChatResult",
    "Gateway",
    "Link",
    "build_gateway",
    "get_gateway",
]
