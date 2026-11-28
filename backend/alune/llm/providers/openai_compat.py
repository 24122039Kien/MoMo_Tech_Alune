"""
One request to any provider that speaks the OpenAI HTTP API: OpenAI, Gemini (its
OpenAI-compatible endpoint), Anthropic (its compatible endpoint), Groq, OpenRouter,
Ollama or vLLM. Switching provider is configuration: a base URL, keys, a model name and
how the provider takes a JSON schema.

"Compatible" is not identical, see StructuredOutput.
"""

import asyncio
import contextlib
import json
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from alune.llm.providers.types import ChatRequest, Message

# How a provider is told which JSON to return. Whatever it is, the gateway validates the
# result with pydantic.
#   json_schema_strict  schema rewritten to the strict subset, strict: true (OpenAI; the
#                       only mode Anthropic's compatible endpoint accepts)
#   json_schema         schema as it is, without strict (Gemini)
#   json_object         the provider only promises JSON; the schema goes into the prompt
StructuredOutput = Literal["json_schema_strict", "json_schema", "json_object"]


class BadResponse(Exception):
    """The provider answered 200 with something that is not a usable completion."""


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    # Up to and including the version, e.g. https://api.openai.com/v1
    base_url: str
    # Empty for a local server without authentication. Not in repr, so not in any log.
    api_keys: list[str] = field(default_factory=list, repr=False)
    structured_output: StructuredOutput = "json_schema"
    # Recent Claude models refuse temperature and top_p
    send_temperature: bool = True
    # Gemini 3+ puts a thought_signature in each tool call (extra_content) and refuses
    # the next round without it. Other providers refuse the unknown field.
    keeps_tool_call_extra: bool = False
    timeout_s: float = 20.0
    requires_key: bool = True

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).netloc


# Keywords every strict implementation understands. Others (minimum, minItems,
# default...) are accepted by some providers and refused by others, so they are left
# out: pydantic validation of the answer still applies them.
_STRICT_KEYWORDS = {"type", "description", "enum", "const", "$ref"}


def strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """
    A pydantic JSON schema rewritten for `strict: true`: every object is closed and
    requires all its properties.
    """
    if "$ref" in schema:
        return {"$ref": schema["$ref"]}  # nothing may stand next to a reference

    result = {key: value for key, value in schema.items() if key in _STRICT_KEYWORDS}

    for key in ("anyOf", "oneOf"):
        if key in schema:
            result["anyOf"] = [strict_schema(option) for option in schema[key]]
    if "items" in schema:
        result["items"] = strict_schema(schema["items"])
    if "$defs" in schema:
        result["$defs"] = {
            name: strict_schema(definition) for name, definition in schema["$defs"].items()
        }

    if schema.get("type") == "object":
        if isinstance(schema.get("additionalProperties"), dict):
            raise ValueError("A dict with free keys cannot be a strict schema")
        properties = schema.get("properties", {})
        result["properties"] = {name: strict_schema(value) for name, value in properties.items()}
        result["required"] = list(properties)
        result["additionalProperties"] = False

    return result


def build_body(config: ProviderConfig, model: str, request: ChatRequest) -> dict[str, Any]:
    messages: list[Message] = [dict(m) for m in request.messages]
    body: dict[str, Any] = {"model": model}

    if request.response_schema is not None:
        schema = request.response_schema.model_json_schema()
        name = request.response_schema.__name__
        if config.structured_output == "json_schema_strict":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": strict_schema(schema)},
            }
        elif config.structured_output == "json_schema":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": name, "schema": schema},
            }
        else:
            body["response_format"] = {"type": "json_object"}
            instruction = (
                "Answer with one JSON object that follows this JSON schema:\n"
                + json.dumps(schema, ensure_ascii=False)
            )
            messages.insert(0, {"role": "system", "content": instruction})

    if request.tools:
        body["tools"] = request.tools
    if request.temperature is not None and config.send_temperature:
        body["temperature"] = request.temperature
    if request.max_tokens is not None:
        body["max_tokens"] = request.max_tokens

    if not config.keeps_tool_call_extra:
        messages = [_without_tool_call_extra(m) for m in messages]
    body["messages"] = messages
    return body


def _without_tool_call_extra(message: Message) -> Message:
    calls = message.get("tool_calls")
    if not calls:
        return message
    return {
        **message,
        "tool_calls": [{k: v for k, v in c.items() if k != "extra_content"} for c in calls],
    }


def clean_message(message: dict[str, Any]) -> Message:
    """
    The assistant message reduced to the fields every OpenAI-compatible provider accepts.

    Providers add their own fields (refusal, reasoning_content, annotations, an index on
    each tool call...). An agent sends this message back in the history of its next call,
    possibly to another provider after a fallback, and an unknown field there is a 400:
    the fallback link would be lost for a reason that has nothing to do with it. The one
    exception kept is a tool call's extra_content, which build_body removes for the
    providers that do not take it.
    """
    cleaned: Message = {"role": "assistant", "content": message.get("content")}
    calls = []
    for call in message.get("tool_calls") or []:
        if not isinstance(call, dict):
            continue
        function = call.get("function") or {}
        extra = call.get("extra_content")
        calls.append(
            {
                "id": call.get("id"),
                "type": "function",
                "function": {
                    "name": function.get("name"),
                    "arguments": function.get("arguments") or "{}",
                },
            }
            | ({"extra_content": extra} if extra else {})
        )
    if calls:
        cleaned["tool_calls"] = calls
    return cleaned


class OpenAICompatAdapter:
    def __init__(self, config: ProviderConfig, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        self._transport = transport  # tests pass a fake server here
        # One client per provider keeps connections open between calls: no new TCP + TLS
        # handshake on each of the 4-6 calls of a chat turn. A client belongs to the event
        # loop it was created in, so a new loop (tests, a reload) gets a new client.
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        if self._client is None or self._client.is_closed or self._client_loop is not loop:
            if self._client is not None and not self._client.is_closed:
                # Its sockets belong to a loop that has ended: close them now instead of
                # leaving them to the garbage collector (ResourceWarning, open sockets)
                # A dead loop's connections may not close cleanly
                with contextlib.suppress(Exception):
                    await self._client.aclose()
            self._client = httpx.AsyncClient(
                timeout=self.config.timeout_s, transport=self._transport
            )
            self._client_loop = loop
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None

    async def complete(
        self, model: str, request: ChatRequest, api_key: str, timeout_s: float | None = None
    ) -> tuple[Message, int, int]:
        """
        One attempt: the assistant message, input tokens, output tokens.
        Raises httpx errors as they are (the gateway classifies them) and BadResponse.
        `timeout_s` overrides the provider's timeout for this call (time left before the
        request's deadline).
        """
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        client = await self._get_client()
        response = await client.post(
            self.config.base_url.rstrip("/") + "/chat/completions",
            headers=headers,
            json=build_body(self.config, model, request),
            timeout=self.config.timeout_s if timeout_s is None else timeout_s,
        )
        response.raise_for_status()

        # Some gateways answer 200 with an error body
        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise BadResponse("unexpected response body") from e
        if not isinstance(message, dict) or not (
            message.get("content") or message.get("tool_calls")
        ):
            raise BadResponse("empty completion")

        usage = data.get("usage") if isinstance(data, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        return (
            clean_message(message),
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )
