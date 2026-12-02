"""
Vietnamese text helpers every layer needs: matching rules, reading amounts, comparing facts.

Vietnamese has two Unicode forms for the same letter with diacritics (precomposed and
combining). Text from a model and text from our code may use different ones, so every
comparison goes through `normalise` first.
"""

import unicodedata

from alune.sanitize import clean_text


def normalise(text: str) -> str:
    """Lowercase, single spaces, without invisible characters, fullwidth forms as plain ones.

    NFKC also composes like NFC. The rules of the router read this, so "O<ZWSP>TP" or "ＯＴＰ"
    cannot slip past them (alune/sanitize.py).
    """
    return " ".join(clean_text(text).lower().split())


def fold_vi(text: str) -> str:
    """Lowercase Vietnamese without diacritics (đ -> d, ă/â -> a, ...) and single spaces."""
    decomposed = unicodedata.normalize("NFD", normalise(text))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")
