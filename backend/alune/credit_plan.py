"""
The purchase decision and the payment plans, computed by code from a borrower's numbers.

Shared by both toolboxes behind the agents' `Toolbox` interface: the demo one
(alune/demo/toolbox.py, fixed numbers) and the real one (alune/ml/toolbox.py, numbers from
the wallet histories and the credit model). Each supplies the borrower and the features;
this module turns them into a decision, payment options and their evidence.
"""

import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

from alune import clock
from alune.domain.money import ceil_to, floor_to, format_vnd
from alune.domain.tool_output import ToolOutput
from alune.insights import affordability
from alune.insights.forecast import get_forecaster
from alune.insights.stats import day_of
from alune.personas import by_user_id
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

log = logging.getLogger(__name__)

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
    # Extended financial context (defaults preserve 100% backward compatibility)
    piggy_total: Money = 0
    upcoming_bills: Money = 0
    monthly_expense_avg: Money = 0
    monthly_income_avg: Money = 0
    existing_installments: Money = 0
    active_goals: tuple[tuple[str, Money, Money], ...] = ()  # (goal_name, saved, target)
    fee_rate: float | None = None  # None = no interest/fee rate data available


def financial_snapshot(u: Borrower) -> dict:
    """Normalized financial summary to keep calculations separate from the LLM."""
    spendable_cash = max(0, u.balance - u.upcoming_bills)
    total_assets = u.balance + u.piggy_total
    has_cashflow = u.monthly_income_avg > 0 and u.monthly_expense_avg > 0
    monthly_surplus = (
        u.monthly_income_avg - u.monthly_expense_avg - u.existing_installments
        if has_cashflow
        else None
    )
    remaining_limit = max(0, TIER_LIMIT[u.tier] - u.existing_installments * 3)
    return {
        "available_balance": u.balance,
        "piggy_total": u.piggy_total,
        "total_assets": total_assets,
        "upcoming_bills": u.upcoming_bills,
        "spendable_cash": spendable_cash,
        "monthly_income_avg": u.monthly_income_avg,
        "monthly_expense_avg": u.monthly_expense_avg,
        "existing_installments": u.existing_installments,
        "monthly_surplus": monthly_surplus,
        "credit_limit": TIER_LIMIT[u.tier],
        "remaining_limit": remaining_limit,
        "active_goals": [
            {
                "name": name,
                "saved": saved,
                "target": target,
                "remaining": max(0, target - saved),
            }
            for name, saved, target in u.active_goals
        ],
        "fee_rate_known": u.fee_rate is not None,
    }


