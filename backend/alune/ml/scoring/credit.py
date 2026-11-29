"""
Credit readiness from a wallet history (TU-05..07): the Taiwan bill-repayment model, the
scorecard, and the tier policy. Code decides the tier; the LLM only explains it.

Why the Taiwan model and not the Alfa one (plan_and_report/model_results/ML_IN_APP.md):
the Alfa portable model reads only the rhythm of transactions and gives the three demo
personas the same probability, while the Taiwan model reads bill repayment, which is
what separates them. Both are trained far from Vietnamese students; the probability is
a ranking signal, not a promise.

Bill features follow notebooks/taiwan_credit/taiwan_credit.py over the last 6 months:
- a month is late when one of its bills was paid after its due date (Taiwan counts months
  of delay, so a few days late is read as one month: stricter than the data it learned);
- the payment ratio of a month = amount paid / amount billed (Alune bills are paid in
  full or not at all), over the 5 most recent months as in Taiwan (PAY_AMT / BILL_AMT).
"""

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from alune.ml.features.core import Bill, format_vnd
from alune.schemas import Factor, FeatureValue, Tier

ARTIFACTS = Path(__file__).resolve().parent.parent / "artifacts" / "taiwan"
MODEL_VERSION = "taiwan-lgbm-portable-v2 + policy-v1"
BILL_FEATURES = [
    "n_late_months", "recent_late", "late_trend", "pay_ratio_mean",
    "pay_ratio_min", "n_full_pay", "n_no_pay",
]  # fmt: skip
# Taiwan default rate: a probability above it is worse than the average Taiwan cardholder
PD_MAX_T1 = 0.221

# Responsible-lending gates on the wallet behaviour (plan.md 4.4), checked before the model
MIN_INCOME_MONTHS = 5
MAX_NEGATIVE_MONTHS = 1
MAX_LATE_BILLS = 1


@dataclass(frozen=True)
class Gate:
    feature: str
    ok: bool
    sentence_ok: str
    sentence_fail: str


@dataclass(frozen=True)
class Score:
    tier: Tier
    pd: float
    points: int
    factors: list[Factor]
    gates: list[Gate]
    out_of_range: list[str]  # model inputs outside what the model saw in training


# ----- bill features ----- #


def bill_features(bills: list[Bill], window: list[tuple[int, int]]) -> list[FeatureValue]:
    by_month = {m: [b for b in bills if b.due_date[:7] == f"{m[0]}-{m[1]:02d}"] for m in window}
    recent_first = list(reversed(window))  # PAY_1 = most recent month
    late = {
        m: [b for b in by_month[m] if b.paid_date is None or b.paid_date > b.due_date]
        for m in window
    }
    flags = [1 if late[m] else 0 for m in recent_first]
    ratios = []
    for m in recent_first[:5]:
        billed = [b for b in by_month[m]]
        if billed:
            ratios.append(sum(b.paid_date is not None for b in billed) / len(billed))
    late_bills = [b for m in window for b in late[m]]
    paid = [b for m in window for b in by_month[m] if b.paid_date is not None]
    n = len(window)
    values = {
        "n_late_months": sum(flags),
        "recent_late": flags[0],
        "late_trend": sum(flags[:3]) / 3 - sum(flags[3:6]) / 3,
        "pay_ratio_mean": sum(ratios) / len(ratios) if ratios else math.nan,
        "pay_ratio_min": min(ratios) if ratios else math.nan,
        "n_full_pay": sum(r >= 0.99 for r in ratios),
        "n_no_pay": sum(r == 0 for r in ratios),
    }
    labels = {
        "n_late_months": f"{values['n_late_months']}/{n} tháng có hóa đơn trả trễ",
        "recent_late": "Tháng gần nhất có hóa đơn trả trễ"
        if values["recent_late"]
        else "Tháng gần nhất trả hóa đơn đúng hạn",
        "late_trend": "Trả trễ nhiều hơn trước"
        if values["late_trend"] > 0
        else "Trả trễ ít hơn hoặc bằng trước",
        "pay_ratio_mean": f"Trung bình trả {round(100 * values['pay_ratio_mean'])}% số hóa đơn",
        "pay_ratio_min": f"Tháng thấp nhất trả {round(100 * values['pay_ratio_min'])}% số hóa đơn",
        "n_full_pay": f"{values['n_full_pay']}/{len(ratios)} tháng trả đủ hóa đơn",
        "n_no_pay": f"{values['n_no_pay']}/{len(ratios)} tháng không trả hóa đơn nào",
    }
    late_ids = [b.tx_id for b in late_bills if b.tx_id]
    paid_ids = [b.tx_id for b in paid if b.tx_id]
    ids = {
        "n_late_months": late_ids,
        "recent_late": late_ids,
        "late_trend": late_ids,
        "pay_ratio_mean": paid_ids,
        "pay_ratio_min": paid_ids,
        "n_full_pay": paid_ids,
        "n_no_pay": [],
    }
    return [
        FeatureValue(
            name=f, label_vi=labels[f], value=float(values[f]), unit=None, controllable=True,
            tx_ids=ids[f], evidence_id=f"ev_feat_{f}",
        )
        for f in BILL_FEATURES
    ]  # fmt: skip


# ----- model ----- #


@dataclass(frozen=True)
class _Model:
    boosters: list
    calibrator: tuple[np.ndarray, np.ndarray]
    ranges: dict[str, tuple[float, float]]
    scorecard: dict


