"""
The three sub-agents (credit, plan, scam) and the single-agent baseline.

Each sub-agent lets a model choose its tool calls, then `ensure` runs, in code, the calls
the answer cannot do without (a decision for a purchase, a scam check for a pasted
message). So the model adds judgement and notes, but a model that is down, slow or
distracted cannot leave the user without a decision.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from alune.llm import untrusted
from alune.llm.graph.state import Route
from alune.llm.tools import ToolResults, ToolRunner

Ensure = Callable[[ToolRunner, ToolResults, Route], Awaitable[None]]

NEXT_TIER = {"T0": "T1", "T1": "T2"}


async def ensure_credit(runner: ToolRunner, results: ToolResults, route: Route) -> None:
    if results.credit is None:
        await runner.call("score_user", {})
    assert results.credit is not None
    target = NEXT_TIER.get(results.credit.tier)
    if target and not results.what_if:
        await runner.call("what_if", {"target_tier": target})


async def ensure_plan(runner: ToolRunner, results: ToolResults, route: Route) -> None:
    if route.amount is None:
        return
    if results.decision is None:
        await runner.call("decide", {})
    if not results.options:
        await runner.call("plan_purchase", {"item": route.item})
    if not results.odds:  # an advice next to the plan; empty when the history is too short
        await runner.call("instalment_odds", {})


async def ensure_scam(runner: ToolRunner, results: ToolResults, route: Route) -> None:
    if results.scam is None and route.scam_text:
        await runner.call("scam_check", {"text": route.scam_text})


@dataclass(frozen=True)
class AgentSpec:
    name: str
    role: str  # the gateway role (llm_providers.yaml) whose chain this agent uses
    prompt: str
    tools: tuple[str, ...]
    ensure: Ensure | None = None  # None: the orchestrator ensures for every routed agent


AGENTS: dict[str, AgentSpec] = {
    "credit": AgentSpec(
        "credit", "subagent", "credit_agent", ("get_features", "score_user", "what_if"),
        ensure_credit,
    ),
    "plan": AgentSpec("plan", "subagent", "plan_agent", ("decide", "plan_purchase"), ensure_plan),
    "scam": AgentSpec("scam", "scam", "scam_agent", ("scam_check",), ensure_scam),
}  # fmt: skip

SINGLE = AgentSpec(
    "single",
    "subagent",
    "single_agent",
    ("get_features", "score_user", "what_if", "decide", "plan_purchase", "scam_check"),
)


def agent_task(route: Route, message: str) -> str:
    """What the orchestrator tells a sub-agent: the message and what code already read."""
    lines = ["Tin nhắn của người dùng:", untrusted.wrap(message, "message")]
    if route.amount is not None:
        lines.append(f"Số tiền người dùng nói (code đã đọc): {route.amount} VND")
    if route.item:
        lines.append(f"Món hàng: {route.item}")
    if route.scam_text and route.scam_text != message:
        lines += ["Đoạn tin nhắn cần kiểm tra:", untrusted.wrap(route.scam_text, "pasted")]
    return "\n".join(lines)
