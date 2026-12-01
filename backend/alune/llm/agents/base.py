"""
The tool-calling loop every sub-agent runs (implementation_plan.md 13.2 step 2, 13.4).

Bounded on purpose: at most `max_rounds` rounds of tool calls, a deadline handed to every
model call, and no tool that starts another agent. A sub-agent cannot loop forever, wait
for another agent or call back into the router.
"""

import json
import logging
from typing import Protocol

from alune.llm.graph.state import Finding
from alune.llm.providers.types import ChatRequest, ChatResult
from alune.llm.tools import TOOL_SPECS, ToolRunner

logger = logging.getLogger("alune.agents")

REPEAT_REMINDER = (
    "Bạn vừa gọi lại đúng các tool đó với cùng tham số, nên kết quả không đổi. Hãy dùng kết "
    "quả đã có để viết ghi chú ngay, đừng gọi lại."
)


def _call_key(call: dict) -> str:
    """One tool call as "name:arguments", arguments with their keys sorted when JSON."""
    function = call.get("function") or {}
    raw = function.get("arguments") or "{}"
    try:
        arguments = json.dumps(json.loads(raw), sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        arguments = str(raw)
    return f"{function.get('name', '')}:{arguments}"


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
    seen: set[str] = set()  # "name:arguments" already called this turn
    repeats = 0  # rounds in which every call was one already made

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

        keys = {_call_key(call) for call in calls}
        repeated = keys <= seen
        if repeated:
            # Same tools, same arguments: the results cannot change. Remind once, then stop
            # instead of spending the rest of the rounds and the turn deadline on a loop.
            repeats += 1
            logger.info("agent_repeated_calls agent=%s repeats=%d", name, repeats)
            if repeats >= 2:
                return Finding(name, "partial", "", evidence_ids)
        seen |= keys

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
        if repeated:
            messages.append({"role": "user", "content": REPEAT_REMINDER})

    logger.info("agent_rounds_exhausted agent=%s rounds=%d", name, max_rounds)
    return Finding(name, "partial", "", evidence_ids)
