"""
A spoken note about money -> a draft record: spending, income, or a bill split in a group.

Rules only, like alune/voice.py. The draft is shown to the user, who confirms before
anything is saved (alune/records.py). Amounts use the strict reader of voice_amount.py, so
a number that is not understood in full is asked again.
"""

import re
from datetime import date, timedelta

from alune.domain.money import format_vnd
from alune.llm.text import normalise
from alune.ml.category.model import classify
from alune.schemas import VoiceRecordDraft, VoiceShare
from alune.voice import REFUSAL_RE, spoken_vnd
from alune.voice_amount import scan_amounts

CATEGORY_VI = {
    "income_parttime": "Làm thêm",
    "income_family": "Gia đình gửi",
    "p2p_in": "Nhận tiền",
    "food": "Ăn uống",
    "shopping": "Mua sắm",
    "transport": "Di chuyển",
    "entertainment": "Giải trí",
    "bill_utility": "Điện nước",
    "bill_phone": "Cước điện thoại",
    "tuition": "Học phí",
    "p2p_out": "Chuyển tiền",
    "other": "Khác",
}
MAX_PEOPLE = 20


def _words(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)")


# The first match wins: "điện nước" before "nước", "mua cơm" is food, not shopping
_EXPENSE = [
    ("bill_phone", _words(r"điện thoại|cước|nạp thẻ|4g|5g|internet|wifi|data")),
    (
        "bill_utility",
        _words(r"điện nước|tiền điện|tiền nước|tiền nhà|tiền trọ|phòng trọ|ký túc|ktx|tiền phòng"),
    ),
    ("tuition", _words(r"học phí|khóa học|tiền học|lệ phí thi")),
    ("transport", _words(r"xăng|gửi xe|xe ôm|xe buýt|vé xe|grab|taxi|đi lại|sửa xe|xe")),
    ("entertainment", _words(r"phim|game|karaoke|du lịch|đi chơi|concert|spotify|netflix")),
    (
        "food",
        _words(r"ăn|cơm|phở|bún|bánh|trà sữa|cà phê|cafe|nước|trà|lẩu|nhậu|đồ ăn|mì|cháo|xôi|kem"),
    ),
    ("shopping", _words(r"mua|quần|áo|giày|dép|sách|vở|bút|shopee|mỹ phẩm|son|siêu thị")),
]


def _expense_category(note: str) -> str:
    """The category model; the keyword rules above only when the model is not available."""
    guess = classify(note)
    if guess:
        return guess.category
    return next((c for c, pattern in _EXPENSE if pattern.search(note)), "other")


_FAMILY = r"bố mẹ|ba mẹ|ba má|mẹ|bố|ba|má|gia đình|ông bà|anh hai|chị hai"
_FAMILY_GIVES = _words(rf"({_FAMILY}) (?:(?:vừa|mới|đã) )?(?:gửi|cho|chuyển)")
_PAID_ME = _words(r"trả (?:lại )?(?:cho )?(?:mình|tôi|tui)")
_EARNED = _words(
    # not a bare "nhận": "ghi nhận" is how people start writing down a spending
    r"lương|tiền công|làm thêm|dạy kèm|nhận được|(?<!ghi )nhận|được cho|được trả|được thưởng|"
    r"được tặng|tiền thưởng|bán được|thu nhập"
)
_JOB = _words(r"lương|tiền công|làm thêm|dạy kèm")
_SENDS = re.compile(r"(?<!\w)(?:chuyển|gửi)(?!\s+xe)(?!\w).*(?<!\w)(?:cho|đến|tới|vào)(?!\w)")
_DAY = [(_words("hôm kia"), 2), (_words("hôm qua|tối qua|sáng qua|trưa qua|chiều qua"), 1)]
_FROM_WALLET = _words(r"từ ví|bằng ví|trong ví|trả bằng ví")
_FILLER = _words(
    r"ghi lại|ghi nhận|ghi chép|ghi|giúp mình|cho mình|giùm|mình|tôi|tui|vừa|mới|đã|hết|"
    r"tốn|mất|chi|tiêu|khoản|số tiền|hôm nay|hôm qua|hôm kia|tối qua|sáng qua|trưa qua|"
    r"chiều qua|nhé|nha|ạ|bằng tiền mặt|tiền mặt|từ ví|bằng ví|trong ví|là|nội dung"
)

_COUNT_WORDS = {
    "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "sáu": 6, "bảy": 7, "tám": 8, "chín": 9,
    "mười": 10,
}  # fmt: skip
_SPLIT = _words("chia")
_PEOPLE = re.compile(
    r"(?<!\w)(?:cho |làm |thành )?(\d{1,2}|"
    + "|".join(_COUNT_WORDS)
    + r") (?:người|đứa|bạn|phần)(?!\w)"
)
_NAMES = re.compile(r"(?<!\w)(?:cho|với|giữa) (.+)$")
_ME = {"mình", "tôi", "tui", "em", "tớ"}


def _title(text: str) -> str:
    text = _FILLER.sub(" ", text)
    text = " ".join(re.sub(r"[,.!?;:]", " ", text).split())
    text = re.sub(r"^(?:tiền|cho)\s+(?=\S)", "", text)
    return text[:1].upper() + text[1:80]


def _without(text: str, spans: list[tuple[int, int]]) -> str:
    for start, end in sorted(spans, reverse=True):
        text = f"{text[:start]} {text[end:]}"
    return text


def _spoken_day(text: str, today: date) -> date | None:
    """ "hôm qua", "hôm kia"; None = today."""
    return next((today - timedelta(days=back) for p, back in _DAY if p.search(text)), None)


