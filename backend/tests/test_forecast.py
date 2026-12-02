"""
The spend forecasters behind FORECAST_IMPL (alune/insights/forecast.py): every one keeps
the same contract, a trained or remote model that cannot answer falls back to the
statistics and says so, and the default (stats) leaves the persona numbers unchanged.
"""

import hashlib
import json
import random
import re
from datetime import timedelta
from pathlib import Path

import httpx
import numpy as np
import pytest

from alune.insights import analyse
from alune.insights.forecast import (
    LGBMForecaster,
    RemoteForecaster,
    StatsForecaster,
    get_forecaster,
)
from alune.insights.forecast_features import FEATURES, spend_features
from scripts.eval_forecast import run as backtest
from tests.test_insights import TODAY, tx

NOTEBOOK = Path(__file__).resolve().parents[2] / "notebooks/alfa_forecast/alfa_forecast.py"


def history(days=120, seed=7):
    """A student: a meal most days, a bigger outing on some weekends, income each month."""
    rng = random.Random(seed)
    txs = []
    for i in range(days):
        day = TODAY - timedelta(days=i)
        if rng.random() < 0.85:
            txs.append(tx(f"f{i}", day, -rng.randrange(25_000, 70_000)))
        if day.weekday() == 5 and rng.random() < 0.5:
            txs.append(tx(f"e{i}", day, -rng.randrange(100_000, 300_000), "entertainment"))
        if day.day == 5:
            txs.append(tx(f"i{i}", day, 3_000_000, "income_family"))
    return txs


def fake_artifact(folder: Path) -> Path:
    """Three tiny quantile models on random features, written the way the notebook does."""
    lgb = pytest.importorskip("lightgbm")
    rng = random.Random(0)
    rows = [[rng.uniform(0, 2) for _ in FEATURES] for _ in range(300)]
    target = [r[FEATURES.index("rate_28")] * rng.uniform(0.7, 1.3) for r in rows]
    meta = {"version": "test-1", "features": FEATURES, "models": {}}
    for name, alpha in (("q15", 0.15), ("q50", 0.5), ("q85", 0.85)):
        params = {"objective": "quantile", "alpha": alpha, "verbose": -1, "num_leaves": 4}
        booster = lgb.train(
            params, lgb.Dataset(np.array(rows), np.array(target)), num_boost_round=20
        )
        text = booster.model_to_string().encode("utf-8")
        (folder / f"spend_{name}.txt").write_bytes(text)
        meta["models"][name] = {
            "file": f"spend_{name}.txt",
            "sha256": hashlib.sha256(text).hexdigest(),
        }
    (folder / "spend_forecast.json").write_text(json.dumps(meta), encoding="utf-8")
    return folder


