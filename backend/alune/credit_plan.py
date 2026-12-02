"""
The purchase decision and the payment plans, computed by code from a borrower's numbers.

Shared by both toolboxes behind the agents' `Toolbox` interface: the demo one
(alune/demo/toolbox.py, fixed numbers) and the real one (alune/ml/toolbox.py, numbers from
the wallet histories and the credit model). Each supplies the borrower and the features;
this module turns them into a decision, payment options and their evidence.
"""

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

from alune.domain.money import ceil_to, floor_to, format_vnd
from alune.domain.tool_output import ToolOutput
from alune.scam import guard
from alune.schemas import (
    Decision,
    Evidence,
    FeatureValue,
    Money,
    PlanOption,
    Reason,
    Tier,
)

TIER_LIMIT: dict[str, Money] = {"T0": 0, "T1": 3_000_000, "T2": 8_000_000}
TIER_TENORS: dict[str, list[int]] = {"T0": [], "T1": [3], "T2": [3, 6]}
# Responsible lending: a monthly payment above this share of the LOWEST monthly income of
# the last 6 months is not affordable (plan.md 4.4)
MAX_PAYMENT_TO_MIN_INCOME = 0.30
# Save-first: put this share of the price aside before buying, at most this share of the
# lowest monthly income per month (4 weeks a month, stated in the evidence)
SNPL_DEPOSIT_SHARE = 0.30
SNPL_SAVE_SHARE = 0.30


@dataclass(frozen=True)
class Borrower:
    """The numbers a decision needs about one user."""

    name: str
    balance: Money
    income_min: Money
    income_months: int
    late_bills: int
    negative_months: int
    impulse_pct: int
    piggy_deposits: int
    tier: Tier
    pd: float
    points: int


