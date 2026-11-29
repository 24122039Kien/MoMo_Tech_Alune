"""The one clock of the backend (Asia/Ho_Chi_Minh), replaceable in tests."""

from datetime import UTC, datetime, timedelta, timezone

# Vietnam has no daylight saving time: a fixed offset needs no tzdata package
VN = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")


def now() -> datetime:
    return datetime.now(VN)


def aware(value: datetime) -> datetime:
    """SQLite returns datetimes without a zone; they are stored in UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def to_vn(value: datetime | None) -> datetime | None:
    return None if value is None else aware(value).astimezone(VN)
