"""
Inputs of the trained spend forecast (LGBMForecaster), shared word for word with the
training notebook notebooks/alfa_forecast/alfa_forecast.py: the block between the two
"shared features" markers is copied there, and tests/test_forecast.py fails when the two
copies differ. Plain Python, no numpy, so both sides compute exactly the same numbers.

Every feature is divided by the user's own mean daily spend, and the model predicts the
spend ahead in that unit. A model trained on Alfa-Bank clients (normalized amounts) can
then be applied to a Vietnamese student's wallet in VND.
"""

from datetime import date, timedelta

from alune.insights import stats
from alune.schemas import Transaction

# --- shared features: begin ---
HISTORY_DAYS = 91
MIN_DAYS = 28
FEATURES = [
    "horizon",
    "history_share",
    "rate_7",
    "rate_14",
    "rate_28",
    "trend_28",
    "active_28",
    "max_day_28",
    "median_day",
    "week_cv",
    "cycle_ahead",
    "since_income",
    "income_ahead",
    "top_category_28",
]


def spend_features(daily, horizon, income_days_ago=(), category_totals_28=()):
    """Features of one user on one cut day, and the scale they are divided by.

    daily: spending of each day, oldest first; the last one is the cut day (91 kept).
    horizon: days ahead to forecast. income_days_ago: days from each income to the cut day
    (0 = that day). category_totals_28: spending of each category over the last 28 days.
    The model's target is spend over the horizon / (scale * horizon). None when there are
    fewer than 28 days or nothing was spent."""
    daily = [float(v) for v in daily][-HISTORY_DAYS:]
    n = len(daily)
    if n < MIN_DAYS or horizon < 1:
        return None
    scale = sum(daily) / n
    if scale <= 0:
        return None

    def rate(days):
        part = daily[-days:]
        return sum(part) / len(part) / scale

    last_28, before = daily[-28:], daily[-56:-28]
    trend = rate(28) - sum(before) / len(before) / scale if len(before) >= 14 else 0.0
    weeks = [sum(daily[i - 7 : i]) for i in range(n, 6, -7)]  # whole weeks, from the cut day
    week_mean = sum(weeks) / len(weeks)
    week_sd = (sum((w - week_mean) ** 2 for w in weeks) / len(weeks)) ** 0.5
    # Spending at each place of the 7-day cycle (0 = the cut day's weekday), so the days
    # ahead get the user's own weekly rhythm without knowing which day is Saturday
    slot_sum, slot_n = [0.0] * 7, [0] * 7
    for i, v in enumerate(daily):
        slot = (i - (n - 1)) % 7
        slot_sum[slot] += v
        slot_n[slot] += 1
    profile = [slot_sum[s] / slot_n[s] / scale for s in range(7)]
    spent_days = sorted(v for v in daily if v > 0)
    incomes = sorted({int(d) for d in income_days_ago if 0 <= d < n})
    since = incomes[0] if incomes else n
    gaps = sorted(b - a for a, b in zip(incomes, incomes[1:], strict=False))
    gap = gaps[len(gaps) // 2] if gaps else 0
    categories = [c for c in category_totals_28 if c > 0]
    values = {
        "horizon": float(horizon),
        "history_share": n / HISTORY_DAYS,
        "rate_7": rate(7),
        "rate_14": rate(14),
        "rate_28": rate(28),
        "trend_28": trend,
        "active_28": sum(v > 0 for v in last_28) / 28,
        "max_day_28": max(last_28) / scale,
        "median_day": spent_days[len(spent_days) // 2] / scale,
        "week_cv": week_sd / week_mean if week_mean > 0 else 0.0,
        "cycle_ahead": sum(profile[j % 7] for j in range(1, horizon + 1)) / horizon,
        "since_income": min(since, 60) / 30,
        "income_ahead": 1.0 if gap and since + horizon >= gap else 0.0,
        "top_category_28": max(categories) / sum(categories) if categories else 0.0,
    }
    return [values[f] for f in FEATURES], scale


# --- shared features: end ---


def wallet_inputs(txs: list[Transaction], as_of: date) -> tuple[list[int], list[int], list[int]]:
    """(daily, income_days_ago, category_totals_28) of spend_features from a wallet: bills
    left out (they are added at their amount), the history starts at the first transaction."""
    if not txs:
        return [], [], []
    start = max(min(stats.day_of(t) for t in txs), as_of - timedelta(days=HISTORY_DAYS - 1))
    daily = stats.daily_totals(txs, start, as_of)
    incomes = [
        (as_of - stats.day_of(t)).days
        for t in txs
        if t.category.startswith("income_") and start <= stats.day_of(t) <= as_of
    ]
    since = as_of - timedelta(days=27)
    by_category: dict[str, int] = {}
    for t in txs:
        if t.category not in stats.FIXED and since <= stats.day_of(t) <= as_of:
            by_category[t.category] = by_category.get(t.category, 0) + stats.spent(t)
    return daily, incomes, list(by_category.values())