def _draft(said: str, kind: str, readback: str, **fields: object) -> VoiceRecordDraft:
    return VoiceRecordDraft(
        transcript=said.strip(), kind=kind, readback_vi=readback, spoken_vi=readback, **fields
    )


def parse_record(said: str, today: date) -> VoiceRecordDraft:
    text = normalise(said)
    if REFUSAL_RE.search(text):
        return _draft(
            said,
            "unknown",
            "Mình nghe là bạn chưa muốn ghi, nên không điền gì cả.",
            missing=["amount"],
        )
    if _SPLIT.search(text):
        return _split(said, text, today)

    income = bool(_FAMILY_GIVES.search(text) or _PAID_ME.search(text) or _EARNED.search(text))
    if not income and _SENDS.search(text):
        return _draft(
            said,
            "transfer",
            "Câu này là chuyển tiền. Bạn dùng màn Chuyển tiền để app kiểm tra và hỏi PIN nhé.",
        )

    found = scan_amounts(text)
    if sum(value is not None for value, _, _ in found) > 1:
        return _draft(
            said,
            "unknown",
            "Mỗi lần mình ghi một khoản thôi. Bạn nói từng khoản nhé.",
            missing=["amount"],
        )
    amount = found[0][0] if len(found) == 1 else None
    rest = _without(text, [(start, end) for _, start, end in found])
    day = _spoken_day(text, today)
    source = "wallet" if _FROM_WALLET.search(text) else "cash"

    if income:
        family = _FAMILY_GIVES.search(text)
        if family:
            category, counterparty = "income_family", family.group(1).capitalize()
        else:
            category = (
                "p2p_in"
                if _PAID_ME.search(text)
                else "income_parttime"
                if _JOB.search(text)
                else "other"
            )
            counterparty = _title(rest) or CATEGORY_VI[category]
        kind = "income"
    else:
        category = _expense_category(rest)
        counterparty = _title(rest) or CATEGORY_VI[category]
        kind = "expense"

    if amount is None:
        ask = "Mình chưa nghe rõ số tiền. Ví dụ: “ăn trưa ba mươi lăm nghìn”."
        return _draft(
            said,
            kind,
            ask,
            category=category,
            counterparty=counterparty,
            source=source,
            date=day,
            missing=["amount"],
        )
    what = "Thu" if kind == "income" else "Chi"
    where = "từ ví" if source == "wallet" else "tiền mặt, không trừ số dư ví"
    readback = (
        f"{what} {format_vnd(amount)}: {counterparty} ({CATEGORY_VI[category]}, {where}). "
        "Bạn kiểm tra rồi bấm Lưu."
    )
    draft = _draft(
        said,
        kind,
        readback,
        amount=amount,
        category=category,
        counterparty=counterparty,
        source=source,
        date=day,
    )
    draft.spoken_vi = f"{what} {spoken_vnd(amount)}, {counterparty}. Bạn kiểm tra rồi bấm lưu nhé."
    return draft


def _people(text: str) -> tuple[int | None, list[str], str]:
    """(number of people including the user, their names, the text without that part)."""
    counted = _PEOPLE.search(text)
    if counted:
        raw = counted.group(1)
        n = int(raw) if raw.isdigit() else _COUNT_WORDS[raw]
        return n, [], _without(text, [counted.span()])
    named = _NAMES.search(text)
    if not named:
        return None, [], text
    names = []
    for part in re.split(r",|(?<!\w)(?:và|với|cùng)(?!\w)", named.group(1)):
        words = part.strip(" .!?").split()
        # A name is one or two words; anything longer is not a list of people
        if not 1 <= len(words) <= 2 or any(w[0].isdigit() for w in words):
            return None, [], text
        if words[0] not in _ME:
            names.append(" ".join(w.capitalize() for w in words))
    if not names:
        return None, [], text
    return len(names) + 1, names, text[: named.start()]


def _split(said: str, text: str, today: date) -> VoiceRecordDraft:
    people, names, rest = _people(text)
    found = scan_amounts(rest)
    total = found[0][0] if len(found) == 1 else None
    missing = []
    if total is None:
        missing.append("amount")
    if people is None or not 2 <= people <= MAX_PEOPLE:
        missing.append("people")
    if missing:
        ask = "Bạn nói đủ số tiền và số người nhé, ví dụ: “chia 300 nghìn cho 4 người”."
        return _draft(said, "split", ask, total=total, missing=missing)

    others = total // people // 1_000 * 1_000  # round down; the user takes the remainder
    mine = total - others * (people - 1)
    labels = names or [f"Bạn {i}" for i in range(1, people)]
    shares = [VoiceShare(name="Bạn", amount=mine)]
    shares += [VoiceShare(name=name, amount=others) for name in labels]
    title = _title(_SPLIT.sub(" ", _without(rest, [(s, e) for _, s, e in found]))) or "Chia tiền"
    category = _expense_category(title.lower())
    readback = (
        f"Chia {format_vnd(total)} cho {people} người (gồm bạn): phần bạn {format_vnd(mine)}, "
        f"mỗi người còn lại {format_vnd(others)}. Bấm Lưu để ghi phần của bạn."
    )
    draft = _draft(
        said,
        "split",
        readback,
        amount=mine,
        total=total,
        shares=shares,
        category=category,
        counterparty=title,
        source="wallet" if _FROM_WALLET.search(text) else "cash",
        date=_spoken_day(text, today),
    )
    draft.spoken_vi = f"Phần của bạn là {spoken_vnd(mine)}, mỗi người còn lại {spoken_vnd(others)}."
    return draft
