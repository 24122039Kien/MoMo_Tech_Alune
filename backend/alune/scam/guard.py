"""
Scam Guard (KI-08): one pasted message in, a ScamResult with its evidence out.

Today only tier 1 (rules.py) decides. The small model and the LLM (EDA.md, section 4) are
to be merged here later; a high alert from the rules must stay high.
"""

import hashlib
import unicodedata

from alune.llm.tools import ToolOutput
from alune.scam.rules import Hit, check
from alune.schemas import Evidence, SafeAlternative, ScamResult, ScamSignal

MAX_SIGNALS = 6
# Context for the combinations, not a warning sign by itself: never shown to the user
HIDDEN_CODES = {"BRAND"}

ADVICE = {
    "high": "Đừng chuyển tiền. Đây là kịch bản lừa đảo quen thuộc; hãy chặn người gửi và báo "
    "cáo tin nhắn.",
    "medium": "Chưa nên chuyển tiền. Hãy tự kiểm tra lại người gửi qua kênh chính thức trước.",
    "low": "Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận trước khi chuyển.",
}
SAFE_ALTERNATIVES = [
    SafeAlternative(type="open_plan", title_vi="Xem kế hoạch tài chính an toàn của bạn"),
    SafeAlternative(type="call_hotline", title_vi="Gọi đường dây nóng của ví để xác minh"),
    SafeAlternative(type="ask_family", title_vi="Hỏi ý kiến người thân trước khi chuyển"),
]


def _signals(hits: list[Hit]) -> list[ScamSignal]:
    """The strongest hits first (the answer quotes the first three), one per quote."""
    shown: dict[str, ScamSignal] = {}
    for h in sorted(hits, key=lambda h: (not h.critical, h.combo, -h.weight)):
        if h.quote and h.code not in HIDDEN_CODES and h.quote not in shown:
            shown[h.quote] = ScamSignal(
                source="rule", code=h.code, quote=h.quote, reason_vi=h.reason_vi
            )
    return list(shown.values())[:MAX_SIGNALS]


def scam_check(text: str) -> ToolOutput:
    text = unicodedata.normalize("NFC", text)
    check_id = "sc_" + hashlib.sha1(text.encode()).hexdigest()[:10]
    found = check(text)
    # A low risk shows no signals: a lone link or "urgent" would read as an accusation
    signals = _signals(found.hits) if found.risk != "low" else []
    evidence = [
        Evidence(
            evidence_id=f"ev_scam_{check_id}_{i}",
            kind="scam_signal",
            label_vi=f"“{s.quote}”: {s.reason_vi}",
            value=s.code,
        )
        for i, s in enumerate(signals, 1)
    ]
    result = ScamResult(
        check_id=check_id,
        risk=found.risk,
        score=found.score,
        scam_type=found.scam_type if found.risk != "low" else "none",
        signals=signals,
        advice_vi=ADVICE[found.risk],
        safe_alternatives=SAFE_ALTERNATIVES if found.risk != "low" else [],
        evidence_ids=[e.evidence_id for e in evidence],
    )
    return ToolOutput(result, evidence)
