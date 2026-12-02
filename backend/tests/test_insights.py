"""
Spending insights (alune/insights): the forecast of the month, categories, unusual spending.
The numbers must add up with the wallet, ranges must be honest (checked by a backtest), and
nothing is flagged that the user's own history explains.
"""

from datetime import date, datetime, timedelta

from alune import clock
from alune.insights import analyse, money_vi
from alune.schemas import Transaction
from scripts.eval_forecast import run as backtest
from tests.test_api_session_actions import client, login  # noqa: F401
from tests.test_money_rules import code

# ----- the endpoint ----- #


def insights(client, headers, as_of=None):  # noqa: F811
    params = {"as_of": as_of} if as_of else {}
    return client.get("/api/insights", headers=headers, params=params)


def test_the_numbers_add_up(client) -> None:  # noqa: F811
    headers = login(client)
    body = insights(client, headers, "2026-11-12").json()
    f = body["forecast"]
    assert f["as_of"] == "2026-11-12" and f["days_in_month"] == 30
    assert sum(c["spent"] for c in body["by_category"]) == f["spent_so_far"]
    assert len(body["daily"]) == 30
    assert body["daily"][11]["actual"] == f["spent_so_far"]
    assert all(p["actual"] is None for p in body["daily"][12:])
    assert all(p["band"] is None for p in body["daily"][:11])
    assert body["daily"][-1]["band"] == f["end_of_month"]
    band = f["end_of_month"]
    assert f["spent_so_far"] <= band["low"] <= band["mid"] <= band["high"]
    assert "7 trên 10" in f["explain_vi"] and body["advice_vi"]


def test_the_range_only_grows_towards_the_end_of_the_month(client) -> None:  # noqa: F811
    headers = login(client)
    bands = [p["band"] for p in insights(client, headers, "2026-11-12").json()["daily"][11:]]
    for before, after in zip(bands, bands[1:], strict=False):
        assert after["low"] >= before["low"] and after["high"] >= before["high"]


def test_the_same_day_gives_the_same_answer(client) -> None:  # noqa: F811
    headers = login(client)
    assert (
        insights(client, headers, "2026-11-12").json()
        == insights(client, headers, "2026-11-12").json()
    )


def test_a_day_in_the_future_is_refused(client) -> None:  # noqa: F811
    headers = login(client)
    refused = insights(client, headers, (clock.today() + timedelta(days=1)).isoformat())
    assert refused.status_code == 422 and code(refused) == "as_of_in_future"


def test_what_the_user_writes_down_is_counted(client) -> None:  # noqa: F811
    headers = login(client)
    before = insights(client, headers).json()["forecast"]["spent_so_far"]
    record = {"kind": "expense", "amount": 120_000, "category": "food", "counterparty": "Lẩu"}
    assert client.post("/api/transactions", headers=headers, json=record).status_code == 200
    assert insights(client, headers).json()["forecast"]["spent_so_far"] == before + 120_000


# ----- the arithmetic, on made-up histories ----- #

TODAY = date(2026, 11, 20)


def tx(tx_id, day, amount, category="food", counterparty="Cơm tấm"):
    ts = datetime.combine(day, datetime.min.time()).replace(hour=12, tzinfo=clock.VN)
    kind = "p2p" if category.startswith("p2p") else "merchant"
    return Transaction(
        tx_id=tx_id,
        ts=ts,
        amount=amount,
        category=category,
        counterparty=counterparty,
        counterparty_type=kind,
    )


def steady(days=120, amount=-40_000):
    """One meal a day for `days` days up to TODAY."""
    return [tx(f"t{i}", TODAY - timedelta(days=i), amount) for i in range(days)]


def test_a_steady_history_is_forecast_at_its_pace() -> None:
    result = analyse(steady(), TODAY, [])
    band = result.forecast.end_of_month
    assert band.low == band.mid == band.high == 30 * 40_000
    assert result.anomalies == []
    assert "chưa thấy khoản nào lạ" in result.advice_vi[0]


def test_bills_still_to_come_are_added_at_their_amount() -> None:
    result = analyse(steady(), TODAY, [(TODAY + timedelta(days=3), 250_000)])
    assert result.forecast.bills_left == 250_000
    assert result.forecast.end_of_month.mid == 30 * 40_000 + 250_000


def test_without_four_weeks_of_history_there_is_no_forecast() -> None:
    result = analyse(steady(days=20), TODAY, [])
    assert result.forecast.end_of_month is None
    assert "Chưa đủ 4 tuần" in result.forecast.explain_vi
    assert all(p.band is None for p in result.daily)


def test_saving_into_the_piggy_bank_is_not_spending() -> None:
    txs = [*steady(), tx("pig", TODAY, -500_000, "piggy_in", "Heo đất")]
    assert analyse(txs, TODAY, []).forecast.spent_so_far == 20 * 40_000


def test_one_big_meal_is_flagged_and_explained() -> None:
    txs = [*steady(), tx("big", TODAY - timedelta(days=2), -400_000, counterparty="Quán nướng")]
    found = [a for a in analyse(txs, TODAY, []).anomalies if a.kind == "transaction"]
    assert [a.tx_ids for a in found] == [["big"]]
    assert found[0].usual == 40_000 and "gấp 10 lần" in found[0].explain_vi


def test_a_meal_friends_paid_back_is_not_flagged() -> None:
    day = TODAY - timedelta(days=2)
    txs = [
        *steady(),
        tx("big", day, -150_000, counterparty="Quán nướng"),
        tx("back", day + timedelta(days=1), 100_000, "p2p_in", "Lan"),
    ]
    result = analyse(txs, TODAY, [])
    assert result.anomalies == []
    assert result.forecast.spent_so_far == 20 * 40_000 + 50_000


def test_a_category_running_high_this_month_is_flagged() -> None:
    shopping = [tx(f"s{m}", date(2026, m, 5), -100_000, "shopping", "Shopee") for m in range(6, 11)]
    this_month = [tx(f"n{i}", date(2026, 11, 3 + i), -100_000, "shopping") for i in range(3)]
    result = analyse([*steady(days=200), *shopping, *this_month], TODAY, [])
    high = [a for a in result.anomalies if a.kind == "category_month"]
    assert [a.category for a in high] == ["shopping"]
    assert high[0].amount == 300_000 and high[0].usual == 100_000
    assert "gấp 3 lần" in high[0].explain_vi


def test_money_is_said_the_way_people_say_it() -> None:
    assert money_vi(3_947_000) == "3,9 triệu"
    assert money_vi(3_000_000) == "3 triệu"
    assert money_vi(450_000) == "450 nghìn"


# ----- the forecast is honest about its range ----- #


def test_backtest_range_holds_about_seven_times_in_ten_and_beats_naive_guesses() -> None:
    """120 forecasts (3 personas x 8 months x 5 cut days) against the real month."""
    result = backtest()
    assert 0.6 <= result["coverage"] <= 0.85
    assert result["mape_model"] < result["mape_pace"] / 2
    # Not asserted: beating "the median of past months". The persona generator fixes each
    # month's total and only spreads it over random days, so that median is close to the
    # answer by construction (INSIGHTS.md). Real spending does not work that way.
