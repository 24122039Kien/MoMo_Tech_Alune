"""
The tool-calling loop every sub-agent runs (implementation_plan.md 13.2 step 2, 13.4).

Bounded on purpose: at most `max_rounds` rounds of tool calls, a deadline handed to every
model call, and no tool that starts another agent. A sub-agent cannot loop forever, wait
for another agent or call back into the router.
"""

import logging
from typing import Protocol

from alune.llm.graph.state import Finding
from alune.llm.providers.types import ChatRequest, ChatResult
from alune.llm.tools import TOOL_SPECS, ToolRunner

logger = logging.getLogger("alune.agents")


class LLM(Protocol):
    """The gateway as the graph sees it; tests pass a scripted fake."""

    async def chat(self, role: str, request: ChatRequest) -> ChatResult: ...


async def run_agent(
    llm: LLM,
    *,
    name: str,
    role: str,
    system: str,
    task: str,
    tools: tuple[str, ...],
    runner: ToolRunner,
    deadline: float,
    max_rounds: int = 4,
) -> Finding:
    """Lets the model call its tools until it writes its notes, within bounds."""
    messages: list[dict] = [
        {"role": "system", "content": system},
        {"role": "user", "content": task},
    ]
    specs = [TOOL_SPECS[t] for t in tools]
    evidence_ids: list[str] = []

    for _ in range(max_rounds):
        result = await llm.chat(
            role,
            ChatRequest(
                messages=messages,
                tools=specs,
                max_tokens=500,
                operation=f"{name}_agent",
                deadline=deadline,
            ),
        )
        if result.is_template:
            return Finding(name, "partial", "", evidence_ids)
        calls = result.tool_calls
        if not calls:
            return Finding(name, "ok", (result.content or "").strip(), evidence_ids)

        messages.append(result.message or {"role": "assistant", "content": None})
        for call in calls:
            function = call.get("function") or {}
            tool_name = function.get("name", "")
            if tool_name not in tools:
                content = f'{{"error": "tool {tool_name!r} is not available to this agent"}}'
                ids: list[str] = []
            else:
                content, ids = await runner.call_for_model(tool_name, function.get("arguments"))
            evidence_ids += [i for i in ids if i not in evidence_ids]
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "content": content})

    logger.info("agent_rounds_exhausted agent=%s rounds=%d", name, max_rounds)
    return Finding(name, "partial", "", evidence_ids)
