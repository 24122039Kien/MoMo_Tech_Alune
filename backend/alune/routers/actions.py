"""Actions with money, levels A–D (decisions_2811.md 2.2, flows.md 9)."""

from fastapi import APIRouter

from alune import actions as service
from alune.db import DbSession
from alune.llm.graph.build import get_orchestrator
from alune.schemas import (
    ActionBatchRequest,
    ActionConfirm,
    ActionRequest,
    ActionResult,
    PendingAction,
)
from alune.sessions import CurrentSession

router = APIRouter(prefix="/actions", tags=["actions"])


@router.post("", response_model=PendingAction)
def create(
    body: ActionRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> PendingAction:
    """An action the user starts: level A runs at once (with undo), the others wait."""
    return service.propose(db, ctx, body, get_orchestrator().toolbox, origin="user")


@router.post("/batch", response_model=list[PendingAction])
def create_batch(
    body: ActionBatchRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> list[PendingAction]:
    """Two to five transfers said in one sentence: one action each, limits judged on the total."""
    return service.propose_batch(db, ctx, body.transfers, get_orchestrator().toolbox)


@router.post("/{action_id}/confirm", response_model=ActionResult)
def confirm(
    action_id: str,
    body: ActionConfirm,
    ctx: CurrentSession,
    db: DbSession,
) -> ActionResult:
    return service.confirm(db, ctx, action_id, body, get_orchestrator().toolbox)


@router.post("/{action_id}/cancel", response_model=PendingAction)
def cancel(
    action_id: str,
    ctx: CurrentSession,
    db: DbSession,
) -> PendingAction:
    return service.cancel(db, ctx, action_id)


@router.post("/{action_id}/undo", response_model=PendingAction)
def undo(
    action_id: str,
    ctx: CurrentSession,
    db: DbSession,
) -> PendingAction:
    return service.undo(db, ctx, action_id)
