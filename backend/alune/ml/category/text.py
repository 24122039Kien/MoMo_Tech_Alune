"""Text clean-up for a spending note: lower case, no diacritics, no amounts."""

import re
import unicodedata

# "35k", "1tr2", "50.000đ", "2 triệu": the amount says nothing about the category
_AMOUNT = re.compile(r"\d[\d.,]*\s*(?:k|tr|d|vnd|nghin|ngan|trieu|cu)?(?![a-z])")


def fold(text: str) -> str:
    """'Trà sữa' -> 'tra sua'. Vietnamese 'đ' has no decomposition, so it is mapped by hand."""
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def clean(text: str) -> str:
    """The words of a note: folded, without amounts or punctuation."""
    return " ".join(re.sub(r"[^a-z\s]", " ", _AMOUNT.sub(" ", fold(text))).split())
