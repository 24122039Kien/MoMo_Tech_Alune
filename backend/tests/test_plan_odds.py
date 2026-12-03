"""
The chance that every month still has the instalment left, inside the purchase plan
(alune/credit_plan.py instalment_odds, alune/purchase_plan.py). An advice: it never changes
which option is recommended, only what the first-installment step tells the user.
"""

# ruff: noqa: F811  (the imported `client` fixture)

import pytest

from alune.demo.toolbox import DemoToolbox
from alune.purchase_plan import _odds_text
from alune.schemas import Evidence
from tests.test_api_session_actions import client, login  # noqa: F401
from tests.test_purchase_plan import HEADPHONES
from tests.test_spending import ask


def odds_evidence(probability: int, suggested: int | None) -> Evidence:
    return Evidence(
        evidence_id="ev_odds_1800000_3",
        kind="calculation",
        label_vi="x",
        value=probability,
        unit="%",
        detail={"months": 3, "suggested_months": suggested},
    )


def test_the_toolbox_gives_the_odds_for_each_number_of_instalments() -> None:
    out = DemoToolbox().instalment_odds("u_an", 1_800_000)
    assert [o.months for o in out.data] == [3, 6]
    assert [e.evidence_id for e in out.evidence] == ["ev_odds_1800000_3", "ev_odds_1800000_6"]
    assert all(0 <= o.probability <= 1 for o in out.data)


def test_no_history_means_no_advice_not_a_failure() -> None:
    out = DemoToolbox().instalment_odds("nobody", 1_800_000)
    assert out.data == [] and out.evidence == []


def test_a_sure_month_is_said_without_a_warning() -> None:
    vi, en = _odds_text(odds_evidence(90, None))
    assert "9 trên 10" in vi and "chắc hơn" not in vi and "9 in 10" in en


def test_a_doubtful_month_suggests_more_instalments() -> None:
    vi, en = _odds_text(odds_evidence(50, 6))
    assert "5 trên 10" in vi and "Chia 6 kỳ" in vi and "6 installments" in en


def test_without_odds_the_step_is_unchanged() -> None:
    assert _odds_text(None) == ("", "")


@pytest.mark.parametrize("persona", ["p_an", "p_binh", "p_chi"])
def test_the_chat_plan_carries_the_advice_when_it_recommends_instalments(client, persona) -> None:
    chat = ask(client, login(client, persona), HEADPHONES)
    plan = chat["plan"]
    if chat["recommendation"]["type"] != "installment":
        pytest.skip("this persona is not offered instalments for this price")
    first = plan["steps"][1]
    assert "trên 10 khả năng" in first["text_vi"]
    assert any(e.startswith("ev_odds_") for e in first["evidence_ids"])
    assert "ev_odds_1800000_3" in chat["evidence"] or any(
        e["evidence_id"].startswith("ev_odds_") for e in chat["evidence"]
    )


def test_it_never_claims_ten_in_ten() -> None:
    vi, en = _odds_text(odds_evidence(100, None))
    assert "hơn 9 trên 10" in vi and "10 trên 10" not in vi.replace("9 trên 10", "")
    assert "more than 9 in 10" in en
