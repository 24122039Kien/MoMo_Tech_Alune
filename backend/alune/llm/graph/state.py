"""The state of one chat turn, shared by every step of the graph."""

import time
from dataclasses import dataclass, field
from typing import Literal

from alune.llm.tools import ToolResults

Intent = Literal["purchase", "credit", "scam", "saving", "greeting", "forbidden", "other"]
AgentName = Literal["credit", "plan", "scam"]
AGENT_ORDER: tuple[AgentName, ...] = ("credit", "plan", "scam")


@dataclass
class Route:
    intent: Intent
    agents: list[AgentName]
    amount: int | None = None  # read by code from the message, never by a model
    item: str | None = None
    scam_text: str | None = None
    need_amount: bool = False  # wants to buy but gave no price
    source: Literal["llm", "rules"] = "rules"


@dataclass
class Finding:
    agent: str
    status: Literal["ok", "partial", "failed"]
    notes_vi: str = ""
    evidence_ids: list[str] = field(default_factory=list)


@dataclass
class Step:
    name: str
    start_ms: int
    end_ms: int
    status: str = "ok"


@dataclass
class TurnState:
    user_id: str
    message: str
    deadline: float  # time.monotonic() by which the answer must be ready
    started: float = field(default_factory=time.monotonic)
    # The last turns of the conversation ({"role", "text"}) and the user's name: context for
    # the words only. Numbers still come from the tools.
    history: list[dict[str, str]] = field(default_factory=list)
    user_name: str | None = None
    language: Literal["vi", "en"] = "vi"
    route: Route | None = None
    results: ToolResults = field(default_factory=ToolResults)
    findings: list[Finding] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)

    def elapsed_ms(self, at: float | None = None) -> int:
        return int(((at if at is not None else time.monotonic()) - self.started) * 1000)

    def remaining_s(self) -> float:
        return self.deadline - time.monotonic()

    def mark(self, name: str, started_at: float, status: str = "ok") -> None:
        self.steps.append(Step(name, self.elapsed_ms(started_at), self.elapsed_ms(), status))

    def timeline(self) -> str:
        """'router:0-120|credit:120-900|plan:121-850', for the log line of the turn."""
        return "|".join(
            f"{s.name}:{s.start_ms}-{s.end_ms}" + ("" if s.status == "ok" else f"({s.status})")
            for s in self.steps
        )
