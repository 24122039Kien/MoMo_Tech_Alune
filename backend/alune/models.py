"""
Tables of the backend. Changing one means a new Alembic migration (alune/migrations).

Demo data of the personas is never written: what a judge does in a session (transfers,
piggy deposits, installments) is stored as session_events, the session's own overlay
(implementation_plan.md 3.6). Reset deletes the overlay; other sessions never see it.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from alune.db import Base, UTCDateTime


def _session_fk() -> ForeignKey:
    return ForeignKey("sessions.token_hash", ondelete="CASCADE")


class SessionRow(Base):
    __tablename__ = "sessions"

    # sha256 of the bearer token: a leaked database does not leak usable tokens
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(40))
    persona_id: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    # The demo PIN that confirms levels B and C (alune/pin.py): salted scrypt, never the PIN
    pin_hash: Mapped[str | None] = mapped_column(String(160))
    pin_failed: Mapped[int] = mapped_column(Integer, default=0)
    pin_locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())


class SessionEvent(Base):
    __tablename__ = "session_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), _session_fk(), index=True)
    kind: Mapped[str] = mapped_column(
        String(32)
    )  # transfer | piggy_deposit | piggy_withdraw | installment | scam_check
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    undone: Mapped[bool] = mapped_column(Boolean, default=False)


class ActionRow(Base):
    __tablename__ = "actions"

    action_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), _session_fk(), index=True)
    type: Mapped[str] = mapped_column(String(20))
    amount: Mapped[int] = mapped_column(BigInteger)
    level: Mapped[str] = mapped_column(String(1))
    status: Mapped[str] = mapped_column(String(12))
    origin: Mapped[str] = mapped_column(String(12))  # user | assistant
    request: Mapped[dict[str, Any]] = mapped_column(JSON)  # the ActionRequest, as sent
    reasons: Mapped[list[str]] = mapped_column(JSON)
    params: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    confirm_after: Mapped[datetime | None] = mapped_column(UTCDateTime())
    confirm_code: Mapped[str | None] = mapped_column(String(12))
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    undo_until: Mapped[datetime | None] = mapped_column(UTCDateTime())
    event_id: Mapped[int | None] = mapped_column(Integer)
    reason_given: Mapped[str | None] = mapped_column(String(300))


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), _session_fk(), index=True)
    # A purchase question waiting for its price (exit "clarify"): {"message", "until"}
    pending_clarify: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    # The last turns, for follow-up questions: [{"role": "user" | "assistant", "text": ...}]
    history: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class EvidenceRow(Base):
    __tablename__ = "evidence"

    token_hash: Mapped[str] = mapped_column(String(64), _session_fk(), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
