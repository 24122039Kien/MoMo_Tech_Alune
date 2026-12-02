"""
Scam Guard tier 1: rules (KI-08). Fast, free, explainable, and still there when the LLM
is down. The rules themselves are data in rules.yaml; this module folds the text, runs
them, combines them and keeps every quote verbatim.

    from alune.scam.rules import check
    result = check("Vay duyệt 5 phút, chuyển phí hồ sơ 500k vào STK ...")
    result.risk, result.scam_type, [h.quote for h in result.hits]

Input is expected in NFC (the API normalizes it); quotes are substrings of that text.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

from alune.sanitize import is_invisible

RULES_FILE = Path(__file__).resolve().parent / "rules.yaml"

# Below a critical hit, the capped weights decide (SpamAssassin-style threshold)
HIGH_SCORE = 6.0
MEDIUM_SCORE = 3.0

Risk = Literal["low", "medium", "high"]

# ----- folding: one character of folded text points back to one of the original ----- #

_LEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a"}
_SEPARATORS = set(".-_*·")


def fold(text: str) -> tuple[str, list[int]]:
    """
    Folded text and, for each of its characters, the index of the original character
    it came from. Lower case, no diacritics, đ -> d, c0 -> co, p.h.i -> phi, one space.
    """
    chars, origin = _plain_letters(text)
    out = _unleet(chars)
    keep = _letter_separators_dropped(out)
    return _one_space(out, keep, origin)


def _plain_letters(text: str) -> tuple[list[str], list[int]]:
    """Lower case without diacritics, each character with the index it came from."""
    chars: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        # "O<ZWSP>TP", "ＯＴＰ": invisible characters are skipped and fullwidth forms read as
        # plain letters (alune/sanitize.py), so a scam cannot hide from the rules that way
        if is_invisible(ch):
            continue
        low = unicodedata.normalize("NFKC", ch).lower().replace("đ", "d")
        for c in unicodedata.normalize("NFD", low):
            if unicodedata.category(c) != "Mn":
                chars.append(c)
                origin.append(i)
    return chars, origin


def _unleet(chars: list[str]) -> list[str]:
    """Digits read as letters inside a word (g4i, c0 -> gai, co), but never in a number."""
    n = len(chars)
    out = chars[:]
    for k, c in enumerate(chars):
        if c in _LEET and k > 0 and chars[k - 1].isalpha():
            nxt = chars[k + 1] if k + 1 < n else " "
            if not nxt.isdigit():
                out[k] = _LEET[c]
    return out


def _letter_separators_dropped(out: list[str]) -> list[bool]:
    """False for a separator between single letters (p.h.i, v-a-y): it is dropped."""
    n = len(out)
    keep = [True] * n
    for k, c in enumerate(out):
        if c in _SEPARATORS and 0 < k < n - 1 and out[k - 1].isalpha() and out[k + 1].isalpha():
            left_single = k < 2 or not out[k - 2].isalpha()
            right_single = k + 2 >= n or not out[k + 2].isalpha()
            if left_single and right_single:
                keep[k] = False
    return keep


def _one_space(out: list[str], keep: list[bool], origin: list[int]) -> tuple[str, list[int]]:
    """The kept characters, with every run of white space read as one space."""
    folded: list[str] = []
    mapping: list[int] = []
    for k, c in enumerate(out):
        if not keep[k]:
            continue
        if c.isspace():
            if not folded or folded[-1] == " ":
                continue
            c = " "
        folded.append(c)
        mapping.append(origin[k])
    return "".join(folded), mapping


# ----- rules ----- #


@dataclass(frozen=True)
class Signal:
    code: str
    group: str
    weight: float
    reason_vi: str
    patterns: tuple[re.Pattern, ...]
    critical: bool = False
    unless: re.Pattern | None = None


@dataclass(frozen=True)
class Combo:
    code: str
    reason_vi: str
    scam_type: str
    require: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Rules:
    signals: tuple[Signal, ...]
    combos: tuple[Combo, ...]
    group_max: dict[str, float]


@lru_cache
def load_rules(path: Path = RULES_FILE) -> Rules:
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    signals = tuple(
        Signal(
            code=s["code"],
            group=s["group"],
            weight=float(s["weight"]),
            reason_vi=s["reason_vi"],
            patterns=tuple(re.compile(p) for p in s["patterns"]),
            critical=s.get("severity") == "critical",
            unless=re.compile(s["unless"]) if s.get("unless") else None,
        )
        for s in spec["signals"]
    )
    combos = tuple(
        Combo(c["code"], c["reason_vi"], c["scam_type"], tuple(tuple(g) for g in c["require"]))
        for c in spec["combos"]
    )
    known = {s.code for s in signals} | {LOOKALIKE.code}
    for c in combos:
        unknown = {code for g in c.require for code in g} - known
        if unknown:
            raise ValueError(f"combo {c.code} uses unknown codes {sorted(unknown)}")
    return Rules(signals, combos, dict(spec["group_max"]))


# ----- look-alike domains (pattern seen in the ChongLuaDao blocklist) ----- #

# A brand inside a domain that is not the brand's own: momo-live.vip, vcb-xacminh.com
_BRANDS = {
    "momo": ("momo.vn",),
    "vietcombank": ("vietcombank.com.vn",),
    "vcb": ("vietcombank.com.vn", "vcbdigibank.vn"),
    "techcombank": ("techcombank.com", "techcombank.com.vn"),
    "bidv": ("bidv.com.vn",),
    "agribank": ("agribank.com.vn",),
    "vietinbank": ("vietinbank.vn",),
    "mbbank": ("mbbank.com.vn",),
    "tpbank": ("tpb.vn", "tpbank.com.vn"),
    "vpbank": ("vpbank.com.vn",),
    "sacombank": ("sacombank.com.vn",),
    "zalopay": ("zalopay.vn",),
    "shopee": ("shopee.vn",),
    "lazada": ("lazada.vn",),
    "viettel": ("viettel.vn", "viettel.com.vn", "vietteltelecom.vn"),
}
_DOMAIN = re.compile(r"\b((?:[a-z0-9-]+\.)+[a-z]{2,})(?:/\S*)?")
LOOKALIKE = Signal(
    code="LOOKALIKE_DOMAIN",
    group="link",
    weight=5,
    reason_vi="Đường link mang tên ngân hàng hay ví nhưng không phải trang chính thức của họ.",
    patterns=(),
    critical=True,
)


# Official link shorteners seen in legitimate carrier messages of the training split
_TRUSTED_HOSTS = ("go.link",)


def _lookalike(folded: str) -> re.Match | None:
    """
    In the ChongLuaDao blocklist, 2,065 of the 2,120 domains that carry one of these
    brands do NOT end in .vn (counted 28/11/2026), while the brands' own services in the
    training messages all do (viettelmoney.vn, myviettel.vn...). So a brand in a non-.vn
    domain that is not the brand's own is flagged; .vn look-alikes are left to the other
    layers (a .vn domain needs an identity check to register).
    """
    for m in _DOMAIN.finditer(folded):
        host = m.group(1)
        if host.endswith(".vn") or any(host == t or host.endswith("." + t) for t in _TRUSTED_HOSTS):
            continue
        for brand, official in _BRANDS.items():
            if brand in host and not any(host == d or host.endswith("." + d) for d in official):
                return m
    return None


# ----- checking ----- #


@dataclass(frozen=True)
class Hit:
    code: str
    quote: str  # verbatim substring of the checked text
    reason_vi: str
    weight: float = 0.0
    critical: bool = False
    combo: bool = False


@dataclass
class RuleResult:
    risk: Risk
    score: float  # 0..1, for display; the decision is `risk`
    raw_score: float  # sum of capped weights
    scam_type: str
    hits: list[Hit] = field(default_factory=list)

    @property
    def codes(self) -> set[str]:
        return {h.code for h in self.hits}


_TYPE_BY_CODE = [
    ("ADVANCE_FEE", "advance_fee_loan"),
    ("INSTANT_LOAN", "advance_fee_loan"),
    ("AUTHORITY", "impersonation_authority"),
    ("JOB_TASK", "job_scam"),
    ("DEPOSIT_FIRST", "fake_shop"),
    ("LOOKALIKE_DOMAIN", "phishing_link"),
    ("OTP_REQUEST", "phishing_link"),
    ("REMOTE_APP", "phishing_link"),
]


def check(text: str, rules: Rules | None = None) -> RuleResult:
    rules = rules or load_rules()
    folded, mapping = fold(text)

    def quote(m: re.Match) -> str:
        start, end = m.span()
        if end <= start:
            return ""
        return text[mapping[start] : mapping[end - 1] + 1]

    hits: list[Hit] = []
    for s in rules.signals:
        if s.unless is not None and s.unless.search(folded):
            continue
        m = next((m for p in s.patterns if (m := p.search(folded)) and m.end() > m.start()), None)
        if m:
            hits.append(Hit(s.code, quote(m), s.reason_vi, s.weight, s.critical))
    m = _lookalike(folded)
    if m:
        hits.append(Hit(LOOKALIKE.code, quote(m), LOOKALIKE.reason_vi, LOOKALIKE.weight, True))

    by_code = {h.code: h for h in hits}
    scam_type = None
    for c in rules.combos:
        if all(any(code in by_code for code in group) for group in c.require):
            first = next(by_code[code] for g in c.require for code in g if code in by_code)
            hits.append(Hit(c.code, first.quote, c.reason_vi, critical=True, combo=True))
            scam_type = scam_type or c.scam_type

    groups: dict[str, float] = {}
    group_of = {s.code: s.group for s in rules.signals} | {LOOKALIKE.code: LOOKALIKE.group}
    for h in hits:
        if not h.combo:
            g = group_of[h.code]
            groups[g] = min(rules.group_max.get(g, 99), groups.get(g, 0) + h.weight)
    raw = sum(groups.values())

    critical = any(h.critical for h in hits)
    risk: Risk = (
        "high" if critical or raw >= HIGH_SCORE else "medium" if raw >= MEDIUM_SCORE else "low"
    )
    if scam_type is None:
        codes = {h.code for h in hits}
        scam_type = next((t for c, t in _TYPE_BY_CODE if c in codes), None)
        scam_type = scam_type or ("other" if risk != "low" else "none")
    score = max(0.9, min(1.0, raw / 10)) if risk == "high" else round(min(0.85, raw / 8), 2)
    return RuleResult(risk, round(score, 2), round(raw, 2), scam_type, hits)


def as_scam_signals(result: RuleResult) -> list[dict]:
    """The hits in the shape of schemas.ScamSignal (source = rule)."""
    return [
        {"source": "rule", "code": h.code, "quote": h.quote, "reason_vi": h.reason_vi}
        for h in result.hits
        if h.quote
    ]
