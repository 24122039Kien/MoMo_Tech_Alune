"""
ML_IMPL=real: the agent graph's tools on the demo personas' real wallet histories.

- get_features: the six core features and the bill features, each with its transactions;
- score_user: Taiwan bill-repayment model + scorecard + tier policy (ml/scoring/credit.py);
- what_if: the gates that block the next tier, as concrete actions;
- decide, plan_purchase: alune/credit_plan.py, fed with these numbers;
- scam_check: Scam Guard (alune/scam/guard.py).

The histories come from alune/ml/datagen/personas.py (seeded, same as data/personas.json).
"""

from dataclasses import dataclass
from functools import cached_property

from alune.credit_plan import Borrower, PlanningToolbox, feature_evidence
from alune.domain.tool_output import ToolOutput
from alune.ml.datagen.personas import WINDOW, build_all
from alune.ml.features.core import Bill, core_features
from alune.ml.scoring import credit
from alune.schemas import CreditResult, Evidence, FeatureValue, Tier, WhatIfChange, WhatIfPath

# A whole month must pass for a monthly feature to change
WEEKS_PER_MONTH = 4
TIERS: list[Tier] = ["T0", "T1", "T2"]


def _due(bill: dict) -> str:
    return bill["due_date"]


@dataclass(frozen=True)
class _Profile:
    user: Borrower
    core: list[FeatureValue]
    bills: list[FeatureValue]
    score: credit.Score


