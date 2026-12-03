"""
Can the user pay an instalment every month? An advice from the spending forecast, never a gate.

The hard rule stays where it is (credit_plan.py: an instalment is at most 30% of the lowest
monthly income). This module adds what the rule cannot see: how much the user will probably
spend in the next 30 days. From the forecast's three points (7 in 10 between low and high,
and the median) it draws a rough distribution, and reads off the chance that the month still
has the instalment left after the usual income, the bills due and the spending.

    left = income - bills - spending >= instalment      (spending is the forecast)

The distribution is a straight line between the quantiles the forecaster gives, extended past
them at the same slope: a rough shape, good for "about 8 in 10", not for a second decimal.
"""

import statistics
from datetime import date

from alune.domain.money import ceil_to
from alune.insights import money_vi, stats
from alune.insights.forecast import SpendForecast, SpendForecaster
from alune.insights.stats import day_of
from alune.schemas import Band, InstalmentOdds, Transaction

HORIZON = 30
SURE_ENOUGH = 0.8  # "8 in 10" is the bar for a suggested number of instalments
TENORS = (3, 6)  # the numbers of instalments the app offers (credit_plan.TIER_TENORS)
MIN_INCOME_MONTHS = 3
# Quantiles are at 0.15, 0.5 and 0.85: past the outer two the line keeps the same slope
_TAIL = 0.15 / 0.35


def cdf(forecast: SpendForecast, x: float) -> float:
    """The chance that the spending of the next days is at most x."""
    low, mid, high = forecast.low, forecast.median, forecast.high
    if high <= low:
        return 1.0 if x >= mid else 0.0
    points = [
        (max(0.0, low - (mid - low) * _TAIL), 0.0),
        (low, 0.15),
        (mid, 0.5),
        (high, 0.85),
        (high + (high - mid) * _TAIL, 1.0),
    ]
    if x <= points[0][0]:
        return 0.0
    if x >= points[-1][0]:
        return 1.0
    for (x0, p0), (x1, p1) in zip(points, points[1:], strict=False):
        if x <= x1:
            return p0 if x1 == x0 else p0 + (p1 - p0) * (x - x0) / (x1 - x0)
    return 1.0


def monthly_income(txs: list[Transaction], as_of: date) -> int | None:
    """The usual income of a month: the median over the past complete months that had any.
    None with fewer than three such months."""
    months = stats.past_months(txs, as_of)
    totals = [
        sum(
            t.amount
            for t in txs
            if t.amount > 0 and t.category.startswith("income") and day_of(t).replace(day=1) == m
        )
        for m in months
    ]
    got = [x for x in totals if x > 0]
    return round(statistics.median(got)) if len(got) >= MIN_INCOME_MONTHS else None


def odds(
    txs: list[Transaction],
    as_of: date,
    bills_next_30d: int,
    amount: int,
    months: int,
    forecaster: SpendForecaster,
) -> InstalmentOdds:
    return for_tenors(txs, as_of, bills_next_30d, amount, forecaster, (months,))[0]


def for_tenors(
    txs: list[Transaction],
    as_of: date,
    bills_next_30d: int,
    amount: int,
    forecaster: SpendForecaster,
    tenors: tuple[int, ...] = TENORS,
) -> list[InstalmentOdds]:
    """The odds for several numbers of instalments, forecasting the spending once."""
    txs = stats.net_of_refunds(txs)
    income = monthly_income(txs, as_of)
    ahead = forecaster.forecast(txs, as_of, HORIZON)
    return [_odds(amount, m, bills_next_30d, income, ahead) for m in tenors]


def _odds(
    amount: int, months: int, bills_next_30d: int, income: int | None, ahead: SpendForecast | None
) -> InstalmentOdds:
    instalment = ceil_to(amount / months)
    base = {
        "amount": amount,
        "months": months,
        "instalment": instalment,
        "monthly_income": income,
        "bills_next_30d": bills_next_30d,
    }
    if income is None or ahead is None:
        return InstalmentOdds(
            **base,
            spend=None,
            explain_vi="Chưa đủ lịch sử thu chi để ước lượng khả năng trả góp. Trần 30% thu nhập "
            "tháng thấp nhất vẫn được áp dụng như thường.",
        )

    def chance(per_month: int) -> float:
        return cdf(ahead, income - bills_next_30d - per_month)

    p = chance(instalment)
    suggested = next((m for m in TENORS if chance(ceil_to(amount / m)) >= SURE_ENOUGH), None)
    # The curve is rough: never claim 10 in 10
    chance = "hơn 9 trên 10" if p >= 0.95 else f"khoảng {max(1, round(p * 10))} trên 10"
    text = (
        f"Mỗi kỳ {money_vi(instalment)}. Với thu nhập thường {money_vi(income)}, hóa đơn "
        f"{money_vi(bills_next_30d)} và mức bạn hay tiêu, {chance} khả năng tháng "
        "nào cũng còn đủ tiền trả kỳ này."
    )
    if p < SURE_ENOUGH:
        text += (
            f" Chia thành {suggested} kỳ thì đủ chắc hơn."
            if suggested
            else " Dù chia nhiều kỳ, khả năng vẫn thấp: nên để dành thêm trước khi mua."
        )
    return InstalmentOdds(
        **base,
        spend=Band(low=ahead.low, mid=ahead.median, high=ahead.high),
        probability=round(p, 2),
        suggested_months=suggested,
        model=ahead.label,
        explain_vi=text,
    )