class PlanningToolbox(ABC):
    """`decide`, `plan_purchase`, `get_features` and `scam_check` for any source of numbers.

    Subclasses say who the borrower is and what the features are, and score them.
    """

    @abstractmethod
    def _user(self, user_id: str) -> Borrower: ...

    @abstractmethod
    def _features(self, user_id: str) -> list[FeatureValue]: ...

    def get_features(self, user_id: str) -> ToolOutput:
        features = self._features(user_id)
        return ToolOutput(features, [feature_evidence(f) for f in features])

    # ----- decision and plan ----- #

    def decide(self, user_id: str, amount: Money) -> ToolOutput:
        u = self._user(user_id)
        limit = TIER_LIMIT[u.tier]
        reasons: list[Reason] = []
        if u.tier == "T0":
            status, down = "save_first", 0
            reasons.append(Reason(text_vi="Bạn đang ở bậc T0, vì vậy nên tích lũy trước rồi mới "
                                  "mua trả góp.", evidence_id="ev_score"))  # fmt: skip
            if u.negative_months:
                reasons.append(Reason(
                    text_vi=f"{u.negative_months}/6 tháng gần đây bạn chi nhiều hơn thu.",
                    evidence_id="ev_feat_negative_cashflow_months",
                ))  # fmt: skip
        elif amount <= limit:
            status, down = "approve", 0
            reasons.append(Reason(text_vi=f"Bạn có thu nhập đều {u.income_months}/6 tháng.",
                                  evidence_id="ev_feat_income_months_active"))  # fmt: skip
            reasons.append(Reason(text_vi=f"Hạn mức bậc {u.tier} là {format_vnd(limit)}.",
                                  evidence_id=f"ev_decide_{amount}"))  # fmt: skip
        else:
            status, down = "counter_offer", amount - limit
            reasons.append(Reason(
                text_vi=f"Món này vượt hạn mức {format_vnd(limit)} của bậc {u.tier}.",
                evidence_id=f"ev_decide_{amount}",
            ))  # fmt: skip
        decision = Decision(
            status=status, tier=u.tier, max_limit=limit,
            allowed_tenors=[] if status == "save_first" else TIER_TENORS[u.tier],
            min_down_payment=down, reasons=reasons,
        )  # fmt: skip
        evidence = Evidence(
            evidence_id=f"ev_decide_{amount}",
            kind="calculation",
            label_vi=f"Hạn mức bậc {u.tier}: {format_vnd(limit)}; món hàng {format_vnd(amount)}",
            value=limit,
            unit="VND",
            detail={"amount": amount, "status": status, "min_down_payment": down},
        )
        return ToolOutput(decision, [evidence])

    def plan_purchase(self, user_id: str, amount: Money, item: str) -> ToolOutput:
        u = self._user(user_id)
        decision: Decision = self.decide(user_id, amount).data
        income_ev = feature_evidence(
            next(f for f in self._features(user_id) if f.name == "income_min_6m")
        )
        options: list[PlanOption] = []
        evidence: list[Evidence] = [income_ev]

        def add(option: PlanOption, label: str, value: Money, detail: dict) -> None:
            ev_id = f"ev_opt_{option.option_id}_{amount}"
            option.evidence_ids = [ev_id, income_ev.evidence_id]
            options.append(option)
            evidence.append(Evidence(evidence_id=ev_id, kind="calculation", label_vi=label,
                                     value=value, unit="VND", detail=detail))  # fmt: skip

        ratio = amount / u.income_min
        add(
            PlanOption(option_id="pay_now", type="pay_now", title_vi=f"Trả thẳng {item}",
                       monthly_payment=amount, months=1, total_cost=amount,
                       affordable=u.balance >= amount, payment_to_min_income=round(ratio, 3)),
            f"Số dư hiện tại {format_vnd(u.balance)}; giá {format_vnd(amount)}",
            u.balance, {"price": amount, "balance": u.balance},
        )  # fmt: skip

        if decision.status != "save_first":
            principal = amount - decision.min_down_payment
            for months in decision.allowed_tenors:
                monthly = ceil_to(principal / months)
                ratio = monthly / u.income_min
                pct = round(ratio * 100)
                add(
                    PlanOption(
                        option_id=f"inst_{months}", type="installment",
                        title_vi=f"Trả góp {months} kỳ", monthly_payment=monthly,
                        months=months, total_cost=monthly * months + decision.min_down_payment,
                        down_payment=decision.min_down_payment,
                        affordable=ratio <= MAX_PAYMENT_TO_MIN_INCOME,
                        payment_to_min_income=round(ratio, 3),
                    ),
                    f"Trả góp {months} kỳ: {format_vnd(monthly)}/tháng, bằng {pct}% thu nhập "
                    f"tháng thấp nhất",
                    monthly,
                    {"months": months, "down_payment": decision.min_down_payment,
                     "payment_pct": pct, "max_pct": round(MAX_PAYMENT_TO_MIN_INCOME * 100)},
                )  # fmt: skip

        target = ceil_to(amount * SNPL_DEPOSIT_SHARE)
        weekly = max(floor_to(u.income_min * SNPL_SAVE_SHARE / 4), 10_000)
        weeks = math.ceil(target / weekly)
        add(
            PlanOption(option_id="snpl", type="snpl", title_vi="Tích lũy trước rồi mới mua",
                       monthly_payment=weekly * 4, months=math.ceil(weeks / 4),
                       total_cost=amount, affordable=True,
                       payment_to_min_income=round(weekly * 4 / u.income_min, 3)),
            f"Tích lũy {format_vnd(target)} (30% giá) trong {weeks} tuần, mỗi tuần "
            f"{format_vnd(weekly)}",
            weekly,
            {"target": target, "weeks": weeks, "weekly": weekly, "deposit_pct": 30},
        )  # fmt: skip
        add(
            PlanOption(option_id="wait", type="wait", title_vi="Hoãn mua, giữ quỹ dự phòng",
                       monthly_payment=0, months=0, total_cost=0, affordable=True,
                       payment_to_min_income=0.0),
            "Hoãn mua: không phát sinh khoản trả nào",
            0, {},
        )  # fmt: skip
        return ToolOutput(options, evidence)

    # ----- scam ----- #

    def scam_check(self, user_id: str, text: str) -> ToolOutput:
        self._user(user_id)
        return guard.scam_check(text)


def feature_evidence(f: FeatureValue) -> Evidence:
    return Evidence(evidence_id=f.evidence_id, kind="feature", label_vi=f.label_vi,
                    value=f.value, unit=f.unit, tx_ids=f.tx_ids)  # fmt: skip
