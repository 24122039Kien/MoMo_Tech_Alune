"""
"Tạo quỹ du lịch Đà Lạt 5 triệu" in the chat: the assistant reads the name and the goal and
proposes a new piggy bank (action piggy_create). Like every action it is only a proposal: the
piggy bank exists once the user taps Confirm on the card. The name and the amount are read by
code, never invented by a model, and it works without an LLM.
"""

import re
from dataclasses import dataclass

from alune.domain.money import parse_amount
from alune.domain.text import fold_vi, normalise
from alune.sanitize import clean_text

# Matched on the folded text (no diacritics); its positions are the same in the normalised one
_CREATE = re.compile(
    r"\b(?:tao|mo|lap|them|create|open|make|new)\b(?:\s+(?:giup|cho|minh|toi|em|1|mot|cai|them|"
    r"giup minh|cho minh|cho toi|a|new))*\s+"
    r"(?:quy(?:\s+tiet\s+kiem)?|heo\s+dat|heo|hu(?:\s+tiet\s+kiem)?|muc\s+tieu(?:\s+tiet\s+kiem)?|"
    r"piggy(?:\s*bank)?|savings?\s+(?:goal|fund|jar)|goal|fund)\b"
)
# Words around the name that are not part of it
_LEAD = re.compile(
    r"^(?:(?:(?:moi|ten(?:\s+la)?|la|de|cho|nham|dung\s+de|voi|co|gom|called|named|for)\b|"
    r"[:,-])\s*)+"
)
_TAIL = re.compile(
    r"(?:\s*(?:,|-|:|\bvoi\b|\bmuc\s+tieu\b|\bmuc\b|\bkhoang\b|\btam\b|\bla\b|\bden\b|"
    r"\bgoal\b|\bof\b|\bdi\b|\bnhe\b|\bnha\b|\bnhen\b|\bnghe\b|\bha\b|\bdum\b|\bgiup\b|"
    r"\bvay\b|\bnao\b|\bvoi\s+muc\s+tieu\b))+$"
)
_AMOUNT_START = re.compile(r"\d")


@dataclass(frozen=True)
class NewPiggy:
    name: str | None  # None: the user did not say what it is for
    goal: int | None  # None: the user did not say how much


def parse(message: str) -> NewPiggy | None:
    """The piggy bank the message asks to create, or None if it does not ask for one."""
    text = normalise(message)
    folded = fold_vi(text)
    # The same text with the user's capital letters, for the name
    cased = " ".join(clean_text(message).split())
    if len(cased) != len(text):
        cased = text
    if len(folded) != len(text):  # should not happen; never slice the wrong letters
        return None
    match = _CREATE.search(folded)
    if match is None:
        return None
    rest_folded = folded[match.end() :]
    rest = cased[match.end() :]
    digit = _AMOUNT_START.search(rest_folded)
    cut = digit.start() if digit else len(rest_folded)
    name_folded = rest_folded[:cut].rstrip()
    lead = _LEAD.match(name_folded.strip())
    start = len(name_folded) - len(name_folded.lstrip()) + (lead.end() if lead else 0)
    tail = _TAIL.search(name_folded)
    end = tail.start() if tail else len(name_folded)
    name = " ".join(rest[start:end].split()).strip(" .,:;-!?\"'“”")
    name = name[:1].upper() + name[1:] if name else ""
    goal = parse_amount(message)
    return NewPiggy(name=name if len(name) >= 2 else None, goal=goal if goal and goal > 0 else None)
