"""sessions, session overlay, actions, conversations, evidence

Revision ID: 0001
Revises:
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TS = sa.DateTime(timezone=True)


def _session_fk() -> sa.ForeignKey:
    return sa.ForeignKey("sessions.token_hash", ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(40), nullable=False),
        sa.Column("persona_id", sa.String(40), nullable=False),
        sa.Column("created_at", _TS, nullable=False),
        sa.Column("expires_at", _TS, nullable=False),
    )
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table(
        "session_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("token_hash", sa.String(64), _session_fk(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("created_at", _TS, nullable=False),
        sa.Column("undone", sa.Boolean, nullable=False),
    )
    op.create_index("ix_session_events_token_hash", "session_events", ["token_hash"])
    op.create_table(
        "actions",
        sa.Column("action_id", sa.String(40), primary_key=True),
        sa.Column("token_hash", sa.String(64), _session_fk(), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("amount", sa.BigInteger, nullable=False),
        sa.Column("level", sa.String(1), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("origin", sa.String(12), nullable=False),
        sa.Column("request", sa.JSON, nullable=False),
        sa.Column("reasons", sa.JSON, nullable=False),
        sa.Column("params", sa.JSON, nullable=False),
        sa.Column("created_at", _TS, nullable=False),
        sa.Column("expires_at", _TS, nullable=False),
        sa.Column("confirm_after", _TS, nullable=True),
        sa.Column("confirm_code", sa.String(12), nullable=True),
        sa.Column("done_at", _TS, nullable=True),
        sa.Column("undo_until", _TS, nullable=True),
        sa.Column("event_id", sa.Integer, nullable=True),
        sa.Column("reason_given", sa.String(300), nullable=True),
    )
    op.create_index("ix_actions_token_hash", "actions", ["token_hash"])
    op.create_table(
        "conversations",
        sa.Column("conversation_id", sa.String(40), primary_key=True),
        sa.Column("token_hash", sa.String(64), _session_fk(), nullable=False),
        sa.Column("pending_clarify", sa.JSON, nullable=True),
        sa.Column("updated_at", _TS, nullable=False),
    )
    op.create_index("ix_conversations_token_hash", "conversations", ["token_hash"])
    op.create_table(
        "evidence",
        sa.Column("token_hash", sa.String(64), _session_fk(), primary_key=True),
        sa.Column("evidence_id", sa.String(120), primary_key=True),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("created_at", _TS, nullable=False),
    )


def downgrade() -> None:
    for table in ("evidence", "conversations", "actions", "session_events", "sessions"):
        op.drop_table(table)
