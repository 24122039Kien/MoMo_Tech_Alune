"""
The demo PIN that confirms an action with money at levels B and C (policy.yaml `pin`).

It proves "the person who set this session's PIN", not who they are in real life: anyone
can pick a demo persona. The money is simulated too.

- Only a salted scrypt hash is stored, on the session row; the PIN is never logged.
- A 6-digit PIN has only a million values, so the hash does not stop someone who has the
  database from guessing it offline. What protects it here is the attempt limit: after
  `max_attempts` wrong PINs the session is locked for `lock_s` seconds.
- A wrong PIN is committed before the error goes out, so retrying does not reset it, and it
  is counted by the database itself, so parallel requests cannot share one attempt.
"""

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from alune import clock
from alune.errors import AluneError
from alune.models import SessionRow
from alune.policy import load_policy
from alune.schemas import PinStatus
from alune.sessions import SessionContext

_FORMAT = re.compile(r"^\d{6}$")
_EASY = {"123456", "654321", "123123", "112233", "121212"}
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}


def _hash(pin: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=salt, **_SCRYPT)


def _matches(pin: str, stored: str) -> bool:
    scheme, salt, digest = stored.split("$")
    return scheme == "scrypt" and hmac.compare_digest(_hash(pin, bytes.fromhex(salt)).hex(), digest)


def _row(db: Session, ctx: SessionContext) -> SessionRow:
    row = db.get(SessionRow, ctx.token_hash)
    assert row is not None  # current_session found it a moment ago
    return row


def _locked_until(row: SessionRow):  # type: ignore[no-untyped-def]
    if row.pin_locked_until is None:
        return None
    until = clock.aware(row.pin_locked_until)
    return until if until > clock.now() else None


def status(db: Session, ctx: SessionContext) -> PinStatus:
    row = _row(db, ctx)
    locked = _locked_until(row)
    left = 0 if locked else load_policy().pin.max_attempts - row.pin_failed
    return PinStatus(
        pin_set=row.pin_hash is not None,
        locked_until=clock.to_vn(locked),
        attempts_left=left,
    )


def _check_new(pin: str) -> None:
    if not _FORMAT.match(pin):
        raise AluneError("PIN gồm đúng 6 chữ số.", code="pin_format", status_code=422)
    if len(set(pin)) == 1 or pin in _EASY:
        raise AluneError(
            "PIN này dễ đoán quá, bạn chọn số khác nhé.", code="pin_too_easy", status_code=422
        )


def set_pin(db: Session, ctx: SessionContext, pin: str, current_pin: str | None) -> PinStatus:
    """The first PIN of a session, or a new one: changing it needs the current PIN."""
    row = _row(db, ctx)
    if row.pin_hash is not None:
        verify(db, ctx, current_pin)
        db.commit()  # the right PIN clears earlier mistakes even if the new one is refused
    _check_new(pin)
    salt = secrets.token_bytes(16)
    row.pin_hash = f"scrypt${salt.hex()}${_hash(pin, salt).hex()}"
    row.pin_failed, row.pin_locked_until = 0, None
    db.commit()
    return status(db, ctx)


def verify(db: Session, ctx: SessionContext, pin: str | None) -> None:
    """
    Raises unless `pin` is the session's PIN; counts and locks wrong attempts. A wrong PIN
    is committed here. A right one is left for the caller to commit: committing here would
    release the session lock in the middle of a confirm.
    """
    row = _row(db, ctx)
    policy = load_policy().pin
    if row.pin_hash is None:
        raise AluneError(
            "Bạn đặt PIN demo trước khi xác nhận nhé.", code="pin_not_set", status_code=428
        )
    if locked := _locked_until(row):
        minutes = max(1, round((locked - clock.now()).total_seconds() / 60))
        raise AluneError(
            f"Nhập sai PIN quá nhiều lần. Bạn thử lại sau khoảng {minutes} phút.",
            code="pin_locked",
            status_code=423,
        )
    if pin is not None and _matches(pin, row.pin_hash):
        if row.pin_failed or row.pin_locked_until is not None:
            row.pin_failed, row.pin_locked_until = 0, None
        return
    # One UPDATE ... SET pin_failed = pin_failed + 1: parallel wrong PINs each count. Read,
    # add 1, write would let a burst of requests that all read 0 guess many PINs at once.
    failed = db.execute(
        update(SessionRow)
        .where(SessionRow.token_hash == row.token_hash)
        .values(pin_failed=SessionRow.pin_failed + 1)
        .returning(SessionRow.pin_failed)
        .execution_options(synchronize_session=False)
    ).scalar_one()
    db.expire(row, ["pin_failed"])
    left = policy.max_attempts - failed
    if left <= 0:
        row.pin_failed = 0
        row.pin_locked_until = clock.now() + timedelta(seconds=policy.lock_s)
        db.commit()
        raise AluneError(
            "Nhập sai PIN quá nhiều lần, tạm khóa xác nhận.", code="pin_locked", status_code=423
        )
    db.commit()
    raise AluneError(f"PIN chưa đúng, còn {left} lần thử.", code="wrong_pin", status_code=422)
