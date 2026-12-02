"""
VietQR / NAPAS 247 payload parser (EMVCo merchant-presented QR, TLV).

The browser decodes the image into a string; this reads the string. Pure code, no model: a
payload is trusted only when its CRC-16/CCITT-FALSE matches, and a malformed or foreign one
raises VietQRError instead of being guessed at. A VietQR holds the bank and the account, not
the recipient's name (the web asks the user to check the name the bank shows).
"""

from dataclasses import dataclass

from alune.errors import AluneError

GUID_NAPAS = "A000000727"
SERVICES = {"QRIBFTTA": "account", "QRIBFTTC": "card"}
VND = "704"

# NAPAS BIN -> display name (same names as transfer_read.BANKS)
BANKS_BY_BIN = {
    "970436": "Vietcombank",
    "970415": "VietinBank",
    "970418": "BIDV",
    "970405": "Agribank",
    "970422": "MB Bank",
    "970407": "Techcombank",
    "970416": "ACB",
    "970432": "VPBank",
    "970423": "TPBank",
    "970403": "Sacombank",
    "970437": "HDBank",
    "970441": "VIB",
    "970443": "SHB",
    "970448": "OCB",
    "970426": "MSB",
    "970440": "SeABank",
    "970431": "Eximbank",
    "970449": "LPBank",
}


class VietQRError(AluneError):
    status_code = 422
    code = "qr_invalid"


@dataclass(frozen=True)
class VietQR:
    bank_bin: str
    bank: str | None  # None: BIN not in the table; the BIN is still kept
    account: str
    service: str  # "account" (QRIBFTTA) or "card" (QRIBFTTC)
    amount: int | None = None
    note: str | None = None
    merchant_name: str | None = None
    city: str | None = None


def crc16(data: str) -> int:
    """CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no reflection."""
    crc = 0xFFFF
    for byte in data.encode("ascii", "replace"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _tlv(data: str) -> dict[str, str]:
    """`ID(2) LEN(2) VALUE` repeated; the whole string must be consumed."""
    out: dict[str, str] = {}
    i = 0
    while i < len(data):
        if i + 4 > len(data) or not data[i : i + 4].isdigit():
            raise VietQRError("Mã QR không đúng định dạng VietQR.")
        tag, length = data[i : i + 2], int(data[i + 2 : i + 4])
        value = data[i + 4 : i + 4 + length]
        if len(value) != length:
            raise VietQRError("Mã QR bị cắt hoặc hỏng, hãy quét lại.")
        out.setdefault(tag, value)
        i += 4 + length
    return out


def _bad(why: str) -> VietQRError:
    return VietQRError(f"Mã QR không dùng được: {why}.")


def parse(payload: str) -> VietQR:
    s = payload.strip()
    if len(s) < 30 or not s.isascii() or not s[:2].isdigit():
        raise VietQRError("Đây không phải mã VietQR.")
    if s[-8:-4] != "6304":
        raise VietQRError("Mã QR thiếu mã kiểm tra (CRC), hãy quét lại.")
    if f"{crc16(s[:-4]):04X}" != s[-4:].upper():
        raise VietQRError("Mã QR bị hỏng hoặc đã bị sửa (sai mã kiểm tra), hãy quét lại.")

    top = _tlv(s)
    if top.get("00") != "01":
        raise _bad("không đúng chuẩn EMVCo")
    if top.get("53") != VND:
        raise _bad("chỉ hỗ trợ tiền VND")

    if "38" not in top:
        raise _bad("không có thông tin tài khoản NAPAS")
    account_info = _tlv(top["38"])
    if account_info.get("00") != GUID_NAPAS:
        raise _bad("không phải mã chuyển khoản NAPAS")
    receiver = _tlv(account_info.get("01", ""))
    bank_bin, account = receiver.get("00", ""), receiver.get("01", "")
    if not (bank_bin.isdigit() and len(bank_bin) == 6):
        raise _bad("thiếu mã ngân hàng")
    if not account.isalnum():
        raise _bad("thiếu số tài khoản")
    service = SERVICES.get(account_info.get("02", ""))
    if service is None:
        raise _bad("không phải chuyển nhanh đến tài khoản hay thẻ")

    amount = None
    if "54" in top:
        try:
            value = float(top["54"])
        except ValueError:
            raise _bad("số tiền không hợp lệ") from None
        if value != int(value) or value <= 0:
            raise _bad("số tiền không hợp lệ")
        amount = int(value)

    extra = _tlv(top["62"]) if "62" in top else {}
    return VietQR(
        bank_bin=bank_bin,
        bank=BANKS_BY_BIN.get(bank_bin),
        account=account,
        service=service,
        amount=amount,
        note=(extra.get("08") or "").strip() or None,
        merchant_name=top.get("59") or None,
        city=top.get("60") or None,
    )
