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
from alune.domain.money import format_vnd, parse_amount
from alune.llm.agents.router import rules_route
from alune.llm.text import fold_vi
from alune.schemas import AnswerBlock, Evidence, SafeToSpend, Transaction
from alune.voice_records import CATEGORY_VI
from alune.wallet import WalletView

# Without a regular allowance to wait for, plan the balance over two weeks
DEFAULT_HORIZON_DAYS = 14
# Money moved into the piggy bank is saved, not spent
NOT_SPENDING = {"piggy_in", "piggy_out"}

# Regex chạy trên văn bản đã bỏ dấu (fold_vi) để hiểu tốt khi gõ thiếu dấu hoặc viết tắt
# (dc, bn, ko)
_SAVE = re.compile(r"de danh|tiet kiem|danh dum|gom")
_DURATION = re.compile(r"(\d{1,3}|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (tuan|thang)")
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
    rf"(?<!\w)(?:duoc|dc|nen) (?:tieu|xai) {_HOW_MUCH}"
)
_BILLS = re.compile(
    r"(?<!\w)sap (?:toi |den )?(?:minh |toi |tui |em )?(?:phai )?"
    r"(?:dong|tra|thanh toan)(?! truoc| gop)(?!\w)|"
    r"(?<!\w)(?:dong|tra|thanh toan) (?:khoan|hoa don) (?:nao|gi)(?!\w)|"
    rf"(?<!\w)hoa don(?!\w).*(?<!\w)(?:nao|gi|sap|{_HOW_MUCH}|den han)(?!\w)|"
    r"(?<!\w)khoan (?:nao|gi)(?!\w).*(?<!\w)(?:dong|den han)(?!\w)"
)
_INCOME = re.compile(
    rf"(?<!\w)(?:thu nhap|thu duoc|thu dc|nhan duoc|nhan dc|kiem duoc|kiem dc|thu)(?!\w).*(?<!\w){_HOW_MUCH}(?!\w)"  # noqa: E501
)
_SPENT = re.compile(
    rf"{_SPEND_VERB}(?! phi ho so).*(?<!\w)(?:{_HOW_MUCH}|(?:viec |cai )?gi|nhieu nhat|dau|"
    r"nhieu qua|qua nhieu|qua tay|boc dong|hoang)(?!\w)|"
    rf"(?<!\w)(?:{_HOW_MUCH}|nhieu nhat)(?!\w).*{_SPEND_VERB}|(?<!\w)tien(?!\w).*di dau|"
    rf"(?<!\w)(?:het|ton|mat) {_HOW_MUCH}(?!\w)|"
    r"(?<!\w)(?:xem|tong|thong ke) chi tieu|(?<!\w)chi tieu (?:thang|tuan|hom)"
)
# "tiêu lố chưa", "chi vượt chưa": a yes or no, from spending against income
_OVERSPENT = re.compile(
    rf"{_SPEND_VERB}\s+(?:co\s+)?(?:bi\s+)?(?:lo|qua da|vuot)(?!\w)|"
    rf"{_SPEND_VERB}(?!\w).*(?<!\w)(?:lo|vuot)\s+(?:chua|khong|ko)(?!\w)"
)
# "sao tháng nào mình cũng hết tiền": answered with the last three months
_BROKE = re.compile(
    r"(?<!\w)(?:sao|vi sao|tai sao)(?!\w).*(?<!\w)(?:het|chay|thieu)\s+(?:sach\s+)?tien(?!\w)"
)
# "chuyển giúp mình 200k vào heo đất": a request for a money action. The verb starts the
# message or asks for help, so "muốn để dành…" and "có nên bỏ heo…?" are not caught
_DEPOSIT = re.compile(
    r"^(?!.*(?<!\w)(?:rut|dung|co nen|dap)(?!\w))"
    r"(?:.*(?<!\w)(?:chuyen|nap|bo|gui)\s+(?:giup|ho|dum|gium)(?!\w)|"
    r"\s*(?:(?:alune|ban)\s+(?:oi\s+)?)?(?:hay\s+)?(?:chuyen|nap|bo|gui)(?!\w)).*"
    r"(?<!\w)(?:heo dat|vao (?:con )?heo)(?!\w)"
)
NEXT_AFTER_SPENT = (
    'Muốn kiểm soát tốt hơn, bạn hỏi mình "Tuần này mình còn được tiêu bao nhiêu?" để biết '
    "mức chi an toàn mỗi ngày nhé."
)
_BALANCE = re.compile(rf"so du|con {_HOW_MUCH} tien|trong vi con")
_CATEGORY = [
    ("food", r"an uong|\ban\b|ca phe|cafe|tra sua"),
    ("transport", r"di chuyen|di lai|xang|\bxe\b"),
    ("shopping", r"mua sam|quan ao"),
    ("entertainment", r"giai tri|xem phim|game"),
    ("bill_utility", r"dien nuoc|tien nha"),
    ("bill_phone", r"dien thoai|cuoc"),
    ("tuition", r"hoc phi"),
]


