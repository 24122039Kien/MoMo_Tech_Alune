"""
Who forecasts the spending of the days ahead, behind one small interface so the method can
be swapped with FORECAST_IMPL (stats | lgbm | remote) without touching the insights page:

- StatsForecaster: the bootstrap of the user's own weeks (alune/insights/stats.py);
- LGBMForecaster: LightGBM quantile models trained on Alfa-Bank histories
  (notebooks/alfa_forecast/), artifacts in alune/ml/artifacts/forecast/;
- RemoteForecaster: the same question to a model served over HTTP.

Spending here leaves bills out: they are known in advance and added at their amount. A
trained or remote model that cannot answer (no artifact, bad file, timeout) hands the
question to the statistics, and the answer says so in `model`.
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import date
from functools import cached_property, lru_cache
from pathlib import Path
from typing import ClassVar, Protocol

import httpx
import numpy as np

from alune.config import get_settings
from alune.insights import stats
from alune.insights.forecast_features import (
    FEATURES,
    MIN_DAYS,
    spend_features,
    wallet_inputs,
)
from alune.schemas import Band, Transaction

log = logging.getLogger(__name__)

ARTIFACTS = Path(__file__).resolve().parents[1] / "ml" / "artifacts" / "forecast"
META_FILE = "spend_forecast.json"
QUANTILES = ("q15", "q50", "q85")


@dataclass(frozen=True)
class SpendForecast:
    """Spending of the next `horizon` days (bills left out): 7 in 10 between low and high."""

    low: int
    median: int
    high: int
    model: str
    version: str
    fallback_from: str | None = None  # the model that could not answer, if any

    @property
    def label(self) -> str:
        name = f"{self.model}/{self.version}"
        return f"{name} (thay {self.fallback_from})" if self.fallback_from else name


class SpendForecaster(Protocol):
    name: ClassVar[str]

    def forecast(self, txs: list[Transaction], as_of: date, horizon: int) -> SpendForecast | None:
        """`txs`: the user's transactions up to as_of, refunds netted. None when there is
        not enough history to say anything."""
        ...


class StatsForecaster:
    name: ClassVar[str] = "stats"
    version: ClassVar[str] = "1"

    def forecast(self, txs, as_of, horizon):
        usual = stats.usual_rest(txs, as_of, horizon)
        simulation = stats.simulate(txs, as_of, 0, [], usual, horizon)
        if simulation is None:
            return None
        end = simulation.end
        return SpendForecast(end.low, end.mid, end.high, self.name, self.version)


def _fallback(txs, as_of, horizon, failed: str) -> SpendForecast | None:
    answer = StatsForecaster().forecast(txs, as_of, horizon)
    if answer is None:
        return None
    return SpendForecast(
        answer.low, answer.median, answer.high, answer.model, answer.version, failed
    )


def _ordered(values: list[float], scale: float, horizon: int) -> tuple[int, int, int]:
    low, mid, high = sorted(max(0.0, v) * scale * horizon for v in values)
    return round(low), round(mid), round(high)


class LGBMForecaster:
    name: ClassVar[str] = "lgbm"

    def __init__(self, folder: Path = ARTIFACTS) -> None:
        self.folder = folder
        self.broken: str | None = None  # why the artifact could not be loaded, said once

    @cached_property
    def _models(self) -> tuple[str, list]:
        """(version, one booster per quantile). Raises when a file is missing, changed since
        training (sha256) or was trained on other features."""
        import lightgbm as lgb  # imported here: the stats path must not need it

        meta = json.loads((self.folder / META_FILE).read_text(encoding="utf-8"))
        if meta["features"] != FEATURES:
            raise ValueError("artifact trained on other features than forecast_features.py")
        boosters = []
        for q in QUANTILES:
            entry = meta["models"][q]
            text = (self.folder / entry["file"]).read_bytes()
            if hashlib.sha256(text).hexdigest() != entry["sha256"]:
                raise ValueError(f"{entry['file']} does not match its sha256")
            boosters.append(lgb.Booster(model_str=text.decode("utf-8").replace("\r\n", "\n")))
        return str(meta["version"]), boosters

    def forecast(self, txs, as_of, horizon):
        if self.broken:
            return _fallback(txs, as_of, horizon, self.broken)
        try:
            version, boosters = self._models
        except Exception as error:  # noqa: BLE001 - no usable artifact: stats from now on
            log.warning("lgbm forecaster unavailable, using stats: %s", error)
            self.broken = f"{self.name}: {type(error).__name__}"
            return _fallback(txs, as_of, horizon, self.broken)
        try:
            got = spend_features(*_inputs(txs, as_of, horizon))
            if got is None:
                return _fallback(txs, as_of, horizon, f"{self.name}: lịch sử quá ngắn")
            row, scale = got
            values = [float(b.predict(np.array([row]))[0]) for b in boosters]
            return SpendForecast(*_ordered(values, scale, horizon), self.name, version)
        except Exception as error:  # noqa: BLE001 - this one answer falls back, and is logged
            log.warning("lgbm forecaster failed, using stats: %s", error)
            return _fallback(txs, as_of, horizon, f"{self.name}: {type(error).__name__}")


def _inputs(txs, as_of, horizon):
    daily, incomes, categories = wallet_inputs(txs, as_of)
    return daily, horizon, incomes, categories


class RemoteForecaster:
    """POSTs the model inputs (daily totals, never counterparties or notes) to FORECAST_URL
    and expects {"low", "median", "high", "model", "version"}: amounts of the horizon."""

    name: ClassVar[str] = "remote"

    def __init__(
        self, url: str, timeout_s: float = 2.0, transport: httpx.BaseTransport | None = None
    ) -> None:
        self.url, self.timeout_s, self.transport = url, timeout_s, transport

    def forecast(self, txs, as_of, horizon):
        try:
            if not self.url:
                raise ValueError("FORECAST_URL is empty")
            daily, _, incomes, categories = _inputs(txs, as_of, horizon)
            if len(daily) < MIN_DAYS:
                return None
            payload = {
                "as_of": as_of.isoformat(),
                "horizon": horizon,
                "daily": daily,
                "income_days_ago": incomes,
                "category_totals_28": categories,
            }
            with httpx.Client(transport=self.transport, timeout=self.timeout_s) as client:
                response = client.post(self.url, json=payload)
                response.raise_for_status()
                body = response.json()
            low, mid, high = (int(body[k]) for k in ("low", "median", "high"))
            if not 0 <= low <= mid <= high:
                raise ValueError(f"not an ordered range: {low}, {mid}, {high}")
            model = f"{self.name}:{body.get('model', '?')}"
            return SpendForecast(low, mid, high, model, str(body.get("version", "?")))
        except Exception as error:  # noqa: BLE001
            log.warning("remote forecaster failed, using stats: %s", error)
            return _fallback(txs, as_of, horizon, f"{self.name}: {type(error).__name__}")


@lru_cache
def _make(impl: str, url: str, timeout_s: float) -> SpendForecaster:
    if impl == "lgbm":
        return LGBMForecaster()
    if impl == "remote":
        return RemoteForecaster(url, timeout_s)
    return StatsForecaster()


def get_forecaster() -> SpendForecaster:
    """The forecaster FORECAST_IMPL asks for (one per setting, models loaded once)."""
    s = get_settings()
    return _make(s.forecast_impl, s.forecast_url, s.forecast_timeout_s)


def forecaster_for(impl: str) -> SpendForecaster:
    """A named forecaster, to compare methods side by side (never `remote`: no URL here)."""
    s = get_settings()
    return _make("lgbm" if impl == "lgbm" else "stats", s.forecast_url, s.forecast_timeout_s)


CARD_LIMITS_VI = [
    "Học từ lịch sử thẻ của khách hàng ngân hàng Alfa, không phải sinh viên.",
    "Số tiền trong dữ liệu Alfa đã được chuẩn hóa: model học 'chi nhiều hay ít hơn mức "
    "bình thường của chính bạn', không học số đồng.",
    "Trên 3 persona demo, sai số số giữa (10,2%) cao hơn cách thống kê (8,3%), nên app mặc "
    "định dùng thống kê; model chạy khi đặt FORECAST_IMPL=lgbm.",
    "Chi tiêu từng ngày của một người rất nhiễu: sai số tuyệt đối vẫn lớn (MAPE khoảng 61% "
    "ở 30 ngày trên dữ liệu Alfa).",
]


def card(active_impl: str, folder: Path = ARTIFACTS) -> dict:
    """What the model card shows, read from the artifact's own metadata."""
    base = {
        "active_impl": active_impl,
        "trained_on_vi": "LightGBM phân vị (q15, q50, q85) huấn luyện trên lịch sử chi tiêu "
        "thẻ Alfa-Bank (CC BY 4.0), tách train/valid/test theo người dùng.",
        "target_vi": "Chi tiêu N ngày tới, chia cho mức tiêu trung bình mỗi ngày của chính "
        "người đó.",
        "limits_vi": CARD_LIMITS_VI,
    }
    try:
        meta = json.loads((folder / META_FILE).read_text(encoding="utf-8"))
        metrics = {
            horizon: {
                method: {k: float(v) for k, v in numbers.items() if isinstance(v, int | float)}
                for method, numbers in methods.items()
            }
            for horizon, methods in meta["metrics_test"].items()
        }
        return {
            **base,
            "artifact_ok": True,
            "version": str(meta["version"]),
            "features": list(meta["features"]),
            "horizons": [int(h) for h in meta["horizons"]],
            "metrics": metrics,
        }
    except Exception as error:  # noqa: BLE001 - no artifact: the card still answers
        log.warning("forecast card without artifact: %s", error)
        return {**base, "artifact_ok": False, "version": None, "features": [], "horizons": [],
                "metrics": {}}  # fmt: skip


