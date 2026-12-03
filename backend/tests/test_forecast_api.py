"""
The forecast model's endpoints and the instalment odds: a forecast to compare methods, the
model card, and an advice on instalments that never replaces the 30% rule.
"""

# ruff: noqa: F811  (the imported `client` fixture)

from datetime import date

import pytest

from alune.insights import affordability
from alune.insights.forecast import SpendForecast
from tests.test_api_session_actions import client, login  # noqa: F401
from tests.test_insights import TODAY, tx

SPREAD = SpendForecast(1_000_000, 1_500_000, 2_000_000, "fake", "1")


class FakeForecaster:
    name = "fake"

    def __init__(self, answer: SpendForecast | None = SPREAD):
        self.answer = answer

    def forecast(self, txs, as_of, horizon):
        return self.answer


# ----- the chance that spending stays under a limit ----- #


def test_the_distribution_passes_through_the_three_points() -> None:
    assert affordability.cdf(SPREAD, 1_000_000) == pytest.approx(0.15)
    assert affordability.cdf(SPREAD, 1_500_000) == pytest.approx(0.5)
    assert affordability.cdf(SPREAD, 2_000_000) == pytest.approx(0.85)


def test_the_distribution_only_goes_up_and_ends_at_0_and_1() -> None:
    values = [affordability.cdf(SPREAD, x) for x in range(0, 4_000_001, 100_000)]
    assert values == sorted(values)
    assert values[0] == 0.0 and values[-1] == 1.0


def test_no_spread_is_a_step() -> None:
    flat = SpendForecast(900_000, 900_000, 900_000, "fake", "1")
    assert affordability.cdf(flat, 899_999) == 0.0 and affordability.cdf(flat, 900_000) == 1.0


# ----- the odds ----- #


@pytest.fixture
def usual_income(monkeypatch):
    def set_to(amount: int | None) -> None:
        monkeypatch.setattr(affordability, "monthly_income", lambda txs, as_of: amount)

    return set_to


def test_a_comfortable_month_is_sure(usual_income) -> None:
    usual_income(6_000_000)
    got = affordability.odds([], TODAY, 500_000, 3_000_000, 3, FakeForecaster())
    assert got.instalment == 1_000_000 and got.probability == 1.0
    assert got.suggested_months == 3 and "hơn 9 trên 10" in got.explain_vi


def test_a_tight_month_suggests_more_instalments(usual_income) -> None:
    usual_income(3_000_000)
    got = affordability.odds([], TODAY, 500_000, 3_000_000, 3, FakeForecaster())
    assert got.probability == pytest.approx(0.5)  # 3M - 0.5M - 1M = 1.5M = the median spend
    assert got.suggested_months == 6 and "6 kỳ" in got.explain_vi


def test_when_no_number_of_instalments_is_safe_it_says_to_save_first(usual_income) -> None:
    usual_income(2_000_000)
    got = affordability.odds([], TODAY, 500_000, 3_000_000, 3, FakeForecaster())
    assert got.probability == 0.0 and got.suggested_months is None
    assert "để dành" in got.explain_vi


def test_without_history_there_is_no_number(usual_income) -> None:
    usual_income(None)
    got = affordability.odds([], TODAY, 0, 3_000_000, 3, FakeForecaster())
    assert got.probability is None and got.spend is None and "30%" in got.explain_vi
    usual_income(5_000_000)
    got = affordability.odds([], TODAY, 0, 3_000_000, 3, FakeForecaster(None))
    assert got.probability is None


def months_ago(n: int, day: int = 5) -> date:
    """The `day` of the month n months before TODAY's month."""
    year, month = divmod(TODAY.year * 12 + TODAY.month - 1 - n, 12)
    return date(year, month + 1, day)


def test_the_usual_income_is_the_median_of_months_that_had_some() -> None:
    spending = [tx(f"s{m}", months_ago(m), -50_000) for m in range(1, 7)]
    assert affordability.monthly_income(spending, TODAY) is None  # no income at all
    pay = [3_000_000, 3_200_000, 2_800_000, 3_000_000, 3_400_000]
    income = [
        tx(f"i{m}", months_ago(m), pay[m - 1], "income_parttime", "Quán") for m in range(1, 6)
    ]
    assert affordability.monthly_income([*spending, *income], TODAY) == 3_000_000
    assert affordability.monthly_income([*spending, *income[:2]], TODAY) is None  # too few


# ----- the endpoints ----- #


def test_a_forecast_for_the_next_days(client) -> None:
    body = client.get("/api/ml/forecast?horizon=14", headers=login(client)).json()
    assert body["horizon"] == 14 and body["low"] <= body["median"] <= body["high"]
    assert body["model"].startswith("stats/") and "7 trên 10" in body["explain_vi"]


def test_methods_can_be_compared_live(client) -> None:
    headers = login(client)
    stats = client.get("/api/ml/forecast?impl=stats", headers=headers).json()
    trained = client.get("/api/ml/forecast?impl=lgbm", headers=headers).json()
    assert stats["model"].startswith("stats/") and "lgbm" in trained["model"]
    assert trained["low"] <= trained["median"] <= trained["high"]


@pytest.mark.parametrize("query", ["horizon=2", "horizon=31", "impl=remote", "impl=magic"])
def test_a_bad_forecast_request_is_refused(client, query) -> None:
    assert client.get(f"/api/ml/forecast?{query}", headers=login(client)).status_code == 422


def test_the_model_card_shows_how_good_it_is_and_where_it_falls_short(client) -> None:
    card = client.get("/api/ml/forecast/card", headers=login(client)).json()
    assert card["active_impl"] == "stats" and card["artifact_ok"] is True
    assert card["horizons"] == [3, 7, 14, 30] and "q50" not in card["features"]
    h30 = card["metrics"]["h30"]
    assert h30["lgbm"]["coverage"] > h30["boot_weeks"]["coverage"]
    assert len(card["limits_vi"]) >= 3


def test_instalment_odds_are_an_advice(client) -> None:
    headers = login(client)
    got = client.get("/api/ml/instalment-odds?amount=1800000&months=3", headers=headers)
    body = got.json()
    assert got.status_code == 200 and body["instalment"] == 600_000
    assert body["probability"] is None or 0 <= body["probability"] <= 1
    assert body["explain_vi"]


@pytest.mark.parametrize("query", ["amount=0", "amount=1000&months=0", "amount=1000&months=99"])
def test_bad_instalment_odds_requests_are_refused(client, query) -> None:
    assert client.get(f"/api/ml/instalment-odds?{query}", headers=login(client)).status_code == 422


@pytest.mark.parametrize(
    "path", ["/api/ml/forecast", "/api/ml/forecast/card", "/api/ml/instalment-odds?amount=1000"]
)
def test_the_endpoints_need_a_session(client, path) -> None:
    assert client.get(path).status_code == 401
