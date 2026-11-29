"""
The assistant: chat (the agent graph), credit, plan and Scam Guard (implementation_plan.md
3.6, flows.md 4 and 10). The user is always the one of the session, never a client header.
"""

import time

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from alune import chat as chat_service
from alune.db import DbSession
from alune.errors import AluneError
from alune.llm.agents.subagents import NEXT_TIER
from alune.llm.graph.build import get_orchestrator
from alune.scam import guard
from alune.schemas import (
    ChatRequest,
    ChatResponse,
    CreditResponse,
    PlanRequest,
    PlanResponse,
    ScamCheckRequest,
    ScamResult,
)
from alune.sessions import CurrentSession

router = APIRouter(tags=["assistant"])

SCAM_CHECK_DEADLINE_S = 12.0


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
    outcome = await orchestrator.run(ctx.user_id, message, conversation_id)
    outcome.response.pending_action = await run_in_threadpool(
        chat_service.finish, db, ctx, conversation_id, message, outcome, orchestrator.toolbox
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


@router.post("/plan", response_model=PlanResponse)
async def plan(body: PlanRequest, ctx: CurrentSession) -> PlanResponse:
    toolbox = get_orchestrator().toolbox
    decision = (await run_in_threadpool(toolbox.decide, ctx.user_id, body.amount)).data
    options = (
        await run_in_threadpool(toolbox.plan_purchase, ctx.user_id, body.amount, body.item)
    ).data
    return PlanResponse(decision=decision, options=options)


@router.post("/scam/check", response_model=ScamResult)
async def scam_check(
    body: ScamCheckRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> ScamResult:
    text = body.text or " ".join(x for x in (body.recipient_name, body.recipient_account) if x)
    if not text.strip():
        raise AluneError("Bạn dán tin nhắn cần kiểm tra nhé.", code="empty", status_code=422)
    found = await run_in_threadpool(guard.scam_check, text)
    deadline = time.monotonic() + SCAM_CHECK_DEADLINE_S
    reviewed = await guard.review(get_orchestrator().llm, deadline, text, found)
    result: ScamResult = reviewed.data
    if result.risk != "low":
        quoted = f"{text} {body.recipient_account or ''}"
        await run_in_threadpool(chat_service.record_scam, db, ctx, result, quoted)
    return result
