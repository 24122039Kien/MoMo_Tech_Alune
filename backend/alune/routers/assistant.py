"""
The assistant: chat (the agent graph), credit, plan and Scam Guard (implementation_plan.md
3.6, flows.md 4 and 10). The user is always the one of the session, never a client header.
"""

import time

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from alune import chat as chat_service
from alune import receipts
from alune.db import DbSession
from alune.llm.agents.composer import recommended_option
from alune.llm.agents.subagents import NEXT_TIER
from alune.llm.graph.build import get_orchestrator
from alune.personas import by_persona_id
from alune.scam import guard
from alune.schemas import (
    ChatRequest,
    ChatResponse,
    CreditResponse,
    CreditResult,
    Evidence,
    PlanRequest,
    PlanResponse,
    ReceiptScanRequest,
    ReceiptScanResponse,
    ScamCheckRequest,
    ScamResult,
    WhatIfPath,
)
from alune.sessions import CurrentSession

router = APIRouter(tags=["assistant"])

SCAM_CHECK_DEADLINE_S = 12.0
EMPTY_SCAM_RESULT = ScamResult(
    check_id="sc_empty",
    risk="low",
    score=0.0,
    scam_type="none",
    advice_vi=(
        "Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận trước khi chuyển."
    ),
)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> ChatResponse:
    orchestrator = get_orchestrator()
    conversation_id, message = await run_in_threadpool(
        chat_service.prepare, db, ctx, body.conversation_id, body.message
    )
    history = await run_in_threadpool(chat_service.load_history, db, conversation_id)
    own_money = await run_in_threadpool(
        chat_service.answer_spending, db, ctx, conversation_id, message, body.language
    )
    if own_money is not None:
        await run_in_threadpool(
            chat_service.remember_turn, db, conversation_id, body.message, own_money.answer_blocks
        )
        return own_money
    persona = by_persona_id(ctx.persona_id)
    message = chat_service.contextualize(history, message)
    outcome = await orchestrator.run(
        ctx.user_id,
        message,
        conversation_id,
        history,
        persona.persona.display_name if persona else None,
        body.language,
    )
    outcome.response.pending_action = await run_in_threadpool(
        chat_service.finish, db, ctx, conversation_id, message, outcome, orchestrator.toolbox
    )
    await run_in_threadpool(
        chat_service.remember_turn,
        db,
        conversation_id,
        body.message,
        outcome.response.answer_blocks,
    )
    return outcome.response


@router.get("/credit", response_model=CreditResponse)
async def credit(ctx: CurrentSession) -> CreditResponse:
    toolbox = get_orchestrator().toolbox
    result = (await run_in_threadpool(toolbox.score_user, ctx.user_id)).data
    paths = []
    if target := NEXT_TIER.get(result.tier):
        paths = (await run_in_threadpool(toolbox.what_if, ctx.user_id, target)).data
    return CreditResponse(**result.model_dump(), what_if_next=paths)


class CreditReadinessResponse(BaseModel):
    """The shape the web app (web/lib/api.ts) reads; same data as /credit plus evidence."""

    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


@router.get("/credit/readiness", response_model=CreditReadinessResponse)
async def credit_readiness(ctx: CurrentSession, db: DbSession) -> CreditReadinessResponse:
    toolbox = get_orchestrator().toolbox
    score = await run_in_threadpool(toolbox.score_user, ctx.user_id)
    outputs = [score]
    if target := NEXT_TIER.get(score.data.tier):
        outputs.append(await run_in_threadpool(toolbox.what_if, ctx.user_id, target))
    evidence = {e.evidence_id: e for out in outputs for e in out.evidence}
    # The credit screen opens these with GET /api/evidence/{id}: keep them for the session,
    # as the chat does, or a factor opened before any chat is a 404
    await run_in_threadpool(chat_service.remember_evidence, db, ctx, list(evidence.values()))
    return CreditReadinessResponse(
        user_id=ctx.user_id,
        credit=score.data,
        what_if=outputs[1].data if len(outputs) > 1 else [],
        evidence=evidence,
    )


@router.post("/plan", response_model=PlanResponse)
async def plan(body: PlanRequest, ctx: CurrentSession) -> PlanResponse:
    toolbox = get_orchestrator().toolbox
    decision = (await run_in_threadpool(toolbox.decide, ctx.user_id, body.amount)).data
    options = (
        await run_in_threadpool(toolbox.plan_purchase, ctx.user_id, body.amount, body.item)
    ).data
    best = recommended_option(decision, options)
    return PlanResponse(
        decision=decision,
        options=options,
        recommended_option_id=best.option_id if best else None,
    )


@router.post("/scam/check", response_model=ScamResult)
async def scam_check(
    body: ScamCheckRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> ScamResult:
    text = (body.text or "").strip()  # only the message: names gave false positives
    if not text.strip():
        return EMPTY_SCAM_RESULT  # the web app shows this as a hint, not an error
    found = await run_in_threadpool(guard.scam_check, text)
    result: ScamResult = found.data
    if result.risk != "high":  # tier 1 already sure of a scam: no model call needed
        deadline = time.monotonic() + SCAM_CHECK_DEADLINE_S
        result = (await guard.review(get_orchestrator().llm, deadline, text, found)).data
    if result.risk != "low":
        quoted = f"{text} {body.recipient_account or ''}"
        await run_in_threadpool(chat_service.record_scam, db, ctx, result, quoted)
    return result


# ---------- Quét hóa đơn (alune/receipts.py) ----------


@router.post("/receipt/scan", response_model=ReceiptScanResponse)
async def scan_receipt(req: ReceiptScanRequest, ctx: CurrentSession) -> ReceiptScanResponse:
    """A draft from a photo; the user checks it and saves it with POST /api/records."""
    return await receipts.scan(req.image_base64, req.mime_type)
