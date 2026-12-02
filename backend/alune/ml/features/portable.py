"""
The 16 "portable" features of the Alfa credit model (notebooks/alfa_credit/alfa_lgbm.py),
computed from an Alune wallet history instead of Alfa card transactions.

Same formulas as the notebook. Mapping of the Alfa fields:
- days_before: whole days between the transaction and the scoring date;
- hour: hour of the transaction (Vietnam time);
- hour_diff: hours since the previous transaction (the first one has none);
- weekofyear: ISO week;
- amnt: absolute amount. Alfa amounts are normalized; only amnt_cv and amnt_share_30
  use them, and both are unchanged by a linear rescaling (assumption in the report).

Alfa keeps up to one year of card history before the application. Moves to the user's own
piggy bank are left out: they are savings, not card activity.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from alune.schemas import Transaction

SAVINGS = {"piggy_in", "piggy_out"}
FEATURES = [
    "tx_per_day", "active_day_ratio", "active_week_ratio", "db_min", "db_span",
    "share_30", "share_90", "trend_30_vs_180", "trend_90_vs_365", "night_share",
    "hour_mean", "hd_log_mean", "hd_cv", "burst_share", "amnt_cv", "amnt_share_30",
]  # fmt: skip
MAX_DAYS = 365


@dataclass(frozen=True)
class PortableFeatures:
    values: dict[str, float]
    # Transactions behind the features a user can act on, for the evidence chips
    tx_ids: dict[str, list[str]]
    n_transactions: int


def _std(xs: list[float]) -> float:
    m = sum(xs) / len(xs)
    return math.sqrt(max(sum(x * x for x in xs) / len(xs) - m * m, 0.0))


def portable_features(transactions: Iterable[Transaction], scored_on: date) -> PortableFeatures:
    txs = sorted(
        (
            t
            for t in transactions
            if t.category not in SAVINGS and 0 <= (scored_on - t.ts.date()).days <= MAX_DAYS
        ),
        key=lambda t: t.ts,
    )
    if not txs:
        raise ValueError("no wallet transaction in the year before the scoring date")
    n = len(txs)
    db = [(scored_on - t.ts.date()).days for t in txs]
    hours = [t.ts.hour for t in txs]
    amounts = [abs(t.amount) for t in txs]
    gaps = [(b.ts - a.ts).total_seconds() / 3600 for a, b in zip(txs, txs[1:], strict=False)]

    db_min, db_max = min(db), max(db)
    span = db_max - db_min
    count = {w: sum(d <= w for d in db) for w in (30, 90, 180, 365)}
    # week numbers, not (year, week): the notebook counts distinct `weekofyear` values
    weeks = {t.ts.isocalendar()[1] for t in txs}
    amnt_mean = sum(amounts) / n
    total = sum(amounts)
    v = {
        "tx_per_day": n / (span + 1),
        "active_day_ratio": len(set(db)) / (span + 1),
        "active_week_ratio": len(weeks) / max((span + 1) / 7, 1),
        "db_min": float(db_min),
        "db_span": float(span),
        "share_30": count[30] / n,
        "share_90": count[90] / n,
        "trend_30_vs_180": (count[30] / 30) / (count[180] / 180 + 1e-9),
        "trend_90_vs_365": (count[90] / 90) / (count[365] / 365 + 1e-9),
        "night_share": sum(0 <= h <= 5 for h in hours) / n,
        "hour_mean": sum(hours) / n,
        "hd_log_mean": sum(math.log1p(g) for g in gaps) / len(gaps) if gaps else math.nan,
        "hd_cv": _std(gaps) / (sum(gaps) / len(gaps)) if gaps and sum(gaps) > 0 else math.nan,
        "burst_share": sum(g < 1 for g in gaps) / len(gaps) if gaps else math.nan,
        "amnt_cv": _std(amounts) / amnt_mean if amnt_mean > 0 else math.nan,
        "amnt_share_30": sum(a for a, d in zip(amounts, db, strict=True) if d <= 30) / total
        if total > 0
        else math.nan,
    }
    ids = {
        "night_share": [t.tx_id for t in txs if 0 <= t.ts.hour <= 5],
        "share_30": [t.tx_id for t, d in zip(txs, db, strict=True) if d <= 30],
        "burst_share": [b.tx_id for a, b, g in zip(txs, txs[1:], gaps, strict=False) if g < 1],
    }
    ids["amnt_share_30"] = ids["share_30"]
    return PortableFeatures({k: v[k] for k in FEATURES}, ids, n)
