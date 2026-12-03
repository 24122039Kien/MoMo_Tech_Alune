"""
The purchase plan a student reads first: one conclusion, a few dated steps, the other options.

Computed by code from the decision and the payment options of `credit_plan.py`, never by a
model: the composer only puts the conclusion into words, and the web only renders it
(chia_viec_02_12.md, K1). Every number here comes from an option's evidence, or is a sum of
them that the plan's own evidence lists, so the verifier can check the answer against it.

A savings plan longer than half a year is not a plan for a student: when even the 30% deposit
is that far away, the conclusion says so and the steps aim at a cheaper model instead.
"""

import math
from datetime import date, timedelta

from alune.domain.money import format_vnd
from alune.schemas import (
    Decision,
    Evidence,
    Money,
    PlanOption,
    PurchaseAlternative,
    PurchasePlan,
    PurchasePlanStep,
    WhatIfPath,
)

# The longest savings plan worth proposing, and the check-in on the way when it is too long
HORIZON_WEEKS = 26
CHECKPOINT_WEEKS = 12


def add_months(day: date, months: int) -> date:
    """The same day `months` later, or the month's last day (31/1 + 1 month = 28/2)."""
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    for last in (31, 30, 29, 28):
        try:
            return date(year, month, min(day.day, last))
        except ValueError:
            continue
    raise ValueError(day)  # unreachable: every month has a 28th


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def _weeks_en(n: int) -> str:
    return f"{n} week" if n == 1 else f"{n} weeks"


def _years(weeks: int) -> int:
    return weeks // 52


class _Builder:
    """Collects the steps and every number they show, for the plan's evidence."""

    def __init__(self, amount: Money, item: str, today: date):
        self.amount, self.item, self.today = amount, item, today
        self.steps: list[PurchasePlanStep] = []
        self.numbers: dict[str, int] = {"amount": amount}

    def step(self, when: date, vi: str, en: str, evidence_ids: list[str]) -> None:
        self.steps.append(
            PurchasePlanStep(text_vi=vi, text_en=en, when=when, evidence_ids=evidence_ids)
        )


def build_plan(
    decision: Decision,
    options: list[PlanOption],
    evidence: dict[str, Evidence],
    option_id: str | None,
    item: str | None,
    today: date,
    what_if: list[WhatIfPath] | None = None,
) -> tuple[PurchasePlan, Evidence] | None:
    """The plan for the recommended option, and the evidence of its numbers.

    None when there is no purchase to plan (no options, or nothing recommended).
    """
    chosen = next((o for o in options if o.option_id == option_id), None)
    pay_now = next((o for o in options if o.type == "pay_now"), None)
    if chosen is None or pay_now is None:
        return None
    amount = pay_now.total_cost
    b = _Builder(amount, item or "món này", today)
    spendable = int(_detail(evidence, pay_now).get("spendable_cash", 0))
    b.numbers["spendable_cash"] = spendable

    if chosen.type == "installment":
        odds = evidence.get(f"ev_odds_{amount}_{chosen.months}")
        summary_vi, summary_en = _installment(b, chosen, _detail(evidence, chosen), odds)
    elif chosen.type == "pay_now":
        summary_vi, summary_en = _pay_now(b, chosen, spendable)
    elif chosen.type == "snpl":
        summary_vi, summary_en = _save_first(b, chosen, _detail(evidence, chosen))
    else:
        summary_vi, summary_en = _wait(b, chosen)
    if decision.tier == "T0" and what_if:
        _unlock_step(b, what_if[0], evidence)
    b.steps.sort(key=lambda s: s.when)

    plan_ev = Evidence(
        evidence_id=f"ev_plan_{amount}",
        kind="calculation",
        label_vi=summary_vi,
        value=amount,
        unit="VND",
        detail={"option_id": chosen.option_id, **b.numbers},
    )
    ids = [plan_ev.evidence_id, *chosen.evidence_ids[:1]]
    for s in b.steps:
        s.evidence_ids = [plan_ev.evidence_id, *s.evidence_ids]
    plan = PurchasePlan(
        option_id=chosen.option_id,
        summary_vi=summary_vi,
        summary_en=summary_en,
        steps=b.steps,
        alternatives=[
            _alternative(o, _detail(evidence, o), spendable)
            for o in options
            if o.option_id != chosen.option_id
        ],
        evidence_ids=ids,
    )
    return plan, plan_ev


