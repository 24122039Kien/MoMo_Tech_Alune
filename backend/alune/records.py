"""
Transactions the user writes down: cash spending, money received, a bill paid.

They are session events like every other action, so the persona's data is never changed and
alune/wallet.py applies them for the wallet, the transaction list and the spending answers.
A cash record does not move the wallet balance; a "wallet" record does. Nothing here sends
money to anyone: transfers still go through alune/actions.py (levels A-D, PIN).

The credit score keeps reading the persona's history only, so typing an income cannot raise it.
"""

import uuid
from datetime import date, datetime, time

from sqlalchemy.orm import Session

from alune import clock
from alune.errors import AluneError
from alune.models import SessionEvent
from alune.schemas import Transaction, TransactionCreate, TransactionUpdate
from alune.sessions import SessionContext, lock_session
from alune.wallet import WalletView, load_view

MAX_RECORDS = 300  # per session: enough for any demo, not enough to fill the database

INCOME_CATEGORIES = {"income_parttime", "income_family", "p2p_in", "other"}
EXPENSE_CATEGORIES = {
    "food",
    "shopping",
    "transport",
    "entertainment",
    "bill_utility",
    "bill_phone",
    "tuition",
    "p2p_out",
    "other",
}


def _signed(kind: str, amount: int, category: str) -> int:
    allowed = INCOME_CATEGORIES if kind == "income" else EXPENSE_CATEGORIES
    if category not in allowed:
        raise AluneError("Danh mục không hợp với khoản này.", code="bad_category", status_code=422)
    return amount if kind == "income" else -amount


def _counterparty_type(kind: str, category: str) -> str:
    if category.startswith("income_"):
        return "family" if category == "income_family" else "employer"
    if category in ("p2p_in", "p2p_out"):
        return "p2p"
    return "biller" if category.startswith("bill") or category == "tuition" else "merchant"


def _timestamp(day: date | None) -> datetime:
    now = clock.wallet_now()
    if day is None or day == now.date():
        return now
    if day > now.date():
        raise AluneError("Ngày ghi không được ở tương lai.", code="bad_date", status_code=422)
    return datetime.combine(day, time(12, 0), tzinfo=clock.VN)


def _check_balance(view: WalletView, change: int) -> None:
    if change < 0 and view.balance + change < 0:
        raise AluneError(
            "Số dư ví không đủ cho khoản này.", code="insufficient_balance", status_code=422
        )


def _check_bill(view: WalletView, body: TransactionCreate) -> None:
    """A bill is paid from the wallet, once, for its full amount."""
    if body.bill_id in view.paid_bills():
        raise AluneError("Hóa đơn này đã được ghi trả rồi.", code="already_used", status_code=409)
    bill = next((b for b in view.upcoming_bills(clock.today()) if b.bill_id == body.bill_id), None)
    if bill is None:
        raise AluneError("Không tìm thấy hóa đơn này.", code="not_found", status_code=404)
    if body.source != "wallet" or body.kind != "expense" or body.amount != bill.amount:
        raise AluneError(
            "Hóa đơn phải trả từ ví, đúng số tiền của hóa đơn.",
            code="bad_bill_payment",
            status_code=422,
        )


def _add_event(db: Session, ctx: SessionContext, kind: str, payload: dict) -> None:
    db.add(
        SessionEvent(
            token_hash=ctx.token_hash,
            kind=kind,
            payload=payload,
            created_at=clock.now(),
            undone=False,
        )
    )


def create(db: Session, ctx: SessionContext, body: TransactionCreate) -> Transaction:
    lock_session(db, ctx)
    view = load_view(db, ctx)
    if sum(e.kind == "record" for e in view.events) >= MAX_RECORDS:
        raise AluneError(
            "Phiên này ghi quá nhiều khoản rồi.", code="too_many_records", status_code=429
        )
    if body.bill_id:
        _check_bill(view, body)
    amount = _signed(body.kind, body.amount, body.category)
    from_wallet = body.source == "wallet"
    if from_wallet:
        _check_balance(view, amount)
    transaction = Transaction(
        tx_id=f"tx_rec_{uuid.uuid4().hex[:12]}",
        ts=_timestamp(body.date),
        amount=amount,
        category=body.category,
        counterparty=body.counterparty.strip(),
        counterparty_type=_counterparty_type(body.kind, body.category),
        note=(body.note or "").strip() or None,
        cash=not from_wallet,
    )
    _add_event(
        db,
        ctx,
        "record",
        {
            "transaction": transaction.model_dump(mode="json"),
            "affects_balance": from_wallet,
            "bill_id": body.bill_id,
        },
    )
    db.commit()
    return transaction


def _find(view: WalletView, tx_id: str) -> tuple[Transaction, SessionEvent | None]:
    """The visible transaction, and the event that holds it when the user wrote it."""
    current = next((t for t in view.transactions() if t.tx_id == tx_id), None)
    if current is None:
        raise AluneError("Không tìm thấy giao dịch này.", code="not_found", status_code=404)
    for event in view.events:
        if not event.undone and event.payload.get("transaction", {}).get("tx_id") == tx_id:
            if event.kind != "record":
                raise AluneError(
                    "Giao dịch thực hiện qua ví nên không sửa hay xóa được.",
                    code="locked_transaction",
                    status_code=409,
                )
            return current, event
    return current, None


def update(db: Session, ctx: SessionContext, tx_id: str, body: TransactionUpdate) -> Transaction:
    lock_session(db, ctx)
    view = load_view(db, ctx)
    current, event = _find(view, tx_id)
    amount = _signed(body.kind, body.amount, body.category)
    changed = current.model_copy(
        update={
            "amount": amount,
            "category": body.category,
            "counterparty": body.counterparty.strip(),
            "counterparty_type": _counterparty_type(body.kind, body.category),
            "note": (body.note or "").strip() or None,
        }
    )
    if event is None:  # the persona's history: keep a patch, the original stays
        _add_event(db, ctx, "tx_edit", {"edited": changed.model_dump(mode="json")})
    else:
        if event.payload.get("affects_balance"):
            _check_balance(view, amount - current.amount)
        # A new dict, so SQLAlchemy sees the JSON column changed
        event.payload = {**event.payload, "transaction": changed.model_dump(mode="json")}
    db.commit()
    return changed


def delete(db: Session, ctx: SessionContext, tx_id: str) -> None:
    lock_session(db, ctx)
    view = load_view(db, ctx)
    current, event = _find(view, tx_id)
    if event is None:
        _add_event(db, ctx, "tx_hide", {"tx_id": tx_id})
    else:
        if event.payload.get("affects_balance"):
            _check_balance(view, -current.amount)
        event.undone = True
    db.commit()
