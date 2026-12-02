"""
Sessions by persona (flows.md 11, KI-03). A judge picks a persona and gets a bearer token;
every other endpoint takes the user from that token, never from the client.

The token is random and shown once; only its sha256 is stored. A session lives 2 hours.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from alune import clock
from alune.db import DbSession
from alune.errors import AluneError
from alune.models import ActionRow, Conversation, EvidenceRow, SessionEvent, SessionRow
from alune.personas import by_persona_id

SESSION_TTL = timedelta(hours=2)


@dataclass(frozen=True)
class SessionContext:
    token_hash: str
    user_id: str
    persona_id: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, persona_id: str) -> tuple[str, SessionRow]:
    data = by_persona_id(persona_id)
    if data is None:
        raise AluneError("Không có nhân vật demo này.", code="unknown_persona", status_code=404)
    now = clock.now()
    # Expired sessions are cleared here, so the table does not grow during the contest
    db.execute(delete(SessionRow).where(SessionRow.expires_at < now - timedelta(days=1)))
    token = secrets.token_urlsafe(32)
    row = SessionRow(
        token_hash=hash_token(token),
        user_id=data.persona.user_id,
        persona_id=persona_id,
        created_at=now,
        expires_at=now + SESSION_TTL,
    )
    db.add(row)
    db.commit()
    return token, row


def lock_session(db: Session, ctx: SessionContext) -> None:
    """
    One change of a session's money at a time: call it before reading the balance, and the
    next request of the same session waits here until this one commits or rolls back.
    Without it, two requests both see enough money and both spend it.

    An UPDATE that changes nothing locks the session's row on Postgres and takes the write
    lock on SQLite (which ignores SELECT ... FOR UPDATE). A commit releases it.
    """
    db.execute(
        update(SessionRow)
        .where(SessionRow.token_hash == ctx.token_hash)
        .values(pin_failed=SessionRow.pin_failed)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()  # whatever was read before the lock may be out of date


def reset_session(db: Session, ctx: SessionContext) -> None:
    """Back to the persona's original data: the session's overlay is deleted.

    Locked like a change of money: a reset in the middle of a confirm would otherwise delete
    the action while the transfer it makes is being written.
    """
    lock_session(db, ctx)
    for table in (SessionEvent, ActionRow, Conversation, EvidenceRow):
        db.execute(delete(table).where(table.token_hash == ctx.token_hash))
    db.commit()


def current_session(
    db: DbSession,
    authorization: Annotated[str | None, Header()] = None,
) -> SessionContext:
    """FastAPI dependency: the session of the `Authorization: Bearer <token>` header."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AluneError("Bạn cần chọn nhân vật demo trước.", code="unauthorized", status_code=401)
    row = db.get(SessionRow, hash_token(token.strip()))
    if row is None or clock.aware(row.expires_at) <= clock.now():
        raise AluneError(
            "Phiên đã hết hạn, bạn chọn lại nhân vật nhé.", code="session_expired", status_code=401
        )
    return SessionContext(row.token_hash, row.user_id, row.persona_id)


CurrentSession = Annotated[SessionContext, Depends(current_session)]
