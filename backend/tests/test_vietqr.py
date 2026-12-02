"""VietQR parsing and the QR path of POST /api/transfer/scan: nothing moves on its own."""

# ruff: noqa: F811  (the imported `client` fixture)

import pytest

from alune import vietqr
from tests.test_api_session_actions import balance, client, login  # noqa: F401


def tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def make_qr(
    bank_bin="970436",
    account="1031234567",
    amount: int | None = 500_000,
    note: str | None = "tien phong",
    currency="704",
    service="QRIBFTTA",
) -> str:
    receiver = tlv("00", bank_bin) + tlv("01", account)
    napas = tlv("00", "A000000727") + tlv("01", receiver) + tlv("02", service)
    body = tlv("00", "01") + tlv("01", "12") + tlv("38", napas) + tlv("53", currency)
    if amount is not None:
        body += tlv("54", str(amount))
    body += tlv("58", "VN")
    if note:
        body += tlv("62", tlv("08", note))
    body += "6304"
    return body + f"{vietqr.crc16(body):04X}"


def scan(client, headers, **body):
    return client.post("/api/transfer/scan", headers=headers, json=body)


def test_crc_known_vector() -> None:
    assert f"{vietqr.crc16('123456789'):04X}" == "29B1"  # CRC-16/CCITT-FALSE check value


def test_valid_qr_with_amount_and_note() -> None:
    qr = vietqr.parse(make_qr())
    assert (qr.bank, qr.bank_bin, qr.account) == ("Vietcombank", "970436", "1031234567")
    assert (qr.amount, qr.note, qr.service) == (500_000, "tien phong", "account")


def test_valid_qr_without_amount() -> None:
    qr = vietqr.parse(make_qr(amount=None, note=None))
    assert qr.amount is None and qr.note is None


def test_lowercase_crc_and_whitespace_are_accepted() -> None:
    assert vietqr.parse(f"  {make_qr()[:-4]}{make_qr()[-4:].lower()}\n").account == "1031234567"


def test_unknown_bin_keeps_the_bin() -> None:
    qr = vietqr.parse(make_qr(bank_bin="970999"))
    assert qr.bank is None and qr.bank_bin == "970999"


def test_bad_crc_is_refused() -> None:
    good = make_qr()
    bad = good[:-1] + ("0" if good[-1] != "0" else "1")
    with pytest.raises(vietqr.VietQRError):
        vietqr.parse(bad)


def test_a_tampered_amount_fails_the_crc() -> None:
    with pytest.raises(vietqr.VietQRError):
        vietqr.parse(make_qr().replace("540650", "540695", 1).replace("500000", "900000"))


def test_wrong_currency_is_refused() -> None:
    with pytest.raises(vietqr.VietQRError, match="VND"):
        vietqr.parse(make_qr(currency="840"))


@pytest.mark.parametrize("junk", ["", "hello", "000201", "0002" + "x" * 40, make_qr()[:-10]])
def test_malformed_is_refused(junk) -> None:
    with pytest.raises(vietqr.VietQRError):
        vietqr.parse(junk)


# ----- through the API ----- #


def test_qr_becomes_a_pending_transfer_and_asks_to_check_the_name(client) -> None:
    headers = login(client)
    before = balance(client, headers)
    body = scan(client, headers, qr_text=make_qr()).json()
    assert (body["source"], body["reader"], body["bank"]) == ("qr", "qr", "Vietcombank")
    assert (body["amount"], body["recipient_account"]) == (500_000, "1031234567")
    assert body["recipient_name"] is None and body["note"] == "tien phong"
    assert body["confidence"]["amount"] == 1.0 and body["confidence"]["recipient_account"] == 1.0
    assert "tên" in body["issue_vi"]
    action = body["action"]
    assert action["status"] == "pending" and action["requires_pin"]
    assert balance(client, headers) == before  # nothing moved


def test_qr_without_amount_proposes_nothing(client) -> None:
    headers = login(client)
    before = balance(client, headers)
    body = scan(client, headers, qr_text=make_qr(amount=None, note=None)).json()
    assert body["action"] is None and body["missing"] == ["amount"]
    assert body["recipient_account"] == "1031234567"
    assert balance(client, headers) == before


def test_bad_qr_is_a_clear_error(client) -> None:
    r = scan(client, login(client), qr_text=make_qr()[:-1] + "0")
    assert r.status_code == 422 and r.json()["error"]["code"] == "qr_invalid"


def test_scam_note_in_a_qr_is_blocked(client) -> None:
    note = "phi ho so vay online duyet 5 phut, chuyen khoan giai ngan ngay"
    body = scan(client, login(client), qr_text=make_qr(note=note)).json()
    assert body["scam"]["risk"] != "low"


def test_qr_and_text_together_are_refused(client) -> None:
    assert scan(client, login(client), qr_text=make_qr(), text="STK 1").status_code == 422
