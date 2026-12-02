"""
Evidence Verifier: the hard gate between the composer and the user (implementation_plan.md
13.1, KI-07). Deterministic code, no LLM.

A block of the answer is a claim when it holds a number or cites evidence. It is grounded
when every evidence id it cites exists and every number in its text (amounts, percentages,
counts of months, weeks, installments) matches a value of the evidence it cites, within
the rounding the writer used.

Also checked, for the whole answer:
- the recommendation agrees with the decision computed by code (and with Scam Guard);
- the text never says an action with money was done: the assistant only proposes.

This is the first version written with the agent graph (KI-06b). KI-07 adds more number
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
    tolerance = max(mention.tolerance, 0.5)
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
        label = f"block {index + 1}"
        mentions = find_mentions(block.text)
        is_claim = bool(mentions or block.evidence_ids)
        if is_claim:
            report.claims_total += 1
        failed = False

        unknown = [eid for eid in block.evidence_ids if eid not in evidence]
        if unknown:
            report.problems.append(f"{label}: evidence_id không tồn tại: {', '.join(unknown)}")
            failed = True
        cited = [evidence[eid] for eid in block.evidence_ids if eid in evidence]
        allowed: set[float] = set()
        for item in cited:
            allowed |= evidence_numbers(item)

        for mention in mentions:
            if not cited:
                report.problems.append(
                    f"{label}: có số '{mention.text}' nhưng không trỏ tới evidence nào"
                )
                failed = True
                break
            if not _matches(mention, allowed):
                report.problems.append(
                    f"{label}: số '{mention.text}' không khớp evidence "
                    f"{', '.join(block.evidence_ids)}"
                )
                failed = True

        if _ACTION_DONE.search(normalise(block.text)):
            report.problems.append(
                f"{label}: nói như thể đã thực hiện thao tác với tiền; chỉ được đề xuất và "
                "chờ người dùng xác nhận"
            )
            failed = True

        if failed:
            report.bad_blocks.add(index)
        elif is_claim:
            report.claims_grounded += 1

    if recommendation is not None:
        if scam is not None and scam.risk == "high" and recommendation.type != "block_transfer":
            report.problems.append("recommendation phải là block_transfer khi rủi ro lừa đảo cao")
        elif decision is not None and recommendation.type != "block_transfer":
            allowed_types = ALLOWED_RECOMMENDATIONS[decision.status]
            if recommendation.type not in allowed_types:
                report.problems.append(
                    f"recommendation '{recommendation.type}' trái với quyết định "
                    f"'{decision.status}' của code"
                )
    return report
