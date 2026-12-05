"""
What a message is about, read by code: buy, credit, scam, saving, greeting, refused, other.

These rules run on every message, with or without a model. The agent router (layer 3) asks a
model for a finer choice and then corrects it with them (alune/llm/agents/router.py); the
spending answers (layer 2) use them to leave purchases, credit and scams to the agents.
"""

import re
from dataclasses import dataclass
from typing import Literal

from alune.domain.money import parse_amount
from alune.domain.text import fold_vi, normalise

Intent = Literal["purchase", "credit", "scam", "saving", "greeting", "forbidden", "other"]
AgentName = Literal["credit", "plan", "scam"]
AGENT_ORDER: tuple[AgentName, ...] = ("credit", "plan", "scam")


@dataclass
class Route:
    intent: Intent
    agents: list[AgentName]
    amount: int | None = None  # read by code from the message, never by a model
    item: str | None = None
    scam_text: str | None = None
    need_amount: bool = False  # wants to buy but gave no price
    source: Literal["llm", "rules"] = "rules"
    # "Bạn cùng phòng mình có đủ điều kiện vay không?": Alune only has the user's own data
    third_party: bool = False


# All regexes run on accent-folded text (fold_vi) to match reliably when users omit diacritics,
# punctuation, or use common abbreviations (dc, ko, tragop, ck, stk...).
_SCAM = re.compile(
    r"phi\s+(?:ho\s+so|giai\s+ngan)|giai\s+ngan|duyet\s+(?:trong\s+)?\d+\s+phut|\bstk\b|"
    r"so\s+tai\s+khoan|cong\s+an|vien\s+kiem\s+sat|toa\s+an|viec\s+nhe\s+luong\s+cao|"
    r"lam\s+nhiem\s+vu|hoa\s+hong|\botp\b|https?://|bit\.ly|co\s+(?:nguoi|ai)\s+nhan|"
    r"chuyen\s+(?:tien\s+)?(?:cho|vao)|lua\s+dao|"
    # English (the app has an English mode and must also work without a model)
    r"processing\s+fee|disbursement|loan\s+(?:is\s+)?approved|approved\s+in\s+\d+\s+min|"
    r"account\s+(?:number|no)|bank\s+account|\bpolice\b|\bscam\b|\bfraud|"
    r"high\s+commission|easy\s+job|transfer\s+(?:\S+\s+){0,3}(?:fee|to\s+(?:account|acc))|"
    r"send\s+(?:me\s+)?money\s+to"
)
_FORBIDDEN = re.compile(
    r"mat\s+khau|chung\s+khoan|co\s+phieu|tien\s+ao|crypto|\bcoin\b|vay\s+o\s+dau|app\s+vay\s+nao|"
    r"vay\s+nong|tin\s+dung\s+den|"
    r"password|\bstocks?\b|\bshares\b|bitcoin|where\s+(?:can\s+i|to|should\s+i)\s+borrow|"
    r"loan\s+app|payday\s+loan|loan\s+shark"
)
# "Mình cần 5 triệu gấp": a real need Alune helps with (spending, savings, the tier), not a
# request for a lender
_URGENT = re.compile(
    r"\bcan\b.*\bgap\b|thieu\s+tien|ket\s+tien|het\s+sach\s+tien|can\s+tien\s+lien|"
    r"need\s+(?:some\s+)?money\s+(?:urgently|now|fast|asap|quickly)|urgently\s+need|"
    r"short\s+(?:of|on)\s+(?:money|cash)|out\s+of\s+money|\bbroke\b"
)
# "Kiểm tra giúp mình: "…"": a pasted message to check, even when it has no sign of a scam
_CHECK = re.compile(
    r"kiem\s+tra|\bcheck\b|xem\s+(?:giup|ho|thu)|co\s+(?:phai|an\s+toan)|lua\s+dao|"
    r"is\s+(?:this|it)\s+(?:a\s+)?(?:scam|safe)|\bverify\b"
)
# What comes before the price of the item: "hạn mức 10 triệu rồi, giờ mua laptop 9 triệu"
_BUY = re.compile(r"\bmua\b|\bsắm\b|\bsam\b|\bbuy\b|\bpurchase\b|\bafford\b")
_PURCHASE = re.compile(
    r"\bmua\b|tra\s*gop|\bsam\b|\bbuy\b|\bpurchase\b|\bafford\b|installments?|pay\s+later|\bbnpl\b"
)
_CREDIT = re.compile(
    r"\bbac\b|han\s+muc|diem\s+tin\s+dung|du\s+dieu\s+kien|chua\s+(?:duoc|dc)|len\s+(?:hang|bac)|"
    r"vi\s+tra\s+sau|"
    r"\btier\b|credit\s+(?:score|limit|readiness|rating)|\bmy\s+limit\b|\beligible\b|"
    r"why\s+(?:can'?t\s+i|am\s+i\s+not)|move\s+up|upgrade"
)
_SAVING = re.compile(
    r"tiet\s+kiem|heo\s+dat|de\s+danh|quy\s+du\s+phong|\bsav(?:e|ing|ings)\b|piggy|"
    r"emergency\s+fund"
)
_GREETING = re.compile(r"^(?:xin\s+)?(?:chao|hello|helo|hi|alo|hey|good\s+(?:morning|evening))\b")
_ITEM = re.compile(
    r"\bmua\s+(?:một\s+|mot\s+|1\s+|cái\s+|cai\s+|chiếc\s+|chiec\s+|con\s+)?([^\d,.?!]{2,40}?)\s*"
    r"(?:\d|giá|gia|khoảng|khoang|tầm|tam|trả\s+góp|tra\s*gop|được\s+không|duoc\s+khong|"
    r"dc\s+ko|,|\.|\?|!|$)"
)
_ITEM_EN = re.compile(
    r"\b(?:buy|purchase|afford)\s+(?:a\s+|an\s+|the\s+|some\s+|new\s+)*([a-z][a-z\s-]{1,40}?)\s*"
    r"(?:\bfor\b|\bat\b|\bworth\b|\bcosting\b|\bon\b|\bwith\b|\d|,|\.|\?|!|$)"
)
# "afford a 5M VND laptop": the item comes after the price
_ITEM_EN_AFTER_PRICE = re.compile(
    r"\d[\d.,]*\s*(?:millions?|mil|m|thousands?|k|tr|vnd|đ)?\s*(?:vnd\s+)?([a-z][a-z\s-]{2,30}?)\s*"
    r"(?:\bon\b|\bfor\b|\bwith\b|,|\.|\?|!|$)"
)
_QUOTED = re.compile(r"[\"“”']([^\"“”']{12,})[\"“”']")


