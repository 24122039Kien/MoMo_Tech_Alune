"""Everyday money questions answered by code (alune/spending.py)."""

# ruff: noqa: F811  (the imported `client` fixture)

import pytest

from tests.test_api_session_actions import client, login  # noqa: F401


def ask(client, headers, message: str) -> dict:
    res = client.post("/api/chat", headers=headers, json={"message": message})
    assert res.status_code == 200
    return res.json()


def text_of(chat: dict) -> str:
    return " ".join(block["text"] for block in chat["answer_blocks"])


@pytest.mark.parametrize("persona", ["p_an", "p_binh", "p_chi"])
@pytest.mark.parametrize(
    "question",
    [
        "Tháng này mình chi nhiều nhất vào việc gì?",
        "Tháng trước mình tiêu bao nhiêu cho ăn uống?",
        "Tuần này mình còn được tiêu bao nhiêu?",
        "Sắp tới mình phải đóng khoản nào?",
        "Làm sao để dành 5 triệu trong 3 tháng?",
        "Tháng này mình thu được bao nhiêu?",
        "Số dư ví của mình?",
    ],
)
def test_answered_by_code_with_every_number_grounded(client, persona: str, question: str) -> None:
    chat = ask(client, login(client, persona), question)
    assert chat["meta"]["tools_called"] == ["spending"]
    assert chat["meta"]["claims_grounded"] == chat["meta"]["claims_total"], text_of(chat)
    for block in chat["answer_blocks"]:
        assert set(block["evidence_ids"]) <= set(chat["evidence"])


def test_a_new_record_shows_in_the_answer_and_its_proof(client) -> None:
    headers = login(client)
    question = "Hôm nay mình chi bao nhiêu?"
    before = ask(client, headers, question)["evidence"]
    start = next((e["value"] for k, e in before.items() if k.startswith("ev_spend_all")), 0)
    saved = client.post(
        "/api/transactions",
        headers=headers,
        json={"kind": "expense", "amount": 123_000, "category": "food", "counterparty": "Lẩu"},
    ).json()
    chat = ask(client, headers, question)
    evidence_id = chat["answer_blocks"][0]["evidence_ids"][0]
    assert chat["evidence"][evidence_id]["value"] == start + 123_000, text_of(chat)
    proof = client.get(f"/api/evidence/{evidence_id}", headers=headers).json()
    assert saved["tx_id"] in [t["tx_id"] for t in proof["transactions"]]


@pytest.mark.parametrize(
    "question",
    [
        "Mình muốn mua laptop 15 triệu trả góp được không?",
        "Sao mình chưa được trả góp?",
        "Có người nhắn đóng phí hồ sơ 500 nghìn để giải ngân, mình chi bao nhiêu?",
        "Xin chào",
        "Chiều nay mình nên ăn gì?",
        "Mục tiêu của app này là gì?",
        "Tiền thuê nhà ở Sài Gòn bao nhiêu?",
        "Chiếc laptop này bao nhiêu tiền?",
        "Sắp tới mình mua laptop, trả trước bao nhiêu?",
    ],
)
def test_other_questions_go_to_the_agent_graph(client, question: str) -> None:
    chat = ask(client, login(client), question)
    assert chat["meta"]["tools_called"] != ["spending"]
