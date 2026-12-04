"""
Several piggy banks: create one (action piggy_create, level A), save into a chosen one, and
the chat proposing a new piggy bank from "Tạo quỹ ... 5 triệu" without moving any money.
"""

from alune.piggy_goal import parse
from tests.test_api_session_actions import PIN, balance, client, login  # noqa: F401


def create(client, headers, name="Du lịch Đà Lạt", goal=5_000_000):  # noqa: F811
    body = {"type": "piggy_create", "amount": goal, "item": name}
    return client.post("/api/actions", headers=headers, json=body)


def piggies(client, headers):  # noqa: F811
    return client.get("/api/wallet", headers=headers).json()["piggybanks"]


def test_parse_reads_the_name_and_the_goal():
    assert parse("Tạo quỹ du lịch Đà Lạt 5 triệu") == parse("tạo quỹ Du lịch Đà Lạt 5tr")
    found = parse("tao quy mua laptop muc tieu 15tr nhe")
    assert (found.name, found.goal) == ("Mua laptop", 15_000_000)
    found = parse("Mở heo đất mới tên Học phí, mục tiêu 3.000.000đ")
    assert (found.name, found.goal) == ("Học phí", 3_000_000)
    assert parse("tạo quỹ").goal is None
    assert parse("Mình muốn mua laptop 15 triệu") is None
    assert parse("Nạp 100k vào heo đất") is None


def test_create_adds_an_empty_piggy_and_moves_no_money(client):  # noqa: F811
    headers = login(client)
    before = balance(client, headers)
    action = create(client, headers).json()
    assert action["level"] == "A" and action["status"] == "done"
    assert balance(client, headers) == before
    names = [p["goal_name"] for p in piggies(client, headers)]
    assert len(names) == 2 and names[1] == "Du lịch Đà Lạt"
    new = piggies(client, headers)[1]
    assert new["saved_amount"] == 0 and new["goal_amount"] == 5_000_000


def test_deposit_and_withdraw_go_to_the_chosen_piggy(client):  # noqa: F811
    headers = login(client)
    create(client, headers)
    first, new = piggies(client, headers)
    body = {"type": "piggy_deposit", "amount": 100_000, "piggy_id": new["piggy_id"]}
    assert client.post("/api/actions", headers=headers, json=body).json()["status"] == "done"
    after = {p["piggy_id"]: p["saved_amount"] for p in piggies(client, headers)}
    assert after[new["piggy_id"]] == 100_000
    assert after[first["piggy_id"]] == first["saved_amount"]
    # More than this piggy holds, even if the persona's one has more
    body = {"type": "piggy_withdraw", "amount": 200_000, "piggy_id": new["piggy_id"]}
    response = client.post("/api/actions", headers=headers, json=body)
    assert response.status_code == 422


def test_cannot_use_a_piggy_of_another_session(client):  # noqa: F811
    headers = login(client)
    create(client, headers)
    other_id = piggies(client, headers)[1]["piggy_id"]
    other = login(client, "p_binh")
    body = {"type": "piggy_deposit", "amount": 50_000, "piggy_id": other_id}
    assert client.post("/api/actions", headers=other, json=body).status_code == 403


def test_duplicate_name_and_missing_name_are_refused(client):  # noqa: F811
    headers = login(client)
    assert create(client, headers).status_code == 200
    assert create(client, headers, name="du lịch đà lạt").status_code == 409
    assert create(client, headers, name=" ").status_code == 422


def test_undo_create_only_while_empty(client):  # noqa: F811
    headers = login(client)
    action = create(client, headers).json()
    new_id = piggies(client, headers)[1]["piggy_id"]
    body = {"type": "piggy_deposit", "amount": 50_000, "piggy_id": new_id}
    client.post("/api/actions", headers=headers, json=body)
    undo = client.post(f"/api/actions/{action['action_id']}/undo", headers=headers)
    assert undo.status_code == 422
    action = create(client, headers, name="Quà sinh nhật", goal=500_000).json()
    undo = client.post(f"/api/actions/{action['action_id']}/undo", headers=headers)
    assert undo.status_code == 200
    assert [p["goal_name"] for p in piggies(client, headers)][-1] == "Du lịch Đà Lạt"


def test_chat_proposes_the_piggy_and_waits_for_the_user(client):  # noqa: F811
    headers = login(client)
    reply = client.post(
        "/api/chat", headers=headers, json={"message": "Tạo quỹ du lịch Đà Lạt 5 triệu"}
    ).json()
    action = reply["pending_action"]
    assert action["type"] == "piggy_create" and action["status"] == "pending"
    assert action["amount"] == 5_000_000
    assert "Du lịch Đà Lạt" in reply["answer_blocks"][0]["text"]
    assert len(piggies(client, headers)) == 1  # nothing until the user confirms
    done = client.post(
        f"/api/actions/{action['action_id']}/confirm", headers=headers, json={}
    ).json()
    assert done["action"]["status"] == "done"
    assert piggies(client, headers)[1]["goal_name"] == "Du lịch Đà Lạt"


def test_chat_asks_when_the_goal_is_missing(client):  # noqa: F811
    headers = login(client)
    reply = client.post("/api/chat", headers=headers, json={"message": "tạo quỹ"}).json()
    assert reply["pending_action"] is None and reply["meta"]["exit"] == "clarify"
