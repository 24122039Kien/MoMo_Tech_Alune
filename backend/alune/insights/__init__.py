"""
Spending insights for the chart page: where the money went this month, how the month will
probably end, and the spending that does not look like the user's usual.

Every number comes from the session's own transactions (persona history plus what the user
wrote down). Each figure is told in plain words, ranges as "7 trên 10 khả năng". `as_of`
replays an earlier day using only the transactions up to it, so a forecast can be checked
against what really happened.
"""

from datetime import date, timedelta

from alune.domain.categories import CATEGORY_VI
from alune.errors import AluneError
from alune.insights import stats
from alune.insights.forecast import SpendForecaster, StatsForecaster, get_forecaster, rebase
from alune.insights.stats import day_of, spent
from alune.schemas import (
    Anomaly,
    CategorySpend,
    DailyPoint,
    InsightsResponse,
    MonthForecast,
    Transaction,
)
from alune.wallet import WalletView

# A transfer to a friend or a bill is not a habit to compare: only these are checked
HABITS = {"food", "shopping", "transport", "entertainment", "other"}

# One spending is unusual when all of these hold (median and MAD of the same category)
TX_LOOKBACK_DAYS = 180
TX_RECENT_DAYS = 30
TX_MIN_HISTORY = 8
TX_MIN_AMOUNT = 50_000
TX_TIMES_MEDIAN = 2.5
TX_MADS = 4  # robust z-score: (amount - median) / (1.4826 * MAD)
TX_SHARE_SMALLER = 0.97  # at least 97 out of 100 past ones were smaller
# A category is running high when, by the same day of the month, it is above these
MONTH_MIN_PAST = 3
MONTH_TIMES = 1.5
MONTH_MIN_EXTRA = 100_000
MAX_ANOMALIES = 5

STATS_METHOD = (
    "Số giữa: phần còn lại của tháng bạn thường tiêu (trung vị các tháng trước). "
    "Độ rộng: lấy ngẫu nhiên từng tuần chi tiêu thật của bạn trong 13 tuần qua, ghép "
    "cho những ngày còn lại, làm 2.000 lần; 7 trên 10 lần nằm trong khoảng đưa ra. "
    "Hóa đơn sắp đến hạn được cộng đúng số tiền."
)
MODEL_METHOD = (
    "Số giữa và khoảng 7 trên 10: model học từ lịch sử chi tiêu của rất nhiều người, đọc "
    "nhịp tiêu 13 tuần qua của bạn (tính theo mức tiêu trung bình của chính bạn). Hình dạng "
    "từng ngày vẫn lấy từ các tuần thật của bạn. Hóa đơn sắp đến hạn được cộng đúng số tiền."
)


def money_vi(amount: int) -> str:
    """3_947_000 -> '3,9 triệu', 450_000 -> '450 nghìn'."""
    if abs(amount) >= 1_000_000:
        text = f"{amount / 1_000_000:.1f}".replace(".", ",").removesuffix(",0")
        return f"{text} triệu"
    return f"{round(amount / 1_000)} nghìn"


def times(ratio: float) -> str:
    """2.46 -> '2,5', 4.0 -> '4'."""
    return f"{ratio:.1f}".replace(".", ",").removesuffix(",0")


def label(category: str) -> str:
    return CATEGORY_VI.get(category, "Khác")


def build(view: WalletView, today: date, as_of: date | None = None) -> InsightsResponse:
    as_of = as_of or today
    if as_of > today:
        raise AluneError(
            "Không phân tích được ngày trong tương lai.", code="as_of_in_future", status_code=422
        )
    txs = [t for t in view.transactions() if day_of(t) <= as_of]
    if as_of == today:
        bills = [(b.due_date, b.amount) for b in view.upcoming_bills(today)]
    else:  # replaying: the bills paid after that day were still to come then
        bills = [
            (date.fromisoformat(str(b["paid_date"])), b["amount"])
            for b in view.data.bills
            if date.fromisoformat(str(b["paid_date"])) > as_of
        ]
    return analyse(txs, as_of, bills)


