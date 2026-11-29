"""API endpoints chính kết nối Frontend với LLM Orchestrator, Scam Guard và ML/Demo Toolbox."""

from __future__ import annotations

import hashlib
import unicodedata

from fastapi import APIRouter, Header
from pydantic import BaseModel, Field

from alune.config import get_settings
from alune.demo.toolbox import SAFE_ALTERNATIVES, SCAM_ADVICE, USERS
from alune.llm.graph.build import build_toolbox, get_orchestrator
from alune.scam.rules import as_scam_signals, check as check_scam_rules
from alune.schemas import (
    ChatRequest,
    ChatResponse,
    CreditResult,
    Evidence,
    PlanRequest,
    PlanResponse,
    ScamCheckRequest,
    ScamResult,
    ScamSignal,
    Tier,
    WhatIfPath,
)

router = APIRouter(tags=["assistant"])


def _resolve_user_id(x_user_id: str | None) -> str:
    """Map user_id về một demo user hợp lệ khi dùng DemoToolbox."""
    if x_user_id and x_user_id in USERS:
        return x_user_id
    return "u_an"


class CreditReadinessResponse(BaseModel):
    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> ChatResponse:
    user_id = _resolve_user_id(x_user_id)
    orchestrator = get_orchestrator()
    return await orchestrator.run_turn(user_id, req.message, req.conversation_id)


@router.post("/scam/check", response_model=ScamResult)
def scam_check(req: ScamCheckRequest) -> ScamResult:
    parts = [p for p in [req.text, req.recipient_name, req.recipient_account] if p]
    raw_text = unicodedata.normalize("NFC", " ".join(parts).strip())
    check_id = "sc_" + hashlib.sha1(raw_text.encode("utf-8")).hexdigest()[:10]

    if not raw_text:
        return ScamResult(
            check_id=check_id,
            risk="low",
            score=0.0,
            scam_type="none",
            signals=[],
            advice_vi="Vui lòng nhập nội dung tin nhắn hoặc thông tin cần kiểm tra.",
            safe_alternatives=[],
            evidence_ids=[],
        )

    rule_res = check_scam_rules(raw_text)
    signals = [ScamSignal(**item) for item in as_scam_signals(rule_res)]
    evidence_ids = [f"ev_scam_{check_id}_{i}" for i in range(1, len(signals) + 1)]

    return ScamResult(
        check_id=check_id,
        risk=rule_res.risk,
        score=rule_res.score,
        scam_type=rule_res.scam_type,  # type: ignore[arg-type]
        signals=signals,
        advice_vi=SCAM_ADVICE[rule_res.risk],
        safe_alternatives=SAFE_ALTERNATIVES if rule_res.risk != "low" else [],
        evidence_ids=evidence_ids,
    )


@router.post("/plan", response_model=PlanResponse)
def plan_purchase(
    req: PlanRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> PlanResponse:
    user_id = _resolve_user_id(x_user_id)
    toolbox = build_toolbox(get_settings().ml_impl)
    decision_out = toolbox.decide(user_id, req.amount)
    plan_out = toolbox.plan_purchase(user_id, req.amount, req.item)
    return PlanResponse(decision=decision_out.data, options=plan_out.data)


@router.get("/credit/readiness", response_model=CreditReadinessResponse)
def credit_readiness(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> CreditReadinessResponse:
    user_id = _resolve_user_id(x_user_id)
    toolbox = build_toolbox(get_settings().ml_impl)
    score_out = toolbox.score_user(user_id)
    credit: CreditResult = score_out.data

    target_tier: Tier = "T1" if credit.tier == "T0" else "T2"
    what_if_out = toolbox.what_if(user_id, target_tier)

    evidence = {e.evidence_id: e for e in [*score_out.evidence, *what_if_out.evidence]}
    return CreditReadinessResponse(
        user_id=user_id,
        credit=credit,
        what_if=what_if_out.data,
        evidence=evidence,
    )
