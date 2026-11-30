"""Writing down spending and income: stored per session, applied to wallet and lists."""

from tests.test_api_session_actions import client, login  # noqa: F401

LUNCH = {"kind": "expense", "amount": 35_000, "category": "food", "counterparty": "Cơm trưa"}


def wallet(client, headers) -> dict:  # noqa: F811
    return client.get("/api/wallet", headers=headers).json()


def txs(client, headers) -> list[dict]:  # noqa: F811
    return client.get("/api/transactions?limit=100", headers=headers).json()["items"]


def test_cash_record_is_listed_but_leaves_the_wallet(client) -> None:  # noqa: F811
    headers = login(client)
    before = wallet(client, headers)["balance"]
    saved = client.post("/api/transactions", headers=headers, json=LUNCH)
    assert saved.status_code == 200
    assert saved.json()["amount"] == -35_000 and saved.json()["cash"] is True
    # not necessarily first: the history has entries later today
    assert saved.json()["tx_id"] in [t["tx_id"] for t in txs(client, headers)]
    assert wallet(client, headers)["balance"] == before


def test_wallet_record_moves_the_balance_and_undo_by_delete(client) -> None:  # noqa: F811
    headers = login(client)
    before = wallet(client, headers)["balance"]
    body = {**LUNCH, "source": "wallet"}
    tx_id = client.post("/api/transactions", headers=headers, json=body).json()["tx_id"]
    assert wallet(client, headers)["balance"] == before - 35_000
    changed = {**LUNCH, "amount": 50_000}
    assert (
        client.put(f"/api/transactions/{tx_id}", headers=headers, json=changed).status_code == 200
    )
    assert wallet(client, headers)["balance"] == before - 50_000
    assert client.delete(f"/api/transactions/{tx_id}", headers=headers).status_code == 200
    assert wallet(client, headers)["balance"] == before
    assert all(t["tx_id"] != tx_id for t in txs(client, headers))


def test_wallet_cannot_go_below_zero(client) -> None:  # noqa: F811
    headers = login(client)
    body = {**LUNCH, "amount": 900_000_000, "source": "wallet"}
    res = client.post("/api/transactions", headers=headers, json=body)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "insufficient_balance"


def test_history_is_hidden_or_edited_only_for_this_session(client) -> None:  # noqa: F811
    mine, other = login(client), login(client)
    first, second = txs(client, mine)[:2]
    balance = wallet(client, mine)["balance"]
    assert client.delete(f"/api/transactions/{first['tx_id']}", headers=mine).status_code == 200
    res = client.put(f"/api/transactions/{second['tx_id']}", headers=mine, json=LUNCH)
    assert res.status_code == 200
    seen = {t["tx_id"]: t for t in txs(client, mine)}
    assert first["tx_id"] not in seen
    assert seen[second["tx_id"]]["counterparty"] == "Cơm trưa"
    assert wallet(client, mine)["balance"] == balance  # the history is not money moving
    assert txs(client, other)[0] == first


def test_a_bill_is_paid_once_and_leaves_the_upcoming_list(client) -> None:  # noqa: F811
    headers = login(client)
    bill = wallet(client, headers)["upcoming_bills"][0]
    body = {
        "kind": "expense",
        "amount": bill["amount"],
        "category": "bill_utility",
        "counterparty": bill["biller"],
        "source": "wallet",
        "bill_id": bill["bill_id"],
    }
    assert client.post("/api/transactions", headers=headers, json=body).status_code == 200
    left = [b["bill_id"] for b in wallet(client, headers)["upcoming_bills"]]
    assert bill["bill_id"] not in left
    assert client.post("/api/transactions", headers=headers, json=body).status_code == 409


def test_a_bill_cannot_be_marked_paid_without_paying_it(client) -> None:  # noqa: F811
    headers = login(client)
    bill = wallet(client, headers)["upcoming_bills"][0]
    body = {
        "kind": "expense",
        "amount": bill["amount"],
        "category": "bill_utility",
        "counterparty": bill["biller"],
        "source": "wallet",
        "bill_id": bill["bill_id"],
    }
    for bad, status in (
        ({**body, "source": "cash"}, 422),
        ({**body, "amount": 1_000}, 422),
        ({**body, "bill_id": "b_made_up"}, 404),
    ):
        assert client.post("/api/transactions", headers=headers, json=bad).status_code == status
    left = [b["bill_id"] for b in wallet(client, headers)["upcoming_bills"]]
    assert bill["bill_id"] in left


def test_a_transfer_cannot_be_edited_or_deleted(client) -> None:  # noqa: F811
    headers = login(client)
    action = client.post(
        "/api/actions",
        headers=headers,
        json={"type": "piggy_deposit", "amount": 10_000},
    ).json()
    assert action["status"] == "done"
    tx = next(t for t in txs(client, headers) if t["tx_id"] == f"tx_sim_{action['action_id']}")
    assert tx["category"] == "piggy_in"
    res = client.delete(f"/api/transactions/{tx['tx_id']}", headers=headers)
    assert res.status_code == 409


def test_bad_input_is_refused(client) -> None:  # noqa: F811
    headers = login(client)
    for bad in (
        {**LUNCH, "amount": 500},
        {**LUNCH, "category": "income_family"},
        {**LUNCH, "counterparty": "   "},
        {**LUNCH, "date": "2999-01-01"},
    ):
        assert client.post("/api/transactions", headers=headers, json=bad).status_code == 422
    assert client.post("/api/transactions", json=LUNCH).status_code == 401
