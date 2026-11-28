"""The demo personas (implementation_plan.md 3.9): the history gives exactly the numbers the
agent graph's demo toolbox uses, and the data is consistent and reproducible."""

import json
from collections import defaultdict
from datetime import date, timedelta

import pytest

from alune.ml.datagen.personas import MONTHS, SURVEY, WINDOW, build, build_all
from alune.ml.datagen.personas import SPECS as PERSONA_SPECS
from alune.ml.features.core import Bill, core_features
from scripts.build_personas import OUT, render

# (income months, lowest monthly income, late bills, negative months, impulse %, piggy
# deposits, balance): the values of alune/demo/toolbox.py on feat/kien/agent-graph
EXPECTED = {
    "u_an": (6, 3_200_000, 0, 0, 12, 10, 2_400_000),
    "u_binh": (4, 1_800_000, 1, 2, 38, 1, 900_000),
    "u_chi": (6, 1_500_000, 0, 0, 8, 4, 650_000),
}
NAMES = [
    "income_months_active",
    "income_min_6m",
    "late_bills_6m",
    "negative_cashflow_months",
    "impulse_spend_pct",
    "piggy_deposits_6m",
]

DATA = build_all()


def features(user_id: str) -> dict:
    data = DATA[user_id]
    bills = [Bill(b["bill_id"], b["due_date"], b["paid_date"], b["tx_id"]) for b in data.bills]
    return {f.name: f for f in core_features(data.transactions, bills, WINDOW)}


@pytest.mark.parametrize("user_id", list(EXPECTED))
def test_features_match_the_golden_personas(user_id: str) -> None:
    f = features(user_id)
    got = tuple(int(f[name].value) for name in NAMES) + (DATA[user_id].balance,)
    assert got == EXPECTED[user_id]


@pytest.mark.parametrize("user_id", list(EXPECTED))
def test_every_feature_points_to_real_transactions(user_id: str) -> None:
    ids = {t.tx_id for t in DATA[user_id].transactions}
    for f in features(user_id).values():
        assert set(f.tx_ids) <= ids, f.name
        if f.value:
            assert f.tx_ids, f"{f.name} has a value but no proof"
        assert f.evidence_id == f"ev_feat_{f.name}"


def test_late_bill_proof_is_the_late_payment() -> None:
    f = features("u_binh")["late_bills_6m"]
    (tx_id,) = f.tx_ids
    bill = next(b for b in DATA["u_binh"].bills if b["tx_id"] == tx_id)
    assert bill["paid_date"] > bill["due_date"]


def test_lowest_income_proof_adds_up() -> None:
    f = features("u_binh")["income_min_6m"]
    txs = {t.tx_id: t for t in DATA["u_binh"].transactions}
    assert sum(txs[i].amount for i in f.tx_ids) == f.value


@pytest.mark.parametrize("user_id", list(EXPECTED))
def test_wallet_never_goes_below_zero(user_id: str) -> None:
    data = DATA[user_id]
    balance = data.start_balance
    assert balance >= 0
    for t in data.transactions:
        balance += t.amount
        assert balance >= 0, t.tx_id


@pytest.mark.parametrize("user_id", list(EXPECTED))
def test_transactions_are_well_formed(user_id: str) -> None:
    txs = DATA[user_id].transactions
    first, last = date(*MONTHS[0], 1), date(2026, 11, 30)
    assert len({t.tx_id for t in txs}) == len(txs)
    assert [t.ts for t in txs] == sorted(t.ts for t in txs)
    for t in txs:
        assert first <= t.ts.date() <= last
        assert t.ts.utcoffset() == timedelta(hours=7)
        assert t.amount != 0 and t.amount % 1_000 == 0
        assert (t.amount > 0) == (t.category in {"income_parttime", "income_family", "p2p_in"})


@pytest.mark.parametrize("user_id", list(EXPECTED))
def test_bills_and_piggy_match_their_transactions(user_id: str) -> None:
    data = DATA[user_id]
    txs = {t.tx_id: t for t in data.transactions}
    for bill in data.bills:
        tx = txs[bill["tx_id"]]
        assert tx.amount == -bill["amount"] and tx.category == bill["category"]
        assert tx.ts.date().isoformat() == bill["paid_date"]
    deposits = [t for t in data.transactions if t.category == "piggy_in"]
    assert data.piggy["saved_amount"] == -sum(t.amount for t in deposits)
    assert data.piggy["saved_amount"] <= data.piggy["goal_amount"]


def test_story_matches_the_data() -> None:
    # Bình: the months with negative cash flow are the months without freelance income
    cash = defaultdict(int)
    freelance = set()
    for t in DATA["u_binh"].transactions:
        month = (t.ts.year, t.ts.month)
        if t.category not in {"piggy_in", "piggy_out"}:
            cash[month] += t.amount
        if t.category == "income_parttime":
            freelance.add(month)
    negative = {m for m in WINDOW if cash[m] < 0}
    assert negative == {m for m in WINDOW if m not in freelance}


def test_generation_is_reproducible() -> None:
    again = build(PERSONA_SPECS[0])
    assert again.transactions == DATA["u_an"].transactions


def test_personas_have_questions_and_stories() -> None:
    for data in DATA.values():
        p = data.persona
        assert p.persona_id == "p_" + p.user_id.removeprefix("u_")
        assert p.story_vi and len(p.suggested_questions) >= 2


def test_committed_json_is_up_to_date() -> None:
    assert OUT.exists(), "run: python scripts/build_personas.py"
    assert json.loads(OUT.read_text(encoding="utf-8")) == json.loads(render()), (
        "backend/data/personas.json is out of date: python scripts/build_personas.py"
    )


# ----- anchored to the public survey (alune/ml/datagen/personas.py SURVEY) ----- #


def monthly(user_id: str) -> dict:
    window = [t for t in DATA[user_id].transactions if (t.ts.year, t.ts.month) in WINDOW]
    spend = [t for t in window if t.amount < 0 and t.category not in {"piggy_in", "piggy_out"}]
    total = -sum(t.amount for t in spend) / len(WINDOW)
    return {
        "spend": total,
        "food_share": -sum(t.amount for t in spend if t.category == "food") / len(WINDOW) / total,
        "shopping": -sum(t.amount for t in spend if t.category == "shopping") / len(WINDOW),
        "parttime": [t.amount for t in window if t.category == "income_parttime"],
    }


def test_an_earns_the_typical_part_time_income() -> None:
    low, high = SURVEY["parttime_income_band"]
    assert all(low <= amount <= high for amount in monthly("u_an")["parttime"])


def test_shopping_sits_around_the_survey_average() -> None:
    average = SURVEY["online_shopping_avg"]
    assert monthly("u_an")["shopping"] < average
    assert monthly("u_chi")["shopping"] < average
    # Bình is the impulsive buyer: well above the average, but not absurdly
    assert average * 1.5 <= monthly("u_binh")["shopping"] <= average * 2.5


def test_food_is_the_largest_share_of_wallet_spending() -> None:
    # Survey: about half of all spending (rent included). Rent does not pass through the
    # wallet, so the food share of wallet spending is a little higher.
    assert 0.55 <= monthly("u_an")["food_share"] <= 0.70
    assert 0.55 <= monthly("u_chi")["food_share"] <= 0.70
    assert 0.30 <= monthly("u_binh")["food_share"] < monthly("u_an")["food_share"]


def test_wallet_spending_stays_below_total_spending() -> None:
    # The wallet holds part of a student's spending: never more than the survey's total
    for user_id in EXPECTED:
        assert monthly(user_id)["spend"] < SURVEY["monthly_spend_total"]
