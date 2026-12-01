"""The one clock of the backend (Asia/Ho_Chi_Minh), replaceable in tests."""

from datetime import UTC, date, datetime, timedelta, timezone

# Vietnam has no daylight saving time: a fixed offset needs no tzdata package
VN = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")


def now() -> datetime:
    """The real time. Sessions, PIN locks, countdowns and quotas always use it."""
    return datetime.now(VN)


def today() -> date:
    """The wallet's today: DEMO_TODAY when set (the demo data ends then), else the real date.

    Every money question ("this month", bills due, safe to spend) and every new wallet
    transaction uses it, so a judge trying the demo after 30/11 still sees a full month.
    """
    from alune.config import get_settings  # config is light, but keep clock import-free

    return get_settings().demo_today or now().date()


def wallet_now() -> datetime:
    """When a new wallet transaction happens: the wallet's today, at the real time of day.

    Equal to now() without DEMO_TODAY. With it, two records made either side of a real
    midnight keep the same day, so their order within that day may not be the real one.
    """
    real = now()
    day = today()
    return real if day == real.date() else datetime.combine(day, real.timetz())


def aware(value: datetime) -> datetime:
    """SQLite returns datetimes without a zone; they are stored in UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def to_vn(value: datetime | None) -> datetime | None:
    return None if value is None else aware(value).astimezone(VN)
