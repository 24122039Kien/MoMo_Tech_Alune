"""
What /api/chat does around the agent graph (flows.md 4 and 11):

1. `prepare`: find the conversation of this session; if the previous turn asked for a price
   (exit "clarify") and this message gives one, ask the graph the completed question.
2. The graph runs (alune/llm/graph/build.py).
3. `finish`: keep the evidence (for /api/evidence/{id}), remember a scam the user showed (the
   action policy blocks a transfer to an account quoted in it), remember a pending clarify,
   and turn the code's recommendation into a pending action the user must confirm.

Database work is synchronous; the router runs it in a thread.
"""

import logging
import re
import time
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from alune import clock, piggy_goal, spending
from alune.actions import propose
from alune.domain.money import format_vnd, parse_amount
from alune.domain.text import fold_vi
from alune.errors import AluneError
from alune.intent import rules_route
from alune.llm.graph.build import TurnOutcome
from alune.llm.tools import Toolbox
from alune.llm.verifier import verify
from alune.models import Conversation, EvidenceRow, SessionEvent
from alune.schemas import (
    ActionRequest,
    AnswerBlock,
    ChatMeta,
    ChatResponse,
    ChatStep,
    Evidence,
    PendingAction,
    ScamResult,
)
from alune.sessions import SessionContext
from alune.wallet import load_view

logger = logging.getLogger("alune.chat")

CLARIFY_TTL = timedelta(minutes=10)
_ACCOUNT = re.compile(r"(?<!\d)\d{8,16}(?!\d)")

HISTORY_TURNS = 6  # question + answer pairs kept per conversation
_TEXT_MAX = 400
# A short question that leans on the one before it
# ("Thế còn trả 6 kỳ thì sao?", also works without diacritics)
_FOLLOW_UP = re.compile(
    r"^(?:the|vay|con|neu|nhung|hay la|sao|tai sao|vi sao)\b|"
    r"\b(?:cai do|mon do|khoan do|phuong an do|the thi|vay thi|the con|vay con)\b|"
    r"\b\d+\s*(?:ky|thang|tuan)\b"
)
_SMALL_TALK = re.compile(r"cam on|\bthanks?\b|\bok(?:e|ay)?\b|tam biet|\bbye\b|duoc roi|dc roi")


def load_history(db: Session, conversation_id: str) -> list[dict[str, str]]:
    """The last turns of the conversation, oldest first: [{"role", "text"}]."""
    conversation = db.get(Conversation, conversation_id)
    return list(conversation.history or []) if conversation is not None else []


def remember_turn(
    db: Session, conversation_id: str, user_text: str, answer_blocks: list[AnswerBlock]
) -> None:
    """Keep the question and the answer of this turn for the next follow-up."""
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        return
    answer = " ".join(block.text for block in answer_blocks)
    turns = [
        *(conversation.history or []),
        {"role": "user", "text": user_text[:_TEXT_MAX]},
        {"role": "assistant", "text": answer[:_TEXT_MAX]},
    ]
    conversation.history = turns[-2 * HISTORY_TURNS :]
    db.commit()


def contextualize(history: list[dict[str, str]], message: str) -> str:
    """A follow-up inherits the subject of the question before it, so the graph can route it:
    "Mua laptop 15 triệu được không?" then "Thế còn trả 6 kỳ thì sao?" is a purchase of 15
    triệu. Anything that stands on its own (or is small talk) is left as it is."""
    previous = next((t["text"] for t in reversed(history) if t.get("role") == "user"), None)
    if previous is None or len(message.split()) > 14:
        return message
    text = fold_vi(message)
    alone = rules_route(message)
    if alone.intent != "other" or alone.third_party or _SMALL_TALK.search(text):
        return message
    if not _FOLLOW_UP.search(text):
        return message
    before = rules_route(previous)
    if before.intent == "purchase" and before.amount:
        return f"{previous} {message}"
    if before.intent in ("credit", "saving"):
        return f"{previous} {message}"
    return message


def prepare(
    db: Session, ctx: SessionContext, conversation_id: str | None, message: str
) -> tuple[str, str]:
    """The conversation id, and the message to give the graph."""
    conversation = db.get(Conversation, conversation_id) if conversation_id else None
    if conversation is None or conversation.token_hash != ctx.token_hash:
        conversation = Conversation(
            conversation_id=f"c_{uuid.uuid4().hex[:12]}",
            token_hash=ctx.token_hash,
            pending_clarify=None,
            updated_at=clock.now(),
        )
        db.add(conversation)
        db.commit()
        return conversation.conversation_id, message

    pending = conversation.pending_clarify
    if pending and clock.now().isoformat() <= pending["until"]:
        alone = rules_route(message)
        # "15 triệu" after "Mình muốn mua laptop": the price of the question asked before
        if parse_amount(message) is not None and alone.intent not in ("scam", "purchase"):
            message = f"{pending['message']} {message}"
    conversation.pending_clarify = None
    db.commit()
    return conversation.conversation_id, message


def record_scam(db: Session, ctx: SessionContext, scam: ScamResult, text: str) -> None:
    """Accounts quoted in a risky message: a transfer to one of them is level D."""
    db.add(
        SessionEvent(
            token_hash=ctx.token_hash,
            kind="scam_check",
            payload={
                "check_id": scam.check_id,
                "risk": scam.risk,
                "scam_type": scam.scam_type,
                "accounts": sorted(set(_ACCOUNT.findall(text))),
            },
            created_at=clock.now(),
            undone=False,
        )
    )
    db.commit()


