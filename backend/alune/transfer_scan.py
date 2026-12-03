"""
A transfer from a photo or a pasted message (K2): read it, check it, propose it.

1. alune/transfer_read.py reads the bank, account, name, amount and note, each with a
   confidence.
2. Scam Guard reads the message (rules, then the model when the rules are not sure). A risky
   message is recorded, so its account numbers are level D for the rest of the session.
3. When the reading is complete and sure enough, the transfer is proposed through
   alune/actions.py with the message's risk: levels A-D, PIN, countdown, exactly as a
   transfer the user typed. It only waits; nothing moves until the user confirms.

Whatever is missing or uncertain is left for the user to check: then no action is made and
the web sends the corrected fields to POST /api/actions.
"""

import time

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from alune import actions, transfer_read, vietqr
from alune.chat import record_scam
from alune.errors import AluneError
from alune.llm.agents.base import LLM
from alune.llm.tools import Toolbox
from alune.scam import guard
from alune.schemas import (
    ActionRequest,
    PendingAction,
    ScamResult,
    TransferConfidence,
    TransferScanRequest,
    TransferScanResponse,
)
from alune.sessions import SessionContext
from alune.transfer_read import TransferReading
from alune.wallet import load_view

# Below this the web asks the user to check the field, and no transfer is proposed when the
# amount or the account is that uncertain
SURE = 0.6
SCAM_DEADLINE_S = 12.0
NO_SIGNS = ScamResult(
    check_id="sc_empty",
    risk="low",
    score=0.0,
    scam_type="none",
    advice_vi="Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận.",
)


async def scan(
    db: Session,
    ctx: SessionContext,
    body: TransferScanRequest,
    toolbox: Toolbox,
    llm: LLM,
) -> TransferScanResponse:
    if body.qr_text and body.qr_text.strip():
        source = "qr"
        reading = _read_qr(body.qr_text)
    elif body.image_base64 is not None:
        source = "image"
        reading = await transfer_read.read_image(body.image_base64, body.mime_type)
    else:
        source = "text"
        reading = await transfer_read.read_text(body.text or "")

    scam = await _scam(llm, reading)
    if scam.risk != "low":
        quoted = f"{reading.message_text} {reading.recipient_account or ''}"
        await run_in_threadpool(record_scam, db, ctx, scam, quoted)

    missing = []
    if reading.amount is None:
        missing.append("amount")
    if not (reading.recipient_account or reading.recipient_name):
        missing.append("recipient")
    unsure = unsure_fields(reading)
    action, issue = None, _issue(reading, missing, unsure)
    if issue is None:
        try:
            action = await run_in_threadpool(_propose, db, ctx, reading, toolbox, scam.risk)
        except AluneError as e:  # not enough money, ...: the draft is still useful
            issue = e.message_vi
        if issue is None and source == "qr":
            issue = await run_in_threadpool(_check_name, db, ctx, reading)
    if scam.risk == "high" and action is None:  # nothing to confirm, but the user must be told
        # Only the warning: "check the amount and press Transfer" would invite the user on
        issue = "Tin nhắn này có dấu hiệu lừa đảo rõ ràng, đừng chuyển tiền."
    return TransferScanResponse(
        source=source,
        reader=reading.reader,
        bank=reading.bank,
        recipient_account=reading.recipient_account,
        recipient_name=reading.recipient_name,
        amount=reading.amount,
        note=reading.note,
        confidence=TransferConfidence(**reading.confidence),
        missing=missing,  # type: ignore[arg-type]
        unsure=unsure,  # type: ignore[arg-type]
        scam=scam,
        action=action,
        issue_vi=issue,
    )


def _read_qr(qr_text: str) -> TransferReading:
    """A valid VietQR is exact: every field it carries is certain. It has no name."""
    qr = vietqr.parse(qr_text)  # VietQRError (422) when the CRC or the format is wrong
    reading = TransferReading(
        reader="qr",
        bank=qr.bank or f"BIN {qr.bank_bin}",
        recipient_account=qr.account,
        amount=qr.amount,
        note=qr.note,
        message_text=qr.note or "",
    )
    for name in ("bank", "recipient_account", "amount", "note"):
        if getattr(reading, name) is not None:
            reading.confidence[name] = 1.0
    return reading


def _check_name(db: Session, ctx: SessionContext, reading: TransferReading) -> str | None:
    """A QR has no recipient name: unless the account is a known contact, ask for a check."""
    known = load_view(db, ctx).known_recipients()
    if reading.recipient_account in known:
        return None
    return (
        "Mã QR không có tên người nhận. Hãy kiểm tra tên chủ tài khoản mà ngân hàng hiển thị "
        "đúng người bạn muốn chuyển rồi mới xác nhận."
    )


async def _scam(llm: LLM, reading: TransferReading) -> ScamResult:
    """Scam Guard on the message only: names alone gave false alarms (routers/assistant.py)."""
    text = " ".join(x for x in (reading.message_text, reading.note) if x).strip()
    if not text:
        return NO_SIGNS
    found = await run_in_threadpool(guard.scam_check, text)
    if found.data.risk == "high":
        return found.data
    return (await guard.review(llm, time.monotonic() + SCAM_DEADLINE_S, text, found)).data


def unsure_fields(reading: TransferReading) -> list[str]:
    """Fields the web asks the user to check: low confidence, or two answers in the message."""
    return [
        name
        for name, value in reading.confidence.items()
        if value < SURE and (getattr(reading, name) is not None or name in reading.conflicts)
    ]


def _issue(reading: TransferReading, missing: list[str], unsure: list[str]) -> str | None:
    if reading.conflicts:
        what = {"amount": "số tiền", "recipient_account": "số tài khoản"}
        return (
            f"Trong tin nhắn có nhiều {' và '.join(what[c] for c in reading.conflicts)} khác "
            "nhau. Bạn chọn đúng cái cần chuyển rồi bấm Chuyển nhé."
        )
    if missing:
        what = {"amount": "số tiền", "recipient": "người nhận"}
        return f"Chưa thấy {' và '.join(what[m] for m in missing)}. Bạn điền giúp mình nhé."
    key = "recipient_account" if reading.recipient_account else "recipient_name"
    doubtful = [f for f in ("amount", key) if f in unsure]
    if doubtful:
        what = {"amount": "số tiền", "recipient_account": "số tài khoản", "recipient_name": "tên"}
        return (
            f"AI chưa chắc {' và '.join(what[f] for f in doubtful)}. Bạn kiểm tra lại rồi bấm "
            "Chuyển nhé."
        )
    return None


def _propose(
    db: Session,
    ctx: SessionContext,
    reading: TransferReading,
    toolbox: Toolbox,
    risk: str,
) -> PendingAction:
    assert reading.amount is not None
    # The bank stays out of the name: a known contact is matched by name or account
    request = ActionRequest(
        type="transfer",
        amount=reading.amount,
        recipient_account=reading.recipient_account,
        recipient_name=reading.recipient_name,
        note=reading.note,
    )
    # "assistant": proposed from what AI read, so it waits for the user at every level
    return actions.propose(db, ctx, request, toolbox, origin="assistant", source_risk=risk)
