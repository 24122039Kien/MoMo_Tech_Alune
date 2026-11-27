"""
DEMO TOOLBOX: fixed data for the golden personas (implementation_plan.md 3.9), so the agent
graph runs end to end before the real parts exist (mock-first, section 0).

To be replaced, behind the same `Toolbox` interface, by:
- features, score, decide, what_if: Tu's ML service (TU-01 stub, then the real model);
- plan_purchase: the plan calculator (KI-05);
- scam_check: Scam Guard (KI-08). The rules below are a minimal placeholder.

The numbers are invented for the demo but computed by code from a few base facts, so every
number in an answer can be traced to an evidence label.
"""

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass

from alune.domain.money import ceil_to, floor_to, format_vnd
from alune.llm.tools import ToolOutput
from alune.schemas import (
    CreditResult,
    Decision,
    Evidence,
    Factor,
    FeatureValue,
    Money,
    PlanOption,
    Reason,
    SafeAlternative,
    ScamResult,
    ScamSignal,
    ScamType,
    Tier,
    WhatIfChange,
    WhatIfPath,
)

MODEL_VERSION = "demo-0"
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
class DemoUser:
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


USERS: dict[str, DemoUser] = {
    "u_an": DemoUser("An", 2_400_000, 3_200_000, 6, 0, 0, 12, 10, "T1", 0.06, 642),
    "u_binh": DemoUser("Bình", 900_000, 1_800_000, 4, 1, 2, 38, 1, "T0", 0.22, 488),
    "u_chi": DemoUser("Chi", 650_000, 1_500_000, 6, 0, 0, 8, 4, "T0", 0.12, 575),
}


def _user(user_id: str) -> DemoUser:
    try:
        return USERS[user_id]
    except KeyError:
        raise ValueError(f"unknown demo user {user_id!r}") from None


def _tx_ids(user_id: str, feature: str, count: int) -> list[str]:
    return [f"tx_{user_id}_{feature}_{i}" for i in range(1, count + 1)]


class DemoToolbox:
    # ----- features and score ----- #

    def _features(self, user_id: str) -> list[FeatureValue]:
        u = _user(user_id)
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

    def get_features(self, user_id: str) -> ToolOutput:
        features = self._features(user_id)
        return ToolOutput(features, [_feature_evidence(f) for f in features])

    def score_user(self, user_id: str) -> ToolOutput:
        u = _user(user_id)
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
        return ToolOutput(result, [score_ev, *(_feature_evidence(f) for f in used)])

    # ----- decision and plan ----- #

    def decide(self, user_id: str, amount: Money) -> ToolOutput:
        u = _user(user_id)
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
        u = _user(user_id)
        decision: Decision = self.decide(user_id, amount).data
        income_ev = _feature_evidence(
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

    def what_if(self, user_id: str, target_tier: Tier) -> ToolOutput:
        u = _user(user_id)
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

    # ----- scam (placeholder for KI-08) ----- #

    def scam_check(self, user_id: str, text: str) -> ToolOutput:
        _user(user_id)
        text = unicodedata.normalize("NFC", text)
        check_id = "sc_" + hashlib.sha1(text.encode()).hexdigest()[:10]
        signals: list[ScamSignal] = []
        for code, pattern, reason in SCAM_RULES:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                signals.append(ScamSignal(source="rule", code=code, quote=match.group(0),
                                          reason_vi=reason))  # fmt: skip
        codes = {s.code for s in signals}
        scam_type: ScamType = next((t for c, t in SCAM_TYPE_BY_CODE if c in codes), "none")
        if scam_type == "none" and signals:
            scam_type = "other"
        severe = codes & {"ADVANCE_FEE", "AUTHORITY", "OTP"}
        risk = "high" if severe or len(signals) >= 3 else "medium" if signals else "low"
        evidence = [
            Evidence(evidence_id=f"ev_scam_{check_id}_{i}", kind="scam_signal",
                     label_vi=f"“{s.quote}”: {s.reason_vi}", value=s.code)
            for i, s in enumerate(signals, 1)
        ]  # fmt: skip
        result = ScamResult(
            check_id=check_id,
            risk=risk,
            score=round(min(0.98, 0.3 + 0.22 * len(signals)), 2) if signals else 0.05,
            scam_type=scam_type,
            signals=signals,
            advice_vi=SCAM_ADVICE[risk],
            safe_alternatives=SAFE_ALTERNATIVES if risk != "low" else [],
            evidence_ids=[e.evidence_id for e in evidence],
        )
        return ToolOutput(result, evidence)


def _feature_evidence(f: FeatureValue) -> Evidence:
    return Evidence(evidence_id=f.evidence_id, kind="feature", label_vi=f.label_vi,
                    value=f.value, unit=f.unit, tx_ids=f.tx_ids)  # fmt: skip


SCAM_RULES: list[tuple[str, str, str]] = [
    ("ADVANCE_FEE",
     r"phí\s+(?:hồ\s+sơ|giải\s+ngân|bảo\s+hiểm\s+khoản\s+vay|mở\s+khóa|xác\s+minh)",
     "Bên cho vay hợp pháp không thu phí trước khi giải ngân."),
    ("INSTANT_APPROVAL",
     r"duyệt\s+(?:trong\s+)?\d+\s+phút|duyệt\s+ngay|không\s+cần\s+thẩm\s+định",
     "Hứa duyệt siêu nhanh, không thẩm định là chiêu quen của app vay lừa đảo."),
    ("PAY_TO_ACCOUNT",
     r"chuyển[^.\n]{0,40}?(?:vào|qua)\s+(?:stk|số\s+tài\s+khoản|tài\s+khoản)",
     "Bị yêu cầu chuyển tiền vào tài khoản cá nhân trước khi nhận được gì."),
    ("AUTHORITY",
     r"công\s+an|viện\s+kiểm\s+sát|tòa\s+án|chứng\s+minh\s+(?:vô\s+tội|trong\s+sạch)",
     "Cơ quan chức năng không làm việc qua điện thoại và không yêu cầu chuyển tiền."),
    ("JOB_TASK",
     r"việc\s+nhẹ\s+lương\s+cao|làm\s+nhiệm\s+vụ|nhận\s+hoa\s+hồng",
     "Việc làm thật không bắt bạn nạp tiền để nhận lương hay hoa hồng."),
    ("LINK", r"https?://\S+|bit\.ly/\S+",
     "Đường link lạ có thể là trang giả để lấy thông tin đăng nhập."),
    ("OTP", r"\bOTP\b|mã\s+xác\s+(?:thực|nhận)",
     "Không ai được phép hỏi mã OTP của bạn, kể cả nhân viên ví."),
    ("URGENCY", r"gấp|ngay\s+lập\s+tức|trong\s+hôm\s+nay|kẻo\s+mất",
     "Giục gấp để bạn không kịp kiểm tra là dấu hiệu thường gặp."),
]  # fmt: skip
SCAM_TYPE_BY_CODE: list[tuple[str, ScamType]] = [
    ("AUTHORITY", "impersonation_authority"),
    ("ADVANCE_FEE", "advance_fee_loan"),
    ("JOB_TASK", "job_scam"),
    ("LINK", "phishing_link"),
]
SCAM_ADVICE = {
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
