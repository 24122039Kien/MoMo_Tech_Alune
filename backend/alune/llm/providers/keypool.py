"""
Which key of a provider to use next, and when a provider should be left alone.

Every key has its own state, so concurrent requests simply skip a key that is cooling
down. A single shared "current key" would need care so that two requests failing on the
same key do not rotate twice.

Quota and rate limits are counted per model (Gemini: per project and model), so a key
rests only for the model that hit the limit and a fallback to another model of the same
provider can still use it. A refused key (AUTH) is off for every model.
"""

import time
from collections.abc import Callable

from alune.llm.providers.failures import Failure, FailureKind

Clock = Callable[[], float]

# Without Retry-After, how long a rate-limited key rests
DEFAULT_RATE_LIMIT_COOLDOWN_S = 30.0
# A spent daily quota comes back at a time the provider decides (Gemini: midnight
# Pacific). Trying such a key once an hour costs one request and finds it as soon as it
# is back, without a restart. The app must run until 11/12 without code changes.
QUOTA_COOLDOWN_S = 3600.0


class KeyPool:
    def __init__(self, keys: list[str], clock: Clock = time.monotonic):
        self.keys = keys
        self._disabled: set[int] = set()
        self._available_at: dict[tuple[int, str], float] = {}  # (key, model)
        self._next = 0
        self._clock = clock

    def _usable(self, index: int, model: str, now: float) -> bool:
        return index not in self._disabled and self._available_at.get((index, model), 0.0) <= now

    def acquire(self, model: str = "") -> tuple[int, str] | None:
        """The next key usable for `model` (round-robin), or None when all rest or are off."""
        now = self._clock()
        for offset in range(len(self.keys)):
            index = (self._next + offset) % len(self.keys)
            if self._usable(index, model, now):
                self._next = (index + 1) % len(self.keys)
                return index, self.keys[index]
        return None

    def report(self, index: int, failure: Failure, model: str = "") -> None:
        now = self._clock()
        if failure.kind is FailureKind.AUTH:
            self._disabled.add(index)
        elif failure.kind is FailureKind.QUOTA:
            self._available_at[index, model] = now + QUOTA_COOLDOWN_S
        elif failure.kind is FailureKind.RATE_LIMIT:
            wait = failure.retry_after or DEFAULT_RATE_LIMIT_COOLDOWN_S
            self._available_at[index, model] = now + wait

    def usable_count(self, model: str = "") -> int:
        now = self._clock()
        return sum(self._usable(i, model, now) for i in range(len(self.keys)))


class CircuitBreaker:
    """
    One per model. After `threshold` failures on the provider side in a row (overload, timeout,
    network), skip the provider for `open_s` seconds so users do not wait for a timeout
    on every request while it is down.

    Half-open: when the pause ends the provider gets a trial. One success closes the
    circuit; one more failure opens it again at once, instead of making `threshold` more
    users wait for a provider that is still down.
    """

    TRIPPING = (FailureKind.OVERLOADED, FailureKind.TIMEOUT, FailureKind.NETWORK)

    def __init__(self, threshold: int = 3, open_s: float = 60.0, clock: Clock = time.monotonic):
        self.threshold = threshold
        self.open_s = open_s
        self._clock = clock
        self._failures = 0
        self._open_until = 0.0
        self._tripped = False  # opened since the last success: the next failure reopens

    def fresh(self) -> "CircuitBreaker":
        """A closed breaker with the same settings."""
        return CircuitBreaker(self.threshold, self.open_s, self._clock)

    def allow(self) -> bool:
        return self._clock() >= self._open_until

    def record_success(self) -> None:
        self._failures = 0
        self._tripped = False

    def record_failure(self, failure: Failure) -> None:
        if failure.kind not in self.TRIPPING:
            return
        self._failures += 1
        if self._tripped or self._failures >= self.threshold:
            self._open_until = self._clock() + self.open_s
            self._failures = 0
            self._tripped = True
