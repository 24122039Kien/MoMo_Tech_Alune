"""
The rules that decide about money, at their exact limits: confirmation levels
(policy.yaml), the action endpoints, the credit gates, rounding and the verifier.
Each case here once could be broken without any test failing.
"""

from types import SimpleNamespace

import pytest

from alune import actions as service
from alune.db import get_sessionmaker
from alune.domain.money import ceil_to, floor_to
from alune.errors import AluneError
from alune.llm.verifier import verify
from alune.ml.features.core import Bill
from alune.ml.scoring import credit
from alune.ml.toolbox import MLToolbox
from alune.models import ActionRow
from alune.policy import PolicyContext, classify, load_policy
from alune.schemas import ActionRequest, Recommendation, ScamResult
from alune.sessions import current_session
from tests.test_api_session_actions import PIN, balance, client, later, login, transfer  # noqa: F401

# ----- confirmation levels ----- #

# A usual transfer of 1.000.000đ: "3 times the usual" is above the 2.000.000đ limit of
# level B, so each rule can be seen alone
CTX = PolicyContext(
    balance=50_000_000,
    own_piggy_id="p",
    known_recipients=frozenset({"lan", "1112223334"}),
    usual_transfer=1_000_000,
)


@pytest.mark.parametrize(
    ("amount", "name", "account", "level", "reasons"),
    [
        (2_000_000, "Lan", None, "B", 1),  # exactly the limit of a known recipient
        (2_000_001, "Lan", None, "C", 1),  # above it, and that is the only reason
        (3_000_000, "Lan", None, "C", 1),  # exactly 3 times the usual is not unusual
        (3_000_001, "Lan", None, "C", 2),
        (100_000, "Chị Lan", "1112223334", "B", 1),  # known by the account alone
        (100_000, "LAN ", None, "B", 1),  # known by the name, however it is typed
        (100_000, "Chị Lan", "9998887776", "C", 1),
    ],
)
def test_transfer_levels_at_their_limits(amount, name, account, level, reasons) -> None:
    request = ActionRequest(
        type="transfer", amount=amount, recipient_name=name, recipient_account=account
    )
    result = classify(request, CTX, load_policy())
    assert (result.level, len(result.reasons_vi)) == (level, reasons), result.reasons_vi


# ----- action endpoints ----- #


def confirm(client, headers, action: dict, pin: str = PIN):  # noqa: F811
    body = {"reason_vi": "Trả tiền nhà", "confirm_code": action["confirm_code"], "pin": pin}
    return client.post(f"/api/actions/{action['action_id']}/confirm", headers=headers, json=body)


def act(client, headers, action: dict, verb: str):  # noqa: F811
    return client.post(f"/api/actions/{action['action_id']}/{verb}", headers=headers)


def code(response) -> str:
    return response.json()["error"]["code"]


def deposit(client, headers, amount: int = 50_000) -> dict:  # noqa: F811
    body = {"type": "piggy_deposit", "amount": amount}
    return client.post("/api/actions", headers=headers, json=body).json()