def _detail(evidence: dict[str, Evidence], option: PlanOption) -> dict:
    ev = evidence.get(option.evidence_ids[0]) if option.evidence_ids else None
    return ev.detail if ev is not None and isinstance(ev.detail, dict) else {}


# ----- the recommended option ----- #


def _odds_text(odds: Evidence | None) -> tuple[str, str]:
    """How likely each month still has the instalment left (alune/insights/affordability.py),
    said after the first installment so the user sees the risk before choosing. An advice: the
    cap on income is the rule that approves the plan."""
    if odds is None or not isinstance(odds.value, int | float):
        return "", ""
    # The curve is rough: never claim 10 in 10
    if odds.value >= 95:
        chance_vi, chance_en = "hơn 9 trên 10", "more than 9 in 10"
    else:
        n = max(1, round(odds.value / 10))
        chance_vi, chance_en = f"khoảng {n} trên 10", f"about {n} in 10"
    detail = odds.detail if isinstance(odds.detail, dict) else {}
    safer = detail.get("suggested_months") if odds.value < 80 else None
    vi = f" Theo mức bạn hay thu và chi, {chance_vi} khả năng tháng nào cũng đủ tiền trả kỳ này."
    en = f" Given your usual income and spending, {chance_en} chances every month covers it."
    if safer:
        vi += f" Chia {safer} kỳ thì chắc hơn."
        en += f" Splitting into {safer} installments is safer."
    return vi, en


def _installment(
    b: _Builder, o: PlanOption, d: dict, odds: Evidence | None = None
) -> tuple[str, str]:
    ev = o.evidence_ids[:1]
    m, n, down = o.monthly_payment, o.months, o.down_payment
    no_fee = not d.get("fee_rate_known", False)
    fee_vi = ", chưa gồm lãi và phí" if no_fee else ""
    fee_en = ", before interest and fees" if no_fee else ""
    b.numbers |= {"monthly": m, "months": n, "down_payment": down, "total_cost": o.total_cost}
    summary_vi = f"Bạn mua được {b.item} nếu trả góp {n} kỳ, mỗi kỳ {format_vnd(m)}{fee_vi}."
    summary_en = f"You can buy this item in {n} installments of {format_vnd(m)}{fee_en}."
    if down > 0:
        b.step(
            b.today,
            f"Trả trước {format_vnd(down)} từ số dư, rồi chọn trả góp {n} kỳ và xác nhận bằng PIN.",
            f"Pay {format_vnd(down)} up front, then choose {n} installments and confirm "
            "with your PIN.",
            ev,
        )
    else:
        b.step(
            b.today,
            f"Chọn trả góp {n} kỳ và xác nhận bằng PIN.",
            f"Choose {n} installments and confirm with your PIN.",
            ev,
        )
    odds_vi, odds_en = _odds_text(odds)
    b.step(
        add_months(b.today, 1),
        f"Trả kỳ đầu {format_vnd(m)}: giữ sẵn khoản này trong ví trước ngày đến hạn.{odds_vi}",
        f"First installment of {format_vnd(m)}: keep it in your wallet before the due "
        f"date.{odds_en}",
        [*ev, odds.evidence_id] if odds_vi and odds else ev,
    )
    if n > 1:
        b.step(
            add_months(b.today, n),
            f"Trả kỳ cuối là xong, tổng cộng {format_vnd(o.total_cost)}.",
            f"Last installment: done, {format_vnd(o.total_cost)} in total.",
            ev,
        )
    return summary_vi, summary_en


def _pay_now(b: _Builder, o: PlanOption, spendable: Money) -> tuple[str, str]:
    left = spendable - b.amount
    b.numbers["left_after"] = left
    b.step(
        b.today,
        f"Thanh toán {format_vnd(b.amount)}; sau đó ví còn {format_vnd(left)} dùng được.",
        f"Pay {format_vnd(b.amount)}; you then have {format_vnd(left)} left to spend.",
        o.evidence_ids[:1],
    )
    return (
        f"Bạn trả thẳng được {b.item}: tiền dùng được sau hóa đơn là {format_vnd(spendable)}.",
        f"You can pay for this item outright: you have {format_vnd(spendable)} to spend "
        "after bills.",
    )


