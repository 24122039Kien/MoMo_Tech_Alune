"""
Voice transfer: turn what the user said into a transfer draft.

The browser does the speech-to-text (Web Speech API); this module only reads the text,
for example "chuyển cho Minh 150 nghìn tiền lẩu". It never moves money: the draft fills
the transfer form, and the user still goes through Scam Guard, the levels A-D and the PIN.

Rules, not an LLM: the answer is instant, needs no API key, and the same sentence always
gives the same draft. What the rules miss is reported in `missing`, so the app asks
again instead of guessing.
"""

import hashlib
import re
import unicodedata
from dataclasses import dataclass

from alune.domain.money import find_mentions, format_vnd
from alune.llm.text import normalise
from alune.schemas import VoiceContact, VoiceDraft
from alune.wallet import WalletView

# "số tài khoản 0123 456 789", "stk 0912345678", "số điện thoại 0912..."
_ACCOUNT_RE = re.compile(
    r"(?:số tài khoản|tài khoản|stk|số điện thoại|sđt|số ví)\s*(?:là\s*)?(\d(?:[\s.-]?\d){7,18})"
)
# "1 triệu 2" = 1.200.000, "2 triệu 500" = 2.500.000: how people say it out loud
_MILLION_TAIL_RE = re.compile(
    r"(?<![\w.,])(\d+)\s*(?:triệu|tr|củ)\s+(\d{1,3})"
    r"(?![\d.,]|\s*(?:nghìn|ngàn|nghin|ngan|k|trăm|đồng|đ)(?!\w))"
)
_NOTE_RE = re.compile(r"(?:với nội dung|nội dung|ghi chú|lời nhắn|lý do)\s*(?:là\s*)?(.+)$")
_TRIGGERS = ("cho", "tới", "đến", "gửi", "chuyển khoản", "chuyển", "ck")
_HONORIFICS = {"bạn", "anh", "chị", "em", "cô", "chú", "bác", "ông", "bà", "thằng", "con"}
# Words that end a name. An accented word must match as said, so "tuần" stops but the name
# "Tuấn" does not; a word without accents (speech-to-text dropped them) matches folded.
_STOP_VI = set(
    [
        "tiền",
        "nội",
        "dung",
        "ghi",
        "chú",
        "với",
        "số",
        "stk",
        "tài",
        "khoản",
        "là",
        "nhé",
        "nha",
        "ạ",
        "giúp",
        "để",
        "vào",
        "qua",
        "luôn",
        "ngay",
        "cái",
        "của",
        "nghìn",
        "ngàn",
        "triệu",
        "trăm",
        "mươi",
        "mười",
        "đồng",
        "k",
        "tr",
        "củ",
        "một",
        "hai",
        "bốn",
        "sáu",
        "bảy",
        "tám",
        "chín",
        "cho",
        "tới",
        "đến",
        "gửi",
        "chuyển",
        "ck",
        "đi",
        "hôm",
        "nay",
        "tháng",
        "tuần",
        "sđt",
        "điện",
        "thoại",
        "lý",
        "do",
        "lời",
        "nhắn",
    ]
)
_POLITE_END = re.compile(r"\s*(?:nhé|nha|nhá|ạ|giúp mình|giúp tôi|đi|luôn)\s*$")


@dataclass(frozen=True)
class Contact:
    name: str
    account: str


def fold(text: str | None) -> str:
    """Lowercase, no diacritics: speech-to-text does not always get the accents right."""
    text = normalise(text or "").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


_STOP_FOLDED = {fold(w) for w in _STOP_VI}


def _is_stop(word: str) -> bool:
    return word in _STOP_VI or (word == fold(word) and word in _STOP_FOLDED)


def demo_account(name: str) -> str:
    """A stable, made-up wallet number for a demo contact (the data has names only)."""
    digest = int(hashlib.sha256(fold(name).encode()).hexdigest(), 16)
    return "09" + str(digest % 10**8).zfill(8)


def contacts(view: WalletView) -> list[Contact]:
    """People this user has dealt with: this session's transfers first, then the persona's."""
    found: dict[str, Contact] = {}
    for event in reversed(view.events):
        name, account = event.payload.get("recipient_name"), event.payload.get("account")
        if event.kind == "transfer" and not event.undone and name and account:
            found.setdefault(fold(name), Contact(name, account))
    # The persona data has names only. Most of these people sent the user money, so the
    # server may still call a transfer to them a first one (level C): that is its call

    for t in view.data.transactions:
        if t.counterparty_type == "p2p":
            name = t.counterparty
            found.setdefault(fold(name), Contact(name, demo_account(name)))
    return list(found.values())


def _account(text: str) -> tuple[str | None, str]:
    """The account number said in the text, and the text without it."""
    match = _ACCOUNT_RE.search(text)
    if not match:
        return None, text
    digits = re.sub(r"\D", "", match.group(1))
    return digits, text[: match.start()] + " " + text[match.end() :]


