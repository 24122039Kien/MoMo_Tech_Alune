"""
The arithmetic behind the insights, on plain numbers (no session, no database), so it can be
tested and backtested on its own.

Spending forecast: the days left in the month are filled with whole weeks of the user's own
past spending (last 13 weeks), picked at random, 2,000 times. Bills still to come are added
at their real amount on their day. "7 out of 10" is the 15th to 85th percentile of those
2,000 months. Whole weeks keep the weekly rhythm (weekend outings) and the bursts (a week of
shopping) that picking single days would smooth away.
"""

import random
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from alune import clock
from alune.schemas import Band, Transaction

# Money moved into the piggy bank is saved, not spent
NOT_SPENDING = {"piggy_in", "piggy_out"}
# Known in advance and paid once a month: added at their amount, never drawn at random
FIXED = {"bill_utility", "bill_phone", "tuition"}
HISTORY_DAYS = 91  # 13 weeks
MIN_HISTORY_DAYS = 28
SIMULATIONS = 2_000
LOW, HIGH = 0.15, 0.85  # 7 out of 10 between them
WEEK = 7


def day_of(t: Transaction) -> date:
    return clock.aware(t.ts).astimezone(clock.VN).date()


def spent(t: Transaction) -> int:
    """What a transaction took out of the user's money, 0 for income and savings."""
    return -t.amount if t.amount < 0 and t.category not in NOT_SPENDING else 0


REFUND_DAYS = 3


def net_of_refunds(txs: list[Transaction]) -> list[Transaction]:
    """A friend paying back their share (p2p_in within 3 days of a bigger spending) lowers
    that spending: the user only spent their own part. Transactions keep their ids."""
    spending = sorted(
        (t for t in txs if spent(t) and t.category not in FIXED), key=lambda t: clock.aware(t.ts)
    )
    adjusted = {t.tx_id: t for t in txs}
    for refund in sorted(
        (t for t in txs if t.category == "p2p_in"), key=lambda t: clock.aware(t.ts)
    ):
        back = refund.amount
        for t in reversed(spending):
            if clock.aware(t.ts) > clock.aware(refund.ts):
                continue
            if (day_of(refund) - day_of(t)).days > REFUND_DAYS:
                break
            current = adjusted[t.tx_id]
            if -current.amount > back:
                adjusted[t.tx_id] = current.model_copy(update={"amount": current.amount + back})
                adjusted.pop(refund.tx_id)
                break
    return list(adjusted.values())


def month_end(day: date) -> date:
    first_next = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    return first_next - timedelta(days=1)


def quantile(values: list[int], q: float) -> int:
    ordered = sorted(values)
    return ordered[round(q * (len(ordered) - 1))]


def band(values: list[int]) -> Band:
    return Band(low=quantile(values, LOW), mid=quantile(values, 0.5), high=quantile(values, HIGH))


@dataclass
class Simulation:
    end: Band
    by_day: list[Band]  # cumulative, one per day from as_of to the end of the month


def daily_totals(txs: Iterable[Transaction], first: date, last: date) -> list[int]:
    """Spending of every day in [first, last], bills left out, days with nothing are 0."""
    totals: dict[date, int] = defaultdict(int)
    for t in txs:
        if t.category not in FIXED and first <= (d := day_of(t)) <= last:
            totals[d] += spent(t)
    return [totals[first + timedelta(days=i)] for i in range((last - first).days + 1)]


def simulate(
    txs: list[Transaction],
    as_of: date,
    spent_so_far: int,
    bills: list[tuple[date, int]],
    usual_rest: int | None = None,
    horizon: int | None = None,
) -> Simulation | None:
    """None when there are fewer than four weeks of history before as_of.

    `usual_rest` (what the user usually spends in the rest of a month, bills left out) sets
    the middle: the drawn weeks are scaled so their median matches it, and only give the
    spread. Without it the middle is the median of the drawn weeks. `horizon` is the number
    of days ahead (default: the rest of the month)."""
    if not txs:
        return None
    start = max(min(day_of(t) for t in txs), as_of - timedelta(days=HISTORY_DAYS - 1))
    if (as_of - start).days + 1 < MIN_HISTORY_DAYS:
        return None
    history = daily_totals(txs, start, as_of)
    left = (month_end(as_of) - as_of).days if horizon is None else horizon
    bill_on = defaultdict(int)
    for due, amount in bills:
        if as_of < due <= month_end(as_of):
            bill_on[(due - as_of).days] += amount
    rng = random.Random(as_of.toordinal())  # same day, same answer
    drawn = []
    for _ in range(SIMULATIONS):
        days: list[int] = []
        while len(days) < left:
            pick = rng.randrange(len(history) - WEEK + 1)
            days += history[pick : pick + WEEK]
        drawn.append(days[:left])
    middle = quantile([sum(d) for d in drawn], 0.5) if left else 0
    scale = usual_rest / middle if usual_rest is not None and middle > 0 else 1.0
    paths = []
    for days in drawn:
        total, path = spent_so_far, [spent_so_far]
        for i in range(1, left + 1):
            total += round(days[i - 1] * scale) + bill_on[i]
            path.append(total)
        paths.append(path)
    by_day = [band([p[i] for p in paths]) for i in range(left + 1)]
    return Simulation(end=by_day[-1], by_day=by_day)


MIN_PAST_MONTHS = 3


def usual_rest(txs: list[Transaction], as_of: date, days: int) -> int | None:
    """What the user usually spends in the `days` after as_of, bills left out: the median,
    over past months, of the spending per day after the same day of the month. None with
    fewer than three past months."""
    per_day = [
        rest_of_month(txs, m, as_of.day) / (month_end(m).day - as_of.day)
        for m in past_months(txs, as_of)
        if month_end(m).day > as_of.day
    ]
    if len(per_day) < MIN_PAST_MONTHS:
        return None
    return round(statistics.median(per_day) * days)


def past_months(txs: list[Transaction], as_of: date, count: int = 6) -> list[date]:
    """First days of the last complete months before as_of's month. The month the history
    starts in is left out: it is only partly recorded."""
    if not txs:
        return []
    first = min(day_of(t) for t in txs)
    months, cursor = [], as_of.replace(day=1)
    while len(months) < count:
        cursor = (cursor - timedelta(days=1)).replace(day=1)
        if cursor <= first:
            break
        months.append(cursor)
    return months


def by_day_of_month(txs: Iterable[Transaction], month: date, day: int, category=None) -> int:
    """Spending of a month from its 1st up to `day` (clipped to the month's length)."""
    last = month.replace(day=min(day, month_end(month).day))
    return sum(
        spent(t)
        for t in txs
        if month <= day_of(t) <= last and (category is None or t.category == category)
    )


def rest_of_month(txs: Iterable[Transaction], month: date, day: int) -> int:
    """Spending of a month after `day`, bills left out."""
    end = month_end(month)
    return sum(
        spent(t)
        for t in txs
        if t.category not in FIXED and month.replace(day=min(day, end.day)) < day_of(t) <= end
    )


def usual(values: list[int]) -> int | None:
    return int(statistics.median(values)) if values else None


def mad(values: list[int]) -> float:
    """Median absolute deviation: how far a typical value is from the median."""
    middle = statistics.median(values)
    return statistics.median(abs(v - middle) for v in values)