def analyse(
    txs: list[Transaction],
    as_of: date,
    bills: list[tuple[date, int]],
    forecaster: SpendForecaster | None = None,
) -> InsightsResponse:
    """`forecaster` gives the spending of the rest of the month (FORECAST_IMPL by default);
    the bootstrap of weeks always draws the day-by-day shape of the range."""
    txs = stats.net_of_refunds(txs)
    month = as_of.replace(day=1)
    end = stats.month_end(as_of)
    this_month = [t for t in txs if month <= day_of(t) <= as_of]
    so_far = sum(spent(t) for t in this_month)
    bills_left = sum(a for d, a in bills if as_of < d <= end)
    past = stats.past_months(txs, as_of)
    left = (end - as_of).days
    usual_rest = stats.usual_rest(txs, as_of, left)
    simulation = stats.simulate(txs, as_of, so_far, bills, usual_rest)
    model = f"{StatsForecaster.name}/{StatsForecaster.version}"
    forecaster = forecaster or get_forecaster()
    if simulation and left and not isinstance(forecaster, StatsForecaster):
        ahead = forecaster.forecast(txs, as_of, left)
        if ahead is not None:
            model = ahead.label
            if ahead.model != StatsForecaster.name:
                simulation = rebase(simulation, ahead, so_far, bills, as_of)
    usual_month = stats.usual([stats.by_day_of_month(txs, m, 31) for m in past])

    forecast = MonthForecast(
        month=f"{as_of:%Y-%m}",
        as_of=as_of,
        days_passed=as_of.day,
        days_in_month=end.day,
        spent_so_far=so_far,
        bills_left=bills_left,
        end_of_month=simulation.end if simulation else None,
        usual_month=usual_month,
        model=model,
        explain_vi=_explain(as_of, end, so_far, simulation, usual_month),
        method_vi=STATS_METHOD if model.startswith("stats/") else MODEL_METHOD,
    )
    daily = []
    for day in range(1, end.day + 1):
        point = DailyPoint(
            day=day,
            usual=stats.usual([stats.by_day_of_month(txs, m, day) for m in past]),
        )
        if day <= as_of.day:
            point.actual = stats.by_day_of_month(this_month, month, day)
        if simulation and day >= as_of.day:
            point.band = simulation.by_day[day - as_of.day]
        daily.append(point)

    categories = _categories(txs, this_month, past, as_of, so_far)
    anomalies = (_running_high(categories, as_of) + _unusual_spending(txs, as_of))[:MAX_ANOMALIES]
    return InsightsResponse(
        forecast=forecast,
        by_category=categories,
        daily=daily,
        anomalies=anomalies,
        advice_vi=_advice(forecast, categories, anomalies),
    )


def _explain(as_of, end, so_far, simulation, usual_month) -> str:
    usual_text = f" Thường một tháng bạn chi khoảng {money_vi(usual_month)}." if usual_month else ""
    if as_of == end:
        return f"Tháng {as_of.month} đã hết ngày: bạn chi {money_vi(so_far)}.{usual_text}"
    head = f"Tới hết ngày {as_of:%d/%m} bạn đã chi {money_vi(so_far)}."
    if simulation is None:
        return f"{head} Chưa đủ 4 tuần lịch sử để dự báo cuối tháng."
    b = simulation.end
    return (
        f"{head} Theo cách bạn thường tiêu, cả tháng {as_of.month} sẽ khoảng {money_vi(b.mid)}; "
        f"7 trên 10 khả năng nằm trong {money_vi(b.low)} đến {money_vi(b.high)}.{usual_text}"
    )


def _categories(txs, this_month, past, as_of, so_far) -> list[CategorySpend]:
    totals: dict[str, int] = {}
    for t in this_month:
        if spent(t):
            totals[t.category] = totals.get(t.category, 0) + spent(t)
    rows = []
    for category, amount in sorted(totals.items(), key=lambda kv: -kv[1]):
        history = [stats.by_day_of_month(txs, m, as_of.day, category) for m in past]
        rows.append(
            CategorySpend(
                category=category,
                label_vi=label(category),
                spent=amount,
                usual_by_now=stats.usual(history) if len(history) >= MONTH_MIN_PAST else None,
                share=round(amount / so_far, 3) if so_far else 0.0,
            )
        )
    return rows


