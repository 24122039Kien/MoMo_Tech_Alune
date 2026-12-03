"""
A transfer from a photo or a pasted message (K2): AI fills the fields, the user confirms.
Nothing moves on its own; the transfer goes through Scam Guard and levels A-D like any other.
"""

# ruff: noqa: F811  (the imported `client` fixture)

import pytest

from alune import transfer_read, transfer_scan
from alune.llm.providers.types import ChatResult
from alune.schemas import ScamResult
from alune.transfer_read import ModelConfidence, ModelRead, read_rules
from tests.test_api_session_actions import PIN, balance, client, later, login  # noqa: F401
from tests.test_batch_transfer import known

IMAGE = "data:image/png;base64," + "A" * 40
FRIEND = "STK 1031234567 Vietcombank NGUYEN VAN A, ck giúp 500k tiền phòng"
SCAM = "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK 5556667778 để giải ngân ngay"


def scan(client, headers, **body):
    return client.post("/api/transfer/scan", headers=headers, json=body)


class FakeGateway:
    def __init__(self, read: ModelRead | None):
        self.read, self.calls = read, []

    async def chat(self, role, request):
        self.calls.append((role, request.messages))
        if self.read is None:
            return ChatResult(message=None, provider="template", model="")
        return ChatResult(
            message={"role": "assistant", "content": self.read.model_dump_json()},
            provider="fake",
            model="m",
            parsed=self.read,
        )


@pytest.fixture
def gateway(monkeypatch):
    def install(read: ModelRead | None) -> FakeGateway:
        fake = FakeGateway(read)
        monkeypatch.setattr(transfer_read, "get_gateway", lambda: fake)
        return fake

    return install


# ----- reading a message with rules ----- #


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (FRIEND, ("Vietcombank", "1031234567", "NGUYEN VAN A", 500_000, None)),
        (
            "Chủ TK: Trần Thị Bích\nSố TK: 1903 4567 8901 23\nNgân hàng: Techcombank\n"
            "Số tiền: 1.250.000đ\nNội dung: tien hoc nhom",
            ("Techcombank", "19034567890123", "Trần Thị Bích", 1_250_000, "tien hoc nhom"),
        ),
        (
            "Bạn ơi chuyển mình 200k vào tk mb 0987654321 nhé, LE MINH KHOA",
            ("MB Bank", "0987654321", "LE MINH KHOA", 200_000, None),
        ),
    ],
)
def test_rules_read_a_pasted_message(text, expected) -> None:
    r = read_rules(text)
    assert (r.bank, r.recipient_account, r.recipient_name, r.amount, r.note) == expected
    assert r.reader == "rules"


def test_a_bare_number_is_read_but_marked_for_checking() -> None:
    r = read_rules("chuyển 150000 cho anh nha")
    assert r.amount == 150_000 and r.confidence["amount"] < transfer_scan.SURE


def test_an_amount_is_not_taken_from_the_account_number() -> None:
    r = read_rules("STK 12345678 nhé")
    assert r.recipient_account == "12345678" and r.amount is None


# ----- through the API ----- #


def test_a_complete_message_becomes_a_transfer_waiting_for_the_user(client) -> None:
    headers = login(client)
    before = balance(client, headers)
    body = scan(client, headers, text=FRIEND).json()
    assert (body["source"], body["reader"]) == ("text", "rules")
    assert (body["amount"], body["recipient_account"]) == (500_000, "1031234567")
    assert body["confidence"]["recipient_account"] >= 0.9
    action = body["action"]
    assert action["status"] == "pending" and action["level"] in ("B", "C")
    assert action["requires_pin"] and action["amount"] == 500_000
    assert balance(client, headers) == before  # nothing moved


def test_a_scam_message_is_blocked(client) -> None:
    body = scan(client, login(client), text=SCAM).json()
    assert body["scam"]["risk"] == "high"
    assert body["action"]["level"] == "D" and body["action"]["status"] == "blocked"


