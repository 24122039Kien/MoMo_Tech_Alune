"""
Text helpers shared by the Evidence Verifier (KI-07) and the eval harness.

`normalise` and `fold_vi` live in alune/domain/text.py so lower layers can use them too.
"""

import re

from alune.domain.text import fold_vi, normalise

__all__ = ["contains_fact", "fact_recall", "fold_vi", "normalise"]


def contains_fact(text: str, fact: str) -> bool:
    """`fact` appears in `text` as whole words, so "5" does not match "15" or "1,5"."""
    pattern = r"(?<![\w.,])" + re.escape(normalise(fact)) + r"(?![\w]|[.,]\d)"
    return re.search(pattern, normalise(text)) is not None


def fact_recall(text: str, facts: list[str]) -> float | None:
    """Share of `facts` found in `text`; None when there is nothing to look for."""
    if not facts:
        return None
    return sum(contains_fact(text, fact) for fact in facts) / len(facts)