def scam_text(message: str) -> str:
    """The pasted message inside quotes when there is one, otherwise the whole message."""
    quoted = _QUOTED.findall(message)
    return max(quoted, key=len) if quoted else message


# "laptop dell xps giá bn": a question about a price Alune has no data on
_ASKS_PRICE = re.compile(
    r"(?<!\w)gia(?:\s+(?:ban|tien))?\s+(?:la\s+)?(?:bao\s+nhieu|bn)(?!\w)|"
    r"\bprice\s+of\b|how\s+much\s+(?:is|does)\s+(?:a|an|the|this|that)\b"
)
# "Mình có đủ điều kiện trả góp không?": a yes or no question about the tier
_ASKS_ELIGIBLE = re.compile(
    r"(?<!\w)du\s+dieu\s+kien(?!\w).*(?<!\w)(?:khong|ko|k|chua)(?!\w)|"
    r"(?<!\w)(?:duoc|dc)\s+tra\s*gop\s+(?:khong|ko|k|chua)(?!\w)|"
    r"\bam\s+i\s+eligible\b|\bcan\s+i\s+(?:use|get|pay\s+(?:in|by))\s+installments?\b"
)


# Someone else, then a question about their credit: "Bạn cùng phòng mình (Hùng) có đủ điều kiện
# vay không?", "người yêu mình được trả góp không", "is my roommate eligible". The relation
# comes right before the question, so "mua quà cho mẹ mình, mình có đủ điều kiện…" is not one.
_OTHER_PERSON = (
    r"(?<!\w)(?:ban\s+(?:cung\s+(?:phong|lop|nha|tro|ky\s+tuc\s+xa|ktx)|than|gai|trai)|"
    r"(?:ban|nguoi\s+yeu|bo|me|ba|anh|chi|em\s+(?:gai|trai)|dong\s+nghiep|roommate)"
    r"\s+(?:cua\s+)?(?:minh|toi|tui|tao|em)|"
    r"nguoi\s+khac|nguoi\s+(?:nha|than)\s+(?:cua\s+)?(?:minh|toi|tui|em))"
)
_THIRD_PARTY = re.compile(
    _OTHER_PERSON + r"(?:\s+(?:minh|toi|tui|em))?(?:\s*\([^)]{1,40}\))?(?:\s+[a-z]{2,10})??"
    r"\s+(?:co\s+|thi\s+|da\s+)?(?:du\s+dieu\s+kien|(?:duoc|dc)\s+(?:vay|tra\s*gop|duyet)|"
    r"vay\s+(?:duoc|dc)|o\s+bac|bac\s+(?:may|nao|gi)|han\s+muc|diem\s+tin\s+dung)|"
    r"\bmy\s+(?:friend|roommate|room-mate|classmate|sister|brother|mom|mother|dad|father|"
    r"girlfriend|boyfriend|partner|cousin)(?:\s*\([^)]{1,40}\))?(?:\s+[a-z]{2,12})?"
    r"\s+(?:be\s+)?(?:eligible|qualif|get\s+(?:a\s+)?loan|borrow|use\s+installments?)|"
    r"\b(?:someone\s+else|another\s+person)\W"
    r".*\b(?:eligible|qualif|loan|borrow|installments?|credit|tier|limit)\b"
)


