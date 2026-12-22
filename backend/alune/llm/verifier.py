"""
Evidence Verifier: the hard gate between the composer and the user. Deterministic code, no LLM.

A block of the answer is a claim when it holds a number or cites evidence. It is grounded
when every evidence id it cites exists and every number in its text (amounts, percentages,
counts of months, weeks, installments) matches a value of the evidence it cites, within
the rounding the writer used. An amount may be off by at most MAX_ROUNDING of what is written:
"2 triệu" is a rounding of 1.900.000, not of 1.500.000.

Also checked, for the whole answer:
- the recommendation agrees with the decision computed by code (and with Scam Guard);
- the text never says an action with money was done: the assistant only proposes.

This is the first version written with the agent graph. Later work may add more number
formats and the logging of the grounding rate.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from alune.domain.money import Mention, find_mentions
from alune.domain.text import normalise
from alune.schemas import AnswerBlock, Decision, Evidence, Recommendation, ScamResult

# Which recommendation types each decision of code allows
ALLOWED_RECOMMENDATIONS = {
    "approve": {"installment", "pay_now", "snpl", "wait"},
    "counter_offer": {"installment", "pay_now", "snpl", "wait"},
    "save_first": {"snpl", "wait"},
}

# "2 triệu" has one digit, so half a unit is 500.000: too far to call it the same amount
MAX_ROUNDING = 0.1

# The assistant saying it did something ("mình đã chuyển…", "Đã mở trả góp…"). Not "nếu bạn
# đã chuyển tiền thì…", which is advice about the user's own past action.
_ACTION_DONE = re.compile(
    r"(?:^|[.!?:]\s*|\b(?:mình|alune|tôi|em)\s+(?:vừa\s+)?)"
    r"đã\s+(?:chuyển|mở|đăng ký|nạp|thanh toán|giải ngân|duyệt)"
)


@dataclass
class VerifyReport:
    blocks: list[AnswerBlock]
    problems: list[str] = field(default_factory=list)
    bad_blocks: set[int] = field(default_factory=set)
    claims_total: int = 0
    claims_grounded: int = 0

    @property
    def ok(self) -> bool:
        return not self.problems

    def kept_blocks(self) -> list[AnswerBlock]:
        """The answer without the blocks that failed."""
        return [b for i, b in enumerate(self.blocks) if i not in self.bad_blocks]


def _numbers(value: Any) -> Iterable[float]:
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        yield float(value)
    elif isinstance(value, str):
        for mention in find_mentions(value):
            yield mention.value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _numbers(item)
    elif isinstance(value, list):
        for item in value:
            yield from _numbers(item)


def evidence_numbers(evidence: Evidence) -> set[float]:
    """Every number an answer may quote from this evidence."""
    values = set(_numbers(evidence.value)) | set(_numbers(evidence.label_vi))
    values |= set(_numbers(evidence.detail))
    return values


def _matches(mention: Mention, allowed: set[float]) -> bool:
    tolerance = mention.tolerance
    if mention.kind == "money":
        tolerance = min(tolerance, MAX_ROUNDING * mention.value)
    tolerance = max(tolerance, 0.5)
    for value in allowed:
        if abs(mention.value - value) <= tolerance:
            return True
        # a ratio stored as 0.19 may be written as 19%
        ratio = mention.kind == "percent" and abs(value) <= 1.5
        if ratio and abs(mention.value - value * 100) <= tolerance:
            return True
    return False


def verify(
    blocks: list[AnswerBlock],
    evidence: dict[str, Evidence],
    recommendation: Recommendation | None = None,
    decision: Decision | None = None,
    scam: ScamResult | None = None,
) -> VerifyReport:
    report = VerifyReport(blocks=blocks)
    for index, block in enumerate(blocks):
        is_claim = bool(find_mentions(block.text) or block.evidence_ids)
        problems = _block_problems(f"block {index + 1}", block, evidence)
        report.claims_total += is_claim
        report.problems += problems
        if problems:
            report.bad_blocks.add(index)
        elif is_claim:
            report.claims_grounded += 1
    report.problems += _recommendation_problems(recommendation, decision, scam)
    return report


def _block_problems(label: str, block: AnswerBlock, evidence: dict[str, Evidence]) -> list[str]:
    """Why one block is not grounded: unknown ids, numbers not in its evidence, a done action."""
    problems = []
    unknown = [eid for eid in block.evidence_ids if eid not in evidence]
    if unknown:
        problems.append(f"{label}: evidence_id không tồn tại: {', '.join(unknown)}")
    cited = [evidence[eid] for eid in block.evidence_ids if eid in evidence]
    problems += _number_problems(label, block, cited)
    if _ACTION_DONE.search(normalise(block.text)):
        problems.append(
            f"{label}: nói như thể đã thực hiện thao tác với tiền; chỉ được đề xuất và "
            "chờ người dùng xác nhận"
        )
    return problems


def _number_problems(label: str, block: AnswerBlock, cited: list[Evidence]) -> list[str]:
    mentions = find_mentions(block.text)
    if mentions and not cited:
        return [f"{label}: có số '{mentions[0].text}' nhưng không trỏ tới evidence nào"]
    allowed: set[float] = set()
    for item in cited:
        allowed |= evidence_numbers(item)
    return [
        f"{label}: số '{m.text}' không khớp evidence {', '.join(block.evidence_ids)}"
        for m in mentions
        if not _matches(m, allowed)
    ]


def _recommendation_problems(
    recommendation: Recommendation | None, decision: Decision | None, scam: ScamResult | None
) -> list[str]:
    """The recommendation must agree with Scam Guard and with the decision of code."""
    if recommendation is None:
        return []
    if scam is not None and scam.risk == "high" and recommendation.type != "block_transfer":
        return ["recommendation phải là block_transfer khi rủi ro lừa đảo cao"]
    kind = recommendation.type
    if decision is not None and kind != "block_transfer":
        allowed = ALLOWED_RECOMMENDATIONS[decision.status]
        if kind not in allowed:
            return [f"recommendation '{kind}' trái với quyết định '{decision.status}' của code"]
    return []
