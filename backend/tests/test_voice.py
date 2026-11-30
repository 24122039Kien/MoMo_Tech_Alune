"""
Voice transfer (alune/voice.py): the sentence the browser heard becomes a draft for the
transfer form. It never moves money, and what it cannot read is listed in `missing`.
"""

import pytest

from alune.voice import Contact, demo_account, parse, spoken_vnd
from tests.test_api_session_actions import client, login  # noqa: F401

BOOK = [
    Contact("Minh", "0911111111"),
    Contact("Lan", "0922222222"),
    Contact("Trang Nguyễn", "0933333333"),
    Contact("Trang Lê", "0944444444"),
]


@pytest.mark.parametrize(
    ("said", "amount"),
    [
        ("chuyển cho Minh 150 nghìn tiền lẩu", 150_000),
        ("chuyển 150k cho Minh", 150_000),
        ("gửi Minh 150.000 đồng", 150_000),
        ("chuyển cho Minh 1 triệu rưỡi", 1_500_000),
        ("chuyển cho Minh 1 triệu 2", 1_200_000),
        ("chuyển cho Minh 1 triệu 200 nghìn", 1_200_000),
        ("chuyển cho Minh 1,5 triệu", 1_500_000),
        ("chuyển cho Minh hai trăm nghìn", 200_000),
    ],
)
def test_amounts_said_out_loud(said: str, amount: int) -> None:
    assert parse(said, BOOK).amount == amount


@pytest.mark.parametrize(
    ("said", "amount"),
    [
        # Read short before: only "một triệu" or "1 triệu" was taken
        ("chuyển cho Minh một triệu hai", 1_200_000),
        ("chuyển cho Minh một triệu năm trăm", 1_500_000),
        ("chuyển cho Minh 1 triệu 2 trăm", 1_200_000),
        ("chuyển cho Minh một triệu hai trăm nghìn", 1_200_000),
        ("chuyển cho Minh một triệu hai trăm năm mươi", 1_250_000),
        ("chuyển cho Minh một triệu tư nhé", 1_400_000),
        ("chuyển cho Minh 2 triệu 500", 2_500_000),
        ("chuyển cho Minh 1tr8", 1_800_000),
        # Asked again before, now understood
        ("chuyển cho Minh hai trăm năm mươi nghìn", 250_000),
        ("chuyển cho Minh năm mươi nghìn", 50_000),
        ("chuyển cho Minh hai mươi lăm nghìn", 25_000),
        ("chuyển cho Minh một trăm linh năm nghìn", 105_000),
        ("chuyển cho Minh nửa triệu", 500_000),
        ("chuyển cho Minh 150.000", 150_000),
        ("chuyển 100 nghìn cho Minh nội dung trả nợ 50 nghìn", 100_000),
    ],
)
def test_amounts_are_read_to_the_last_word(said: str, amount: int) -> None:
    assert parse(said, BOOK).amount == amount


@pytest.mark.parametrize(
    "said",
    [
        "chuyển cho Minh 150",
        "chuyển cho Minh 5 trăm",
        "chuyển cho Minh một triệu hai mươi",
        "chuyển cho Minh 1 triệu 25",
        "chuyển cho Minh một triệu hai người",
        "chuyển cho Minh 2 tỷ 500 nghìn",
        "chuyển cho Minh hai tỷ năm trăm nghìn",
        "chuyển cho Minh vài triệu",
        "chuyển cho Minh mấy trăm nghìn",
        "chuyen cho Minh mot trieu 200 nghin",
        "chuyển cho Minh 100 nghìn rưỡi triệu",
    ],
)
def test_an_amount_not_fully_understood_is_asked(said: str) -> None:
    draft = parse(said, BOOK)
    assert draft.amount is None
    assert "amount" in draft.missing


@pytest.mark.parametrize(
    "said",
    [
        "đừng chuyển cho Minh 100 nghìn",
        "thôi không chuyển cho Minh 100 nghìn nữa",
        "huỷ chuyển 100 nghìn cho Minh",
        "chuyển 100 nghìn cho Minh với 200 nghìn cho Lan",
        "chuyển cho Minh và Lan 100 nghìn",
    ],
)
def test_a_refusal_or_two_transfers_fill_nothing(said: str) -> None:
    draft = parse(said, BOOK)
    assert (draft.amount, draft.recipient_name, draft.recipient_account) == (None, None, None)
    assert draft.missing == ["amount", "recipient"]


