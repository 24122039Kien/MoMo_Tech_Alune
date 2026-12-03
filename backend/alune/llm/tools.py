"""
The tools agents may call, and the runner that executes them for one turn.

Rules the runner enforces whatever the model asks:
- `user_id` comes from the session, never from the model: no tool takes it as argument.
- The amount the user wrote is read by code (`TurnState.amount`); a different amount in
  the model's arguments is replaced by it, so a typo of the model cannot change a decision.
- Every tool returns its evidence; the runner keeps it for the composer and the verifier.
- The same call twice in a turn (two agents asking `decide` for instance) runs once.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel

from alune.domain.tool_output import ToolOutput
from alune.llm import untrusted
from alune.schemas import (
    CreditResult,
    Decision,
    Evidence,
    FeatureValue,
    InstalmentOdds,
    Money,
    PlanOption,
    PurchasePlan,
    ScamResult,
    Tier,
    WhatIfPath,
)

logger = logging.getLogger("alune.agents")


class Toolbox(Protocol):
    """What the agents can ask. ML (Tu), the plan calculator and Scam Guard implement it."""

    def get_features(self, user_id: str) -> ToolOutput: ...  # list[FeatureValue]

    def score_user(self, user_id: str) -> ToolOutput: ...  # CreditResult

    def decide(self, user_id: str, amount: Money) -> ToolOutput: ...  # Decision

    def plan_purchase(self, user_id: str, amount: Money, item: str) -> ToolOutput: ...

    def what_if(self, user_id: str, target_tier: Tier) -> ToolOutput: ...  # list[WhatIfPath]

    def scam_check(self, user_id: str, text: str) -> ToolOutput: ...  # ScamResult

    # list[InstalmentOdds]: an advice next to the plan, empty when the history is too short
    def instalment_odds(self, user_id: str, amount: Money) -> ToolOutput: ...


def _tool(name: str, description: str, properties: dict[str, Any] | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": list(properties or {}),
                "additionalProperties": False,
            },
        },
    }


_AMOUNT = {"type": "integer", "description": "Số tiền VND, số nguyên"}

TOOL_SPECS: dict[str, dict[str, Any]] = {
    "get_features": _tool(
        "get_features", "Các chỉ số hành vi 6 tháng của người dùng, kèm evidence_id."
    ),
    "score_user": _tool(
        "score_user", "Bậc tín dụng (T0/T1/T2), xác suất vỡ nợ và các yếu tố chính."
    ),
    "decide": _tool(
        "decide",
        "Quyết định của code cho một khoản mua: approve, counter_offer hoặc save_first.",
        {"amount": _AMOUNT},
    ),
    "plan_purchase": _tool(
        "plan_purchase",
        "Các phương án thanh toán hợp lệ cho món hàng, với số tiền mỗi kỳ do code tính.",
        {"amount": _AMOUNT, "item": {"type": "string", "description": "Tên món hàng"}},
    ),
    # Run by code for every purchase plan (subagents.ensure_plan); no agent is offered it
    "instalment_odds": _tool(
        "instalment_odds",
        "Khả năng tháng nào cũng còn đủ tiền trả một kỳ góp, theo dự báo chi tiêu.",
        {"amount": _AMOUNT},
    ),
    "what_if": _tool(
        "what_if",
        "Lộ trình nhỏ nhất để lên bậc mong muốn.",
        {"target_tier": {"type": "string", "enum": ["T1", "T2"]}},
    ),
    "scam_check": _tool(
        "scam_check",
        "Kiểm tra một tin nhắn hoặc yêu cầu chuyển tiền có dấu hiệu lừa đảo không.",
        {"text": {"type": "string", "description": "Nguyên văn tin nhắn cần kiểm tra"}},
    ),
}


class ToolError(Exception):
    pass


@dataclass
class ToolResults:
    """What the tools of one turn found: the single source of numbers for the answer."""

    evidence: dict[str, Evidence] = field(default_factory=dict)
    tools_called: list[str] = field(default_factory=list)
    features: list[FeatureValue] = field(default_factory=list)
    credit: CreditResult | None = None
    decision: Decision | None = None
    options: list[PlanOption] = field(default_factory=list)
    odds: list[InstalmentOdds] = field(default_factory=list)
    what_if: list[WhatIfPath] = field(default_factory=list)
    scam: ScamResult | None = None
    plan: PurchasePlan | None = None  # set by composer.attach_plan, from the above


class ToolRunner:
    def __init__(
        self,
        toolbox: Toolbox,
        user_id: str,
        results: ToolResults,
        amount: Money | None = None,
        item: str | None = None,
        scam_review: Callable[[str, ToolOutput], Awaitable[ToolOutput]] | None = None,
    ):
        self.toolbox = toolbox
        # Scam Guard's LLM and model tiers (alune/scam/guard.py review)
        self.scam_review = scam_review
        self.user_id = user_id
        self.results = results
        self.amount = amount
        self.item = item
        self._cache: dict[str, asyncio.Task[ToolOutput]] = {}

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolOutput:
        """Runs a tool (once per turn for the same arguments) and records its results."""
        kwargs = self._arguments(name, arguments)
        key = f"{name}:{json.dumps(kwargs, sort_keys=True, ensure_ascii=False)}"
        task = self._cache.get(key)
        if task is None:
            task = asyncio.ensure_future(self._run(name, kwargs))
            self._cache[key] = task
            output = await task
            self._record(name, output)
            return output
        return await task

    async def _run(self, name: str, kwargs: dict[str, Any]) -> ToolOutput:
        function: Callable[..., ToolOutput] = getattr(self.toolbox, name)
        # ML may be CPU-bound (SHAP): a thread keeps the other agents running
        output = await asyncio.to_thread(function, self.user_id, **kwargs)
        if name == "scam_check" and self.scam_review is not None:
            output = await self.scam_review(kwargs["text"], output)
        return output

    async def call_for_model(self, name: str, raw_arguments: str) -> tuple[str, list[str]]:
        """A tool call asked by a model: the JSON to send back, and the evidence ids."""
        try:
            arguments = json.loads(raw_arguments or "{}")
            if not isinstance(arguments, dict):
                raise ToolError("arguments must be a JSON object")
            output = await self.call(name, arguments)
        except (ToolError, json.JSONDecodeError, TypeError, ValueError) as error:
            logger.warning("tool_rejected tool=%s error=%s", name, error)
            # Say what to change: a bare error makes a model retry the same call
            hint = "Gọi lại tool này với tham số hợp lệ (một JSON object), hoặc viết ghi chú."
            return json.dumps({"error": str(error), "hint": hint}, ensure_ascii=False), []
        return to_model_json(output), [ev.evidence_id for ev in output.evidence]

    def _arguments(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in TOOL_SPECS:
            raise ToolError(f"unknown tool {name!r}")
        if name in ("decide", "plan_purchase", "instalment_odds"):
            amount = self.amount if self.amount is not None else arguments.get("amount")
            if not isinstance(amount, int) or amount <= 0:
                raise ToolError("amount must be a positive integer of VND")
            if self.amount is not None and arguments.get("amount") not in (None, self.amount):
                logger.info("tool_amount_overridden tool=%s by=user_message", name)
            if name in ("decide", "instalment_odds"):
                return {"amount": amount}
            item = str(arguments.get("item") or self.item or "món hàng")
            return {"amount": amount, "item": item[:80]}
        if name == "what_if":
            tier = arguments.get("target_tier")
            if tier not in ("T1", "T2"):
                raise ToolError("target_tier must be T1 or T2")
            return {"target_tier": tier}
        if name == "scam_check":
            text = arguments.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ToolError("text is required")
            # The model may copy the <untrusted_data> block it was given, tags included
            return {"text": untrusted.unwrap(text)[:5000]}
        return {}

    def _record(self, name: str, output: ToolOutput) -> None:
        results = self.results
        if name not in results.tools_called:
            results.tools_called.append(name)
        for evidence in output.evidence:
            results.evidence[evidence.evidence_id] = evidence
        data = output.data
        if name == "get_features":
            results.features = list(data)
        elif name == "score_user":
            results.credit = data
        elif name == "decide":
            results.decision = data
        elif name == "plan_purchase":
            results.options = list(data)
        elif name == "instalment_odds":
            results.odds = list(data)
        elif name == "what_if":
            results.what_if = list(data)
        elif name == "scam_check":
            results.scam = data


def to_model_json(output: ToolOutput, max_chars: int = 6_000) -> str:
    """Tool output for a model: the data and the evidence it may cite, nothing else."""

    def dump(value: Any) -> Any:
        if isinstance(value, BaseModel):
            return value.model_dump(mode="json", exclude={"tx_ids", "cashflow"})
        if isinstance(value, list):
            return [dump(item) for item in value]
        return value

    payload = {
        "data": dump(output.data),
        "evidence": [
            {"evidence_id": e.evidence_id, "label_vi": e.label_vi, "value": e.value, "unit": e.unit}
            for e in output.evidence
        ],
    }
    text = json.dumps(payload, ensure_ascii=False)
    return text if len(text) <= max_chars else text[:max_chars]