def _amount(text: str) -> int | None:
    tail = _MILLION_TAIL_RE.search(text)
    if tail:
        small = tail.group(2)
        return int(tail.group(1)) * 1_000_000 + int(small) * 10 ** (6 - len(small))
    money = [m for m in find_mentions(text) if m.kind == "money"]
    if not money:
        return None
    total = money[0].value
    # "1 triệu 200 nghìn": a smaller amount said right after a bigger one adds to it
    if len(money) > 1 and money[1].value < money[0].value:
        end = text.find(money[0].text) + len(money[0].text)
        if text[end:].lstrip().startswith(money[1].text):
            total += money[1].value
    amount = round(total)
    return amount if amount >= 1_000 else None


def _name(text: str) -> str | None:
    """The words after "cho", "tới", "gửi"... up to the first word that is not a name."""
    for trigger in _TRIGGERS:
        for match in re.finditer(rf"(?<!\w){trigger}(?!\w)", text):
            words: list[str] = []
            for word in text[match.end() :].split():
                word = word.strip(",.!?")
                if not words and word in _HONORIFICS:
                    continue
                if not word.isalpha() or _is_stop(word) or len(words) == 4:
                    break
                words.append(word)
            if words:
                return " ".join(w.capitalize() for w in words)
    return None


def _note(text: str) -> str | None:
    match = _NOTE_RE.search(text)
    if match:
        note = _POLITE_END.sub("", match.group(1)).strip(" ,.")
        return note or None
    # "tiền lẩu", "tiền nhà tháng này": the first "tiền ..." that is not "chuyển tiền cho"
    for match in re.finditer(r"(?<!\w)tiền\s+(.+)$", text):
        words: list[str] = []
        for word in match.group(1).split():
            word = word.strip(",.!?")
            if not word.isalpha() or fold(word) in {"cho", "toi", "den", "gui", "nhe", "nha", "a"}:
                break
            words.append(word)
            if len(words) == 4:
                break
        if words:
            return "tiền " + " ".join(words)
    return None


def _match(name: str, book: list[Contact]) -> list[Contact]:
    key = fold(name)
    exact = [c for c in book if fold(c.name) == key]
    if exact:
        return exact
    # "Nguyễn Văn Minh" said, "Minh" saved; or "Minh" said, "Minh Anh" saved
    parts = set(key.split())
    return [c for c in book if parts & set(fold(c.name).split())]


def spoken_vnd(amount: int) -> str:
    """1200000 -> "1 triệu 200 nghìn đồng": what a speech engine reads naturally."""
    millions, rest = divmod(amount, 1_000_000)
    thousands, units = divmod(rest, 1_000)
    parts = [f"{millions} triệu"] if millions else []
    if thousands:
        parts.append(f"{thousands} nghìn")
    if units:
        parts.append(str(units))
    return " ".join(parts) + " đồng"


def parse(text: str, book: list[Contact]) -> VoiceDraft:
    said = normalise(text)
    account, rest = _account(said)
    amount = _amount(rest)
    name = _name(rest)
    note = _note(rest)

    matches = [c for c in book if c.account == account] if account else []
    if not matches and name:
        matches = _match(name, book)
    contact = matches[0] if len(matches) == 1 else None
    if contact:
        name, account = contact.name, account or contact.account

    missing = []
    if amount is None:
        missing.append("amount")
    if not name and not account:
        missing.append("recipient")
    elif not account:
        missing.append("account")

    return VoiceDraft(
        transcript=text.strip(),
        amount=amount,
        recipient_name=name,
        recipient_account=account,
        note=note,
        known_contact=contact is not None,
        candidates=[VoiceContact(name=c.name, account=c.account) for c in matches[:5]]
        if len(matches) > 1
        else [],
        missing=missing,
        readback_vi=_readback(amount, name, account, note, missing),
        spoken_vi=_spoken(amount, name, note, missing),
    )


def _readback(amount, name, account, note, missing) -> str:
    if missing:
        return _ask(missing)
    who = f"{name} ({account})" if name else account
    text = f"Chuyển {format_vnd(amount)} cho {who}"
    return text + (f", nội dung: {note}." if note else ".")


def _spoken(amount, name, note, missing) -> str:
    if missing:
        return _ask(missing)
    who = name or "số tài khoản bạn vừa nói"
    text = f"Chuyển {spoken_vnd(amount)} cho {who}"
    text += f", nội dung {note}." if note else "."
    return text + " Bạn kiểm tra lại rồi bấm kiểm tra và chuyển tiền nhé."


def _ask(missing: list[str]) -> str:
    asks = {
        "amount": "số tiền",
        "recipient": "người nhận",
        "account": "số tài khoản của người nhận",
    }
    what = " và ".join(asks[m] for m in missing)
    return f"Mình chưa nghe rõ {what}. Bạn nói lại hoặc gõ vào ô nhé."
