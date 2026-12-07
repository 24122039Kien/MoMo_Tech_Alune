"""
Which answer a turn gives, and the response around it. No model calls and no graph here:
plain functions over the turn's results, used by the nodes in build.py.
"""

import logging
import uuid
from dataclasses import dataclass, field

from alune.llm.agents.composer import template_blocks
from alune.llm.graph.state import Route, TurnState
from alune.llm.tools import ToolResults
from alune.llm.verifier import VerifyReport, verify
from alune.policy import load_policy
from alune.schemas import (
    AnswerBlock,
    Card,
    ChatExit,
    ChatMeta,
    ChatResponse,
    ChatStep,
    Recommendation,
)

logger = logging.getLogger("alune.agents")

# alune/policy.yaml hotline_vi, for the English app
HOTLINE_EN = (
    "If you suspect a scam, call your wallet's or bank's official hotline right away and "
    "report it to the police (113)."
)


@dataclass
class TurnOutcome:
    """The response, plus what the API needs to propose an action (alune/actions.py)."""

    response: ChatResponse
    route: Route
    results: ToolResults


@dataclass
class Composed:
    blocks: list[AnswerBlock]
    report: VerifyReport
    revisions: int = 0
    fallback: bool = False
    partial: bool = False
    problems: list[str] = field(default_factory=list)


def template_answer(
    turn: TurnState, recommendation: Recommendation | None, revisions: int = 0
) -> Composed:
    r = turn.results
    blocks = template_blocks(turn, recommendation)
    report = verify(blocks, r.evidence, recommendation, r.decision, r.scam)
    return Composed(blocks, report, revisions, fallback=True)


def settle(
    turn: TurnState,
    recommendation: Recommendation | None,
    attempts: list[Composed],
    revisions: int,
) -> Composed:
    """
    The answer once the revisions are over. The last attempt if it passed everything;
    else a grounded answer only the judge objected to (the latest); else the blocks
    that passed the verifier (exit "partial"); else the template.
    """
    if attempts and not attempts[-1].problems:
        return attempts[-1]
    for attempt in reversed(attempts):
        if attempt.report.ok:
            attempt.revisions = revisions
            return attempt
    r = turn.results
    if attempts:
        best = min(reversed(attempts), key=lambda a: len(a.report.problems))
        kept = best.report.kept_blocks()
        if kept:
            kept_report = verify(kept, r.evidence, recommendation, r.decision, r.scam)
            return Composed(kept, kept_report, revisions, partial=True)
    return template_answer(turn, recommendation, revisions)


def build_outcome(
    turn: TurnState,
    recommendation: Recommendation | None,
    composed: Composed,
    conversation_id: str | None,
    mode: str,
) -> TurnOutcome:
    assert turn.route is not None
    exit_ = _exit(turn, composed)
    blocks = composed.blocks
    scam = turn.results.scam
    if scam is not None and scam.risk == "high":  # handoff: always the safe way out
        hotline = HOTLINE_EN if turn.language == "en" else load_policy().hotline_vi
        blocks = [*blocks, AnswerBlock(text=hotline)]
    response = ChatResponse(
        conversation_id=conversation_id or f"c_{uuid.uuid4().hex[:12]}",
        answer_blocks=blocks,
        recommendation=recommendation,
        alternatives=turn.results.options,
        plan=turn.results.plan,
        cards=_cards(turn),
        evidence=turn.results.evidence,
        meta=ChatMeta(
            claims_total=composed.report.claims_total,
            claims_grounded=composed.report.claims_grounded,
            regenerated=composed.revisions > 0,
            fallback=composed.fallback,
            tools_called=turn.results.tools_called,
            latency_ms=turn.elapsed_ms(),
            exit=exit_,
            revisions=composed.revisions,
            steps=[
                ChatStep(name=s.name, status=s.status, start_ms=s.start_ms, end_ms=s.end_ms)
                for s in turn.steps
            ],
        ),
    )
    logger.info(
        "agent_turn mode=%s intent=%s agents=%s exit=%s timeline=%s latency_ms=%d "
        "grounded=%d/%d revisions=%d fallback=%s",
        mode, turn.route.intent, ",".join(turn.route.agents) or "-", exit_,
        turn.timeline(), response.meta.latency_ms, composed.report.claims_grounded,
        composed.report.claims_total, composed.revisions, composed.fallback,
    )  # fmt: skip
    return TurnOutcome(response, turn.route, turn.results)


def _exit(state: TurnState, composed: Composed) -> ChatExit:
    """The exit of the turn, the most important first."""
    route_ = state.route
    scam = state.results.scam
    if (route_ is not None and route_.intent == "forbidden") or (scam and scam.risk == "high"):
        return "handoff"
    if route_ is not None and route_.need_amount:
        return "clarify"
    if composed.fallback:
        return "template"
    if composed.partial:
        return "partial"
    if composed.revisions:
        return "revised"
    return "answered"


def _cards(state: TurnState) -> list[Card]:
    r = state.results
    cards: list[Card] = []
    if r.scam is not None:
        cards.append(Card(type="scam_alert", data=r.scam.model_dump(mode="json")))
    if r.credit is not None:
        cards.append(Card(type="credit_readiness", data=r.credit.model_dump(mode="json")))
    if r.decision is not None and r.options:
        cards.append(
            Card(
                type="plan_compare",
                data={
                    "decision": r.decision.model_dump(mode="json"),
                    "options": [o.model_dump(mode="json") for o in r.options],
                },
            )
        )
    if r.what_if:
        cards.append(
            Card(type="what_if", data={"paths": [p.model_dump(mode="json") for p in r.what_if]})
        )
    return cards
