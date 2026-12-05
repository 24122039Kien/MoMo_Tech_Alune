"""
Everyday money questions answered by code: where the money went, how much is left to spend,
which bills are coming, how to save for a goal.

No model is involved: the numbers are sums over the session's own transactions (including
what the user just wrote down), and each answer cites them as evidence. Questions about
buying, credit or scams are left to the agent graph.
"""

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from alune import clock
from alune.domain.categories import CATEGORY_EN, CATEGORY_VI
from alune.domain.money import format_vnd, parse_amount
from alune.domain.text import fold_vi
from alune.intent import rules_route
from alune.schemas import AnswerBlock, Evidence, SafeToSpend, Transaction
from alune.wallet import WalletView

# Without a regular allowance to wait for, plan the balance over two weeks
DEFAULT_HORIZON_DAYS = 14
# Money moved into the piggy bank is saved, not spent
NOT_SPENDING = {"piggy_in", "piggy_out"}

# Regexes run on accent-folded text (fold_vi) to handle missing diacritics and abbreviations
# (dc, bn, ko)
_SAVE = re.compile(r"de danh|tiet kiem|danh dum|gom|\bsave\b")
_DURATION = re.compile(
    r"(\d{1,3}|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (tuan|thang|weeks?|months?)"
)
_COUNT = {
    "mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9,
    "muoi": 10,
}  # fmt: skip
# Every verb is a whole word: "chi" is not in "chieu" or "chiec", "thu" not in "thue",
# and "tieu" in "muc tieu" is a goal, not spending
_SPEND_VERB = r"(?<!\w)(?<!muc )(?:chi|tieu|xai)(?!\w)"
_HOW_MUCH = r"(?:bao nhieu|\bbn\b)"
_SAFE = re.compile(
    rf"(?<!\w)con (?:duoc |dc |co the )?{_SPEND_VERB}|{_SPEND_VERB} (?:duoc|dc|them) {_HOW_MUCH}|"
    rf"(?<!\w)(?:duoc|dc|nen) (?:tieu|xai) {_HOW_MUCH}|"
    r"how much (?:can|should) i (?:still )?spend|safe to spend|left to spend|"
    r"spend (?:per|a|each) day|daily (?:limit|budget)"
)
_BILLS = re.compile(
    r"(?<!\w)sap (?:toi |den )?(?:minh |toi |tui |em )?(?:phai )?"
    r"(?:dong|tra|thanh toan)(?! truoc| gop)(?!\w)|"
    r"(?<!\w)(?:dong|tra|thanh toan) (?:khoan|hoa don) (?:nao|gi)(?!\w)|"
    rf"(?<!\w)hoa don(?!\w).*(?<!\w)(?:nao|gi|sap|{_HOW_MUCH}|den han)(?!\w)|"
    r"(?<!\w)khoan (?:nao|gi)(?!\w).*(?<!\w)(?:dong|den han)(?!\w)|"
    r"\bbills?\b.*\b(?:due|coming|upcoming|soon|pay)\b|\bupcoming bills?\b|"
    r"what (?:do|should) i (?:have to )?pay"
)
_INCOME = re.compile(
    rf"(?<!\w)(?:thu nhap|thu duoc|thu dc|nhan duoc|nhan dc|kiem duoc|kiem dc|thu)(?!\w).*(?<!\w){_HOW_MUCH}(?!\w)|"  # noqa: E501
    r"how much (?:did|have) i (?:earn|receive|get|make)|\bmy income\b"
)
_SPENT = re.compile(
    rf"{_SPEND_VERB}(?! phi ho so).*(?<!\w)(?:{_HOW_MUCH}|(?:viec |cai )?gi|nhieu nhat|dau|"
    r"nhieu qua|qua nhieu|qua tay|boc dong|hoang)(?!\w)|"
    rf"(?<!\w)(?:{_HOW_MUCH}|nhieu nhat)(?!\w).*{_SPEND_VERB}|(?<!\w)tien(?!\w).*di dau|"
    rf"(?<!\w)(?:het|ton|mat) {_HOW_MUCH}(?!\w)|"
    r"(?<!\w)(?:xem|tong|thong ke) chi tieu|(?<!\w)chi tieu (?:thang|tuan|hom)|"
    r"(?:what|where) did i spend|spen[dt] (?:the )?most|how much (?:did|have) i spen[dt]|"
    r"\bmy spending\b|where (?:did|does) my money go"
)
# "tiêu lố chưa", "chi vượt chưa": a yes or no, from spending against income
_OVERSPENT = re.compile(
    rf"{_SPEND_VERB}\s+(?:co\s+)?(?:bi\s+)?(?:lo|qua da|vuot)(?!\w)|"
    rf"{_SPEND_VERB}(?!\w).*(?<!\w)(?:lo|vuot)\s+(?:chua|khong|ko)(?!\w)|"
    r"\b(?:did|do|have|am)\s+i\b.*\b(?:overspen[dt]\w*|spen[dt]\w*\s+too\s+much)"
)
# "sao tháng nào mình cũng hết tiền": answered with the last three months
_BROKE = re.compile(
    r"(?<!\w)(?:sao|vi sao|tai sao)(?!\w).*(?<!\w)(?:het|chay|thieu)\s+(?:sach\s+)?tien(?!\w)|"
    r"\bwhy\b.*\b(?:broke|(?:out\s+of|run\w*\s+out\s+of|no)\s+money)\b"
)
# "chuyển giúp mình 200k vào heo đất": a request for a money action. The verb starts the
# message or asks for help, so "muốn để dành…" and "có nên bỏ heo…?" are not caught
_DEPOSIT = re.compile(
    r"^(?:please\s+|can\s+you\s+)?(?:add|put|move|transfer|deposit|send)\b(?!.*\bfrom\b).*"
    r"\bpiggy\b|"
    r"^(?!.*(?<!\w)(?:rut|dung|co nen|dap)(?!\w))"
    r"(?:.*(?<!\w)(?:chuyen|nap|bo|gui)\s+(?:giup|ho|dum|gium)(?!\w)|"
    r"\s*(?:(?:alune|ban)\s+(?:oi\s+)?)?(?:hay\s+)?(?:chuyen|nap|bo|gui)(?!\w)).*"
    r"(?<!\w)(?:heo dat|vao (?:con )?heo)(?!\w)"
)
NEXT_AFTER_SPENT = (
    'Muốn kiểm soát tốt hơn, bạn hỏi mình "Tuần này mình còn được tiêu bao nhiêu?" để biết '
    "mức chi an toàn mỗi ngày nhé."
)
NEXT_AFTER_SPENT_EN = (
    'To keep it under control, ask me "How much can I still spend this week?" to see a safe '
    "daily amount."
)
_BALANCE = re.compile(
    rf"so du|con {_HOW_MUCH} tien|trong vi con|\bbalance\b|how much (?:money )?(?:is )?in my wallet"
)
_CATEGORY = [
    ("food", r"an uong|\ban\b|ca phe|cafe|tra sua|food|eating|coffee|drinks?"),
    ("transport", r"di chuyen|di lai|xang|\bxe\b|transport|travel|fuel|\bbus\b"),
    ("shopping", r"mua sam|quan ao|shopping|clothes"),
    ("entertainment", r"giai tri|xem phim|game|entertainment|movies?"),
    ("bill_utility", r"dien nuoc|tien nha|utilit\w*|electricity|water|\brent\b"),
    ("bill_phone", r"dien thoai|cuoc|\bphone\b"),
    ("tuition", r"hoc phi|tuition"),
]
MONTH_EN = [
    "", "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
]  # fmt: skip