def test_a_missing_recipient_proposes_nothing(client) -> None:
    body = scan(client, login(client), text="Chuyển giúp mình 300k tiền điện").json()
    assert body["action"] is None and body["missing"] == ["recipient"]
    assert "người nhận" in body["issue_vi"]


def test_an_uncertain_amount_proposes_nothing(client) -> None:
    body = scan(client, login(client), text="STK 1031234567 NGUYEN VAN A, chuyển 150000").json()
    assert body["action"] is None and "amount" in body["unsure"]
    assert "số tiền" in body["issue_vi"]


def test_more_than_the_balance_still_returns_the_draft(client) -> None:
    body = scan(client, login(client), text="STK 1031234567 NGUYEN VAN A, chuyển 900 triệu").json()
    assert body["action"] is None and body["amount"] == 900_000_000
    assert "Số dư" in body["issue_vi"]


@pytest.mark.parametrize(
    "body",
    [{}, {"text": "  "}, {"text": FRIEND, "image_base64": IMAGE}],
)
def test_exactly_one_source(client, body) -> None:
    assert scan(client, login(client), **body).status_code == 422


def test_the_message_risk_is_kept_when_confirming(client, monkeypatch) -> None:
    """A medium-risk message makes a known person level C, and still C at confirm."""
    headers = login(client)
    known(client, headers, monkeypatch, ("NGUYEN VAN A", "1031234567"))
    medium = ScamResult(
        check_id="sc_t", risk="medium", score=0.5, scam_type="other", advice_vi="Kiểm tra lại."
    )

    async def fake_scam(llm, reading):
        return medium

    monkeypatch.setattr(transfer_scan, "_scam", fake_scam)
    action = scan(client, headers, text=FRIEND).json()["action"]
    assert action["level"] == "C" and action["params"]["source_risk"] == "medium"
    later(monkeypatch, 31)
    url = f"/api/actions/{action['action_id']}/confirm"
    answer = client.post(url, headers=headers, json={"pin": PIN})  # enough for level B only
    assert answer.status_code == 422 and answer.json()["error"]["code"] == "reason_required"


# ----- a photo: only a model reads it ----- #


def test_a_photo_is_read_by_the_vision_role(client, gateway) -> None:
    fake = gateway(
        ModelRead(
            bank="vietcombank",
            account="1031 234 567",
            name="NGUYEN VAN A",
            amount=250_000,
            note="tien sach",
            confidence=ModelConfidence(bank=0.9, account=0.95, name=0.9, amount=0.9, note=0.8),
        )  # fmt: skip
    )
    body = scan(client, login(client), image_base64=IMAGE, mime_type="image/png").json()
    assert (body["source"], body["reader"]) == ("image", "model")
    assert (body["bank"], body["recipient_account"], body["amount"]) == (
        "Vietcombank", "1031234567", 250_000,
    )  # fmt: skip
    assert body["action"]["status"] == "pending"
    assert fake.calls[0][0] == "vision"


def test_an_unsure_account_in_a_photo_proposes_nothing(client, gateway) -> None:
    gateway(
        ModelRead(
            account="1031234567",
            name="NGUYEN VAN A",
            amount=250_000,
            confidence=ModelConfidence(account=0.4, name=0.9, amount=0.9),
        )  # fmt: skip
    )
    body = scan(client, login(client), image_base64=IMAGE, mime_type="image/png").json()
    assert body["action"] is None and body["unsure"] == ["recipient_account"]
    assert "số tài khoản" in body["issue_vi"]


@pytest.mark.parametrize("read", [None, ModelRead()])
def test_an_unreadable_photo_is_an_error_not_a_guess(client, gateway, read) -> None:
    gateway(read)
    answer = scan(client, login(client), image_base64=IMAGE, mime_type="image/png")
    assert answer.status_code == 422
    assert answer.json()["error"]["code"] == "transfer_unreadable"


def test_only_images_are_sent_to_the_model(client, gateway) -> None:
    fake = gateway(ModelRead())
    answer = scan(client, login(client), image_base64=IMAGE, mime_type="application/pdf")
    assert answer.status_code == 415 and not fake.calls


