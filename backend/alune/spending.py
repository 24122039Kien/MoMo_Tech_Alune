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
from alune.llm.text import normalise
from alune.schemas import AnswerBlock, Evidence, SafeToSpend, Transaction
from alune.voice_records import CATEGORY_VI
from alune.wallet import WalletView

# Without a regular allowance to wait for, plan the balance over two weeks
DEFAULT_HORIZON_DAYS = 14
# Money moved into the piggy bank is saved, not spent
NOT_SPENDING = {"piggy_in", "piggy_out"}

_SAVE = re.compile(r"để dành|tiết kiệm|dành dụm|gom")
_DURATION = re.compile(r"(\d{1,3}|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười) (tuần|tháng)")
_COUNT = {
    "một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9,
    "mười": 10,
}  # fmt: skip
# Every verb is a whole word: "chi" is not in "chiều" or "chiếc", "thu" not in "thuê",
# and "tiêu" in "mục tiêu" is a goal, not spending
_SPEND_VERB = r"(?<!\w)(?<!mục )(?:chi|tiêu|xài)(?!\w)"
_SAFE = re.compile(
    rf"(?<!\w)còn (?:được |có thể )?{_SPEND_VERB}|{_SPEND_VERB} (?:được|thêm) bao nhiêu|"
    rf"(?<!\w)(?:được|nên) (?:tiêu|xài) bao nhiêu"
)
_BILLS = re.compile(
    r"(?<!\w)sắp (?:tới |đến )?(?:mình |tôi |tui |em )?(?:phải )?"
    r"(?:đóng|trả|thanh toán)(?! trước| góp)(?!\w)|"
    r"(?<!\w)(?:đóng|trả|thanh toán) (?:khoản|hóa đơn) (?:nào|gì)(?!\w)|"
    r"(?<!\w)hóa đơn(?!\w).*(?<!\w)(?:nào|gì|sắp|bao nhiêu|đến hạn)(?!\w)|"
    r"(?<!\w)khoản (?:nào|gì)(?!\w).*(?<!\w)(?:đóng|đến hạn)(?!\w)"
)
_INCOME = re.compile(
    r"(?<!\w)(?:thu nhập|thu được|nhận được|kiếm được|thu)(?!\w).*(?<!\w)bao nhiêu(?!\w)"
)
_SPENT = re.compile(
    rf"{_SPEND_VERB}(?! phí hồ sơ).*(?<!\w)(?:bao nhiêu|(?:việc |cái )?gì|nhiều nhất|đâu)(?!\w)|"
    rf"(?<!\w)(?:bao nhiêu|nhiều nhất)(?!\w).*{_SPEND_VERB}|(?<!\w)tiền(?!\w).*đi đâu|"
    r"(?<!\w)(?:xem|tổng|thống kê) chi tiêu|(?<!\w)chi tiêu (?:tháng|tuần|hôm)"
)
_BALANCE = re.compile(r"số dư|còn bao nhiêu tiền|trong ví còn")
_CATEGORY = [
    ("food", r"ăn uống|ăn|cà phê|trà sữa"),
    ("transport", r"di chuyển|đi lại|xăng|xe"),
    ("shopping", r"mua sắm|quần áo"),
    ("entertainment", r"giải trí|xem phim|game"),
    ("bill_utility", r"điện nước|tiền nhà"),
    ("bill_phone", r"điện thoại|cước"),
    ("tuition", r"học phí"),
]


@dataclass
class SpendingAnswer:
    blocks: list[AnswerBlock]
    evidence: list[Evidence]


def _day(t: Transaction) -> date:
    return clock.aware(t.ts).astimezone(clock.VN).date()


def _period(text: str, today: date) -> tuple[date, date, str]:
    if "hôm qua" in text:
        day = today - timedelta(days=1)
        return day, day, "Hôm qua"
    if "hôm nay" in text:
        return today, today, "Hôm nay"
    if "tuần trước" in text:
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6), "Tuần trước"
    if "tuần" in text:
        return today - timedelta(days=today.weekday()), today, "Tuần này"
    if "tháng trước" in text:
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end, f"Tháng {end.month}"
    return today.replace(day=1), today, f"Tháng {today.month}"


def safe_to_spend(view: WalletView, today: date) -> SafeToSpend:
    """(balance - bills due before the next money) / days until then."""
    family = [t for t in view.data.transactions if t.category == "income_family"]
    until = today + timedelta(days=DEFAULT_HORIZON_DAYS)
    if family:
        usual = min(_day(max(family, key=lambda t: clock.aware(t.ts))).day, 28)
        month = today.replace(day=usual)
        if month <= today:
            month = (today.replace(day=1) + timedelta(days=32)).replace(day=usual)
        until = month
    days = max(1, (until - today).days)
    bills = sum(b.amount for b in view.upcoming_bills(today) if b.due_date <= until)
    per_day = max(0, view.balance - bills) // days // 1_000 * 1_000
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
    text = normalise(message)
    route = rules_route(message)
    if route.intent in ("scam", "forbidden", "credit") or "trả góp" in text:
        return None

    duration = _DURATION.search(text)
    goal = parse_amount(message)
    if _SAVE.search(text) and duration and goal:
        raw = duration.group(1)
        count = int(raw) if raw.isdigit() else _COUNT[raw]
        return _saving(view, goal, count, duration.group(2), today) if count else None
    if route.intent == "purchase" and route.amount:
        return None
    if _SAFE.search(text):
        return _safe(view, today)
    if _BILLS.search(text):
        return _bills(view, today)
    if _INCOME.search(text):
        return _income(view, text, today)
    if _SPENT.search(text):
        return _spent(view, text, today)
    if _BALANCE.search(text):
        return _balance(view)
    return None
