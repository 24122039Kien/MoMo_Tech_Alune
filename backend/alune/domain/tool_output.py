"""What a tool returns: its data and the evidence behind it.

Lives in the base layer because the business modules that implement tools (ML, Scam Guard,
the demo toolbox) sit below the agents that call them (ARCHITECTURE.md 5).
"""

from dataclasses import dataclass, field
from typing import Any

from alune.schemas import Evidence


@dataclass
class ToolOutput:
    data: Any
    evidence: list[Evidence] = field(default_factory=list)