def _keep_evidence(db: Session, ctx: SessionContext, evidence: list[Evidence]) -> None:
    for item in evidence:
        db.merge(
            EvidenceRow(
                token_hash=ctx.token_hash,
                evidence_id=item.evidence_id,
                data=item.model_dump(mode="json"),
                created_at=clock.now(),
            )
        )


def remember_evidence(db: Session, ctx: SessionContext, evidence: list[Evidence]) -> None:
    """Keep evidence shown outside the chat (the credit screen), so its chips open too."""
    _keep_evidence(db, ctx, evidence)
    db.commit()


def answer_spending(
    db: Session, ctx: SessionContext, conversation_id: str, message: str, language: str = "vi"
) -> ChatResponse | None:
    """Questions about the user's own money, answered by code (alune/spending.py)."""
    started = time.monotonic()
    found = spending.answer(load_view(db, ctx), message, clock.today(), language)
    if found is None:
        return None
    evidence = {e.evidence_id: e for e in found.evidence}
    report = verify(found.blocks, evidence, None, None, None)
    _keep_evidence(db, ctx, found.evidence)
    db.commit()
    elapsed = int((time.monotonic() - started) * 1000)
    return ChatResponse(
        conversation_id=conversation_id,
        answer_blocks=found.blocks,
        evidence=evidence,
        meta=ChatMeta(
            claims_total=report.claims_total,
            claims_grounded=report.claims_grounded,
            tools_called=["spending"],
            latency_ms=elapsed,
            exit="answered",
            steps=[ChatStep(name="spending[code]", status="ok", start_ms=0, end_ms=elapsed)],
        ),
    )


def answer_new_piggy(
    db: Session,
    ctx: SessionContext,
    conversation_id: str,
    message: str,
    toolbox: Toolbox,
    language: str = "vi",
) -> ChatResponse | None:
    """A message like "Tạo quỹ du lịch 5 triệu": a card to create the piggy bank."""
    found = piggy_goal.parse(message)
    if found is None:
        return None
    started = time.monotonic()
    en = language == "en"
    pending = None
    exit_ = "answered"
    if found.name is None or found.goal is None:
        exit_ = "clarify"
        text = (
            "What is the piggy bank for, and how much do you want to save? "
            "For example: “Create a fund Trip to Da Lat 5 million”."
            if en
            else "Bạn muốn heo đất mới để dành cho việc gì, mục tiêu bao nhiêu? "
            "Ví dụ: “Tạo quỹ du lịch Đà Lạt 5 triệu”."
        )
    else:
        request = ActionRequest(type="piggy_create", amount=found.goal, item=found.name)
        try:
            pending = propose(db, ctx, request, toolbox, origin="assistant")
            text = (
                f"I suggest a new piggy bank “{found.name}” with a goal of "
                f"{format_vnd(found.goal)}. Tap Create on the card to make it; no money moves."
                if en
                else f"Mình đề xuất tạo heo đất “{found.name}”, mục tiêu {format_vnd(found.goal)}. "
                "Bạn bấm Tạo heo đất trên thẻ để tạo; chưa có tiền nào di chuyển."
            )
        except AluneError as error:  # duplicate name, too many piggy banks...
            db.rollback()
            text = error.message_vi
    elapsed = int((time.monotonic() - started) * 1000)
    return ChatResponse(
        conversation_id=conversation_id,
        answer_blocks=[AnswerBlock(text=text)],
        meta=ChatMeta(
            tools_called=["piggy_create"],
            latency_ms=elapsed,
            exit=exit_,  # type: ignore[arg-type]
            steps=[ChatStep(name="piggy_create[code]", status="ok", start_ms=0, end_ms=elapsed)],
        ),
        pending_action=pending,
    )


def _proposal(outcome: TurnOutcome, ctx: SessionContext, db: Session) -> ActionRequest | None:
    rec = outcome.response.recommendation
    route = outcome.route
    if rec is None or route.amount is None:
        return None
    if rec.type == "installment":
        return ActionRequest(
            type="installment", amount=route.amount, option_id=rec.option_id, item=route.item
        )
    if rec.type == "snpl":
        option = next((o for o in outcome.results.options if o.option_id == rec.option_id), None)
        if option is None or not option.evidence_ids:
            return None
        detail = outcome.results.evidence[option.evidence_ids[0]].detail
        weekly = int(detail.get("weekly") or option.monthly_payment // 4)
        piggy_id = load_view(db, ctx).data.piggy["piggy_id"]
        return ActionRequest(type="piggy_deposit", amount=weekly, piggy_id=piggy_id)
    return None


def finish(
    db: Session,
    ctx: SessionContext,
    conversation_id: str,
    graph_message: str,
    outcome: TurnOutcome,
    toolbox: Toolbox,
) -> PendingAction | None:
    now = clock.now()
    _keep_evidence(db, ctx, list(outcome.response.evidence.values()))
    conversation = db.get(Conversation, conversation_id)
    if conversation is not None:
        conversation.updated_at = now
        if outcome.response.meta.exit == "clarify":
            conversation.pending_clarify = {
                "message": graph_message,
                "until": (now + CLARIFY_TTL).isoformat(),
            }
    db.commit()

    scam = outcome.results.scam
    if scam is not None and scam.risk != "low":
        record_scam(db, ctx, scam, graph_message)

    request = _proposal(outcome, ctx, db)
    if request is None:
        return None
    try:
        return propose(db, ctx, request, toolbox, origin="assistant")
    except AluneError as error:  # e.g. not enough balance for the first piggy deposit
        logger.info("no_pending_action code=%s", error.code)
        db.rollback()
        return None