@dataclass
class SpendingAnswer:
    blocks: list[AnswerBlock]
    evidence: list[Evidence]


def _day(t: Transaction) -> date:
    return clock.aware(t.ts).astimezone(clock.VN).date()


def _period(text: str, today: date) -> tuple[date, date, str]:
    if "hom qua" in text:
        day = today - timedelta(days=1)
        return day, day, "Hôm qua"
    if "hom nay" in text:
        return today, today, "Hôm nay"
    if "tuan truoc" in text:
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6), "Tuần trước"
    if "tuan" in text:
        return today - timedelta(days=today.weekday()), today, "Tuần này"
    if "thang truoc" in text:
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end, f"Tháng {end.month}"
    return today.replace(day=1), today, f"Tháng {today.month}"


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
    # Luôn chia tối thiểu trên 14 ngày và giữ lại 20% quỹ dự phòng,
    # để tránh gợi ý tiêu quá cao khi sát ngày nhận tiền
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


def _spent(view: WalletView, text: str, today: date) -> SpendingAnswer:
    start, end, label = _period(text, today)
    spent = [
        t
        for t in view.transactions()
        if t.amount < 0 and start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    wanted = next((c for c, p in _CATEGORY if re.search(rf"(?<!\w)(?:{p})(?!\w)", text)), None)
    if wanted:
        spent = [t for t in spent if t.category == wanted]
    name = f" cho {CATEGORY_VI[wanted].lower()}" if wanted else ""
    if not spent:
        return SpendingAnswer(
            [AnswerBlock(text=f"{label} mình chưa thấy khoản chi nào{name}.")], []
        )
    total = -sum(t.amount for t in spent)
    period_id = f"{start.isoformat()}_{end.isoformat()}"
    evidence = [
        _money_evidence(
            f"ev_spend_{wanted or 'all'}_{period_id}",
            f"{label}: {len(spent)} khoản chi{name}",
            total,
            spent,
            {"count": len(spent)},
        )
    ]
    blocks = [
        AnswerBlock(
            text=f"{label} bạn đã chi {format_vnd(total)}{name}, gồm {len(spent)} khoản.",
            evidence_ids=[evidence[0].evidence_id],
        )
    ]
    if not wanted:
        groups: dict[str, list[Transaction]] = defaultdict(list)
        for t in spent:
            groups[t.category].append(t)
        top = sorted(groups.items(), key=lambda g: sum(t.amount for t in g[1]))[:3]
        parts, ids = [], []
        for category, txs in top:
            amount = -sum(t.amount for t in txs)
            label_vi = CATEGORY_VI.get(category, "Khác")
            item = _money_evidence(
                f"ev_spend_{category}_{period_id}", f"{label}: {label_vi}", amount, txs
            )
            evidence.append(item)
            ids.append(item.evidence_id)
            parts.append(f"{label_vi.lower()} {format_vnd(amount)}")
        blocks.append(AnswerBlock(text=f"Nhiều nhất là {', '.join(parts)}.", evidence_ids=ids))
    return SpendingAnswer(blocks, evidence)


def _against_income(
    view: WalletView, start: date, end: date, label: str, yes_no: bool = True
) -> SpendingAnswer:
    """Spending against income over the period, then where the money went."""
    rows = [
        t for t in view.transactions() if start <= _day(t) <= end and t.category not in NOT_SPENDING
    ]
    spent = [t for t in rows if t.amount < 0]
    got = [t for t in rows if t.amount > 0]
    if not spent:
        return SpendingAnswer([AnswerBlock(text=f"{label} mình chưa thấy khoản chi nào.")], [])
    out, in_ = -sum(t.amount for t in spent), sum(t.amount for t in got)
    period = f"{start.isoformat()}_{end.isoformat()}"
    total = _money_evidence(
        f"ev_spend_all_{period}", f"{label}: {len(spent)} khoản chi", out, spent,
        {"count": len(spent), "difference": abs(in_ - out)},
    )  # fmt: skip
    evidence, ids = [total], [total.evidence_id]
    if got:
        income = _money_evidence(
            f"ev_income_{period}", f"{label}: {len(got)} khoản thu", in_, got, {"count": len(got)}
        )
        evidence.append(income)
        ids.append(income.evidence_id)
    if not got:
        verdict = f"{label} bạn đã chi {format_vnd(out)}, mình chưa thấy khoản thu nào để so sánh."
    elif out > in_:
        verdict = (
            f"Có, {label.lower()} bạn chi {format_vnd(out)} trong khi thu {format_vnd(in_)}, "
            f"vượt {format_vnd(out - in_)}."
        )
    else:
        verdict = (
            f"Chưa, {label.lower()} bạn chi {format_vnd(out)} trên thu {format_vnd(in_)}, "
            f"còn dư {format_vnd(in_ - out)}."
        )
    if not yes_no:  # "why…?" is not a yes or no question: the numbers open the answer
        verdict = verdict.removeprefix("Có, ").removeprefix("Chưa, ")
        verdict = verdict[0].upper() + verdict[1:]
    blocks = [AnswerBlock(text=verdict, evidence_ids=ids)]
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in spent:
        groups[t.category].append(t)
    parts, top_ids = [], []
    for category, txs in sorted(groups.items(), key=lambda g: sum(t.amount for t in g[1]))[:3]:
        amount = -sum(t.amount for t in txs)
        label_vi = CATEGORY_VI.get(category, "Khác")
        item = _money_evidence(f"ev_spend_{category}_{period}", f"{label}: {label_vi}", amount, txs)
        evidence.append(item)
        top_ids.append(item.evidence_id)
        parts.append(f"{label_vi.lower()} {format_vnd(amount)}")
    blocks.append(
        AnswerBlock(text=f"Tiền đi nhiều nhất vào {', '.join(parts)}.", evidence_ids=top_ids)
    )
    blocks.append(AnswerBlock(text=NEXT_AFTER_SPENT))
    return SpendingAnswer(blocks, evidence)


def _income(view: WalletView, text: str, today: date) -> SpendingAnswer:
    start, end, label = _period(text, today)
    got = [t for t in view.transactions() if t.amount > 0 and start <= _day(t) <= end]
    if not got:
        return SpendingAnswer([AnswerBlock(text=f"{label} mình chưa thấy khoản thu nào.")], [])
    total = sum(t.amount for t in got)
    evidence = _money_evidence(
        f"ev_income_{start.isoformat()}_{end.isoformat()}",
        f"{label}: {len(got)} khoản thu",
        total,
        got,
        {"count": len(got)},
    )
    text_ = f"{label} bạn nhận {format_vnd(total)}, gồm {len(got)} khoản."
    return SpendingAnswer(
        [AnswerBlock(text=text_, evidence_ids=[evidence.evidence_id])], [evidence]
    )


def _safe(view: WalletView, today: date) -> SpendingAnswer:
    s = safe_to_spend(view, today)
    evidence = _money_evidence(
        f"ev_safe_{today.isoformat()}",
        "Số tiền có thể tiêu mỗi ngày",
        s.per_day,
        [],
        {"balance": s.balance, "bills": s.bills_total, "days": s.days},
    )
    text = (
        f"Bạn nên tiêu tối đa {format_vnd(s.per_day)} mỗi ngày trong {s.days} ngày tới "
        f"(đến {s.until:%d/%m}). Cách tính: số dư {format_vnd(s.balance)} trừ hóa đơn đến hạn "
        f"{format_vnd(s.bills_total)}, chia cho {s.days} ngày."
    )
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _bills(view: WalletView, today: date) -> SpendingAnswer:
    bills = view.upcoming_bills(today)
    if not bills:
        return SpendingAnswer([AnswerBlock(text="Hiện không có hóa đơn nào sắp đến hạn.")], [])
    blocks, evidence = [], []
    for bill in bills:
        item = _money_evidence(
            f"ev_bill_{bill.bill_id}",
            f"{bill.biller}, hạn {bill.due_date:%d/%m}",
            bill.amount,
            [],
            {"due_date": bill.due_date.isoformat()},
        )
        evidence.append(item)
        blocks.append(
            AnswerBlock(
                text=f"{bill.biller}: {format_vnd(bill.amount)}, hạn {bill.due_date:%d/%m}.",
                evidence_ids=[item.evidence_id],
            )
        )
    return SpendingAnswer(blocks, evidence)


def _deposit(view: WalletView, amount: int, today: date) -> SpendingAnswer:
    """The assistant never moves money: it says where the user does it and confirms."""
    evidence = _money_evidence(
        f"ev_deposit_{today.isoformat()}_{amount}", "Số tiền bạn muốn nạp vào heo đất", amount, []
    )
    if amount > view.balance:
        balance = _money_evidence("ev_balance", "Số dư ví hiện tại", view.balance, [])
        text = (
            f"Số dư ví chỉ còn {format_vnd(view.balance)} nên chưa nạp được "
            f"{format_vnd(amount)}. Bạn thử một số nhỏ hơn nhé."
        )
        ids = [balance.evidence_id, evidence.evidence_id]
        return SpendingAnswer([AnswerBlock(text=text, evidence_ids=ids)], [evidence, balance])
    text = (
        f"Mình không tự chuyển tiền. Để nạp {format_vnd(amount)} vào heo đất, bạn mở màn "
        "Mục tiêu & Heo đất, chọn heo, nhập số tiền rồi xác nhận."
    )
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _balance(view: WalletView) -> SpendingAnswer:
    evidence = _money_evidence("ev_balance", "Số dư ví hiện tại", view.balance, [])
    text = f"Số dư ví của bạn là {format_vnd(view.balance)} (tiền mô phỏng)."
    return SpendingAnswer([AnswerBlock(text=text, evidence_ids=[evidence.evidence_id])], [evidence])


def _saving(view: WalletView, goal: int, count: int, unit: str, today: date) -> SpendingAnswer:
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
        f"Kế hoạch để dành trong {count} {unit}",
        weekly,
        [],
        {"goal": goal, "monthly": monthly, "count": count},
    )
    past = _money_evidence(
        f"ev_surplus_{start.isoformat()}_{end.isoformat()}",
        "Trung bình mỗi tháng còn dư (3 tháng gần nhất)",
        surplus,
        window,
        {"months": 3},
    )
    if surplus >= 0:
        history = f"trung bình mỗi tháng bạn dư {format_vnd(surplus)}"
    else:
        history = f"trung bình mỗi tháng bạn chi nhiều hơn thu {format_vnd(-surplus)}"
        past.detail["deficit"] = -surplus
    if surplus >= monthly:
        verdict = "Mức này nằm trong khả năng, nếu bạn giữ cách chi như hiện tại."
    elif surplus > 0:
        verdict = (
            f"Mức này cao hơn số bạn thường dư khoảng {format_vnd(monthly - surplus)} mỗi "
            "tháng: bạn cần bớt chi hoặc kéo dài thời gian."
        )
        past.detail["gap"] = monthly - surplus
    else:
        verdict = "Bạn cần bớt chi trước khi đặt mục tiêu này."
    return SpendingAnswer(
        [
            AnswerBlock(
                text=(
                    f"Để có {format_vnd(goal)} sau {count} {unit}, bạn cần để dành khoảng "
                    f"{format_vnd(weekly)} mỗi tuần ({format_vnd(monthly)} mỗi tháng)."
                ),
                evidence_ids=[plan.evidence_id],
            ),
            AnswerBlock(
                text=f"3 tháng gần nhất, {history}. {verdict}",
                evidence_ids=[past.evidence_id],
            ),
        ],
        [plan, past],
    )


