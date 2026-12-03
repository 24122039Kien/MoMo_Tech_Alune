"""
The wallet a session sees: the persona's original data plus the session's own overlay
(session_events). Original data is never changed, so judges using the same persona at
the same time do not see each other's actions (implementation_plan.md 3.6, flows.md 11).
"""

import re
import statistics
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from alune import clock
from alune.ml.datagen.personas import PersonaData
from alune.models import SessionEvent
from alune.personas import by_user_id
from alune.schemas import (
    Money,
    Piggybank,
    Transaction,
    TransactionPage,
    UpcomingBill,
    WalletResponse,
)
from alune.sessions import SessionContext

# Without any past transfer to learn from, what counts as a usual transfer
DEFAULT_USUAL_TRANSFER: Money = 200_000


@dataclass
class WalletView:
    data: PersonaData
    events: list[SessionEvent]

    @property
    def overlay_transactions(self) -> list[Transaction]:
        return [
            Transaction.model_validate(e.payload["transaction"])
            for e in self.events
            if not e.undone and "transaction" in e.payload
        ]

    @property
    def balance(self) -> Money:
        """Cash records are only written down: they do not move the wallet."""
        return self.data.balance + sum(
            e.payload["transaction"]["amount"]
            for e in self.events
            if not e.undone
            and "transaction" in e.payload
            and e.payload.get("affects_balance", True)
        )

    def paid_bills(self) -> set[str]:
        return {
            e.payload["bill_id"] for e in self.events if not e.undone and e.payload.get("bill_id")
        }

    def transactions(self) -> list[Transaction]:
        """Newest first, with the session's edits and deletions of the history."""
        items = {t.tx_id: t for t in [*self.data.transactions, *self.overlay_transactions]}
        for e in self.events:
            if e.undone:
                continue
            if e.kind == "tx_hide":
                items.pop(e.payload["tx_id"], None)
            elif e.kind == "tx_edit":
                edited = Transaction.model_validate(e.payload["edited"])
                if edited.tx_id in items:
                    items[edited.tx_id] = edited
        return sorted(items.values(), key=lambda t: clock.aware(t.ts), reverse=True)

    def piggies(self) -> list[Piggybank]:
        """The persona's piggy bank first, then the ones made in this session (piggy_create)."""
        base = self.data.piggy
        found = [(base["piggy_id"], base["goal_name"], base["goal_amount"], base["saved_amount"])]
        found += [
            (e.payload["piggy_id"], e.payload["goal_name"], e.payload["goal_amount"], 0)
            for e in self.events
            if e.kind == "piggy_create" and not e.undone
        ]
        moved: dict[str, Money] = {}
        for e in self.events:
            if e.undone or e.kind not in ("piggy_deposit", "piggy_withdraw"):
                continue
            # Events written before there were several piggy banks have the persona's one
            key = e.payload.get("piggy_id") or base["piggy_id"]
            sign = 1 if e.kind == "piggy_deposit" else -1
            moved[key] = moved.get(key, 0) + sign * e.payload["amount"]
        return [
            Piggybank(
                piggy_id=pid,
                goal_name=name,
                goal_amount=goal,
                saved_amount=saved + moved.get(pid, 0),
            )
            for pid, name, goal, saved in found
        ]

    def piggy(self, piggy_id: str | None = None) -> Piggybank:
        """One piggy bank of this user; the persona's own one by default."""
        piggies = self.piggies()
        if piggy_id is None:
            return piggies[0]
        return next(p for p in piggies if p.piggy_id == piggy_id)

    def piggy_ids(self) -> set[str]:
        return {p.piggy_id for p in self.piggies()}

    def upcoming_bills(self, today: date) -> list[UpcomingBill]:
        """The next bill of each biller: one month after its latest one."""
        latest: dict[str, dict] = {}
        for bill in self.data.bills:
            if (
                bill["biller"] not in latest
                or bill["due_date"] > latest[bill["biller"]]["due_date"]
            ):
                latest[bill["biller"]] = bill
        paid = self.paid_bills()
        bills = []
        for bill in latest.values():
            due = _next_month(date.fromisoformat(str(bill["due_date"])))
            while due < today:
                due = _next_month(due)
            bills.append(
                UpcomingBill(
                    bill_id=f"{bill['bill_id']}_next",
                    biller=bill["biller"],
                    category=bill["category"],
                    amount=bill["amount"],
                    due_date=due,
                )
            )
        return sorted((b for b in bills if b.bill_id not in paid), key=lambda b: b.due_date)

    # ----- context for the action policy ----- #

    def known_recipients(self) -> set[str]:
        """Names and accounts this user has already sent money to."""
        known = {
            _key(t.counterparty)
            for t in self.data.transactions
            if t.counterparty_type == "p2p" and t.amount < 0
        }
        for e in self.events:
            if e.kind == "transfer" and not e.undone:
                known |= {_key(e.payload.get("recipient_name")), _key(e.payload.get("account"))}
        return {k for k in known if k}

    def usual_transfer(self) -> Money:
        """The median of past transfers to people."""
        past = [
            -t.amount
            for t in self.data.transactions
            if t.counterparty_type == "p2p" and t.amount < 0
        ]
        return int(statistics.median(past)) if past else DEFAULT_USUAL_TRANSFER

    def flagged_accounts(self) -> set[str]:
        """Accounts quoted in a message Scam Guard rated high in this session."""
        flagged: set[str] = set()
        for e in self.events:
            if e.kind == "scam_check" and e.payload.get("risk") == "high":
                flagged |= set(e.payload.get("accounts", []))
        return flagged


def _key(value: str | None) -> str:
    return " ".join((value or "").lower().split())


def _next_month(day: date) -> date:
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return day.replace(year=year, month=month, day=min(day.day, 28))


def load_view(db: Session, ctx: SessionContext) -> WalletView:
    events = list(
        db.scalars(
            select(SessionEvent)
            .where(SessionEvent.token_hash == ctx.token_hash)
            .order_by(SessionEvent.id)
        )
    )
    return WalletView(by_user_id(ctx.user_id), events)


def wallet(db: Session, ctx: SessionContext) -> WalletResponse:
    from alune.spending import safe_to_spend  # spending imports this module

    view = load_view(db, ctx)
    today = clock.today()
    return WalletResponse(
        safe_to_spend=safe_to_spend(view, today),
        balance=view.balance,
        piggybanks=view.piggies(),
        upcoming_bills=view.upcoming_bills(today),
    )


# The cursor is an offset this server wrote. str.isdigit() is True for "²" or "١", which
# int() rejects or reads; ASCII digits only, short enough for any real list.
_CURSOR = re.compile(r"[0-9]{1,6}")


def _offset(cursor: str | None) -> int:
    return int(cursor) if cursor and _CURSOR.fullmatch(cursor) else 0


def transactions(
    db: Session,
    ctx: SessionContext,
    category: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 30,
    cursor: str | None = None,
) -> TransactionPage:
    items = load_view(db, ctx).transactions()
    if category:
        items = [t for t in items if t.category == category]
    if start:
        items = [t for t in items if clock.aware(t.ts) >= clock.aware(start)]
    if end:
        items = [t for t in items if clock.aware(t.ts) <= clock.aware(end)]
    offset = _offset(cursor)
    page = items[offset : offset + limit]
    more = offset + limit < len(items)
    return TransactionPage(items=page, next_cursor=str(offset + limit) if more else None)
