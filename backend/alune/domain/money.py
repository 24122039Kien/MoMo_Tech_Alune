"""
Reading and writing amounts in Vietnamese text.

Shared by the router (the amount a user mentions), the Evidence Verifier (every number in
an answer must match the evidence it cites) and the template answers.

Vietnamese writes the same amount in many ways: "1.800.000đ", "1,8 triệu", "1.8tr",
"1800k". Each mention keeps a tolerance of half a unit of its last written digit, so
"1,8 triệu" matches 1.833.333 only if the writer rounded to 1,8 (±50.000), and
"1.800.000đ" must match exactly.
"""

import math
import re
from dataclasses import dataclass
from typing import Literal

from alune.llm.text import normalise

MentionKind = Literal["money", "percent", "count"]

_NUM = r"\d+(?:[.,]\d+)*"
_MONEY_UNITS = {
    "triệu": 1_000_000,
    "tr": 1_000_000,
    "nghìn": 1_000,
    "ngàn": 1_000,
    "k": 1_000,
    "đồng": 1,
    "đ": 1,
    "₫": 1,
    "vnđ": 1,
    "vnd": 1,
}
_UNIT_ALT = "|".join(sorted((re.escape(u) for u in _MONEY_UNITS), key=len, reverse=True))
_MONEY_RE = re.compile(rf"(?<![\w.,])({_NUM})\s*({_UNIT_ALT})(?!\w)")
_PERCENT_RE = re.compile(rf"(?<![\w.,])({_NUM})\s*(?:%|phần trăm)")
_COUNT_UNITS = "tháng|tuần|ngày|kỳ|lần|hóa đơn|hoá đơn|khoản"
_COUNT_RE = re.compile(rf"(?<![\w.,/])(\d+)(?:\s*/\s*(\d+))?\s*(?:{_COUNT_UNITS})(?!\w)")


@dataclass(frozen=True)
class Mention:
    text: str
    value: float
    kind: MentionKind
    tolerance: float


def _number(raw: str, multiplier: int) -> tuple[float, float]:
    """The value of a written number and the size of one unit of its last digit."""
    groups = re.split(r"[.,]", raw)
    if len(groups) == 1:
        return float(raw), 1.0
    last = groups[-1]
    # "1.800.000" or "1.800đ": separators of thousands. "1,8 triệu", "2.5tr": a decimal.
    if len(groups) > 2 or (len(last) == 3 and (multiplier == 1 or len(groups[0]) <= 3)):
        return float("".join(groups)), 1.0
    return float(f"{groups[0]}.{last}"), 10.0 ** -len(last)


def find_mentions(text: str) -> list[Mention]:
    """Every amount, percentage and count ("6/6 tháng", "3 kỳ") in the text."""
    text = normalise(text)
    found: list[Mention] = []
    taken: list[tuple[int, int]] = []

    for match in _MONEY_RE.finditer(text):
        multiplier = _MONEY_UNITS[match.group(2)]
        value, unit = _number(match.group(1), multiplier)
        found.append(Mention(match.group(0), value * multiplier, "money", unit * multiplier / 2))
        taken.append(match.span())
    for match in _PERCENT_RE.finditer(text):
        value, unit = _number(match.group(1), 0)
        found.append(Mention(match.group(0), value, "percent", unit / 2))
        taken.append(match.span())
    for match in _COUNT_RE.finditer(text):
        if any(start <= match.start() < end for start, end in taken):
            continue
        found.append(Mention(match.group(0), float(match.group(1)), "count", 0.0))
        if match.group(2):
            found.append(Mention(match.group(0), float(match.group(2)), "count", 0.0))
    return found


def parse_amount(text: str) -> int | None:
    """The first amount of money in the text, in VND, or None."""
    for mention in find_mentions(text):
        if mention.kind == "money":
            return round(mention.value)
    return None


def format_vnd(amount: int) -> str:
    """1800000 -> '1.800.000đ'."""
    sign = "-" if amount < 0 else ""
    return f"{sign}{abs(amount):,}".replace(",", ".") + "đ"


def ceil_to(amount: float, step: int = 1_000) -> int:
    """Round up to a step a person would actually pay or save (default: 1.000đ)."""
    return int(math.ceil(amount / step) * step)


def floor_to(amount: float, step: int = 1_000) -> int:
    return int(math.floor(amount / step) * step)
