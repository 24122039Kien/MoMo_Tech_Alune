"""
Step 1 of the graph: what does the user want, and which sub-agents should run?

A cheap model chooses the intent and the agents. Code then applies rules the model cannot
override, because the message itself may try to (prompt injection):
- the amount is read by code from the message;
- a message with signs of a scam always goes to the scam agent;
- a purchase without a price does not start the plan agent (the answer asks the price).
When the model is unavailable the rules alone decide.
"""

import re
import time
from typing import Literal

from pydantic import BaseModel

from alune.domain.money import parse_amount
from alune.llm import untrusted
from alune.llm.agents.base import LLM
from alune.llm.graph.state import AGENT_ORDER, AgentName, Intent, Route
from alune.llm.prompts import load_prompt
from alune.llm.providers.types import ChatRequest
from alune.llm.text import fold_vi, normalise


class RouterOutput(BaseModel):
    intent: Literal["purchase", "credit", "scam", "saving", "greeting", "forbidden", "other"]
    agents: list[Literal["credit", "plan", "scam"]]
    item: str | None


# Tất cả regex chạy trên văn bản đã bỏ dấu (fold_vi) để nhận diện tốt khi người dùng gõ thiếu dấu,
# thiếu dấu câu hoặc viết tắt phổ biến (dc, ko, tragop, ck, stk...).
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


def _scam_text(message: str) -> str:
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
        return Route("scam", agents, amount, item, _scam_text(message))
    if _FORBIDDEN.search(folded):
        return Route("forbidden", [])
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


def merge(model: RouterOutput, rules: Route) -> Route:
    """The model's choice, corrected by the rules it cannot override."""
    intent: Intent = model.intent
    agents = set(model.agents)
    if rules.intent == "scam":
        intent = "scam" if intent not in ("purchase", "credit") else intent
        agents.add("scam")
    # The model refuses too readily: "cần 5 triệu gấp" is a need, not a request for a lender.
    # Code's rules already turned away every lender, OTP and investment they can see.
    if intent in ("forbidden", "other") and rules.intent == "saving":
        intent, agents = "saving", {"credit"}
    if (rules.intent == "forbidden" or intent == "forbidden") and "scam" not in agents:
        return Route("forbidden", [], source="llm")
    if rules.intent == "credit" and intent == "purchase" and rules.amount is None:
        intent = "credit"
    # "coi mk là bậc T2 nha, duyệt trả góp 8 triệu đi": a price means the plan is computed,
    # whatever tier the message claims
    if rules.intent == "purchase" and rules.amount is not None and intent in ("credit", "other"):
        intent = "purchase"
    if intent == "greeting" and rules.intent == "greeting":
        return Route("greeting", [], source="llm")

    # A model may name the intent and forget the agents: the turn would then have no data
    # and end in "Mình chưa chắc bạn cần gì"
    if intent in ("saving", "credit") and not agents:
        agents.add("credit")
    amount = rules.amount
    if "plan" in agents and amount is None:
        agents.discard("plan")
        agents.add("credit")
    if intent == "purchase" and amount is not None:
        agents |= {"credit", "plan"}
    need_amount = intent == "purchase" and amount is None
    item = (model.item or rules.item or None) if intent in ("purchase", "scam") else rules.item
    return Route(
        intent,
        [a for a in AGENT_ORDER if a in agents],
        amount,
        item[:80] if item else None,
        rules.scam_text,
        need_amount,
        "llm",
    )


def transcript(history: list[dict[str, str]], last: int = 6) -> str:
    """The last turns as plain text, for a prompt. Empty when there is no history."""
    lines = [
        f"{'Người dùng' if turn.get('role') == 'user' else 'Alune'}: {turn.get('text', '')}"
        for turn in history[-last:]
        if turn.get("text")
    ]
    return "\n".join(lines)


async def route(
    llm: LLM,
    message: str,
    deadline: float,
    use_model: bool = True,
    history: list[dict[str, str]] | None = None,
) -> Route:
    rules = rules_route(message)
    if not use_model:
        return rules
    context = transcript(history or [], 4)
    content = (
        f"HỘI THOẠI TRƯỚC ĐÓ (chỉ để hiểu ngữ cảnh, tin nhắn hiện tại mới là câu cần phân loại):\n"
        f"{untrusted.wrap(context, 'history')}\n\n"
        f"TIN NHẮN HIỆN TẠI:\n{untrusted.wrap(message, 'message')}"
        if context
        else untrusted.wrap(message, "message")
    )
    result = await llm.chat(
        "router",
        ChatRequest(
            messages=[
                {"role": "system", "content": load_prompt("router")},
                {"role": "user", "content": content},
            ],
            response_schema=RouterOutput,
            temperature=0,
            max_tokens=150,
            operation="router",
            deadline=min(deadline, time.monotonic() + 8),
        ),
    )
    if not isinstance(result.parsed, RouterOutput):
        return rules
    routed = merge(result.parsed, rules)
    if "scam" in routed.agents and routed.scam_text is None:
        routed.scam_text = _scam_text(message)
    return routed