def remote_ok(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    assert set(body) == {"as_of", "horizon", "daily", "income_days_ago", "category_totals_28"}
    return httpx.Response(200, json={"low": 900_000, "median": 1_000_000, "high": 1_300_000,
                                     "model": "served", "version": "9"})  # fmt: skip


def remote_down(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectTimeout("no answer")


@pytest.fixture(params=["stats", "lgbm", "lgbm_missing", "remote", "remote_down"])
def forecaster(request, tmp_path):
    return {
        "stats": lambda: StatsForecaster(),
        "lgbm": lambda: LGBMForecaster(fake_artifact(tmp_path)),
        "lgbm_missing": lambda: LGBMForecaster(tmp_path / "nothing"),
        "remote": lambda: RemoteForecaster(
            "http://forecast.test", 1.0, httpx.MockTransport(remote_ok)
        ),
        "remote_down": lambda: RemoteForecaster(
            "http://forecast.test", 1.0, httpx.MockTransport(remote_down)
        ),
    }[request.param]()


# ----- the contract, for every implementation ----- #


@pytest.mark.parametrize("horizon", [7, 10, 14, 30])
def test_every_forecaster_gives_an_ordered_range_and_its_name(forecaster, horizon) -> None:
    f = forecaster.forecast(history(), TODAY, horizon)
    assert 0 <= f.low <= f.median <= f.high
    assert f.model and f.version
    assert f.label.startswith(f.model)


def test_every_forecaster_says_nothing_without_four_weeks(forecaster) -> None:
    assert forecaster.forecast(history(days=10), TODAY, 10) is None


def test_every_forecaster_feeds_the_insights_page(forecaster) -> None:
    result = analyse(history(), TODAY, [(TODAY + timedelta(days=3), 250_000)], forecaster)
    f, end = result.forecast, result.forecast.end_of_month
    assert end.low <= end.mid <= end.high
    assert end.low >= f.spent_so_far + f.bills_left
    assert result.daily[-1].band == end
    assert f.model


# ----- falling back ----- #


def test_a_missing_or_failing_model_falls_back_to_stats_and_says_so(tmp_path) -> None:
    stats = StatsForecaster().forecast(history(), TODAY, 10)
    for failing in (
        LGBMForecaster(tmp_path / "nothing"),
        RemoteForecaster("http://forecast.test", 1.0, httpx.MockTransport(remote_down)),
        RemoteForecaster("", 1.0),
    ):
        f = failing.forecast(history(), TODAY, 10)
        assert (f.low, f.median, f.high) == (stats.low, stats.median, stats.high)
        assert f.model == "stats" and f.fallback_from.startswith(failing.name)
        assert "(thay " in f.label


def test_a_changed_artifact_file_is_refused(tmp_path) -> None:
    folder = fake_artifact(tmp_path)
    (folder / "spend_q50.txt").write_text("tree\n", encoding="utf-8")
    assert LGBMForecaster(folder).forecast(history(), TODAY, 10).fallback_from


def test_a_remote_range_out_of_order_is_refused() -> None:
    def backwards(request):
        return httpx.Response(200, json={"low": 5, "median": 3, "high": 1})

    f = RemoteForecaster("http://forecast.test", 1.0, httpx.MockTransport(backwards))
    assert f.forecast(history(), TODAY, 10).fallback_from


def test_the_model_answer_sets_where_the_month_ends() -> None:
    f = RemoteForecaster("http://forecast.test", 1.0, httpx.MockTransport(remote_ok))
    result = analyse(history(), TODAY, [], f)
    end = result.forecast.end_of_month
    so_far = result.forecast.spent_so_far
    assert (end.low, end.mid, end.high) == (
        so_far + 900_000,
        so_far + 1_000_000,
        so_far + 1_300_000,
    )
    assert result.forecast.model == "remote:served/9"
    assert "model học" in result.forecast.method_vi


# ----- the default changes nothing ----- #


def test_stats_is_the_default_and_matches_the_insights_numbers() -> None:
    assert isinstance(get_forecaster(), StatsForecaster)
    result = analyse(history(), TODAY, [])
    f = StatsForecaster().forecast(history(), TODAY, 10)
    end, so_far = result.forecast.end_of_month, result.forecast.spent_so_far
    assert (end.low, end.mid, end.high) == (so_far + f.low, so_far + f.median, so_far + f.high)
    assert result.forecast.model == "stats/1"


def test_forecast_impl_picks_the_implementation(monkeypatch) -> None:
    monkeypatch.setenv("FORECAST_IMPL", "remote")
    monkeypatch.setenv("FORECAST_URL", "http://forecast.test")
    assert isinstance(get_forecaster(), RemoteForecaster)


def test_persona_backtest_numbers_under_stats_are_unchanged() -> None:
    """The figures of plan_and_report/model_results/INSIGHTS_backtest.md."""
    result = backtest()
    assert result["n"] == 120
    assert round(100 * result["coverage"]) == 79
    assert round(result["mape_model"], 1) == 8.3


# ----- the notebook computes the same features ----- #


def test_the_notebook_has_the_same_feature_code() -> None:
    if not NOTEBOOK.exists():
        pytest.skip("notebooks/ not in this checkout")

    def shared(path):
        text = path.read_text(encoding="utf-8")
        return re.search(
            r"# --- shared features: begin ---\n(.*?)# --- shared features: end", text, re.S
        ).group(1)  # noqa: E501

    from alune.insights import forecast_features

    assert shared(NOTEBOOK) == shared(Path(forecast_features.__file__))


def test_features_are_in_the_users_own_unit() -> None:
    """Ten times the money, same features: what lets an Alfa model read a VND wallet."""
    daily = [random.Random(i).randrange(0, 90_000) for i in range(91)]
    a, scale_a = spend_features(daily, 14, [3, 33, 63], [500_000, 200_000])
    b, scale_b = spend_features([10 * v for v in daily], 14, [3, 33, 63], [5_000_000, 2_000_000])
    assert a == pytest.approx(b) and scale_b == pytest.approx(10 * scale_a)
    assert spend_features([0] * 60, 7) is None and spend_features([1] * 20, 7) is None
