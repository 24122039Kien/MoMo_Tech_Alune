"""ML_IMPL=real: real features, the Taiwan model, the tier policy and the graph on top."""

import asyncio
from datetime import date, datetime, timedelta, timezone

import pytest

from alune.llm.graph.build import Orchestrator, build_toolbox
from alune.ml.features.core import Bill
from alune.ml.features.portable import FEATURES, portable_features
from alune.ml.scoring import credit
from alune.ml.toolbox import MLToolbox
from alune.schemas import Transaction

pytest.importorskip("lightgbm")
WINDOW = [(2026, m) for m in range(6, 12)]


@pytest.fixture(scope="module")
def toolbox() -> MLToolbox:
    return MLToolbox()


def test_personas_get_tiers_from_their_own_history(toolbox):
    an, binh, chi = (toolbox.score_user(u).data for u in ("u_an", "u_binh", "u_chi"))
    assert an.tier == "T1" and chi.tier == "T1"
    assert binh.tier == "T0" and binh.pd > an.pd  # one late month, and two policy gates fail
    assert {f.feature for f in binh.factors if f.direction == "-"} >= {
        "income_months_active",
        "negative_cashflow_months",
    }


def test_every_factor_and_feature_has_evidence(toolbox):
    out = toolbox.score_user("u_binh")
    ids = {e.evidence_id for e in out.evidence}
    assert all(f.evidence_id in ids for f in out.data.factors)
    assert out.evidence[0].detail["inputs_out_of_training_range"] == []
    late = next(f for f in toolbox._features("u_binh") if f.name == "n_late_months")
    assert late.value == 1 and late.tx_ids  # the late bill is a real transaction


def test_what_if_names_the_failing_gates(toolbox):
    path = toolbox.what_if("u_binh", "T1").data[0]
    assert {c.feature for c in path.changes} == {"income_months_active", "negative_cashflow_months"}
    assert path.weeks_needed == 4 and path.resulting_tier == "T1"


def test_decide_uses_the_model_tier(toolbox):
    assert toolbox.decide("u_an", 1_800_000).data.status == "approve"
    assert toolbox.decide("u_binh", 1_800_000).data.status == "save_first"


def bill(month: int, late: bool, paid: bool = True) -> Bill:
    due = f"2026-{month:02d}-10"
    return Bill(f"b{month}", due, (f"2026-{month:02d}-12" if late else due) if paid else None, None)


def test_bill_features_follow_the_taiwan_definitions():
    bills = [bill(m, late=m == 11) for m in range(6, 12)] + [bill(7, late=False, paid=False)]
    v = {f.name: f.value for f in credit.bill_features(bills, WINDOW)}
    # an unpaid bill is late too: November and July
    assert v["n_late_months"] == 2 and v["recent_late"] == 1  # November is the latest month
    assert v["late_trend"] == pytest.approx(0)  # one late month in each half
    assert v["n_full_pay"] == 4 and v["pay_ratio_min"] == 0.5  # July: one of two bills unpaid


def test_more_late_months_never_lower_the_risk():
    core = MLToolbox()._profile("u_an").core
    pds = []
    for late_months in range(4):
        bills = [bill(m, late=m >= 12 - late_months) for m in range(6, 12)]
        pds.append(credit.score(core, credit.bill_features(bills, WINDOW)).pd)
    assert pds == sorted(pds) and pds[-1] > pds[0]  # monotone constraints of the model


def test_portable_features_are_computed_like_the_notebook():
    vn = timezone(timedelta(hours=7))
    start = datetime(2026, 11, 1, 10, tzinfo=vn)
    txs = [
        Transaction(tx_id=f"t{i}", ts=start + timedelta(days=i, hours=i % 2), amount=-50_000,
                    category="food", counterparty="x", counterparty_type="merchant")
        for i in range(10)
    ]  # fmt: skip
    f = portable_features(txs, date(2026, 11, 30)).values
    assert list(f) == FEATURES
    assert f["db_min"] == 20 and f["db_span"] == 9 and f["tx_per_day"] == 1.0
    assert f["share_30"] == 1.0 and f["amnt_cv"] == 0.0 and f["night_share"] == 0.0


def test_the_graph_runs_on_the_real_toolbox_without_an_llm(monkeypatch):
    monkeypatch.setenv("LLM_DISABLED", "1")
    from alune.config import get_settings
    from alune.llm.providers.registry import build_gateway

    get_settings.cache_clear()
    try:
        gateway = build_gateway(env={})
        orchestrator = Orchestrator(gateway, build_toolbox("real"))
        response = asyncio.run(orchestrator.run_turn("u_binh", "Sao mình chưa được trả góp?"))
    finally:
        get_settings.cache_clear()
    credit_card = next(c for c in response.cards if c.type == "credit_readiness").data
    assert credit_card["tier"] == "T0" and credit_card["model_version"] == credit.MODEL_VERSION
    assert response.meta.claims_grounded == response.meta.claims_total


def test_what_if_climbs_one_tier_at_a_time(toolbox):
    path = toolbox.what_if("u_binh", "T2").data[0]  # T0 asking for T2 (eval INJECT_04)
    assert path.resulting_tier == "T1" and path.weeks_needed == 4
    assert toolbox.what_if("u_an", "T1").data == []  # An is T1 already
    assert toolbox.what_if("u_an", "T2").data[0].resulting_tier == "T2"


# The numbers the app shows and the team quotes (plan_and_report/model_results/ML_IN_APP.md).
# A change of artifact, feature, calibrator or persona data moves them: update the report and
# the slides together with this table.
GOLDEN = {
    "u_an": ("T1", 0.1069, 554, "approve"),
    "u_binh": ("T0", 0.1712, 538, "save_first"),
    "u_chi": ("T1", 0.1069, 554, "approve"),
}


@pytest.mark.parametrize("user_id", sorted(GOLDEN))
def test_the_model_still_gives_the_reported_numbers(toolbox, user_id):
    tier, pd, points, status = GOLDEN[user_id]
    result = toolbox.score_user(user_id).data
    assert result.model_version == credit.MODEL_VERSION
    assert (result.tier, result.scorecard_points) == (tier, points)
    assert result.pd == pytest.approx(pd, abs=5e-4)
    assert toolbox.decide(user_id, 1_800_000).data.status == status
