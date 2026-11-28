"""
Core behaviour features computed from a wallet history, each with the transactions that
make it (tx_ids), so every number the assistant says can be traced back (TU-04).

These are the six features the agent graph already uses. The other features of
plan.md 4.2 are added next to them, with the same shape.

Definitions (over the last 6 months, June .. November 2026):
- income_months_active: months with at least one part-time income.
- income_min_6m: lowest monthly income (part-time + family), the base of affordability.
- late_bills_6m: bills paid after their due date.
- negative_cashflow_months: months where money out exceeded money in. Moves to the
  user's own piggy bank are savings, not spending, and are left out.
- impulse_spend_pct: share of spending that is unplanned shopping (category shopping),
  spending = every outflow except piggy deposits.
- piggy_deposits_6m: number of deposits into the piggy bank.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from alune.schemas import FeatureValue, Transaction

SAVINGS = {"piggy_in", "piggy_out"}
INCOME = {"income_parttime", "income_family"}


@dataclass(frozen=True)
class Bill:
    bill_id: str
    due_date: str  # ISO date
    paid_date: str | None
    tx_id: str | None


def format_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _month(tx: Transaction) -> tuple[int, int]:
    return tx.ts.year, tx.ts.month


def _feature(name, label, value, unit, controllable, tx_ids) -> FeatureValue:
    return FeatureValue(
        name=name,
        label_vi=label,
        value=value,
        unit=unit,
        controllable=controllable,
        tx_ids=list(tx_ids),
        evidence_id=f"ev_feat_{name}",
    )


def core_features(
    transactions: Iterable[Transaction],
    bills: Iterable[Bill],
    window: list[tuple[int, int]],
) -> list[FeatureValue]:
    months = set(window)
    txs = [t for t in transactions if _month(t) in months]
    by_month: dict[tuple[int, int], list[Transaction]] = defaultdict(list)
    for t in txs:
        by_month[_month(t)].append(t)
    n = len(window)

    parttime = [t for t in txs if t.category == "income_parttime"]
    active = sorted({_month(t) for t in parttime})

    income = {m: [t for t in by_month[m] if t.category in INCOME] for m in window}
    low_month = min(window, key=lambda m: sum(t.amount for t in income[m]))
    income_min = sum(t.amount for t in income[low_month])

    first, last = window[0], window[-1]
    late = [
        b
        for b in bills
        if b.paid_date
        and b.paid_date > b.due_date
        and f"{first[0]}-{first[1]:02d}" <= b.due_date[:7] <= f"{last[0]}-{last[1]:02d}"
    ]

    negative = []
    for m in window:
        flows = [t for t in by_month[m] if t.category not in SAVINGS]
        if sum(t.amount for t in flows) < 0:
            negative.append(m)
    negative_tx = [
        t.tx_id
        for m in negative
        for t in sorted(
            (t for t in by_month[m] if t.amount < 0 and t.category not in SAVINGS),
            key=lambda t: t.amount,
        )[:5]
    ]

    spending = [t for t in txs if t.amount < 0 and t.category not in SAVINGS]
    shopping = [t for t in spending if t.category == "shopping"]
    total_spend = -sum(t.amount for t in spending)
    impulse_pct = round(100 * -sum(t.amount for t in shopping) / total_spend) if total_spend else 0

    deposits = [t for t in txs if t.category == "piggy_in"]

    return [
        _feature("income_months_active", f"{len(active)}/{n} tháng có thu nhập",
                 len(active), "months", False, (t.tx_id for t in parttime)),
        _feature("income_min_6m", f"Thu nhập tháng thấp nhất: {format_vnd(income_min)}",
                 income_min, "VND", False, (t.tx_id for t in income[low_month])),
        _feature("late_bills_6m", f"{len(late)} hóa đơn trễ hạn trong {n} tháng",
                 len(late), "bills", True, (b.tx_id for b in late if b.tx_id)),
        _feature("negative_cashflow_months", f"{len(negative)}/{n} tháng chi nhiều hơn thu",
                 len(negative), "months", True, negative_tx),
        _feature("impulse_spend_pct", f"{impulse_pct}% chi tiêu là mua sắm bốc đồng",
                 impulse_pct, "%", True, (t.tx_id for t in shopping)),
        _feature("piggy_deposits_6m", f"Nạp heo đất {len(deposits)} lần trong {n} tháng",
                 len(deposits), "times", True, (t.tx_id for t in deposits)),
    ]  # fmt: skip