# The demo billers have generic names: shown in English in English mode
BILLER_EN = {
    "Nhà mạng di động": "Mobile carrier",
    "Điện nước phòng trọ": "Room electricity & water",
}


def _biller(name: str, en: bool) -> str:
    return BILLER_EN.get(name, name) if en else name


def _cat(category: str, en: bool) -> str:
    return CATEGORY_EN.get(category, "Other") if en else CATEGORY_VI.get(category, "Khác")


@dataclass
class SpendingAnswer:
    blocks: list[AnswerBlock]
    evidence: list[Evidence]


def _day(t: Transaction) -> date:
    return clock.aware(t.ts).astimezone(clock.VN).date()


def _period(text: str, today: date, en: bool = False) -> tuple[date, date, str]:
    if "hom qua" in text or "yesterday" in text:
        day = today - timedelta(days=1)
        return day, day, "Yesterday" if en else "Hôm qua"
    if "hom nay" in text or "today" in text:
        return today, today, "Today" if en else "Hôm nay"
    if "tuan truoc" in text or "last week" in text:
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6), "Last week" if en else "Tuần trước"
    if "tuan" in text or "week" in text:
        return today - timedelta(days=today.weekday()), today, "This week" if en else "Tuần này"
    if "thang truoc" in text or "last month" in text:
        end = today.replace(day=1) - timedelta(days=1)
        label = f"In {MONTH_EN[end.month]}" if en else f"Tháng {end.month}"
        return end.replace(day=1), end, label
    return (
        today.replace(day=1),
        today,
        f"In {MONTH_EN[today.month]}" if en else f"Tháng {today.month}",
    )


