"""
The wallet a session sees: the persona's original data plus the session's own overlay
(session_events). Original data is never changed, so judges using the same persona at
the same time do not see each other's actions (implementation_plan.md 3.6, flows.md 11).
"""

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
        return self.data.balance + sum(t.amount for t in self.overlay_transactions)

    def transactions(self) -> list[Transaction]:
        """Newest first."""
        return sorted(
            [*self.data.transactions, *self.overlay_transactions],
            key=lambda t: clock.aware(t.ts),
            reverse=True,
        )

    def piggy(self) -> Piggybank:
        piggy = self.data.piggy
        added = sum(
            e.payload["amount"] for e in self.events if e.kind == "piggy_deposit" and not e.undone
        )
        return Piggybank(
            piggy_id=piggy["piggy_id"],
            goal_name=piggy["goal_name"],
            goal_amount=piggy["goal_amount"],
            saved_amount=piggy["saved_amount"] + added,
        )

    def upcoming_bills(self, today: date) -> list[UpcomingBill]:
        """The next bill of each biller: one month after its latest one."""
        latest: dict[str, dict] = {}
        for bill in self.data.bills:
            if (
                bill["biller"] not in latest
                or bill["due_date"] > latest[bill["biller"]]["due_date"]
            ):
                latest[bill["biller"]] = bill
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
        return sorted(bills, key=lambda b: b.due_date)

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
    view = load_view(db, ctx)
    return WalletResponse(
        balance=view.balance,
        piggybanks=[view.piggy()],
        upcoming_bills=view.upcoming_bills(clock.now().date()),
    )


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
    offset = int(cursor) if cursor and cursor.isdigit() else 0
    page = items[offset : offset + limit]
    more = offset + limit < len(items)
    return TransactionPage(items=page, next_cursor=str(offset + limit) if more else None)
