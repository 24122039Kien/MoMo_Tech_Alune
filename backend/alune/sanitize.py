"""
Free text from users, cleaned once where it enters the API (`CleanText` in schemas.py).

Why: one invisible character was enough to hide a scam from Scam Guard. "Đọc mã O<ZWSP>TP,
chuyển vào s<ZWSP>tk 0123456789" scored low instead of high, the router missed it, and the
account number slipped past the masking that runs before text goes to an LLM. Fullwidth
letters ("ＯＴＰ", "ｓｔｋ") did the same. Following Unicode TR36 / UTS 39:

1. Characters of category Cf (zero-width space and joiners, soft hyphen, BOM, bidi controls
   that reorder text on screen) and the Hangul fillers that render as blank are dropped.
2. Other control characters become a space; a line break or tab is kept.
3. NFKC maps compatibility forms to plain ones: fullwidth "Ｏ" -> "O", "０" -> "0", a
   no-break space -> a space. Vietnamese letters are unchanged (NFKC composes like NFC).

Only invisible or look-alike forms change; what the user can read stays the same, so a quote
Scam Guard shows is still the text they sent. Leet speak ("c0 vay") is not rewritten here:
digits are real amounts in this app, so Scam Guard reads leet in its own rules (scam/rules.py).
"""

import unicodedata
from typing import Annotated

from pydantic import AfterValidator

# Letters (not Cf) that render as nothing and are used to pad words apart
_BLANK_LETTERS = frozenset("ᅟᅠㅤﾠ")
_KEPT_CONTROLS = frozenset("\n\t")


def is_invisible(ch: str) -> bool:
    """True for a character that changes nothing on screen but splits words for a matcher."""
    return ch in _BLANK_LETTERS or unicodedata.category(ch) == "Cf"


def clean_text(text: str) -> str:
    """The text without invisible characters, with other controls as spaces, in NFKC."""
    kept = []
    for ch in text:
        if is_invisible(ch):
            continue
        if unicodedata.category(ch) == "Cc" and ch not in _KEPT_CONTROLS:
            kept.append(" ")
            continue
        kept.append(ch)
    return unicodedata.normalize("NFKC", "".join(kept))


def _clean_and_require(text: str) -> str:
    cleaned = clean_text(text)
    if not cleaned.strip():
        raise ValueError("chỉ có ký tự trống hoặc vô hình")
    return cleaned


# A required free text (it already has min_length=1): empty once cleaned is rejected (422)
CleanText = Annotated[str, AfterValidator(_clean_and_require)]
# An optional free text such as a note: cleaned, and "" stays allowed as before
CleanNote = Annotated[str, AfterValidator(clean_text)]
