"""Spoken notes about money -> a draft record (alune/voice_records.py)."""

from datetime import date, timedelta

import pytest

from alune.voice_records import parse_record
from tests.test_api_session_actions import client, login  # noqa: F401

TODAY = date(2026, 11, 30)


@pytest.mark.parametrize(
    ("said", "kind", "amount", "category"),
    [
        ("ăn trưa 35 nghìn", "expense", 35_000, "food"),
        ("ghi giúp mình đổ xăng năm mươi nghìn", "expense", 50_000, "transport"),
        ("gửi xe 5 nghìn", "expense", 5_000, "transport"),
        ("trả tiền điện nước hai trăm nghìn", "expense", 200_000, "bill_utility"),
        ("nạp thẻ điện thoại 100k", "expense", 100_000, "bill_phone"),
        ("mua sách một trăm hai mươi nghìn", "expense", 120_000, "shopping"),
        ("xem phim hết 90 nghìn", "expense", 90_000, "entertainment"),
        ("mẹ gửi 2 triệu", "income", 2_000_000, "income_family"),
        ("bố vừa chuyển cho mình một triệu rưỡi", "income", 1_500_000, "income_family"),
        ("nhận lương làm thêm 850 nghìn", "income", 850_000, "income_parttime"),
        ("Khoa trả mình 50 nghìn", "income", 50_000, "p2p_in"),
    ],
)
def test_expense_and_income(said: str, kind: str, amount: int, category: str) -> None:
    draft = parse_record(said, TODAY)
    assert (draft.kind, draft.amount, draft.category) == (kind, amount, category)
    assert draft.missing == [] and draft.source == "cash"


def test_title_date_and_wallet() -> None:
    draft = parse_record("hôm qua mình ăn phở 45 nghìn từ ví", TODAY)
    assert draft.counterparty == "Ăn phở"
    assert draft.date == date(2026, 11, 29)
    assert draft.source == "wallet"
    assert parse_record("mẹ gửi 2 triệu", TODAY).counterparty == "Mẹ"


@pytest.mark.parametrize(
    "said",
    ["ăn trưa", "ăn trưa 35", "mua giày vài trăm nghìn", "ăn sáng 20 nghìn, ăn trưa 35 nghìn"],
)
def test_unclear_amounts_are_asked(said: str) -> None:
    draft = parse_record(said, TODAY)
    assert draft.amount is None and "amount" in draft.missing


def test_a_transfer_is_sent_to_the_transfer_screen() -> None:
    draft = parse_record("chuyển 100 nghìn cho Khoa", TODAY)
    assert draft.kind == "transfer" and draft.amount is None


def test_a_refusal_records_nothing() -> None:
    assert parse_record("đừng ghi khoản ăn 30 nghìn", TODAY).kind == "unknown"


@pytest.mark.parametrize(
    ("said", "total", "people", "mine", "each"),
    [
        ("chia 300 nghìn cho 4 người", 300_000, 4, 75_000, 75_000),
        ("chia tiền lẩu 500 nghìn cho ba người", 500_000, 3, 168_000, 166_000),
        ("chia một triệu hai cho 4 đứa", 1_200_000, 4, 300_000, 300_000),
        ("chia 90 nghìn cho Lan, Khoa và mình", 90_000, 3, 30_000, 30_000),
        ("chia 100 nghìn với Lan", 100_000, 2, 50_000, 50_000),
    ],
)
def test_split(said: str, total: int, people: int, mine: int, each: int) -> None:
    draft = parse_record(said, TODAY)
    assert (draft.kind, draft.total, draft.amount) == ("split", total, mine)
    assert len(draft.shares) == people
    assert {s.amount for s in draft.shares[1:]} == {each}
    assert sum(s.amount for s in draft.shares) == total


def test_ghi_nhan_is_not_income() -> None:
    draft = parse_record("ghi nhận ăn trưa 35 nghìn", TODAY)
    assert (draft.kind, draft.amount, draft.category) == ("expense", 35_000, "food")


def test_split_keeps_the_spoken_day() -> None:
    draft = parse_record("hôm qua chia tiền lẩu 500 nghìn cho ba người", TODAY)
    assert draft.kind == "split" and draft.date == TODAY - timedelta(days=1)


def test_split_names_and_title() -> None:
    draft = parse_record("chia 90 nghìn cho Lan và Khoa", TODAY)
    assert [s.name for s in draft.shares] == ["Bạn", "Lan", "Khoa"]
    assert parse_record("chia tiền lẩu 500 nghìn cho 5 người", TODAY).counterparty == "Lẩu"


@pytest.mark.parametrize(
    "said", ["chia 300 nghìn", "chia cho 4 người", "chia 300 nghìn cho 1 người"]
)
def test_split_needs_amount_and_people(said: str) -> None:
    draft = parse_record(said, TODAY)
    assert draft.missing and draft.amount is None


def test_api_draft_then_save(client) -> None:  # noqa: F811
    headers = login(client)
    draft = client.post(
        "/api/voice/record", headers=headers, json={"text": "ăn trưa 35 nghìn"}
    ).json()
    body = {k: draft[k] for k in ("kind", "amount", "category", "counterparty", "source")}
    assert client.post("/api/transactions", headers=headers, json=body).status_code == 200
    assert client.post("/api/voice/record", json={"text": "ăn"}).status_code == 401