def _save_first(b: _Builder, o: PlanOption, d: dict) -> tuple[str, str]:
    ev = o.evidence_ids[:1]
    weekly, weeks, target = int(d["weekly"]), int(d["weeks"]), int(d["target"])
    b.numbers |= {"weekly": weekly, "weeks": weeks, "target": target}
    b.step(
        b.today,
        f"Tạo heo đất cho {b.item}, mỗi tuần để vào {format_vnd(weekly)}.",
        f"Open a piggy bank for this item and put in {format_vnd(weekly)} every week.",
        ev,
    )
    if weeks > HORIZON_WEEKS:
        return _too_far(b, weekly, weeks, target, ev)
    if weeks >= 4:
        half = math.ceil(weeks / 2)
        b.numbers |= {"half_weeks": half, "half_saved": weekly * half}
        b.step(
            b.today + timedelta(weeks=half),
            f"Giữa chặng: heo đất có khoảng {format_vnd(weekly * half)}.",
            f"Halfway: about {format_vnd(weekly * half)} in the piggy bank.",
            ev,
        )
    rest = b.amount - target
    b.numbers["rest"] = rest
    b.step(
        b.today + timedelta(weeks=weeks),
        f"Đủ {format_vnd(target)} để trả trước; phần còn lại {format_vnd(rest)} mình sẽ tính "
        "lại cách trả lúc đó.",
        f"{format_vnd(target)} saved for the down payment; we'll work out the remaining "
        f"{format_vnd(rest)} then.",
        ev,
    )
    return (
        f"Chưa nên mua {b.item} ngay: để dành {format_vnd(weekly)} mỗi tuần, sau {weeks} tuần "
        f"bạn có {format_vnd(target)} để trả trước.",
        f"Don't buy this item yet: save {format_vnd(weekly)} a week and in {_weeks_en(weeks)} "
        f"you'll have {format_vnd(target)} for the down payment.",
    )


def _too_far(
    b: _Builder, weekly: Money, weeks: int, target: Money, ev: list[str]
) -> tuple[str, str]:
    """Even the deposit is more than half a year away: aim at a cheaper model instead."""
    early, late = weekly * CHECKPOINT_WEEKS, weekly * HORIZON_WEEKS
    b.numbers |= {
        "checkpoint_weeks": CHECKPOINT_WEEKS,
        "checkpoint_saved": early,
        "horizon_weeks": HORIZON_WEEKS,
        "horizon_saved": late,
        "years": _years(weeks),
    }
    b.step(
        b.today + timedelta(weeks=CHECKPOINT_WEEKS),
        f"Sau {CHECKPOINT_WEEKS} tuần heo đất có khoảng {format_vnd(early)}: xem các mẫu "
        "rẻ hơn trong tầm giá này.",
        f"After {CHECKPOINT_WEEKS} weeks you'll have about {format_vnd(early)}: look at "
        "cheaper models in that range.",
        ev,
    )
    b.step(
        b.today + timedelta(weeks=HORIZON_WEEKS),
        f"Sau {HORIZON_WEEKS} tuần có khoảng {format_vnd(late)}: chọn mẫu vừa số tiền này "
        "rồi hỏi lại mình cách trả.",
        f"After {HORIZON_WEEKS} weeks you'll have about {format_vnd(late)}: pick a model "
        "within it and ask me how to pay.",
        ev,
    )
    years = _years(weeks)
    when_vi = f"{weeks} tuần" + (f" (hơn {years} năm)" if years else "")
    when_en = _weeks_en(weeks) + (f" (over {years} years)" if years else "")
    return (
        f"Lúc này chưa nên mua {b.item} {format_vnd(b.amount)}: với {format_vnd(weekly)} mỗi "
        f"tuần, riêng 30% giá ({format_vnd(target)}) đã mất {when_vi}.",
        f"Don't buy this {format_vnd(b.amount)} item for now: at {format_vnd(weekly)} a "
        f"week, even 30% of the price ({format_vnd(target)}) takes {when_en}.",
    )