def answer(view: WalletView, message: str, today: date) -> SpendingAnswer | None:
    """The answer, or None when the question belongs to the agent graph."""
    text = fold_vi(message)
    route = rules_route(message)
    if route.intent in ("scam", "forbidden", "credit") or "tra gop" in text or "tragop" in text:
        return None

    duration = _DURATION.search(text)
    goal = parse_amount(message)
    if goal and not duration and _DEPOSIT.search(text):
        return _deposit(view, goal, today)
    if _SAVE.search(text) and duration and goal:
        raw = duration.group(1)
        count = int(raw) if raw.isdigit() else _COUNT[raw]
        unit = "tuần" if duration.group(2) == "tuan" else "tháng"
        return _saving(view, goal, count, unit, today) if count else None
    if route.intent == "purchase" and route.amount:
        return None
    if _BROKE.search(text):
        first = today.replace(day=1)
        for _ in range(2):
            first = (first - timedelta(days=1)).replace(day=1)
        return _against_income(view, first, today, "3 tháng gần đây", yes_no=False)
    if _OVERSPENT.search(text):
        start, end, label = _period(text, today)
        return _against_income(view, start, end, label)
    if _SAFE.search(text):
        return _safe(view, today)
    if _BILLS.search(text):
        return _bills(view, today)
    if _INCOME.search(text):
        return _income(view, text, today)
    if _SPENT.search(text):
        found = _spent(view, text, today)
        if found.evidence:  # what to do with these numbers, not only the numbers
            found.blocks.append(AnswerBlock(text=NEXT_AFTER_SPENT))
        return found
    if _BALANCE.search(text):
        return _balance(view)
    return None