def test_the_whole_balance_can_be_sent(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    action = transfer(client, headers, balance(client, headers)).json()
    later(monkeypatch, 11)
    assert confirm(client, headers, action).status_code == 200
    assert balance(client, headers) == 0


def test_the_whole_piggy_bank_can_be_withdrawn(client) -> None:  # noqa: F811
    headers = login(client)
    saved = client.get("/api/wallet", headers=headers).json()["piggybanks"][0]["saved_amount"]
    body = {"type": "piggy_withdraw", "amount": saved}
    action = client.post("/api/actions", headers=headers, json=body).json()
    assert confirm(client, headers, action).status_code == 200


def test_a_transfer_needs_a_recipient(client) -> None:  # noqa: F811
    headers = login(client)
    response = client.post(
        "/api/actions", headers=headers, json={"type": "transfer", "amount": 10_000}
    )
    assert response.status_code == 422 and code(response) == "missing_recipient"


def test_the_balance_is_checked_again_on_confirm(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    amount = balance(client, headers) - 100_000
    first = transfer(client, headers, amount, "Bạn A", "1111111111").json()
    second = transfer(client, headers, amount, "Bạn B", "2222222222").json()
    later(monkeypatch, 11)
    assert confirm(client, headers, first).status_code == 200
    refused = confirm(client, headers, second)
    assert refused.status_code == 422 and code(refused) == "insufficient_balance"
    assert balance(client, headers) == 100_000


def test_a_cancelled_action_is_refused_before_the_pin_is_looked_at(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    action = transfer(client, headers, 600_000).json()
    assert act(client, headers, action, "cancel").status_code == 200
    later(monkeypatch, 11)
    assert code(confirm(client, headers, action, pin="999998")) == "already_used"
    assert client.get("/api/session/pin", headers=headers).json()["attempts_left"] == 5


def test_a_done_action_cannot_be_cancelled(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    action = transfer(client, headers, 600_000).json()
    later(monkeypatch, 11)
    assert confirm(client, headers, action).status_code == 200
    assert code(act(client, headers, action, "cancel")) == "already_used"


def test_only_a_level_a_action_that_is_done_can_be_undone_once(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    instant = deposit(client, headers)
    assert act(client, headers, instant, "undo").status_code == 200
    assert code(act(client, headers, instant, "undo")) == "not_undoable"
    confirmed = transfer(client, headers, 600_000).json()
    later(monkeypatch, 11)
    assert confirm(client, headers, confirmed).status_code == 200
    assert code(act(client, headers, confirmed, "undo")) == "not_undoable"


def test_what_the_assistant_proposes_never_runs_by_itself(client) -> None:  # noqa: F811
    """A level A deposit runs at once only when the user starts it."""
    headers = login(client)
    before = balance(client, headers)
    request = ActionRequest(type="piggy_deposit", amount=50_000)
    with get_sessionmaker()() as database:
        ctx = current_session(database, headers["Authorization"])
        proposed = service.propose(database, ctx, request, MLToolbox(), origin="assistant")
    assert (proposed.level, proposed.status, proposed.undo_until) == ("A", "pending", None)
    assert balance(client, headers) == before


def test_an_action_is_marked_done_only_once(client) -> None:  # noqa: F811
    """The guard under the session lock: the status changes by a conditional UPDATE."""
    headers = login(client)
    pending = transfer(client, headers, 600_000).json()
    with get_sessionmaker()() as database:
        row = database.get(ActionRow, pending["action_id"])
        service._mark_done(database, row, row.created_at, None)
        database.commit()
        with pytest.raises(AluneError) as refused:
            service._mark_done(database, row, row.created_at, None)
    assert refused.value.code == "already_used"


def test_a_risk_that_grew_asks_for_the_stronger_confirmation(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    first = transfer(client, headers, 300_000, "Lan", "1112223334").json()
    later(monkeypatch, 11)
    assert confirm(client, headers, first).status_code == 200
    action = transfer(client, headers, 200_000, "Lan", "1112223334").json()
    assert action["level"] == "B"
    # The limit of a known recipient drops under the amount before the user confirms
    strict = load_policy().model_copy(deep=True)
    strict.level_b.known_recipient_max = 100_000
    monkeypatch.setattr(service, "load_policy", lambda: strict)
    asked = confirm(client, headers, action | {"confirm_code": None})
    assert asked.status_code == 409 and code(asked) == "needs_strong_confirm"
    wallet_before = balance(client, headers)
    later(monkeypatch, 11)
    # the new code is on the action the server now holds
    with get_sessionmaker()() as database:
        new_code = database.get(ActionRow, action["action_id"]).confirm_code
    assert confirm(client, headers, action | {"confirm_code": new_code}).status_code == 200
    assert balance(client, headers) == wallet_before - 200_000


@pytest.mark.parametrize(
    ("status", "affordable", "accepted"),
    [("approve", True, True), ("approve", False, False), ("save_first", True, False)],
)
def test_only_an_affordable_installment_of_an_approved_purchase(
    status, affordable, accepted
) -> None:
    option = SimpleNamespace(option_id="inst_3", type="installment", affordable=affordable)
    toolbox = SimpleNamespace(
        decide=lambda *_: SimpleNamespace(data=SimpleNamespace(status=status)),
        plan_purchase=lambda *_: SimpleNamespace(data=[option]),
    )
    request = ActionRequest(type="installment", amount=1_800_000, option_id="inst_3")
    found, problem = service._installment_option(toolbox, SimpleNamespace(user_id="u_an"), request)
    assert (found is option, problem is None) == (accepted, accepted)


# ----- credit gates ----- #

MONTHS = [(2026, month) for month in range(6, 12)]


def bills(late_months: int = 0) -> list[Bill]:
    """One bill a month, paid; the most recent `late_months` of them after the due date."""
    return [
        Bill(
            f"b{m}", f"2026-{m:02d}-10", f"2026-{m:02d}-{12 if m > 11 - late_months else 10}", None
        )
        for _, m in MONTHS
    ]


def scored(late_months: int = 0, **core_values: int) -> credit.Score:
    """A wallet that passes every gate, with some of its behaviour changed."""
    values = {"income_months_active": 6, "negative_cashflow_months": 0, "late_bills_6m": 0}
    values |= core_values
    core = [
        f.model_copy(update={"value": float(values[f.name])}) if f.name in values else f
        for f in MLToolbox()._profile("u_an").core
    ]
    return credit.score(core, credit.bill_features(bills(late_months), MONTHS))


@pytest.mark.parametrize(
    ("values", "tier"),
    [
        ({}, "T1"),
        ({"income_months_active": 5}, "T1"),
        ({"income_months_active": 4}, "T0"),
        ({"negative_cashflow_months": 1}, "T1"),
        ({"negative_cashflow_months": 2}, "T0"),
        ({"late_bills_6m": 1}, "T1"),
        ({"late_bills_6m": 2}, "T0"),
    ],
)
def test_each_gate_alone_decides_the_tier_at_its_limit(values, tier) -> None:
    assert scored(**values).tier == tier


def test_a_high_probability_of_late_payment_stays_t0_even_with_every_gate_passed() -> None:
    result = scored(late_months=6)
    assert all(g.ok for g in result.gates) and result.pd > credit.PD_MAX_T1
    assert result.tier == "T0"


def test_scorecard_bins_include_their_lower_edge_and_keep_a_bin_for_missing() -> None:
    card = {"features": {"x": {"edges": [None, 0.5, None], "points": [1, 2, 100]}}}
    points = [credit._points(card, {"x": x}) for x in (0.4, 0.5, 0.6, float("nan"))]
    assert points == [1, 2, 2, 100]


def test_inputs_the_model_never_saw_are_reported() -> None:
    core = MLToolbox()._profile("u_an").core
    features = credit.bill_features(bills(), MONTHS)
    assert credit.score(core, features).out_of_range == []
    odd = [
        f.model_copy(update={"value": 99.0}) if f.name == "n_late_months" else f for f in features
    ]
    assert credit.score(core, odd).out_of_range == ["n_late_months"]


# ----- rounding and the verifier ----- #


def test_payments_round_up_and_limits_round_down() -> None:
    assert [ceil_to(x) for x in (1_000, 1_000.1, 1_999)] == [1_000, 2_000, 2_000]
    assert [floor_to(x) for x in (1_000, 1_999.9)] == [1_000, 1_000]


@pytest.mark.parametrize(("kind", "ok"), [("block_transfer", True), ("info", False)])
def test_a_high_scam_risk_allows_only_blocking(kind: str, ok: bool) -> None:
    scam = ScamResult(
        check_id="c", risk="high", score=0.9, scam_type="advance_fee_loan", advice_vi="Đừng chuyển."
    )
    recommendation = Recommendation(type=kind, title_vi="x")
    assert verify([], {}, recommendation=recommendation, scam=scam).ok is ok