@lru_cache
def _model() -> _Model:
    import lightgbm as lgb  # imported here: the stub toolbox must not need it

    texts = [(ARTIFACTS / f"lgbm_portable_fold{i}.txt").read_text() for i in range(5)]
    # A Windows checkout may turn the model text into CRLF, which LightGBM refuses
    boosters = [lgb.Booster(model_str=t.replace("\r\n", "\n")) for t in texts]
    cal = json.loads((ARTIFACTS / "lgbm_portable_calibrator.json").read_text())
    infos = re.search(r"^feature_infos=(.*)$", texts[0], re.M).group(1).split()
    ranges = {
        f: tuple(float(x) for x in s.strip("[]").split(":"))
        for f, s in zip(BILL_FEATURES, infos, strict=True)
    }
    card = json.loads((ARTIFACTS / "scorecard.json").read_text())
    return _Model(boosters, (np.array(cal["x"]), np.array(cal["y"])), ranges, card)


def _points(card: dict, values: dict[str, float]) -> int:
    total = 0.0
    for name, spec in card["features"].items():
        edges = np.array([-np.inf if e is None else e for e in spec["edges"]], dtype=float)
        edges[-1] = np.inf
        x = values[name]
        if x is None or math.isnan(x):
            i = len(edges) - 1  # the last entry is the missing value
        else:
            i = int(np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2))
        total += spec["points"][i]
    return round(total)


SENTENCES = {  # (good for the user, bad for the user)
    "n_late_months": ("Không có tháng nào trả hóa đơn trễ.", "Có tháng trả hóa đơn trễ hạn."),
    "recent_late": ("Tháng gần nhất bạn trả hóa đơn đúng hạn.", "Tháng gần nhất có hóa đơn trễ."),
    "late_trend": ("Bạn không trả trễ nhiều hơn trước.", "Gần đây bạn trả trễ nhiều hơn trước."),
    "pay_ratio_mean": ("Bạn trả đủ các hóa đơn.", "Có hóa đơn chưa được trả."),
    "pay_ratio_min": ("Tháng nào bạn cũng trả đủ hóa đơn.", "Có tháng bạn chưa trả đủ hóa đơn."),
    "n_full_pay": ("Bạn trả đủ hóa đơn đều các tháng.", "Ít tháng trả đủ hóa đơn."),
    "n_no_pay": ("Không có tháng nào bỏ trả hóa đơn.", "Có tháng không trả hóa đơn nào."),
}


def score(core: list[FeatureValue], bills: list[FeatureValue]) -> Score:
    m = _model()
    c = {f.name: f for f in core}
    b = {f.name: f for f in bills}
    values = {f: b[f].value for f in BILL_FEATURES}
    x = np.array([[values[f] for f in BILL_FEATURES]], dtype=float)
    raw = float(np.mean([bo.predict(x)[0] for bo in m.boosters]))
    pd = float(np.clip(np.interp(raw, *m.calibrator), 0.0, 1.0))
    contrib = np.mean([bo.predict(x, pred_contrib=True)[0][:-1] for bo in m.boosters], axis=0)
    out = [
        f
        for f in BILL_FEATURES
        if not math.isnan(values[f]) and not m.ranges[f][0] <= values[f] <= m.ranges[f][1]
    ]

    income = int(c["income_months_active"].value)
    negative = int(c["negative_cashflow_months"].value)
    late = int(c["late_bills_6m"].value)
    gates = [
        Gate("income_months_active", income >= MIN_INCOME_MONTHS,
             f"Bạn có thu nhập làm thêm {income}/6 tháng.",
             f"Chỉ {income}/6 tháng có thu nhập làm thêm (cần ít nhất {MIN_INCOME_MONTHS})."),
        Gate("negative_cashflow_months", negative <= MAX_NEGATIVE_MONTHS,
             f"{negative}/6 tháng chi nhiều hơn thu." if negative else
             "Không có tháng nào chi nhiều hơn thu.",
             f"{negative}/6 tháng bạn chi nhiều hơn thu (tối đa {MAX_NEGATIVE_MONTHS})."),
        Gate("late_bills_6m", late <= MAX_LATE_BILLS,
             "Không có hóa đơn nào trễ hạn." if late == 0 else f"Có {late} hóa đơn trễ hạn.",
             f"Có {late} hóa đơn trễ hạn trong 6 tháng (tối đa {MAX_LATE_BILLS})."),
    ]  # fmt: skip
    tier: Tier = "T1" if all(g.ok for g in gates) and pd <= PD_MAX_T1 else "T0"

    factors = [
        Factor(
            feature=g.feature, label_vi=c[g.feature].label_vi, direction="+" if g.ok else "-",
            impact=0.3 if g.ok else 1.0, sentence_vi=g.sentence_ok if g.ok else g.sentence_fail,
            evidence_id=c[g.feature].evidence_id,
        )
        for g in gates
        # bills are explained by the model's own factors below, unless the gate fails
        if not (g.ok and g.feature == "late_bills_6m")
    ]  # fmt: skip
    total = float(np.abs(contrib).sum()) or 1.0
    for name, value in sorted(zip(BILL_FEATURES, contrib, strict=True), key=lambda z: -abs(z[1]))[
        :2
    ]:
        good = value < 0  # a negative contribution lowers the risk
        factors.append(
            Factor(
                feature=name, label_vi=b[name].label_vi, direction="+" if good else "-",
                impact=round(abs(float(value)) / total, 3),
                sentence_vi=SENTENCES[name][0 if good else 1], evidence_id=b[name].evidence_id,
            )
        )  # fmt: skip
    factors.sort(key=lambda f: (f.direction == "+", -f.impact))
    return Score(tier, round(pd, 4), _points(m.scorecard, values), factors, gates, out)


def pd_label(pd: float) -> str:
    return f"{round(pd * 100)}%"


__all__ = ["MODEL_VERSION", "Score", "bill_features", "format_vnd", "pd_label", "score"]
