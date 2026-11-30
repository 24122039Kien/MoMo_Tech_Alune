"""Wallet, transactions and evidence of the session's persona (implementation_plan.md 3.6)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query

from alune import records
from alune import wallet as wallet_service
from alune.db import DbSession
from alune.errors import AluneError
from alune.models import EvidenceRow
from alune.schemas import (
    EvidenceDetail,
    OkResponse,
    Transaction,
    TransactionCreate,
    TransactionPage,
    TransactionUpdate,
    WalletResponse,
)
from alune.sessions import CurrentSession

router = APIRouter(tags=["wallet"])


@router.get("/wallet", response_model=WalletResponse)
def wallet(ctx: CurrentSession, db: DbSession) -> WalletResponse:
    return wallet_service.wallet(db, ctx)


@router.get("/transactions", response_model=TransactionPage)
def transactions(
    ctx: CurrentSession,
    db: DbSession,
    category: str | None = None,
    start: Annotated[datetime | None, Query(alias="from")] = None,
    end: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 30,
    cursor: str | None = None,
) -> TransactionPage:
    return wallet_service.transactions(db, ctx, category, start, end, limit, cursor)


@router.post("/transactions", response_model=Transaction)
def record(body: TransactionCreate, ctx: CurrentSession, db: DbSession) -> Transaction:
    """Writes down a spending or an income. It never sends money to anyone."""
    return records.create(db, ctx, body)


@router.put("/transactions/{tx_id}", response_model=Transaction)
def edit_transaction(
    tx_id: str, body: TransactionUpdate, ctx: CurrentSession, db: DbSession
) -> Transaction:
    return records.update(db, ctx, tx_id, body)


@router.delete("/transactions/{tx_id}", response_model=OkResponse)
def delete_transaction(tx_id: str, ctx: CurrentSession, db: DbSession) -> OkResponse:
    records.delete(db, ctx, tx_id)
    return OkResponse()


@router.get("/evidence/{evidence_id}", response_model=EvidenceDetail)
def evidence(
    evidence_id: str,
    ctx: CurrentSession,
    db: DbSession,
) -> EvidenceDetail:
    """A proof chip opened in the drawer: the evidence and its original transactions."""
    row = db.get(EvidenceRow, (ctx.token_hash, evidence_id))
    if row is None:
        raise AluneError("Không tìm thấy bằng chứng này.", code="not_found", status_code=404)
    detail = EvidenceDetail.model_validate(row.data)
    wanted = set(detail.tx_ids)
    view = wallet_service.load_view(db, ctx)
    detail.transactions = [t for t in view.transactions() if t.tx_id in wanted]
    return detail