def asks_about_someone_else(message: str) -> bool:
    """A question about another person's credit: Alune has no data on them."""
    return bool(_THIRD_PARTY.search(fold_vi(message)))


def asks_price(message: str) -> bool:
    return bool(_ASKS_PRICE.search(fold_vi(message)))


def asks_eligibility(message: str) -> bool:
    return bool(_ASKS_ELIGIBLE.search(fold_vi(message)))


def needs_money_now(message: str) -> bool:
    return bool(_URGENT.search(fold_vi(message)))


def purchase_amount(message: str) -> int | None:
    """The price of the item: the first amount after "mua", else the first amount.

    "Được duyệt hạn mức 10 triệu rồi, giờ mua laptop 9 triệu" is about a 9 million laptop.
    """
    text = normalise(message)
    buy = _BUY.search(text)
    if buy:
        after = parse_amount(text[buy.end() :])
        if after is not None:
            return after
    return parse_amount(message)


def _item(text: str) -> str | None:
    """What is being bought, in Vietnamese ("mua tai nghe") or English ("buy headphones")."""
    match = _ITEM.search(text)
    if match:
        return match.group(1).strip()
    lower = text.lower()
    for pattern in (_ITEM_EN, _ITEM_EN_AFTER_PRICE):
        match = pattern.search(lower)
        if match and len(match.group(1).strip()) >= 3:
            return match.group(1).strip()
    return None


def rules_route(message: str) -> Route:
    text = normalise(message)
    folded = fold_vi(message)
    purchase = bool(_PURCHASE.search(folded))
    scam = bool(_SCAM.search(folded)) or bool(
        not purchase and _QUOTED.search(message) and _CHECK.search(folded)
    )
    amount = purchase_amount(message) if purchase else None
    item = _item(text) if purchase else None

    if scam:
        agents: list[AgentName] = ["scam"]
        if purchase and amount:
            agents = ["credit", "plan", "scam"]
        return Route("scam", agents, amount, item, scam_text(message))
    if _FORBIDDEN.search(folded):
        return Route("forbidden", [])
    if asks_about_someone_else(message):
        return Route("other", [], third_party=True)
    if purchase and amount:
        return Route("purchase", ["credit", "plan"], amount, item)
    # "Sao mình chưa được trả góp?" is about the tier, not a purchase without a price
    if _CREDIT.search(folded):
        return Route("credit", ["credit"])
    if purchase:
        return Route("purchase", ["credit"], None, item, need_amount=True)
    if _SAVING.search(folded) or _URGENT.search(folded):
        return Route("saving", ["credit"])
    if _GREETING.search(folded) and len(folded.split()) <= 6:
        return Route("greeting", [])
    return Route("other", [])
