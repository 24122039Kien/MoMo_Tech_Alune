"""Personas and sessions (implementation_plan.md 3.6, flows.md 11)."""

from fastapi import APIRouter

from alune import clock, pin
from alune.db import DbSession
from alune.personas import by_persona_id, list_personas
from alune.schemas import (
    OkResponse,
    Persona,
    PinSet,
    PinStatus,
    SessionCreate,
    SessionResponse,
)
from alune.sessions import CurrentSession, create_session, reset_session

router = APIRouter(tags=["session"])


@router.get("/personas", response_model=list[Persona])
def personas() -> list[Persona]:
    return list_personas()


@router.post("/session", response_model=SessionResponse)
def start_session(body: SessionCreate, db: DbSession) -> SessionResponse:
    token, row = create_session(db, body.persona_id)
    data = by_persona_id(body.persona_id)
    assert data is not None
    expires_at = clock.to_vn(row.expires_at)
    assert expires_at is not None
    return SessionResponse(token=token, expires_at=expires_at, persona=data.persona)


@router.post("/session/reset", response_model=OkResponse)
def reset(ctx: CurrentSession, db: DbSession) -> OkResponse:
    reset_session(db, ctx)
    return OkResponse()


@router.get("/session/pin", response_model=PinStatus)
def pin_status(ctx: CurrentSession, db: DbSession) -> PinStatus:
    return pin.status(db, ctx)


@router.post("/session/pin", response_model=PinStatus)
def set_pin(body: PinSet, ctx: CurrentSession, db: DbSession) -> PinStatus:
    """The session's demo PIN (levels B and C). Changing it needs the current PIN."""
    return pin.set_pin(db, ctx, body.pin, body.current_pin)