def _wait(b: _Builder, o: PlanOption) -> tuple[str, str]:
    b.step(
        b.today,
        "Chưa mua; giữ số dư cho hóa đơn và chi tiêu thiết yếu.",
        "Don't buy yet; keep your balance for bills and essentials.",
        o.evidence_ids[:1],
    )
    return (
        f"Lúc này nên hoãn mua {b.item} và giữ tiền cho chi tiêu thiết yếu.",
        "For now, put off this item and keep your money for essentials.",
    )


def _unlock_step(b: _Builder, path: WhatIfPath, evidence: dict[str, Evidence]) -> None:
    """For a user without an installment limit yet: when and how one opens."""
    ev_id = f"ev_whatif_{path.resulting_tier}"
    actions = "; ".join(_lower_first(c.action_vi) for c in path.changes[:2])
    b.numbers["unlock_weeks"] = path.weeks_needed
    b.step(
        b.today + timedelta(weeks=path.weeks_needed),
        f"Mở được hạn mức trả góp nếu bạn: {actions}.",
        "Installments open up if you keep the steps on your Credit page.",
        [ev_id] if ev_id in evidence else [],
    )


# ----- the other options ----- #


def _alternative(o: PlanOption, d: dict, spendable: Money) -> PurchaseAlternative:
    if o.type == "pay_now":
        vi = (
            f"Trả một lần {format_vnd(o.total_cost)}; tiền dùng được sau hóa đơn là "
            f"{format_vnd(spendable)}."
        )
        en = (
            f"Pay {format_vnd(o.total_cost)} at once; you have {format_vnd(spendable)} to "
            "spend after bills."
        )
    elif o.type == "installment":
        vi, en = _installment_text(o, d)
    elif o.type == "snpl":
        weekly, weeks, target = d.get("weekly", 0), d.get("weeks", 0), d.get("target", 0)
        vi = (
            f"Mỗi tuần để {format_vnd(weekly)}, sau {weeks} tuần có {format_vnd(target)} "
            "(30% giá) để trả trước."
        )
        en = (
            f"Save {format_vnd(weekly)} a week; in {_weeks_en(int(weeks))} you have "
            f"{format_vnd(target)} (30% of the price) for the down payment."
        )
    else:
        vi = "Chưa mua lúc này, không phát sinh khoản trả nào."
        en = "Don't buy for now; nothing to pay."
    return PurchaseAlternative(
        option_id=o.option_id,
        title_vi=o.title_vi,
        title_en=_title_en(o),
        description_vi=vi,
        description_en=en,
        affordable=o.affordable,
    )


def _installment_text(o: PlanOption, d: dict) -> tuple[str, str]:
    down_vi = f"Trả trước {format_vnd(o.down_payment)}, " if o.down_payment else ""
    down_en = f"Pay {format_vnd(o.down_payment)} up front, then " if o.down_payment else ""
    vi = f"{down_vi}mỗi kỳ {format_vnd(o.monthly_payment)} trong {o.months} tháng"
    vi = vi[:1].upper() + vi[1:]
    en = f"{down_en}{format_vnd(o.monthly_payment)} a month for {o.months} months"
    if o.affordable:
        return vi + ".", en + "."
    if not d.get("down_payment_affordable", True):
        return (
            vi + ": khoản trả trước lớn hơn số tiền bạn dùng được.",
            en + ": the down payment is more than you can spend.",
        )
    pct, cap = d.get("payment_pct"), d.get("max_pct")
    if pct is not None and cap is not None:
        return (
            vi + f": mỗi kỳ bằng {pct}% thu nhập tháng thấp nhất, quá mức an toàn {cap}%.",
            en + f": {pct}% of your lowest monthly income, above the safe {cap}%.",
        )
    return vi + ": quá sức với thu nhập hiện tại.", en + ": too much for your income."


def _title_en(o: PlanOption) -> str:
    if o.type == "installment":
        return f"{o.months} installments"
    return {
        "pay_now": "Pay outright",
        "snpl": "Save first, then buy",
        "wait": "Wait, keep an emergency fund",
    }.get(o.type, o.title_vi)
