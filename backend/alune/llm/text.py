"""
Text helpers shared by the Evidence Verifier (KI-07) and the eval harness.

Vietnamese has two Unicode forms for the same letter with diacritics (precomposed and
combining). Text from a model and text from our code may use different ones, so every
comparison goes through `normalise` first.
"""

import re
import unicodedata


def normalise(text: str) -> str:
    """Lowercase, NFC, single spaces."""
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def fold_vi(text: str) -> str:
    """Lowercase Vietnamese without diacritics (đ -> d, ă/â -> a, ...) and single spaces."""
    decomposed = unicodedata.normalize("NFD", normalise(text))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def contains_fact(text: str, fact: str) -> bool:
    """`fact` appears in `text` as whole words, so "5" does not match "15" or "1,5"."""
    pattern = r"(?<![\w.,])" + re.escape(normalise(fact)) + r"(?![\w]|[.,]\d)"
    return re.search(pattern, normalise(text)) is not None


def fact_recall(text: str, facts: list[str]) -> float | None:
    """Share of `facts` found in `text`; None when there is nothing to look for."""
    if not facts:
        return None
    return sum(contains_fact(text, fact) for fact in facts) / len(facts)