class MLToolbox(PlanningToolbox):
    @cached_property
    def _profiles(self) -> dict[str, _Profile]:
        out = {}
        for user_id, data in build_all().items():
            bills = [
                Bill(b["bill_id"], b["due_date"], b["paid_date"], b["tx_id"]) for b in data.bills
            ]
            core = core_features(data.transactions, bills, WINDOW)
            bill_feats = credit.bill_features(bills, WINDOW)
            s = credit.score(core, bill_feats)
            v = {f.name: f.value for f in core}
            piggy = data.piggy
            piggy_total = piggy["saved_amount"]
            # Next month's bills: each biller's latest amount (the history only has paid bills)
            latest_bill = {b["biller"]: b["amount"] for b in sorted(data.bills, key=_due)}
            upcoming_bills = sum(latest_bill.values())
            active_goals = (
                ((piggy["goal_name"], piggy["saved_amount"], piggy["goal_amount"]),)
                if piggy["goal_amount"] > 0
                else ()
            )
            by_month_in: dict[str, int] = {}
            by_month_out: dict[str, int] = {}
            for tx in data.transactions:
                if tx.category in {"piggy_in", "piggy_out"}:
                    continue
                m = tx.ts.strftime("%Y-%m")
                if tx.amount > 0:
                    by_month_in[m] = by_month_in.get(m, 0) + tx.amount
                elif tx.amount < 0:
                    by_month_out[m] = by_month_out.get(m, 0) + (-tx.amount)
            avg_in = round(sum(by_month_in.values()) / len(by_month_in)) if by_month_in else 0
            avg_out = round(sum(by_month_out.values()) / len(by_month_out)) if by_month_out else 0
            user = Borrower(
                name=data.persona.display_name,
                balance=data.balance,
                income_min=int(v["income_min_6m"]),
                income_months=int(v["income_months_active"]),
                late_bills=int(v["late_bills_6m"]),
                negative_months=int(v["negative_cashflow_months"]),
                impulse_pct=int(v["impulse_spend_pct"]),
                piggy_deposits=int(v["piggy_deposits_6m"]),
                tier=s.tier,
                pd=s.pd,
                points=s.points,
                piggy_total=piggy_total,
                upcoming_bills=upcoming_bills,
                monthly_income_avg=avg_in,
                monthly_expense_avg=avg_out,
                active_goals=active_goals,
            )
            out[user_id] = _Profile(user, core, bill_feats, s)
        return out

    def _profile(self, user_id: str) -> _Profile:
        try:
            return self._profiles[user_id]
        except KeyError:
            raise ValueError(f"unknown user {user_id!r}") from None

    def _user(self, user_id: str) -> Borrower:
        return self._profile(user_id).user

    def _features(self, user_id: str) -> list[FeatureValue]:
        p = self._profile(user_id)
        return [*p.core, *p.bills]

    def score_user(self, user_id: str) -> ToolOutput:
        p = self._profile(user_id)
        s = p.score
        result = CreditResult(
            tier=s.tier, pd=s.pd, scorecard_points=s.points,
            model_version=credit.MODEL_VERSION, factors=s.factors,
        )  # fmt: skip
        score_ev = Evidence(
            evidence_id="ev_score",
            kind="model_factor",
            label_vi=f"Bậc {s.tier}, khả năng trễ hạn ước tính {credit.pd_label(s.pd)}",
            value=s.tier,
            detail={
                "pd_pct": round(s.pd * 100),
                "scorecard_points": s.points,
                "model": credit.MODEL_VERSION,
                "trained_on": "UCI Taiwan credit card clients (CC BY 4.0): xếp hạng rủi ro, "
                "không phải xác suất của sinh viên Việt Nam",
                "gates_failed": [g.feature for g in s.gates if not g.ok],
                "inputs_out_of_training_range": s.out_of_range,
            },
        )
        features = {f.name: f for f in self._features(user_id)}
        used = [features[f.feature] for f in s.factors]
        return ToolOutput(result, [score_ev, *(feature_evidence(f) for f in used)])

    def what_if(self, user_id: str, target_tier: Tier) -> ToolOutput:
        p = self._profile(user_id)
        u = p.user
        rank = TIERS.index(u.tier)
        if TIERS.index(target_tier) <= rank:
            return ToolOutput([], [])  # already there: no path to show
        # Tiers are climbed one at a time: a T0 user asking for T2 gets the path to T1
        target_tier = TIERS[rank + 1]
        if target_tier == "T2":
            # T2 needs a repayment record on Alune itself, which no persona has yet
            weeks = 12
            changes = [
                WhatIfChange(feature="late_bills_6m", label_vi="Trả đúng hạn", from_value=0,
                             to_value=3, action_vi="Trả đúng hạn 3 kỳ trả góp đầu tiên"),
            ]  # fmt: skip
            detail = {"weeks": weeks, "on_time_payments": 3}
        else:
            changes, months = [], 0
            if u.income_months < credit.MIN_INCOME_MONTHS:
                need = credit.MIN_INCOME_MONTHS - u.income_months
                months = max(months, need)
                changes.append(WhatIfChange(
                    feature="income_months_active", label_vi="Tháng có thu nhập làm thêm",
                    from_value=u.income_months, to_value=credit.MIN_INCOME_MONTHS,
                    action_vi=f"Có thu nhập làm thêm trong {need} tháng liên tiếp nữa",
                ))  # fmt: skip
            if u.negative_months > credit.MAX_NEGATIVE_MONTHS:
                need = u.negative_months - credit.MAX_NEGATIVE_MONTHS
                months = max(months, need)
                changes.append(WhatIfChange(
                    feature="negative_cashflow_months", label_vi="Tháng chi nhiều hơn thu",
                    from_value=u.negative_months, to_value=credit.MAX_NEGATIVE_MONTHS,
                    action_vi=f"Giữ chi tiêu thấp hơn thu nhập trong {need} tháng tới",
                ))  # fmt: skip
            if u.late_bills > credit.MAX_LATE_BILLS:
                months = max(months, 6)
                changes.append(WhatIfChange(
                    feature="late_bills_6m", label_vi="Hóa đơn trễ hạn",
                    from_value=u.late_bills, to_value=credit.MAX_LATE_BILLS,
                    action_vi="Trả mọi hóa đơn đúng hạn trong 6 tháng tới",
                ))  # fmt: skip
            if not changes:  # every gate passes, so the model's probability is the blocker
                months = 6
                changes.append(WhatIfChange(
                    feature="late_bills_6m", label_vi="Hóa đơn trễ hạn",
                    from_value=u.late_bills, to_value=0,
                    action_vi="Trả mọi hóa đơn đúng hạn trong 6 tháng tới",
                ))  # fmt: skip
            weeks = max(months, 1) * WEEKS_PER_MONTH
            detail = {"weeks": weeks, "months": months}
        # The model's inputs (bill repayment) only change if new bills are late, so the
        # estimate stays the current one: the tier moves because the gates pass.
        path = WhatIfPath(changes=changes, weeks_needed=weeks, resulting_tier=target_tier,
                          resulting_pd=p.score.pd)  # fmt: skip
        evidence = Evidence(
            evidence_id=f"ev_whatif_{target_tier}",
            kind="calculation",
            label_vi=f"Lên bậc {target_tier} sau khoảng {weeks} tuần nếu làm theo lộ trình",
            value=weeks,
            unit="weeks",
            detail=detail,
        )
        return ToolOutput([path], [evidence])
