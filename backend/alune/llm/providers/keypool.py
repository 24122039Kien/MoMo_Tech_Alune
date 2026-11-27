"""
Which key of a provider to use next, and when a provider should be left alone.

Every key has its own state, so concurrent requests simply skip a key that is cooling
down. A single shared "current key" would need care so that two requests failing on the
same key do not rotate twice.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass

from alune.llm.providers.failures import Failure, FailureKind

Clock = Callable[[], float]

# Without Retry-After, how long a rate-limited key rests
DEFAULT_RATE_LIMIT_COOLDOWN_S = 30.0
# A spent daily quota comes back at a time the provider decides (Gemini: midnight
# Pacific). Trying such a key once an hour costs one request and finds it as soon as it
# is back, without a restart. The app must run until 11/12 without code changes.
QUOTA_COOLDOWN_S = 3600.0


@dataclass
class _KeyState:
    available_at: float = 0.0
    disabled: bool = False


class KeyPool:
    def __init__(self, keys: list[str], clock: Clock = time.monotonic):
        self.keys = keys
        self._state = [_KeyState() for _ in keys]
        self._next = 0
        self._clock = clock

    def acquire(self) -> tuple[int, str] | None:
        """The next usable key (round-robin), or None when every key is resting or off."""
        now = self._clock()
        for offset in range(len(self.keys)):
            index = (self._next + offset) % len(self.keys)
            state = self._state[index]
            if not state.disabled and state.available_at <= now:
                self._next = (index + 1) % len(self.keys)
                return index, self.keys[index]
        return None

    def report(self, index: int, failure: Failure) -> None:
        state = self._state[index]
        now = self._clock()
        if failure.kind is FailureKind.AUTH:
            state.disabled = True
        elif failure.kind is FailureKind.QUOTA:
            state.available_at = now + QUOTA_COOLDOWN_S
        elif failure.kind is FailureKind.RATE_LIMIT:
            state.available_at = now + (failure.retry_after or DEFAULT_RATE_LIMIT_COOLDOWN_S)

    def usable_count(self) -> int:
        now = self._clock()
        return sum(not s.disabled and s.available_at <= now for s in self._state)


class CircuitBreaker:
    """
    After `threshold` failures of the provider itself in a row (overload, timeout,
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
