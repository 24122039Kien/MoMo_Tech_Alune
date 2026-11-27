"""
The gateway's own request and result, in the OpenAI Chat Completions format.

Messages and tools stay plain dicts in that format (`{"role": ..., "content": ...}`,
`{"type": "function", "function": {...}}`) so an agent can pass them on unchanged.
"""

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

Message = dict[str, Any]
Tool = dict[str, Any]


@dataclass
class ChatRequest:
    messages: list[Message]
    tools: list[Tool] | None = None
    # When set, the answer must be one JSON object valid against this model. The gateway
    # validates it and, when it is not valid, retries once and then tries the next link.
    response_schema: type[BaseModel] | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    # A short name for logs and cost reports, e.g. "router", "credit_agent"
    operation: str = "chat"
    # Absolute time.monotonic() by which the gateway must answer, template included.
    # The graph computes it once per turn (TURN_DEADLINE_S) and passes it to every call,
    # so a chain of slow providers cannot make the user wait past it (13.4).
    deadline: float | None = None

    def remaining_s(self, now: float) -> float | None:
        return None if self.deadline is None else self.deadline - now


@dataclass
class ChatResult:
    # The assistant message: {"role": "assistant", "content": ..., "tool_calls": [...]}.
    # None when the chain ended with the template: the caller builds the answer from
    # its own data (meta.fallback = true).
    message: Message | None
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    # Set when response_schema was given and the answer was valid
    parsed: BaseModel | None = None
    # Each link tried before this one, with why it was left: ["gemini:x quota", ...]
    skipped: list[str] = field(default_factory=list)

    @property
    def is_template(self) -> bool:
        return self.message is None

    @property
    def content(self) -> str | None:
        return None if self.message is None else self.message.get("content")

    @property
    def tool_calls(self) -> list[dict[str, Any]]:
        if self.message is None:
            return []
        return self.message.get("tool_calls") or []
