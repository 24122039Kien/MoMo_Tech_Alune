"""
Money requests of one session that arrive at the same moment, and an undo that would take
back savings already withdrawn. Same fixtures as the action tests; CI also runs them on
Postgres, where row locks behave differently from SQLite's.
"""

import contextlib
import threading

import pytest

from alune import actions as service
from alune import records
from alune.db import get_sessionmaker
from alune.models import SessionRow
from alune.sessions import current_session, lock_session
from tests.test_api_session_actions import PIN, balance, client, later, login, transfer  # noqa: F401

# How long the first request is held in the middle of its work. Long enough for the other one
# to get through if nothing stops it, shorter than SQLite's 5 s wait for a lock.
HOLD_S = 1.0


def together(monkeypatch, calls: list, modules=(service,), after="load_view") -> list:
    """
    Runs the calls at the same moment. Each pauses after `<module>.<after>` (by default once
    it has read the wallet) until the others got that far too; when the server lets only one
    in at a time, it moves on after HOLD_S.
    """
    gate = threading.Barrier(len(calls))
    real = getattr(modules[0], after)

    def paused(*args):
        value = real(*args)
        with contextlib.suppress(threading.BrokenBarrierError):
            gate.wait(HOLD_S)
        return value

    for module in modules:
        monkeypatch.setattr(module, after, paused)
    answers: list = [None] * len(calls)

    def run(i: int) -> None:
        answers[i] = calls[i]()

    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(calls))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for module in modules:
        monkeypatch.setattr(module, after, real)
    return answers


def outcomes(answers: list) -> list[tuple[int, str]]:
    return sorted((a.status_code, a.json().get("error", {}).get("code", "")) for a in answers)


def post(client, headers, path: str, **body):  # noqa: F811
    return client.post(path, headers=headers, json=body)


def confirmer(client, headers, action: dict):  # noqa: F811
    body = {"reason_vi": "Trả tiền nhà", "confirm_code": action.get("confirm_code"), "pin": PIN}
    return lambda: post(client, headers, f"/api/actions/{action['action_id']}/confirm", **body)


def piggy(client, headers) -> int:  # noqa: F811
    return client.get("/api/wallet", headers=headers).json()["piggybanks"][0]["saved_amount"]


def test_two_transfers_confirmed_at_once_cannot_overspend(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    start = balance(client, headers)
    amount = start - 100_000  # either one fits, both together do not
    first = transfer(client, headers, amount, "Bạn A", "1111111111").json()
    second = transfer(client, headers, amount, "Bạn B", "2222222222").json()
    later(monkeypatch, 11)
    calls = [confirmer(client, headers, first), confirmer(client, headers, second)]
    answers = together(monkeypatch, calls)
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) == 100_000


def test_two_withdrawals_confirmed_at_once_cannot_empty_the_piggy_twice(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    saved = piggy(client, headers)
    body = {"type": "piggy_withdraw", "amount": saved}
    actions = [post(client, headers, "/api/actions", **body).json() for _ in range(2)]
    answers = together(monkeypatch, [confirmer(client, headers, a) for a in actions])
    assert outcomes(answers) == [(200, ""), (422, "insufficient_piggy")]
    assert piggy(client, headers) == 0


def test_two_instant_deposits_at_once_cannot_overspend(client, monkeypatch) -> None:  # noqa: F811
    """Level A runs inside the request that creates it, without a confirm."""
    headers = login(client)
    drain = transfer(client, headers, balance(client, headers) - 150_000, "Bạn A").json()
    later(monkeypatch, 11)
    assert confirmer(client, headers, drain)().status_code == 200
    deposit = lambda: post(client, headers, "/api/actions", type="piggy_deposit", amount=100_000)  # noqa: E731
    answers = together(monkeypatch, [deposit, deposit])
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) == 50_000