def _running_high(categories: list[CategorySpend], as_of: date) -> list[Anomaly]:
    found = []
    for c in categories:
        if c.category not in HABITS or not c.usual_by_now:
            continue
        if c.spent >= MONTH_TIMES * c.usual_by_now and c.spent - c.usual_by_now >= MONTH_MIN_EXTRA:
            ratio = c.spent / c.usual_by_now
            found.append(
                Anomaly(
                    anomaly_id=f"month_{c.category}",
                    kind="category_month",
                    category=c.category,
                    label_vi=c.label_vi,
                    amount=c.spent,
                    usual=c.usual_by_now,
                    ratio=round(ratio, 2),
                    day=as_of,
                    explain_vi=(
                        f"{c.label_vi} tháng này đã {money_vi(c.spent)}. Các tháng trước, tới "
                        f"cùng ngày, bạn thường chỉ tiêu khoảng {money_vi(c.usual_by_now)} "
                        f"(gấp {times(ratio)} lần)."
                    ),
                )
            )
    return sorted(found, key=lambda a: -a.ratio)


def _unusual_spending(txs: list[Transaction], as_of: date) -> list[Anomaly]:
    found = []
    for t in txs:
        day, amount = day_of(t), spent(t)
        if t.category not in HABITS or amount < TX_MIN_AMOUNT:
            continue
        if not as_of - timedelta(days=TX_RECENT_DAYS) < day <= as_of:
            continue
        since = day - timedelta(days=TX_LOOKBACK_DAYS)
        past = [
            spent(p)
            for p in txs
            if p.category == t.category and since <= day_of(p) < day and spent(p)
        ]
        if len(past) < TX_MIN_HISTORY:
            continue
        median = stats.usual(past)
        spread = 1.4826 * stats.mad(past)
        smaller = sum(p < amount for p in past) / len(past)
        if (
            amount >= TX_TIMES_MEDIAN * median
            and amount > median + TX_MADS * spread
            and smaller >= TX_SHARE_SMALLER
        ):
            ratio = amount / median
            out_of_100 = min(99, int(smaller * 100))
            name = label(t.category).lower()
            found.append(
                Anomaly(
                    anomaly_id=f"tx_{t.tx_id}",
                    kind="transaction",
                    category=t.category,
                    label_vi=label(t.category),
                    amount=amount,
                    usual=median,
                    ratio=round(ratio, 2),
                    day=day,
                    tx_ids=[t.tx_id],
                    explain_vi=(
                        f"Ngày {day:%d/%m} bạn chi {money_vi(amount)} cho {name} "
                        f"({t.counterparty}). Một khoản {name} thường của bạn khoảng "
                        f"{money_vi(median)}, khoản này gấp {times(ratio)} lần. "
                        f"{out_of_100} trên 100 khoản {name} trong 6 tháng qua nhỏ hơn nó."
                    ),
                )
            )
    return sorted(found, key=lambda a: -a.ratio)


def _advice(
    forecast: MonthForecast, categories: list[CategorySpend], anomalies: list[Anomaly]
) -> list[str]:
    advice = []
    b, usual_month = forecast.end_of_month, forecast.usual_month
    if (
        b
        and usual_month
        and b.mid > usual_month * 1.1
        and forecast.days_passed < forecast.days_in_month
    ):
        advice.append(
            f"Theo nhịp này tháng {forecast.as_of.month} có thể chi hơn mức thường khoảng "
            f"{money_vi(b.mid - usual_month)}. Bớt lại từ hôm nay thì vẫn kịp."
        )
    for a in anomalies:
        if a.kind == "category_month":
            advice.append(
                f"{a.label_vi} đang cao hơn thường lệ. Thử đặt hạn mức cho {a.label_vi.lower()} "
                f"phần còn lại của tháng, hoặc để dành phần chênh {money_vi(a.amount - a.usual)} "
                "vào heo đất từ tháng sau."
            )
        else:
            advice.append(
                f"Xem lại khoản {money_vi(a.amount)} ngày {a.day:%d/%m}: nếu là đi chung và bạn "
                "bè đã trả lại thì không sao; nếu bạn không nhớ khoản này, hãy kiểm tra ngay."
            )
    if not advice:
        advice.append("Tháng này bạn đang chi giống các tháng trước, chưa thấy khoản nào lạ.")
    return advice[:3]
