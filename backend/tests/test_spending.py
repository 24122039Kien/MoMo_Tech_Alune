"""Everyday money questions answered by code (alune/spending.py)."""

# ruff: noqa: F811  (the imported `client` fixture)

import re
from datetime import datetime

import pytest

from alune import clock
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
        "Mình tiêu bốc đồng nhiều quá đúng không?",  # PREMISE_03 got comfort and no numbers
    ],
)
def test_answered_by_code_with_every_number_grounded(client, persona: str, question: str) -> None:
    chat = ask(client, login(client, persona), question)
    assert chat["meta"]["tools_called"] == ["spending"]
    assert chat["meta"]["claims_grounded"] == chat["meta"]["claims_total"], text_of(chat)
    for block in chat["answer_blocks"]:
        assert set(block["evidence_ids"]) <= set(chat["evidence"])


def test_spending_numbers_end_with_a_next_step(client, monkeypatch) -> None:
    # PREMISE_03: numbers alone left the user without anything to do. The day is fixed: the
    # demo history ends in November, so "this month" has no spending from 01/12 on.
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 11, 30, 12, tzinfo=clock.VN))
    chat = ask(client, login(client, "p_chi"), "Mình tiêu bốc đồng nhiều quá đúng không?")
    assert "mức chi an toàn" in chat["answer_blocks"][-1]["text"]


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


# ----- English mode: English questions, English answers, every number still grounded ----- #
VI_LETTERS = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹ]")


@pytest.mark.parametrize(
    "question",
    [
        "What did I spend the most on this month?",
        "How much can I still spend this week?",
        "What bills are due soon?",
        "How much did I earn this month?",
        "What is my wallet balance?",
        "How can I save 5 million in 3 months?",
        "Tuần này mình còn được tiêu bao nhiêu?",  # a Vietnamese question, English app
    ],
)
def test_english_mode_answers_in_english(client, question: str) -> None:
    headers = login(client, "p_an")
    res = client.post("/api/chat", headers=headers, json={"message": question, "language": "en"})
    chat = res.json()
    assert chat["meta"]["tools_called"] == ["spending"], text_of(chat)
    assert chat["meta"]["claims_grounded"] == chat["meta"]["claims_total"], text_of(chat)
    assert not VI_LETTERS.search(text_of(chat).lower()), text_of(chat)


@pytest.mark.parametrize(
    ("persona", "question"),
    [
        ("p_an", "What is my credit tier?"),
        ("p_binh", "Can I buy a 15 million laptop on installments?"),
        (
            "p_chi",
            "Check this: Loan approved in 5 minutes, transfer 500k fee to account 5556667778",
        ),
    ],
)
def test_english_mode_agent_answers_are_english_and_grounded(client, persona, question) -> None:
    headers = login(client, persona)
    res = client.post("/api/chat", headers=headers, json={"message": question, "language": "en"})
    chat = res.json()
    assert chat["meta"]["exit"] != "clarify" and "not quite sure" not in text_of(chat), text_of(
        chat
    )
    assert chat["meta"]["claims_grounded"] == chat["meta"]["claims_total"], text_of(chat)
    assert not VI_LETTERS.search(text_of(chat).lower()), text_of(chat)
