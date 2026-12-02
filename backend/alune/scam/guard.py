"""
Scam Guard (KI-08): one pasted message in, a ScamResult with its evidence out.

Three tiers (plan_and_report/model_results/SCAM_GUARD.md):
1. rules (rules.py): precise, explainable, work offline. A high alert from them is final
   and costs no LLM call;
2. the LLM (llm.py) reads every other message and may RAISE the risk, never lower it;
3. when no LLM answers, the small model (classifier.py) may raise a low risk to medium.

`scam_check` is tier 1 (sync, a graph tool); `review` adds tiers 2 and 3 to its result.
"""

import hashlib
import logging
import re
import time
import unicodedata

from alune.domain.tool_output import ToolOutput
from alune.sanitize import clean_text
from alune.scam import classifier
from alune.scam.llm import Verdict, request
from alune.scam.rules import Hit, check
from alune.schemas import Evidence, SafeAlternative, ScamResult, ScamSignal

logger = logging.getLogger("alune.scam")

MAX_SIGNALS = 6
# Context for the combinations, not a warning sign by itself: never shown to the user
HIDDEN_CODES = {"BRAND"}
LLM_TIMEOUT_S = 6.0
LEVELS = {"low": 0, "medium": 1, "high": 2}
# Shown score when a later tier raised the risk above the rules' own
LEVEL_SCORE = {"low": 0.05, "medium": 0.6, "high": 0.9}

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

# LLM scam type -> (schema type, reason shown with the quote)
LLM_TYPES = {
    "advance_fee_loan": ("advance_fee_loan", "Dấu hiệu lừa vay: đòi tiền trước khi giải ngân."),
    "impersonation": ("impersonation_authority", "Có dấu hiệu giả danh cơ quan hoặc tổ chức."),
    "phishing": ("phishing_link", "Có dấu hiệu dụ lấy thông tin đăng nhập hoặc mã xác thực."),
    "job_task_scam": ("job_scam", "Dấu hiệu lừa việc làm, làm nhiệm vụ."),
    "prize_scam": ("other", "Dấu hiệu lừa trúng thưởng, quà tặng."),
    "hacked_friend": ("other", "Người quen nhờ chuyển tiền gấp: hãy gọi điện kiểm tra."),
    "fake_shop": ("fake_shop", "Dấu hiệu shop giả: đòi cọc hoặc chuyển khoản trước."),
    "investment": ("other", "Hứa lãi cao bất thường."),
    "spam_ads": ("other", "Tin quảng cáo từ nguồn chưa rõ."),
    "none": ("other", "Mô hình đánh giá tin nhắn đáng ngờ."),
}

# Long digit runs (phones, account numbers) stay on our side: the LLM does not need them
_PRIVATE = [
    (re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9,10}(?!\d)"), "[PHONE]"),
    (re.compile(r"(?<!\d)\d{8,}(?!\d)"), "[BANK_ACC]"),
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


def _check_id(text: str) -> str:
    return "sc_" + hashlib.sha1(text.encode()).hexdigest()[:10]


def _output(
    check_id: str,
    risk: str,
    score: float,
    scam_type: str,
    signals: list[ScamSignal],
    extra: list[Evidence] | None = None,
) -> ToolOutput:
    evidence = [
        Evidence(
            evidence_id=f"ev_scam_{check_id}_{i}",
            kind="scam_signal",
            label_vi=f"“{s.quote}”: {s.reason_vi}",
            value=s.code,
        )
        for i, s in enumerate(signals, 1)
    ] + (extra or [])
    result = ScamResult(
        check_id=check_id,
        risk=risk,
        score=score,
        scam_type=scam_type if risk != "low" else "none",
        signals=signals,
        advice_vi=ADVICE[risk],
        safe_alternatives=SAFE_ALTERNATIVES if risk != "low" else [],
        evidence_ids=[e.evidence_id for e in evidence],
    )
    return ToolOutput(result, evidence)


def scam_check(text: str) -> ToolOutput:
    """Tier 1 only."""
    text = unicodedata.normalize("NFC", text)
    found = check(text)
    # A low risk shows no signals: a lone link or "urgent" would read as an accusation
    signals = _signals(found.hits) if found.risk != "low" else []
    return _output(_check_id(text), found.risk, found.score, found.scam_type, signals)


def llm_level(v: Verdict) -> str:
    """
    How far the verdict raises the risk, chosen on a training sample
    (eval/reports/scam_policy.md). Only a confident verdict blocks a transfer.
    """
    if not v.is_scam:
        return "low"
    if v.risk == "high":
        return "high"
    # an advertisement the model is unsure about: ordinary carrier and bank promotions
    return "low" if v.scam_type == "spam_ads" else "medium"


def mask_private(text: str) -> str:
    # "0123<ZWSP>456789" must still be masked before the text reaches an LLM provider
    text = clean_text(text)
    for pattern, token in _PRIVATE:
        text = pattern.sub(token, text)
    return text


async def review(llm, deadline: float | None, text: str, found: ToolOutput) -> ToolOutput:
    """Tiers 2 and 3 on top of `scam_check`. `llm` is the gateway (role `scam`)."""
    rules: ScamResult = found.data
    if rules.risk == "high":
        return found
    text = unicodedata.normalize("NFC", text)
    limit = time.monotonic() + LLM_TIMEOUT_S
    answer = await llm.chat(
        "scam",
        request(mask_private(text), deadline=limit if deadline is None else min(deadline, limit)),
    )
    verdict = answer.parsed if isinstance(answer.parsed, Verdict) else None

    if verdict is None:
        small = classifier.score(text)
        logger.info("scam_review llm=unavailable classifier=%s", small and small[1])
        if small is None or not small[1] or rules.risk != "low":
            return found
        probability = round(small[0], 2)
        note = Evidence(
            evidence_id=f"ev_scam_{rules.check_id}_model",
            kind="scam_signal",
            label_vi="Bộ phân loại tin nhắn đánh giá tin này giống tin lừa đảo hoặc tin rác",
            value=probability,
            detail={"model": "tfidf-logreg", "probability": probability},
        )
        return _output(rules.check_id, "medium", probability, "other", [], [note])

    level = llm_level(verdict)
    if LEVELS[level] <= LEVELS[rules.risk]:
        return found
    scam_type, reason = LLM_TYPES[verdict.scam_type]
    if rules.scam_type not in ("none", "other"):
        scam_type = rules.scam_type
    signals = _signals(check(text).hits)
    seen = {s.quote for s in signals}
    for quote in verdict.signals:
        quote = quote.strip()
        # only words that really are in the message may be shown as a quote
        if quote and quote in text and quote not in seen:
            seen.add(quote)
            signals.insert(
                0, ScamSignal(source="llm", code="LLM_READING", quote=quote, reason_vi=reason)
            )
    note = Evidence(
        evidence_id=f"ev_scam_{rules.check_id}_llm",
        kind="scam_signal",
        label_vi=reason,
        value=verdict.risk,
        detail={"model": f"{answer.provider}:{answer.model}"},
    )
    score = max(LEVEL_SCORE[level], rules.score)
    return _output(rules.check_id, level, score, scam_type, signals[:MAX_SIGNALS], [note])