def test_words_in_the_note_are_not_a_refusal() -> None:
    draft = parse("chuyển cho Minh 100 nghìn nội dung đừng quên mua sách", BOOK)
    assert draft.amount == 100_000
    assert draft.note == "đừng quên mua sách"


def test_a_name_that_is_also_a_number_word() -> None:
    draft = parse("chuyển cho Ba 100 nghìn", BOOK)
    assert (draft.recipient_name, draft.amount) == ("Ba", 100_000)


def test_known_contact_fills_the_account() -> None:
    draft = parse("Chuyển cho minh 150 nghìn tiền lẩu nhé", BOOK)
    assert draft.recipient_name == "Minh"
    assert draft.recipient_account == "0911111111"
    assert draft.known_contact
    assert draft.note == "tiền lẩu"
    assert draft.missing == []
    assert draft.readback_vi == "Chuyển 150.000đ cho Minh (0911111111), nội dung: tiền lẩu."
    assert "150 nghìn đồng" in draft.spoken_vi


def test_accents_lost_by_speech_to_text_still_match() -> None:
    draft = parse("chuyen cho lan 50 nghin", BOOK)
    assert draft.recipient_account == "0922222222"


def test_honorific_and_note_keyword() -> None:
    draft = parse("chuyển cho bạn Lan 80 nghìn nội dung trả tiền cơm", BOOK)
    assert draft.recipient_name == "Lan"
    assert draft.note == "trả tiền cơm"


def test_two_people_with_the_same_name_ask_which_one() -> None:
    draft = parse("chuyển cho Trang 100 nghìn", BOOK)
    assert draft.recipient_account is None
    assert {c.account for c in draft.candidates} == {"0933333333", "0944444444"}
    assert draft.missing == ["account"]


def test_unknown_person_needs_an_account() -> None:
    draft = parse("chuyển cho Tuấn 100 nghìn", BOOK)
    assert draft.recipient_name == "Tuấn"
    assert not draft.known_contact
    assert draft.missing == ["account"]
    assert "số tài khoản" in draft.spoken_vi


def test_account_said_out_loud() -> None:
    draft = parse("chuyển 200 nghìn cho Tuấn số tài khoản 0123 456 789", BOOK)
    assert draft.recipient_account == "0123456789"
    assert draft.amount == 200_000
    assert draft.missing == []


def test_missing_amount_is_asked_not_guessed() -> None:
    draft = parse("chuyển tiền cho Minh", BOOK)
    assert draft.amount is None
    assert draft.missing == ["amount"]
    assert draft.recipient_name == "Minh"


def test_spoken_amounts_and_demo_accounts() -> None:
    assert spoken_vnd(1_200_000) == "1 triệu 200 nghìn đồng"
    assert spoken_vnd(150_000) == "150 nghìn đồng"
    assert demo_account("Khoa") == demo_account("khoa")
    assert len(demo_account("Khoa")) == 10


def test_api_uses_the_persona_contacts(client) -> None:  # noqa: F811
    headers = login(client)
    book = client.get("/api/voice/contacts", headers=headers).json()
    khoa = next(c for c in book if c["name"] == "Khoa")
    draft = client.post(
        "/api/voice/parse", headers=headers, json={"text": "chuyển cho Khoa 120 nghìn tiền sách"}
    ).json()
    assert draft["recipient_account"] == khoa["account"]
    assert draft["amount"] == 120_000
    # The draft goes through the normal transfer. An has only received money from Khoa,
    # so the server still treats it as a first transfer (level C), with the PIN
    action = client.post(
        "/api/actions",
        headers=headers,
        json={
            "type": "transfer",
            "amount": draft["amount"],
            "recipient_name": draft["recipient_name"],
            "recipient_account": draft["recipient_account"],
            "note": draft["note"],
        },
    ).json()
    assert action["level"] == "C"
    assert "Lần đầu bạn chuyển cho người này." in action["reasons_vi"]
    assert action["requires_pin"]


def test_api_needs_a_session(client) -> None:  # noqa: F811
    assert client.post("/api/voice/parse", json={"text": "chuyển"}).status_code == 401
