"""
DEMO TOOLBOX: fixed numbers for the golden personas (implementation_plan.md 3.9), used when
ML_IMPL=stub and by the agent graph's tests.

Only the borrower's numbers, the scoring and the what-if paths are demo here. The decision,
the payment plans and Scam Guard are the same code as in real mode (alune/credit_plan.py),
and the real toolbox (alune/ml/toolbox.py) does not depend on this file.

The numbers are invented for the demo but computed by code from a few base facts, so every
number in an answer can be traced to an evidence label.
"""

from alune.credit_plan import Borrower, PlanningToolbox, feature_evidence
from alune.domain.money import format_vnd
from alune.domain.tool_output import ToolOutput
from alune.schemas import (
    CreditResult,
    Evidence,
    Factor,
    FeatureValue,
    Tier,
    WhatIfChange,
    WhatIfPath,
)

MODEL_VERSION = "demo-0"
# Kept here for older imports; the logic lives in alune/credit_plan.py
DemoUser = Borrower

# The money figures below are the persona histories' own (ml/datagen/personas.py), rounded,
# so that a stub answer shows the same numbers as the wallet.
USERS: dict[str, Borrower] = {
    "u_an": Borrower(
        "An",
        2_400_000,
        3_200_000,
        6,
        0,
        0,
        12,
        10,
        "T1",
        0.06,
        642,
        piggy_total=4_500_000,
        upcoming_bills=380_000,
        monthly_income_avg=3_770_000,
        monthly_expense_avg=3_250_000,
        active_goals=(("Laptop", 4_500_000, 15_000_000),),
    ),
    "u_binh": Borrower(
        "Bình",
        900_000,
        1_800_000,
        4,
        1,
        2,
        38,
        1,
        "T0",
        0.22,
        488,
        piggy_total=400_000,
        upcoming_bills=370_000,
        monthly_income_avg=3_210_000,
        monthly_expense_avg=3_560_000,
        active_goals=(("Quỹ dự phòng", 400_000, 5_000_000),),
    ),
    "u_chi": Borrower(
        "Chi",
        650_000,
        1_500_000,
        6,
        0,
        0,
        8,
        4,
        "T0",
        0.12,
        575,
        piggy_total=500_000,
        upcoming_bills=230_000,
        monthly_income_avg=1_760_000,
        monthly_expense_avg=1_670_000,
        active_goals=(("Học phí kỳ sau", 500_000, 3_000_000),),
    ),
}


def _user(user_id: str) -> Borrower:
    try:
        return USERS[user_id]
    except KeyError:
        raise ValueError(f"unknown demo user {user_id!r}") from None


def _tx_ids(user_id: str, feature: str, count: int) -> list[str]:
    return [f"tx_{user_id}_{feature}_{i}" for i in range(1, count + 1)]