def rebase(
    simulation: stats.Simulation,
    ahead: SpendForecast,
    spent_so_far: int,
    bills: list[tuple[date, int]],
    as_of: date,
) -> stats.Simulation:
    """Keep the day-by-day shape of the bootstrap but end where the model says: the part of
    each day's range that is spending (not bills) is scaled to the model's low/mid/high."""
    left = len(simulation.by_day) - 1
    end_day = stats.month_end(as_of)
    bill_by_day = [0] * (left + 1)
    for due, amount in bills:
        if as_of < due <= end_day:
            bill_by_day[(due - as_of).days] += amount
    fixed, running = [], spent_so_far
    for amount in bill_by_day:
        running += amount
        fixed.append(running)
    target = {"low": ahead.low, "mid": ahead.median, "high": ahead.high}
    end_rest = {k: getattr(simulation.end, k) - fixed[-1] for k in target}
    by_day = []
    for i, band in enumerate(simulation.by_day):
        values = []
        for k, goal in target.items():
            rest = getattr(band, k) - fixed[i]
            share = rest / end_rest[k] if end_rest[k] > 0 else i / max(left, 1)
            values.append(fixed[i] + round(share * goal))
        low, mid, high = sorted(values)
        by_day.append(Band(low=low, mid=mid, high=high))
    return stats.Simulation(end=by_day[-1], by_day=by_day)