def test_one_action_confirmed_twice_at_once_pays_once(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    start = balance(client, headers)
    action = transfer(client, headers, 600_000).json()
    later(monkeypatch, 11)
    call = confirmer(client, headers, action)
    answers = together(monkeypatch, [call, call])
    assert outcomes(answers) == [(200, ""), (409, "already_used")]
    assert balance(client, headers) == start - 600_000


def test_cancel_during_a_confirm_cannot_hide_a_payment(client, monkeypatch) -> None:  # noqa: F811
    """Cancel has read "pending"; the confirm arrives before cancel writes."""
    headers = login(client)
    start = balance(client, headers)
    action = transfer(client, headers, 600_000).json()
    later(monkeypatch, 11)
    read, confirmed = threading.Event(), threading.Event()
    real = service._owned

    def owned(*args):
        row = real(*args)
        if not read.is_set():  # only the first request, the cancel, is held
            read.set()
            confirmed.wait(HOLD_S)
        return row

    monkeypatch.setattr(service, "_owned", owned)
    answers = {}
    path = f"/api/actions/{action['action_id']}/cancel"
    cancel = threading.Thread(target=lambda: answers.update(cancel=post(client, headers, path)))
    cancel.start()
    assert read.wait(5)
    answers["confirm"] = confirmer(client, headers, action)()
    confirmed.set()
    cancel.join()
    paid = start - balance(client, headers)
    won = [name for name, answer in answers.items() if answer.status_code == 200]
    assert len(won) == 1, answers
    assert paid == (600_000 if won == ["confirm"] else 0)


@pytest.mark.parametrize(("withdrawn_extra", "allowed"), [(0, True), (1, False)])
def test_undo_cannot_take_back_savings_already_withdrawn(
    client,  # noqa: F811
    withdrawn_extra: int,
    allowed: bool,
) -> None:
    headers = login(client)
    before = piggy(client, headers)
    deposit = post(client, headers, "/api/actions", type="piggy_deposit", amount=100_000).json()
    assert deposit["level"] == "A"
    # withdrawing what was there before leaves exactly the new deposit; one đồng more does not
    body = {"type": "piggy_withdraw", "amount": before + withdrawn_extra}
    withdraw = post(client, headers, "/api/actions", **body).json()
    assert confirmer(client, headers, withdraw)().status_code == 200
    undo = post(client, headers, f"/api/actions/{deposit['action_id']}/undo")
    assert undo.status_code == (200 if allowed else 422), undo.text
    assert piggy(client, headers) >= 0


def spend(client, headers, amount: int, **extra):  # noqa: F811
    """A wallet expense the user writes down (alune/records.py)."""
    body = {"kind": "expense", "amount": amount, "category": "food", "counterparty": "Quán"}
    return lambda: post(client, headers, "/api/transactions", source="wallet", **body | extra)


def test_two_wallet_records_at_once_cannot_overspend(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    call = spend(client, headers, balance(client, headers) - 100_000)
    answers = together(monkeypatch, [call, call], modules=(records,))
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) == 100_000


def test_a_record_and_a_confirm_at_once_cannot_overspend(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    amount = balance(client, headers) - 100_000
    action = transfer(client, headers, amount).json()
    later(monkeypatch, 11)
    calls = [confirmer(client, headers, action), spend(client, headers, amount)]
    answers = together(monkeypatch, calls, modules=(service, records))
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) == 100_000


def test_a_bill_paid_twice_at_once_is_paid_once(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    start = balance(client, headers)
    bill = client.get("/api/wallet", headers=headers).json()["upcoming_bills"][0]
    call = spend(client, headers, bill["amount"], bill_id=bill["bill_id"], category="bill_utility")
    answers = together(monkeypatch, [call, call], modules=(records,))
    assert outcomes(answers) == [(200, ""), (409, "already_used")]
    assert balance(client, headers) == start - bill["amount"]


def test_an_undo_and_a_withdrawal_at_once_cannot_both_take_the_deposit(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    before = piggy(client, headers)
    deposit = post(client, headers, "/api/actions", type="piggy_deposit", amount=100_000).json()
    body = {"type": "piggy_withdraw", "amount": before + 100_000}
    withdraw = post(client, headers, "/api/actions", **body).json()
    undo = lambda: post(client, headers, f"/api/actions/{deposit['action_id']}/undo")  # noqa: E731
    answers = together(monkeypatch, [confirmer(client, headers, withdraw), undo])
    assert outcomes(answers) == [(200, ""), (422, "insufficient_piggy")]
    assert piggy(client, headers) >= 0


def test_two_edits_at_once_cannot_overspend(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    ids = [spend(client, headers, 1_000)().json()["tx_id"] for _ in range(2)]
    bigger = balance(client, headers) - 100_000
    body = {"kind": "expense", "amount": bigger, "category": "food", "counterparty": "Quán"}
    calls = [
        lambda tx_id=tx_id: client.put(f"/api/transactions/{tx_id}", headers=headers, json=body)
        for tx_id in ids
    ]
    answers = together(monkeypatch, calls, modules=(records,))
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) >= 0


def test_deleting_an_income_while_spending_it_cannot_overspend(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    start = balance(client, headers)
    income = {"kind": "income", "amount": 1_000_000, "category": "income_family"}
    added = post(
        client, headers, "/api/transactions", source="wallet", counterparty="Mẹ", **income
    ).json()
    delete = lambda: client.delete(f"/api/transactions/{added['tx_id']}", headers=headers)  # noqa: E731
    calls = [delete, spend(client, headers, start + 500_000)]
    answers = together(monkeypatch, calls, modules=(records,))
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) >= 0


def test_the_pin_check_does_not_release_the_lock(client, monkeypatch) -> None:  # noqa: F811
    """A right PIN after a wrong one writes the counter: it must not commit mid-confirm."""
    headers = login(client)
    amount = balance(client, headers) - 100_000
    first = transfer(client, headers, amount, "Bạn A", "1111111111").json()
    second = transfer(client, headers, amount, "Bạn B", "2222222222").json()
    later(monkeypatch, 11)
    wrong = {"reason_vi": "Trả tiền", "confirm_code": first["confirm_code"], "pin": "999998"}
    path = f"/api/actions/{first['action_id']}/confirm"
    assert post(client, headers, path, **wrong).status_code == 422
    calls = [confirmer(client, headers, first), confirmer(client, headers, second)]
    answers = together(monkeypatch, calls, modules=(service.pin,), after="verify")
    assert outcomes(answers) == [(200, ""), (422, "insufficient_balance")]
    assert balance(client, headers) == 100_000


def test_what_was_read_before_the_lock_is_read_again(client) -> None:  # noqa: F811
    headers = login(client)
    with get_sessionmaker()() as waiting, get_sessionmaker()() as other:
        ctx = current_session(waiting, headers["Authorization"])
        stale = waiting.get(SessionRow, ctx.token_hash)
        assert stale.pin_failed == 0
        other.get(SessionRow, ctx.token_hash).pin_failed = 3
        other.commit()
        lock_session(waiting, ctx)
        assert stale.pin_failed == 3
        waiting.rollback()