def safe_to_spend(view: WalletView, today: date) -> SafeToSpend:
    """80% of (balance - bills due) spread over at least 14 days.

    The 14-day floor keeps the daily amount from spiking when payday is close.
    """
    family = [t for t in view.data.transactions if t.category == "income_family"]
    until = today + timedelta(days=DEFAULT_HORIZON_DAYS)
    if family:
        usual = min(_day(max(family, key=lambda t: clock.aware(t.ts))).day, 28)
        month = today.replace(day=usual)
        if month <= today:
            month = (today.replace(day=1) + timedelta(days=32)).replace(day=usual)
        until = month
    raw_days = max(1, (until - today).days)
    # Always spread over at least 14 days and keep a 20% safety buffer,
    # to avoid suggesting overly high daily spending right before payday
    days = max(raw_days, DEFAULT_HORIZON_DAYS)
    if days > raw_days:
        until = today + timedelta(days=days)
    bills = sum(b.amount for b in view.upcoming_bills(today) if b.due_date <= until)
    spendable = max(0, (view.balance - bills) * 4 // 5)  # 80%, in whole VND
    per_day = spendable // days // 1_000 * 1_000
    return SafeToSpend(
        per_day=per_day, days=days, until=until, balance=view.balance, bills_total=bills
    )


def _money_evidence(
    evidence_id: str, label: str, value: int, txs: list[Transaction], detail: dict | None = None
) -> Evidence:
    return Evidence(
        evidence_id=evidence_id,
        kind="transactions" if txs else "calculation",
        label_vi=label,
        value=value,
        unit="VND",
        tx_ids=[t.tx_id for t in txs],
        detail=detail or {},
    )


def _spent(view: WalletView, text: str, today: date, en: bool = False) -> SpendingAnswer:
    start, end, label = _period(text, today, en)
    spent = [
        t
        for t in view.transactions()
        if t.amount < 0 and start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    wanted = next((c for c, p in _CATEGORY if re.search(rf"(?<!\w)(?:{p})(?!\w)", text)), None)
    if wanted:
        spent = [t for t in spent if t.category == wanted]
    if en:
        name = f" on {_cat(wanted, en).lower()}" if wanted else ""
    else:
        name = f" cho {CATEGORY_VI[wanted].lower()}" if wanted else ""
    if not spent:
        empty = (
            f"{label}, I don't see any spending{name}."
            if en
            else f"{label} mình chưa thấy khoản chi nào{name}."
        )
        return SpendingAnswer([AnswerBlock(text=empty)], [])
    total = -sum(t.amount for t in spent)
    days_elapsed = max(1, (min(end, today) - start).days + 1)
    avg_per_day = round(total / days_elapsed)
    avg_per_tx = round(total / len(spent))
    # One day has no "per day" average, and a share of one category is always 100%
    one_day = days_elapsed == 1
    per_day_vi = "" if one_day else f"{format_vnd(avg_per_day)}/ngày, "
    per_day_en = "" if one_day else f"{format_vnd(avg_per_day)}/day, "
    period_id = f"{start.isoformat()}_{end.isoformat()}"
    evidence = [
        _money_evidence(
            f"ev_spend_{wanted or 'all'}_{period_id}",
            f"{label}: {len(spent)} expense(s){name}"
            if en
            else f"{label}: {len(spent)} khoản chi{name}",
            total,
            spent,
            {
                "count": len(spent),
                "days_elapsed": days_elapsed,
                "avg_per_day": avg_per_day,
                "avg_per_tx": avg_per_tx,
            },
        )
    ]
    blocks = [
        AnswerBlock(
            text=(
                f"{label}, you spent {format_vnd(total)}{name} across {len(spent)} expense(s) "
                f"(averaging {per_day_en}{format_vnd(avg_per_tx)}/transaction)."
                if en
                else f"{label} bạn đã chi {format_vnd(total)}{name} qua {len(spent)} khoản "
                f"(trung bình {per_day_vi}{format_vnd(avg_per_tx)}/giao dịch)."
            ),
            evidence_ids=[evidence[0].evidence_id],
        )
    ]
    if not wanted and len({t.category for t in spent}) > 1:
        groups: dict[str, list[Transaction]] = defaultdict(list)
        for t in spent:
            groups[t.category].append(t)
        ranked = sorted(groups.items(), key=lambda g: sum(t.amount for t in g[1]))
        top = ranked[:4]
        parts, ids = [], []
        for category, txs in top:
            amount = -sum(t.amount for t in txs)
            share_pct = round(amount / total * 100) if total > 0 else 0
            label_vi = _cat(category, en)
            item = _money_evidence(
                f"ev_spend_{category}_{period_id}",
                f"{label}: {label_vi} ({share_pct}%)",
                amount,
                txs,
                {"share_pct": share_pct, "count": len(txs)},
            )
            evidence.append(item)
            ids.append(item.evidence_id)
            parts.append(f"{label_vi} {format_vnd(amount)} ({share_pct}%)")
        if len(ranked) > 4:
            other_txs = [t for _, txs in ranked[4:] for t in txs]
            other_amt = -sum(t.amount for t in other_txs)
            other_pct = max(
                0, 100 - sum(round((-sum(t.amount for t in txs)) / total * 100) for _, txs in top)
            )
            other_ev = _money_evidence(
                f"ev_spend_rest_{period_id}",
                f"{label}: Other categories ({other_pct}%)"
                if en
                else f"{label}: Các danh mục khác ({other_pct}%)",
                other_amt,
                other_txs,
                {"share_pct": other_pct, "count": len(other_txs)},
            )
            evidence.append(other_ev)
            ids.append(other_ev.evidence_id)
            parts.append(
                f"Other {format_vnd(other_amt)} ({other_pct}%)"
                if en
                else f"Các mục khác {format_vnd(other_amt)} ({other_pct}%)"
            )
        most = (
            f"Breakdown from highest to lowest: {', '.join(parts)}."
            if en
            else f"Tỷ trọng chi tiêu giảm dần: {', '.join(parts)}."
        )
        blocks.append(AnswerBlock(text=most, evidence_ids=ids))

    # Comment based on actual income in the same period (no unsupported conclusions). Only
    # compare total spend against total income: a single category cannot be compared ("leftover"
    # ignores other expenses), and a single day's income tells nothing.
    if wanted or one_day:
        return SpendingAnswer(blocks, evidence)
    got = [
        t
        for t in view.transactions()
        if t.amount > 0 and start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    if got:
        income_total = sum(t.amount for t in got)
        spend_ratio = round(total / income_total * 100) if income_total > 0 else 0
        diff = income_total - total
        inc_ev = _money_evidence(
            f"ev_income_{period_id}",
            f"{label}: {len(got)} income item(s)" if en else f"{label}: {len(got)} khoản thu",
            income_total,
            got,
            {"count": len(got), "spend_ratio_pct": spend_ratio, "diff": abs(diff)},
        )
        evidence.append(inc_ev)
        if en:
            ctx_line = (
                f"Compared to your {format_vnd(income_total)} income in this period, "
                f"spending equals {spend_ratio}% "
                + (
                    f"(leaving {format_vnd(diff)})."
                    if diff >= 0
                    else f"(exceeding income by {format_vnd(-diff)})."
                )
            )
        else:
            ctx_line = (
                f"So với thu nhập {format_vnd(income_total)} kỳ này, "
                f"mức chi chiếm khoảng {spend_ratio}% "
                + (
                    f"(còn dư {format_vnd(diff)})."
                    if diff >= 0
                    else f"(vượt thu nhập {format_vnd(-diff)})."
                )
            )
        blocks.append(
            AnswerBlock(text=ctx_line, evidence_ids=[evidence[0].evidence_id, inc_ev.evidence_id])
        )
    else:
        no_inc = (
            "No income was recorded in this period yet, so I cannot judge whether "
            "this spending is high or low relative to your income."
            if en
            else (
                "Chưa có dữ liệu thu nhập trong kỳ này nên mình chưa kết luận "
                "mức chi này cao hay thấp so với thu nhập của bạn."
            )
        )
        blocks.append(AnswerBlock(text=no_inc))

    return SpendingAnswer(blocks, evidence)


def _against_income(
    view: WalletView, start: date, end: date, label: str, en: bool = False, yes_no: bool = True
) -> SpendingAnswer:
    """Spending against income over the period, then where the money went."""
    rows = [
        t for t in view.transactions() if start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    spent = [t for t in rows if t.amount < 0]
    got = [t for t in rows if t.amount > 0]
    if not spent:
        empty = (
            f"{label}, I don't see any spending."
            if en
            else f"{label} mình chưa thấy khoản chi nào."
        )
        return SpendingAnswer([AnswerBlock(text=empty)], [])
    out, in_ = -sum(t.amount for t in spent), sum(t.amount for t in got)
    period = f"{start.isoformat()}_{end.isoformat()}"
    total = _money_evidence(
        f"ev_spend_all_{period}",
        f"{label}: {len(spent)} expense(s)" if en else f"{label}: {len(spent)} khoản chi",
        out,
        spent,
        {"count": len(spent), "difference": abs(in_ - out)},
    )
    evidence, ids = [total], [total.evidence_id]
    if got:
        income = _money_evidence(
            f"ev_income_{period}",
            f"{label}: {len(got)} income item(s)" if en else f"{label}: {len(got)} khoản thu",
            in_,
            got,
            {"count": len(got)},
        )
        evidence.append(income)
        ids.append(income.evidence_id)
    over = out > in_
    if not got:
        opening = ""
        facts = (
            f"{label}, you spent {format_vnd(out)} and I see no income to compare it with."
            if en
            else f"{label} bạn đã chi {format_vnd(out)}, mình chưa thấy khoản thu nào để so sánh."
        )
    elif en:
        opening = "Yes" if over else "No"
        gap = f"{format_vnd(out - in_)} more than" if over else f"{format_vnd(in_ - out)} less than"
        facts = (
            f"{label}, you spent {format_vnd(out)} against {format_vnd(in_)} of income, "
            f"{gap} you earned."
        )
    else:
        opening = "Có" if over else "Chưa"
        facts = (
            f"{label} bạn chi {format_vnd(out)} trong khi thu {format_vnd(in_)}, "
            f"vượt {format_vnd(out - in_)}."
            if over
            else f"{label} bạn chi {format_vnd(out)} trên thu {format_vnd(in_)}, "
            f"còn dư {format_vnd(in_ - out)}."
        )
    # "why…?" is not a yes or no question: the numbers open the answer
    lowered = f"{opening}, {facts[0].lower()}{facts[1:]}"  # "Chưa, tháng 11 bạn chi…"
    verdict = lowered if yes_no and opening else facts
    blocks = [AnswerBlock(text=verdict, evidence_ids=ids)]
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in spent:
        groups[t.category].append(t)
    parts, top_ids = [], []
    for category, txs in sorted(groups.items(), key=lambda g: sum(t.amount for t in g[1]))[:3]:
        amount = -sum(t.amount for t in txs)
        name = _cat(category, en)
        item = _money_evidence(f"ev_spend_{category}_{period}", f"{label}: {name}", amount, txs)
        evidence.append(item)
        top_ids.append(item.evidence_id)
        parts.append(f"{name.lower()} {format_vnd(amount)}")
    most = (
        f"The most went to {', '.join(parts)}."
        if en
        else f"Tiền đi nhiều nhất vào {', '.join(parts)}."
    )
    blocks.append(AnswerBlock(text=most, evidence_ids=top_ids))
    blocks.append(AnswerBlock(text=NEXT_AFTER_SPENT_EN if en else NEXT_AFTER_SPENT))
    return SpendingAnswer(blocks, evidence)


def _income(view: WalletView, text: str, today: date, en: bool = False) -> SpendingAnswer:
    start, end, label = _period(text, today, en)
    got = [
        t
        for t in view.transactions()
        if t.amount > 0 and start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    if not got:
        empty = (
            f"{label}, I don't see any income." if en else f"{label} mình chưa thấy khoản thu nào."
        )
        return SpendingAnswer([AnswerBlock(text=empty)], [])
    total = sum(t.amount for t in got)
    evidence = _money_evidence(
        f"ev_income_{start.isoformat()}_{end.isoformat()}",
        f"{label}: {len(got)} income item(s)" if en else f"{label}: {len(got)} khoản thu",
        total,
        got,
        {"count": len(got)},
    )
    text_ = (
        f"{label}, you received {format_vnd(total)} across {len(got)} item(s)."
        if en
        else f"{label} bạn nhận {format_vnd(total)}, gồm {len(got)} khoản."
    )
    return SpendingAnswer(
        [AnswerBlock(text=text_, evidence_ids=[evidence.evidence_id])], [evidence]
    )


def _safe(view: WalletView, today: date, en: bool = False) -> SpendingAnswer:
    s = safe_to_spend(view, today)
    evidence = _money_evidence(
        f"ev_safe_{today.isoformat()}",
        "Safe amount to spend per day" if en else "Số tiền có thể tiêu mỗi ngày",
        s.per_day,
        [],
        {"balance": s.balance, "bills": s.bills_total, "days": s.days, "share_pct": 80},
    )
    if en:
        text = (
            f"You can spend up to {format_vnd(s.per_day)} a day for the next {s.days} days "
            f"(until {s.until:%d/%m}). How: 80% of your balance {format_vnd(s.balance)} minus "
            f"bills due {format_vnd(s.bills_total)}, divided by {s.days} days."
        )
    else:
        text = (
            f"Bạn nên tiêu tối đa {format_vnd(s.per_day)} mỗi ngày trong {s.days} ngày tới "
            f"(đến {s.until:%d/%m}). Cách tính: 80% của số dư {format_vnd(s.balance)} trừ hóa "
            f"đơn đến hạn {format_vnd(s.bills_total)}, chia cho {s.days} ngày."
        )
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _bills(view: WalletView, today: date, en: bool = False) -> SpendingAnswer:
    bills = view.upcoming_bills(today)
    if not bills:
        empty = "No bills are due soon." if en else "Hiện không có hóa đơn nào sắp đến hạn."
        return SpendingAnswer([AnswerBlock(text=empty)], [])
    blocks, evidence = [], []
    for bill in bills:
        item = _money_evidence(
            f"ev_bill_{bill.bill_id}",
            f"{_biller(bill.biller, en)}, due {bill.due_date:%d/%m}"
            if en
            else f"{bill.biller}, hạn {bill.due_date:%d/%m}",
            bill.amount,
            [],
            {"due_date": bill.due_date.isoformat()},
        )
        evidence.append(item)
        blocks.append(
            AnswerBlock(
                text=(
                    f"{_biller(bill.biller, en)}: {format_vnd(bill.amount)}, "
                    f"due {bill.due_date:%d/%m}."
                    if en
                    else f"{bill.biller}: {format_vnd(bill.amount)}, hạn {bill.due_date:%d/%m}."
                ),
                evidence_ids=[item.evidence_id],
            )
        )
    return SpendingAnswer(blocks, evidence)


def _deposit(view: WalletView, amount: int, today: date, en: bool = False) -> SpendingAnswer:
    """The assistant never moves money: it says where the user does it and confirms."""
    evidence = _money_evidence(
        f"ev_deposit_{today.isoformat()}_{amount}",
        "Amount you want to put in the piggy bank" if en else "Số tiền bạn muốn nạp vào heo đất",
        amount,
        [],
    )
    if amount > view.balance:
        balance = _money_evidence(
            "ev_balance",
            "Current wallet balance" if en else "Số dư ví hiện tại",
            view.balance,
            [],
        )
        text = (
            f"Your wallet only has {format_vnd(view.balance)}, so {format_vnd(amount)} can't go "
            "in yet. Try a smaller amount."
            if en
            else f"Số dư ví chỉ còn {format_vnd(view.balance)} nên chưa nạp được "
            f"{format_vnd(amount)}. Bạn thử một số nhỏ hơn nhé."
        )
        ids = [balance.evidence_id, evidence.evidence_id]
        return SpendingAnswer([AnswerBlock(text=text, evidence_ids=ids)], [evidence, balance])
    text = (
        f"I never move money on my own. To put {format_vnd(amount)} in your piggy bank, open the "
        "Goals & Piggy bank screen, pick the piggy bank, enter the amount and confirm."
        if en
        else f"Mình không tự chuyển tiền. Để nạp {format_vnd(amount)} vào heo đất, bạn mở màn "
        "Mục tiêu & Heo đất, chọn heo, nhập số tiền rồi xác nhận."
    )
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _balance(view: WalletView, en: bool = False) -> SpendingAnswer:
    label = "Current wallet balance" if en else "Số dư ví hiện tại"
    evidence = _money_evidence("ev_balance", label, view.balance, [])
    text = (
        f"Your wallet balance is {format_vnd(view.balance)} (simulated money)."
        if en
        else f"Số dư ví của bạn là {format_vnd(view.balance)} (tiền mô phỏng)."
    )
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _saving(
    view: WalletView, goal: int, count: int, unit: str, today: date, en: bool = False
) -> SpendingAnswer:
    weeks = count if unit == "tuần" else round(count * 52 / 12)
    weekly = math.ceil(goal / max(1, weeks) / 1_000) * 1_000
    monthly = math.ceil(goal / max(1.0, weeks * 12 / 52) / 1_000) * 1_000
    # What was left over in the three full months before this one
    end = today.replace(day=1) - timedelta(days=1)
    start = end.replace(day=1)
    for _ in range(2):
        start = (start - timedelta(days=1)).replace(day=1)
    window = [
        t for t in view.transactions() if start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    surplus = sum(t.amount for t in window) // 3
    plan = _money_evidence(
        f"ev_saving_{goal}_{weeks}",
        f"Saving plan over {count} {_unit_en(unit, count)}"
        if en
        else f"Kế hoạch để dành trong {count} {unit}",
        weekly,
        [],
        {"goal": goal, "monthly": monthly, "count": count},
    )
    past = _money_evidence(
        f"ev_surplus_{start.isoformat()}_{end.isoformat()}",
        "Average left over per month (last 3 months)"
        if en
        else "Trung bình mỗi tháng còn dư (3 tháng gần nhất)",
        surplus,
        window,
        {"months": 3},
    )
    if surplus >= 0:
        history = (
            f"you had {format_vnd(surplus)} left over per month on average"
            if en
            else f"trung bình mỗi tháng bạn dư {format_vnd(surplus)}"
        )
    else:
        history = (
            f"you spent {format_vnd(-surplus)} more than you earned per month on average"
            if en
            else f"trung bình mỗi tháng bạn chi nhiều hơn thu {format_vnd(-surplus)}"
        )
        past.detail["deficit"] = -surplus
    if surplus >= monthly:
        verdict = (
            "That is within reach if you keep spending as you do now."
            if en
            else "Mức này nằm trong khả năng, nếu bạn giữ cách chi như hiện tại."
        )
    elif surplus > 0:
        gap = format_vnd(monthly - surplus)
        verdict = (
            f"That is about {gap} a month more than you usually have left: spend less or give "
            "it more time."
            if en
            else f"Mức này cao hơn số bạn thường dư khoảng {gap} mỗi tháng: bạn cần bớt chi "
            "hoặc kéo dài thời gian."
        )
        past.detail["gap"] = monthly - surplus
    else:
        verdict = (
            "You need to spend less before setting this goal."
            if en
            else "Bạn cần bớt chi trước khi đặt mục tiêu này."
        )
    return SpendingAnswer(
        [
            AnswerBlock(
                text=(
                    f"To have {format_vnd(goal)} in {count} {_unit_en(unit, count)}, save about "
                    f"{format_vnd(weekly)} a week ({format_vnd(monthly)} a month)."
                    if en
                    else f"Để có {format_vnd(goal)} sau {count} {unit}, bạn cần để dành khoảng "
                    f"{format_vnd(weekly)} mỗi tuần ({format_vnd(monthly)} mỗi tháng)."
                ),
                evidence_ids=[plan.evidence_id],
            ),
            AnswerBlock(
                text=(
                    f"Over the last 3 months, {history}. {verdict}"
                    if en
                    else f"3 tháng gần nhất, {history}. {verdict}"
                ),
                evidence_ids=[past.evidence_id],
            ),
        ],
        [plan, past],
    )


def _unit_en(unit: str, count: int) -> str:
    word = "week" if unit == "tuần" else "month"
    return word if count == 1 else word + "s"


def answer(
    view: WalletView, message: str, today: date, language: str = "vi"
) -> SpendingAnswer | None:
    """The answer, in the app's language, or None when the question belongs to the agent graph."""
    en = language == "en"
    text = fold_vi(message)
    route = rules_route(message)
    if (
        route.intent in ("scam", "forbidden", "credit")
        or route.third_party
        or "tra gop" in text
        or "tragop" in text
        or "installment" in text
    ):
        return None

    duration = _DURATION.search(text)
    goal = parse_amount(message)
    if goal and not duration and _DEPOSIT.search(text):
        return _deposit(view, goal, today, en)
    if _SAVE.search(text) and duration and goal:
        raw = duration.group(1)
        count = int(raw) if raw.isdigit() else _COUNT[raw]
        unit = "tuần" if duration.group(2) in ("tuan", "week", "weeks") else "tháng"
        return _saving(view, goal, count, unit, today, en) if count else None
    if route.intent == "purchase" and route.amount:
        return None
    if _BROKE.search(text):
        first = today.replace(day=1)
        for _ in range(2):
            first = (first - timedelta(days=1)).replace(day=1)
        label = "Over the last 3 months" if en else "3 tháng gần đây"
        return _against_income(view, first, today, label, en, yes_no=False)
    if _OVERSPENT.search(text):
        start, end, label = _period(text, today, en)
        return _against_income(view, start, end, label, en)
    if _SAFE.search(text):
        return _safe(view, today, en)
    if _BILLS.search(text):
        return _bills(view, today, en)
    if _INCOME.search(text):
        return _income(view, text, today, en)
    if _SPENT.search(text):
        found = _spent(view, text, today, en)
        if found.evidence:  # what to do with these numbers, not only the numbers
            found.blocks.append(AnswerBlock(text=NEXT_AFTER_SPENT_EN if en else NEXT_AFTER_SPENT))
        return found
    if _BALANCE.search(text):
        return _balance(view, en)
    return None