def financial_context_evidence(u: Borrower) -> Evidence:
    """Aggregated evidence of balance, piggy banks, bills, and cashflow for the verifier."""
    snap = financial_snapshot(u)
    parts = [f"Số dư khả dụng {format_vnd(snap['available_balance'])}"]
    if snap["piggy_total"] > 0:
        parts.append(
            f"heo đất {format_vnd(snap['piggy_total'])} "
            f"(tổng tài sản {format_vnd(snap['total_assets'])}, không tự rút heo đất)"
        )
    if snap["upcoming_bills"] > 0:
        parts.append(
            f"hóa đơn sắp đến hạn {format_vnd(snap['upcoming_bills'])}, "
            f"còn {format_vnd(snap['spendable_cash'])} có thể dùng"
        )
    if snap["existing_installments"] > 0:
        parts.append(f"nghĩa vụ trả góp hiện có {format_vnd(snap['existing_installments'])}/tháng")
    if snap["monthly_surplus"] is not None:
        parts.append(
            f"thu nhập TB {format_vnd(snap['monthly_income_avg'])}/tháng, "
            f"chi TB {format_vnd(snap['monthly_expense_avg'])}/tháng"
        )
    return Evidence(
        evidence_id="ev_financial_context",
        kind="calculation",
        label_vi="; ".join(parts),
        value=snap["spendable_cash"],
        unit="VND",
        detail=snap,
    )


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

    # ----- an advice from the spending forecast ----- #

    def instalment_odds(self, user_id: str, amount: Money) -> ToolOutput:
        """How likely each month still has the instalment left, for each number of instalments
        the app offers. An advice next to the plan: the 30% cap above still decides. Empty when
        the history is too short; it never fails a turn."""
        try:
            data = by_user_id(user_id)
            today = clock.today()
            txs = [t for t in data.transactions if day_of(t) <= today]
            found = affordability.for_tenors(
                txs, today, self._user(user_id).upcoming_bills, amount, get_forecaster()
            )
        except Exception:  # noqa: BLE001 - optional advice: the plan stands without it
            log.warning("instalment_odds unavailable for the plan", exc_info=True)
            return ToolOutput([], [])
        found = [o for o in found if o.probability is not None]
        evidence = [
            Evidence(
                evidence_id=f"ev_odds_{amount}_{o.months}",
                kind="calculation",
                label_vi=o.explain_vi,
                value=round((o.probability or 0) * 100),
                unit="%",
                detail={
                    "months": o.months,
                    "instalment": o.instalment,
                    "monthly_income": o.monthly_income,
                    "bills_next_30d": o.bills_next_30d,
                    "suggested_months": o.suggested_months,
                    "model": o.model,
                },
            )
            for o in found
        ]
        return ToolOutput(found, evidence)

    # ----- decision and plan ----- #

    def decide(self, user_id: str, amount: Money) -> ToolOutput:
        u = self._user(user_id)
        snap = financial_snapshot(u)
        limit = snap["remaining_limit"]
        spendable_cash = snap["spendable_cash"]
        monthly_surplus = snap["monthly_surplus"]
        reasons: list[Reason] = []
        ctx_ev = financial_context_evidence(u)

        if u.tier == "T0":
            status, down = "save_first", 0
            reasons.append(Reason(text_vi="Bạn đang ở bậc T0, vì vậy nên tích lũy trước rồi mới "
                                  "mua trả góp.", evidence_id="ev_score"))  # fmt: skip
            if u.negative_months:
                reasons.append(Reason(
                    text_vi=f"{u.negative_months}/6 tháng gần đây bạn chi nhiều hơn thu.",
                    evidence_id="ev_feat_negative_cashflow_months",
                ))  # fmt: skip
        elif monthly_surplus is not None and monthly_surplus <= 0:
            status, down = "save_first", 0
            reasons.append(
                Reason(
                    text_vi=(
                        "Dòng tiền hàng tháng hiện không còn dư sau chi phí sinh hoạt và nghĩa vụ "
                        "trả góp hiện có, chưa nên phát sinh trả góp mới."
                    ),
                    evidence_id=ctx_ev.evidence_id,
                )
            )
        elif amount <= limit:
            status, down = "approve", 0
            reasons.append(
                Reason(
                    text_vi=f"Bạn có thu nhập đều {u.income_months}/6 tháng.",
                    evidence_id="ev_feat_income_months_active",
                )
            )
            reasons.append(
                Reason(
                    text_vi=(
                        f"Món hàng nằm trong hạn mức dự kiến {format_vnd(limit)} (lưu ý: hạn mức "
                        "dự kiến không đồng nghĩa chắc chắn được đơn vị tín dụng duyệt)."
                    ),
                    evidence_id=f"ev_decide_{amount}",
                )
            )
        else:
            status, down = "counter_offer", amount - limit
            if spendable_cash >= down:
                reasons.append(
                    Reason(
                        text_vi=(
                            f"Món này vượt hạn mức dự kiến {format_vnd(limit)}; phần trả trước "
                            f"tối thiểu {format_vnd(down)} hiện nằm trong số dư khả dụng sau hóa "
                            f"đơn ({format_vnd(spendable_cash)})."
                        ),
                        evidence_id=f"ev_decide_{amount}",
                    )
                )
            else:
                reasons.append(
                    Reason(
                        text_vi=(
                            f"Món này vượt hạn mức dự kiến {format_vnd(limit)}; phần chênh "
                            f"{format_vnd(down)} vượt số dư khả dụng sau hóa đơn "
                            f"({format_vnd(spendable_cash)}), chưa đủ để trả trước nếu không ảnh "
                            "hưởng chi phí thiết yếu hay heo đất."
                        ),
                        evidence_id=f"ev_decide_{amount}",
                    )
                )
        decision = Decision(
            status=status, tier=u.tier, max_limit=limit,
            allowed_tenors=[] if status == "save_first" else TIER_TENORS[u.tier],
            min_down_payment=down, reasons=reasons,
        )  # fmt: skip
        evidence = Evidence(
            evidence_id=f"ev_decide_{amount}",
            kind="calculation",
            label_vi=(
                f"Hạn mức dự kiến: {format_vnd(limit)}; giá món hàng {format_vnd(amount)}; "
                f"số dư khả dụng sau hóa đơn {format_vnd(spendable_cash)}"
            ),
            value=limit,
            unit="VND",
            detail={
                "amount": amount,
                "status": status,
                "min_down_payment": down,
                "spendable_cash": spendable_cash,
                "down_payment_affordable": spendable_cash >= down,
            },
        )
        return ToolOutput(decision, [evidence, ctx_ev])

    def plan_purchase(self, user_id: str, amount: Money, item: str) -> ToolOutput:
        u = self._user(user_id)
        snap = financial_snapshot(u)
        spendable_cash = snap["spendable_cash"]
        monthly_surplus = snap["monthly_surplus"]
        decision: Decision = self.decide(user_id, amount).data
        income_ev = feature_evidence(
            next(f for f in self._features(user_id) if f.name == "income_min_6m")
        )
        ctx_ev = financial_context_evidence(u)
        options: list[PlanOption] = []
        evidence: list[Evidence] = [income_ev, ctx_ev]

        def add(option: PlanOption, label: str, value: Money, detail: dict) -> None:
            ev_id = f"ev_opt_{option.option_id}_{amount}"
            option.evidence_ids = [ev_id, income_ev.evidence_id, ctx_ev.evidence_id]
            options.append(option)
            evidence.append(Evidence(evidence_id=ev_id, kind="calculation", label_vi=label,
                                     value=value, unit="VND", detail=detail))  # fmt: skip

        ratio = (amount / u.income_min) if u.income_min > 0 else 99.0
        # Count only cash available after bills — NEVER withdraw from piggy banks by default
        add(
            PlanOption(
                option_id="pay_now",
                type="pay_now",
                title_vi=f"Trả thẳng {item}",
                monthly_payment=amount,
                months=1,
                total_cost=amount,
                affordable=spendable_cash >= amount,
                payment_to_min_income=round(ratio, 3),
            ),
            f"Số dư khả dụng sau hóa đơn {format_vnd(spendable_cash)} "
            f"(không tính heo đất {format_vnd(u.piggy_total)}); giá {format_vnd(amount)}",
            spendable_cash,
            {
                "price": amount,
                "balance": u.balance,
                "spendable_cash": spendable_cash,
                "piggy_total": u.piggy_total,
            },
        )

        if decision.status != "save_first":
            principal = amount - decision.min_down_payment
            down_ok = spendable_cash >= decision.min_down_payment
            for months in decision.allowed_tenors:
                fee = ceil_to(principal * u.fee_rate) if u.fee_rate is not None else 0
                monthly = ceil_to((principal + fee) / months)
                total_monthly_debt = monthly + u.existing_installments
                ratio = (total_monthly_debt / u.income_min) if u.income_min > 0 else 99.0
                pct = round(ratio * 100)
                # The cap on income is the validated rule. A second gate on the average surplus
                # made the demo's own case (An, 1,8 triệu, 3 kỳ) "not affordable".
                is_affordable = down_ok and (ratio <= MAX_PAYMENT_TO_MIN_INCOME)
                total_cost = monthly * months + decision.min_down_payment
                fee_note = (
                    f"đã gồm phí dự kiến {format_vnd(fee)} ({round(u.fee_rate * 100, 1)}%)"
                    if u.fee_rate is not None
                    else "chỉ tính tiền gốc dự kiến, chưa gồm lãi suất/phí chuyển đổi"
                )
                down_status = (
                    "đủ số dư khả dụng"
                    if down_ok
                    else f"VƯỢT số dư khả dụng {format_vnd(spendable_cash)}"
                )
                down_note = (
                    f"trả trước {format_vnd(decision.min_down_payment)} ({down_status}), "
                    if decision.min_down_payment > 0
                    else ""
                )
                add(
                    PlanOption(
                        option_id=f"inst_{months}",
                        type="installment",
                        title_vi=f"Trả góp {months} kỳ",
                        monthly_payment=monthly,
                        months=months,
                        fee=fee,
                        total_cost=total_cost,
                        down_payment=decision.min_down_payment,
                        affordable=is_affordable,
                        payment_to_min_income=round(ratio, 3),
                    ),
                    f"Trả góp {months} kỳ: {down_note}gốc còn lại {format_vnd(principal)}, "
                    f"mỗi kỳ {format_vnd(monthly)} ({fee_note}), "
                    f"tổng dự kiến {format_vnd(total_cost)}, "
                    f"chiếm {pct}% thu nhập tháng thấp nhất",
                    monthly,
                    {
                        "months": months,
                        "principal": principal,
                        "down_payment": decision.min_down_payment,
                        "down_payment_affordable": down_ok,
                        "fee": fee,
                        "fee_rate_known": u.fee_rate is not None,
                        "total_cost": total_cost,
                        "existing_installments": u.existing_installments,
                        "payment_pct": pct,
                        "max_pct": round(MAX_PAYMENT_TO_MIN_INCOME * 100),
                    },
                )

        target = ceil_to(amount * SNPL_DEPOSIT_SHARE)
        weekly_cap = floor_to(u.income_min * SNPL_SAVE_SHARE / 4) if u.income_min > 0 else 10_000
        if monthly_surplus is not None and monthly_surplus > 0:
            weekly_cap = min(weekly_cap, floor_to(monthly_surplus / 4))
        weekly = max(weekly_cap, 10_000)
        weeks = math.ceil(target / weekly)
        snpl_ratio = round((weekly * 4 / u.income_min) if u.income_min > 0 else 0.0, 3)
        add(
            PlanOption(
                option_id="snpl",
                type="snpl",
                title_vi="Tích lũy trước rồi mới mua",
                monthly_payment=weekly * 4,
                months=math.ceil(weeks / 4),
                total_cost=amount,
                affordable=True,
                payment_to_min_income=snpl_ratio,
            ),
            f"Tích lũy {format_vnd(target)} (30% giá) trong {weeks} tuần, mỗi tuần "
            f"{format_vnd(weekly)}",
            weekly,
            {"target": target, "weeks": weeks, "weekly": weekly, "deposit_pct": 30},
        )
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
