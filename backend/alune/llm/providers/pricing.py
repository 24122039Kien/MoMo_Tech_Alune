"""What a call costs, and the daily budget that turns the LLM off before the bill grows."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

# Vietnam has no daylight saving time; a fixed offset needs no tzdata package (Windows
# and slim Docker images have none)
VN = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")


@dataclass(frozen=True)
class Price:
    input_per_1m: float
    output_per_1m: float

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input_per_1m + output_tokens * self.output_per_1m) / 1e6


class BudgetExceeded(Exception):
    pass


class DailyBudget:
    """
    Spend of the current day (Vietnam time), kept in memory.

    Trade-off: a restart starts the day from zero again, so the cap is per process. Fine
    for one always-on instance; with several instances or frequent restarts the spend
    must move to the llm_logs table.
    """

    def __init__(self, limit_usd: float, today: Callable[[], date] | None = None):
        self.limit_usd = limit_usd
        self._today = today or (lambda: datetime.now(VN).date())
        self._day = self._today()
        self._spent = 0.0

    def _roll(self) -> None:
        day = self._today()
        if day != self._day:
            self._day, self._spent = day, 0.0

    @property
    def spent_usd(self) -> float:
        self._roll()
        return self._spent

    def check(self) -> None:
        """Raises before a call when today's budget is used up."""
        if self.spent_usd >= self.limit_usd:
            raise BudgetExceeded(f"daily LLM budget of {self.limit_usd} USD is used up")

    def add(self, cost_usd: float) -> None:
        self._roll()
        self._spent += cost_usd