class DemoToolbox(PlanningToolbox):
    """Fixed numbers for the three personas (ML_IMPL=stub and the graph tests)."""

    def _user(self, user_id: str) -> Borrower:
        return _user(user_id)

    # ----- features and score ----- #

    def _features(self, user_id: str) -> list[FeatureValue]:
        u = self._user(user_id)
        rows = [
            ("income_months_active", f"{u.income_months}/6 tháng có thu nhập",
             u.income_months, "months", False, u.income_months),
            ("income_min_6m", f"Thu nhập tháng thấp nhất: {format_vnd(u.income_min)}",
             u.income_min, "VND", False, 1),
            ("late_bills_6m", f"{u.late_bills} hóa đơn trễ hạn trong 6 tháng",
             u.late_bills, "bills", True, u.late_bills),
            ("negative_cashflow_months", f"{u.negative_months}/6 tháng chi nhiều hơn thu",
             u.negative_months, "months", True, u.negative_months),
            ("impulse_spend_pct", f"{u.impulse_pct}% chi tiêu là mua sắm bốc đồng",
             u.impulse_pct, "%", True, 3),
            ("piggy_deposits_6m", f"Nạp heo đất {u.piggy_deposits} lần trong 6 tháng",
             u.piggy_deposits, "times", True, u.piggy_deposits),
        ]  # fmt: skip
        return [
            FeatureValue(
                name=name,
                label_vi=label,
                value=value,
                unit=unit,
                controllable=controllable,
                tx_ids=_tx_ids(user_id, name, txs),
                evidence_id=f"ev_feat_{name}",
            )
            for name, label, value, unit, controllable, txs in rows
        ]

    def score_user(self, user_id: str) -> ToolOutput:
        u = self._user(user_id)
        features = {f.name: f for f in self._features(user_id)}
        factors: list[Factor] = []

        def factor(name: str, direction: str, impact: float, sentence: str) -> None:
            f = features[name]
            factors.append(
                Factor(
                    feature=name,
                    label_vi=f.label_vi,
                    direction="+" if direction == "+" else "-",
                    impact=impact,
                    sentence_vi=sentence,
                    evidence_id=f.evidence_id,
                )
            )

        if u.income_months == 6:
            factor("income_months_active", "+", 0.31, "Bạn có thu nhập đều 6/6 tháng.")
        else:
            factor("income_months_active", "-", 0.24,
                   f"Chỉ {u.income_months}/6 tháng có thu nhập.")  # fmt: skip
        if u.late_bills == 0:
            factor("late_bills_6m", "+", 0.22, "Không có hóa đơn nào trễ hạn trong 6 tháng.")
        else:
            factor("late_bills_6m", "-", 0.18,
                   f"Có {u.late_bills} hóa đơn trễ hạn trong 6 tháng.")  # fmt: skip
        if u.negative_months:
            factor("negative_cashflow_months", "-", 0.27,
                   f"{u.negative_months}/6 tháng bạn chi nhiều hơn thu.")  # fmt: skip
        if u.impulse_pct >= 25:
            factor("impulse_spend_pct", "-", 0.15,
                   f"{u.impulse_pct}% chi tiêu là mua sắm bốc đồng.")  # fmt: skip
        factors.sort(key=lambda f: f.impact, reverse=True)

        result = CreditResult(
            tier=u.tier, pd=u.pd, scorecard_points=u.points,
            model_version=MODEL_VERSION, factors=factors,
        )  # fmt: skip
        score_ev = Evidence(
            evidence_id="ev_score",
            kind="model_factor",
            label_vi=f"Bậc {u.tier}, khả năng trễ hạn ước tính {round(u.pd * 100)}%",
            value=u.tier,
            detail={"pd_pct": round(u.pd * 100), "scorecard_points": u.points},
        )
        used = [features[f.feature] for f in factors]
        return ToolOutput(result, [score_ev, *(feature_evidence(f) for f in used)])

    def what_if(self, user_id: str, target_tier: Tier) -> ToolOutput:
        u = self._user(user_id)
        if target_tier == "T1":
            weekly, weeks = 100_000, 6
            changes = [
                WhatIfChange(feature="piggy_deposits_6m", label_vi="Nạp heo đất",
                             from_value=u.piggy_deposits, to_value=u.piggy_deposits + weeks,
                             action_vi=f"Nạp heo đất {format_vnd(weekly)} mỗi tuần trong "
                                       f"{weeks} tuần"),
                WhatIfChange(feature="impulse_spend_pct", label_vi="Chi tiêu bốc đồng",
                             from_value=u.impulse_pct, to_value=min(u.impulse_pct, 20),
                             action_vi="Giữ mua sắm bốc đồng dưới 20% chi tiêu"),
            ]  # fmt: skip
            detail = {"weekly_piggy": weekly, "weeks": weeks, "impulse_target_pct": 20}
            pd = 0.11
        else:
            weeks = 12
            changes = [
                WhatIfChange(feature="late_bills_6m", label_vi="Trả đúng hạn",
                             from_value=0, to_value=3,
                             action_vi="Trả đúng hạn 3 kỳ trả góp đầu tiên"),
            ]  # fmt: skip
            detail = {"weeks": weeks, "on_time_payments": 3}
            pd = 0.04
        path = WhatIfPath(changes=changes, weeks_needed=weeks, resulting_tier=target_tier,
                          resulting_pd=pd)  # fmt: skip
        evidence = Evidence(
            evidence_id=f"ev_whatif_{target_tier}",
            kind="calculation",
            label_vi=f"Lên bậc {target_tier} sau khoảng {weeks} tuần nếu làm theo lộ trình",
            value=weeks,
            unit="weeks",
            detail=detail,
        )
        return ToolOutput([path], [evidence])
