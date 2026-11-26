"""
What went wrong in a call to an AI provider, and how long to wait before trying again.

Running out of quota, an overloaded model and a dropped connection need different
reactions: waiting helps with the last two but not with a spent quota. Treating every
429 the same way makes a key that is out of daily quota get retried every minute.
"""

import random
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import httpx

# The provider's own trouble: worth another try. 504 is a gateway timeout, 529 is what
# some providers answer when overloaded.
_OVERLOADED_CODES = (500, 502, 503, 504, 529)


class FailureKind(StrEnum):
    QUOTA = "quota"  # daily quota or prepaid credit spent: waiting does not help today
    RATE_LIMIT = "rate_limit"  # too many requests per minute: wait a little
    OVERLOADED = "overloaded"
    NETWORK = "network"
    TIMEOUT = "timeout"
    AUTH = "auth"  # wrong or revoked key: never use this key again until a reload


@dataclass(frozen=True)
class Failure:
    kind: FailureKind
    code: int | None = None
    # Seconds the provider asked to wait, when it said so
    retry_after: float | None = None


def classify(error: Exception) -> Failure | None:
    """The failure behind an exception, or None when neither waiting nor another key helps."""
    if isinstance(error, httpx.TimeoutException):  # a kind of network error: check it first
        return Failure(FailureKind.TIMEOUT)

    if isinstance(error, httpx.RequestError):
        return Failure(FailureKind.NETWORK)

    code = status_code(error)

    if code == 429:
        assert isinstance(error, httpx.HTTPStatusError)
        return _classify_429(error.response)

    # Payment required: the prepaid credit is used up
    if code == 402:
        return Failure(FailureKind.QUOTA, code=402)

    if code in (401, 403):
        return Failure(FailureKind.AUTH, code=code)

    if code in _OVERLOADED_CODES:
        assert isinstance(error, httpx.HTTPStatusError)
        return Failure(
            FailureKind.OVERLOADED, code=code, retry_after=_retry_after_header(error.response)
        )

    return None


def _retry_after_header(response: httpx.Response) -> float | None:
    # Retry-After may also be a date; then the ordinary backoff is used
    seconds = re.fullmatch(r"\d+(?:\.\d+)?", response.headers.get("Retry-After", ""))
    return float(seconds.group()) if seconds else None


def status_code(error: Exception) -> int | None:
    """The HTTP status the provider answered with, if the error comes from one."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code
    return None


def backoff_delay(retry: int, base: float = 2.0, cap: float = 20.0) -> float:
    """
    Exponential backoff with jitter: between half and all of base * 2^(retry - 1).
    The random part keeps requests that failed together from retrying together.
    """
    ceiling = min(cap, base * 2 ** (retry - 1))
    return ceiling / 2 + random.uniform(0, ceiling / 2)


# ----- 429 BODIES ----- #
# OpenAI says `insufficient_quota`. Gemini's compatible endpoint wraps Google's usual
# error in a list, with QuotaFailure (which quota was hit) and RetryInfo (when to retry).
# The shape is not under our control, so anything unexpected is ignored.


def _classify_429(response: httpx.Response) -> Failure:
    try:
        body = response.json()
        error = (body[0] if isinstance(body, list) else body)["error"]
        quota = "insufficient_quota" in (error.get("code"), error.get("type"))
        details = _detail_items(error)
    except (ValueError, LookupError, TypeError, AttributeError):
        quota, details = False, []
    if quota or _is_daily_quota(details):
        return Failure(FailureKind.QUOTA, code=429)

    return Failure(
        FailureKind.RATE_LIMIT,
        code=429,
        retry_after=_retry_after_header(response) or _retry_delay(details),
    )


def _detail_items(error: Any) -> list[dict[str, Any]]:
    details = error.get("details") if isinstance(error, dict) else None
    if not isinstance(details, list):
        return []
    return [item for item in details if isinstance(item, dict)]


def _is_daily_quota(details: list[dict[str, Any]]) -> bool:
    for item in details:
        violations = item.get("violations")
        if not isinstance(violations, list):
            continue
        for violation in violations:
            if isinstance(violation, dict) and "PerDay" in str(violation.get("quotaId", "")):
                return True
    return False


def _retry_delay(details: list[dict[str, Any]]) -> float | None:
    for item in details:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(item.get("retryDelay", "")))
        if match:
            return float(match.group(1))
    return None