def test_the_model_never_sees_the_account_of_a_message(client, gateway) -> None:
    """The rules miss the amount, so the model is asked: with the account masked."""
    fake = gateway(ModelRead(amount=120_000, confidence=ModelConfidence(amount=0.8)))
    body = scan(client, login(client), text="STK 1031234567 NGUYEN VAN A, trả tiền cơm").json()
    sent = str(fake.calls[0][1])
    assert "1031234567" not in sent and "[BANK_ACC]" in sent
    assert body["amount"] == 120_000 and body["reader"] == "model"


# ----- a message that says two things: the user picks, nothing is proposed ----- #


def test_two_amounts_are_left_for_the_user() -> None:
    r = read_rules("ck 500k hoặc 5tr gì cũng được, STK 0944112233 Vietcombank")
    assert r.conflicts == ["amount"] and r.confidence["amount"] < transfer_scan.SURE


def test_the_same_amount_written_twice_is_not_a_conflict() -> None:
    r = read_rules("ck 500k (500.000đ) STK 0944112233 Vietcombank")
    assert r.amount == 500_000 and r.conflicts == []


def test_two_accounts_are_never_guessed() -> None:
    r = read_rules("Chuyển 300k vào 0912 111 222 hoặc 0912 333 444 nhé, NGUYEN VAN BINH")
    assert r.recipient_account is None and r.conflicts == ["recipient_account"]


def test_an_amount_with_thousand_separators_is_not_an_account() -> None:
    r = read_rules("ck 1.200.000 cho PHAN VAN KHOI stk 0588990011 tpbank")
    assert (r.amount, r.recipient_account, r.conflicts) == (1_200_000, "0588990011", [])


def test_a_label_without_a_name_does_not_hide_the_name_label() -> None:
    r = read_rules("MB BANK\nTK nguoi nhan: 0355667788\nTEN: VU THI NGA\nSo tien: 250,000 VND")
    assert r.recipient_name == "VU THI NGA"


def test_a_name_in_capitals_of_each_word_after_cho() -> None:
    r = read_rules("chuyển 500k cho Nguyễn Văn Hùng, STK 0123 456 789")
    assert r.recipient_name == "Nguyễn Văn Hùng" and r.recipient_account == "0123456789"


def test_a_one_letter_last_word_is_kept_in_the_name() -> None:
    r = read_rules("chuyển 500k cho Lê Văn B, STK 0123 456 789")
    assert r.recipient_name == "Lê Văn B"
    # a lone capital right after "cho" is not a name
    assert read_rules("chuyển 500k cho A STK 0123456789").recipient_name is None


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ("ck 500k hoặc 5tr gì cũng được, STK 0944112233 Vietcombank", "amount"),
        ("Chuyển 300k vào 0912 111 222 hoặc 0912 333 444, NGUYEN VAN BINH", "recipient_account"),
    ],
)
def test_a_conflicting_message_proposes_nothing(client, text, field) -> None:
    headers = login(client)
    before = balance(client, headers)
    body = scan(client, headers, text=text).json()
    assert body["action"] is None and field in body["unsure"]
    assert "nhiều" in body["issue_vi"]
    assert balance(client, headers) == before


def test_an_account_at_the_end_of_a_sentence_is_still_read() -> None:
    r = read_rules("Chuyển 200k vào 0912345678, nhé.")
    assert r.recipient_account == "0912345678" and r.amount == 200_000


def test_a_note_without_a_colon_is_read() -> None:
    r = read_rules("chuyển 250k cho Nguyễn Văn An stk 0987654320 vietcombank nội dung tien sach")
    assert r.note == "tien sach" and r.amount == 250_000


def test_a_scam_without_a_sure_amount_is_still_called_a_scam(client) -> None:
    """A bare 500000 is not sure, so nothing is proposed: the user must still be told."""
    text = "phí hồ sơ giải ngân vay duyệt trong 5 phút, chuyển 500000 vào 9988776655"
    body = scan(client, login(client), text=text).json()
    assert body["action"] is None and body["scam"]["risk"] == "high"
    assert body["issue_vi"].startswith("Tin nhắn này có dấu hiệu lừa đảo")
