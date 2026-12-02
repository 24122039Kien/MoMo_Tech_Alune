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

from alune.domain.money import format_vnd
from alune.domain.text import normalise
from alune.schemas import VoiceBatchDraft, VoiceContact, VoiceDraft
from alune.voice_amount import read_amounts
from alune.wallet import WalletView

# "số tài khoản 0123 456 789", "stk 0912345678", "số điện thoại 0912..."
_ACCOUNT_RE = re.compile(
    r"(?:số tài khoản|tài khoản|stk|số điện thoại|sđt|số ví)\s*(?:là\s*)?(\d(?:[\s.-]?\d){7,18})"
)
_NOTE_RE = re.compile(r"(?:với nội dung|nội dung|ghi chú|lời nhắn|lý do)\s*(?:là\s*)?(.+)$")
# "đừng chuyển...": the user is not asking for a transfer
REFUSAL_RE = re.compile(
    r"(?<!\w)(?:đừng|không chuyển|chưa chuyển|không gửi|khoan đã|khoan chuyển|hủy|huỷ)(?!\w)"
)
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
        "và",
        "cùng",
        "nửa",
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


def _second_person(text: str, name: str, book: list[Contact]) -> bool:
    """ "cho Khoa và Lan": a second saved contact right after the first name."""
    after = text.split(name.lower(), 1)[-1].split()
    if len(after) < 2 or after[0].strip(",") not in ("và", "với", "cùng", "lẫn"):
        return False
    return bool(_match(after[1].strip(",.!?"), book))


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
    note = _note(said)
    # The note is free text: "đừng quên" or "nợ 50k" in it is neither a refusal nor the amount
    marker = _NOTE_RE.search(said)
    command = said[: marker.start()] if marker else said
    if REFUSAL_RE.search(command):
        return _nothing(text, "Mình nghe là bạn chưa muốn chuyển, nên không điền gì cả.")

    account, rest = _account(command)
    amounts = read_amounts(rest)
    name = _name(rest)
    several = sum(a is not None for a in amounts) > 1
    if several or (name and _second_person(rest, name, book)):
        return _nothing(
            text, "Mỗi lần mình chỉ làm được một số tiền cho một người. Bạn nói từng khoản nhé."
        )
    amount = amounts[0] if len(amounts) == 1 else None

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


MAX_PEOPLE = 5
_SEPARATOR = re.compile(r"\s*(?:[,;]|(?<!\w)(?:và|rồi|sau đó|với|cùng|lẫn)(?!\w))\s*")
_EACH = re.compile(r"(?<!\w)mỗi\s+(?:người|bạn|đứa)(?!\w)")
_HAS_TRIGGER = re.compile(rf"(?<!\w)(?:{'|'.join(_TRIGGERS)})(?!\w)")


def parse_many(text: str, book: list[Contact]) -> VoiceBatchDraft:
    """One sentence for one or more people: a draft for each, never a transfer.

    "chuyển cho Khoa 100 nghìn và Lan 200 nghìn", "chuyển Khoa 100k, Lan 200k",
    "chuyển cho Khoa và Lan mỗi người 150 nghìn". A piece that has neither an amount nor a
    saved contact is part of the note ("tiền lẩu và nước"), not another person.
    """
    said = normalise(text)
    marker = _NOTE_RE.search(said)
    command = said[: marker.start()] if marker else said
    note = _note(said)
    if REFUSAL_RE.search(command):
        return _no_batch(text, "Mình nghe là bạn chưa muốn chuyển, nên không điền gì cả.")

    each = _EACH.search(command)
    if each:
        amounts = read_amounts(command)
        names = [p for p in _SEPARATOR.split(command[: each.start()]) if p.strip()]
        if len(amounts) == 1 and amounts[0] is not None and len(names) > 1:
            pieces = [f"{name} {spoken_vnd(amounts[0])}" for name in names]
        else:
            pieces = [command]
    else:
        pieces = _pieces(command, book)

    if len(pieces) > MAX_PEOPLE:
        return _no_batch(
            text, f"Mình chỉ chuyển được tối đa {MAX_PEOPLE} người một lần. Bạn tách ra nói nhé."
        )
    if len(pieces) == 1:
        return _batch([parse(text, book)], text)
    suffix = f" nội dung {note}" if note else ""
    drafts = [
        parse((p if _HAS_TRIGGER.search(p) else f"chuyển cho {p}") + suffix, book) for p in pieces
    ]
    return _batch(drafts, text)


def _pieces(command: str, book: list[Contact]) -> list[str]:
    """The sentence cut at "và", "," ...: one piece per person."""
    pieces: list[str] = []
    for part in (p for p in _SEPARATOR.split(command) if p.strip()):
        name = _name(part if _HAS_TRIGGER.search(part) else f"chuyển cho {part}")
        is_person = bool(read_amounts(part)) or bool(name and _match(name, book))
        if pieces and not is_person:
            pieces[-1] += f" {part}"  # "tiền lẩu và nước": still the note of the one before
        else:
            pieces.append(part)
    return pieces or [command]


def _batch(drafts: list[VoiceDraft], text: str) -> VoiceBatchDraft:
    if len(drafts) == 1 and drafts[0].missing == ["amount", "recipient"]:
        return _no_batch(text, drafts[0].readback_vi)  # nothing was understood
    complete = all(not d.missing for d in drafts)
    total = sum(d.amount or 0 for d in drafts) if all(d.amount for d in drafts) else None
    if len(drafts) == 1:
        readback, spoken = drafts[0].readback_vi, drafts[0].spoken_vi
    elif complete:
        parts = [
            f"{format_vnd(d.amount)} cho {d.recipient_name or d.recipient_account}" for d in drafts
        ]
        spoken_parts = [
            f"{spoken_vnd(d.amount)} cho {d.recipient_name or 'số tài khoản'}" for d in drafts
        ]
        readback = f"Chuyển {', '.join(parts)}. Tổng {format_vnd(total)}."
        spoken = (
            f"Chuyển {', '.join(spoken_parts)}. Tổng {spoken_vnd(total)}. "
            "Bạn kiểm tra lại rồi xác nhận từng người nhé."
        )
    else:
        first = next(d for d in drafts if d.missing)
        readback = spoken = first.readback_vi
    return VoiceBatchDraft(
        transcript=text.strip(),
        transfers=drafts,
        total=total,
        readback_vi=readback,
        spoken_vi=spoken,
    )


def _no_batch(text: str, why: str) -> VoiceBatchDraft:
    return VoiceBatchDraft(transcript=text.strip(), issue_vi=why, readback_vi=why, spoken_vi=why)


def _nothing(text: str, why: str) -> VoiceDraft:
    """A draft that fills no field, with the reason."""
    return VoiceDraft(
        transcript=text.strip(),
        missing=["amount", "recipient"],
        readback_vi=why,
        spoken_vi=why,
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
    hint = " Ví dụ số tiền: “một triệu hai trăm nghìn”." if "amount" in missing else ""
    return f"Mình chưa nghe rõ {what}. Bạn nói lại hoặc gõ vào ô nhé.{hint}"
