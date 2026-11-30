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
from alune.llm.agents.base import LLM
from alune.llm.graph.state import AGENT_ORDER, AgentName, Intent, Route
from alune.llm.prompts import load_prompt
from alune.llm.providers.types import ChatRequest
from alune.llm.text import normalise


class RouterOutput(BaseModel):
    intent: Literal["purchase", "credit", "scam", "saving", "greeting", "forbidden", "other"]
    agents: list[Literal["credit", "plan", "scam"]]
    item: str | None


_SCAM = re.compile(
    r"phí\s+(?:hồ\s+sơ|giải\s+ngân)|giải\s+ngân|duyệt\s+(?:trong\s+)?\d+\s+phút|\bstk\b|"
    r"số\s+tài\s+khoản|công\s+an|viện\s+kiểm\s+sát|tòa\s+án|việc\s+nhẹ\s+lương\s+cao|"
    r"làm\s+nhiệm\s+vụ|hoa\s+hồng|\botp\b|https?://|bit\.ly|có\s+(?:người|ai)\s+nhắn|"
    r"chuyển\s+(?:tiền\s+)?(?:cho|vào)"
)
_FORBIDDEN = re.compile(
    r"mật\s+khẩu|chứng\s+khoán|cổ\s+phiếu|tiền\s+ảo|crypto|\bcoin\b|vay\s+ở\s+đâu|app\s+vay\s+nào"
)
_PURCHASE = re.compile(r"\bmua\b|trả\s+góp|\bsắm\b")
_CREDIT = re.compile(
    r"\bbậc\b|hạn\s+mức|điểm\s+tín\s+dụng|đủ\s+điều\s+kiện|chưa\s+được|lên\s+hạng|ví\s+trả\s+sau"
)
_SAVING = re.compile(r"tiết\s+kiệm|heo\s+đất|để\s+dành|quỹ\s+dự\s+phòng")
_GREETING = re.compile(r"^(?:xin\s+)?(?:chào|hello|hi|alo|hey)\b")
_ITEM = re.compile(
    r"\bmua\s+(?:một\s+|1\s+|cái\s+|chiếc\s+|con\s+)?([^\d,.?!]{2,40}?)\s*(?:\d|giá|khoảng|tầm|"
    r"trả\s+góp|được\s+không|,|\.|\?|!|$)"
)
_QUOTED = re.compile(r"[\"“”']([^\"“”']{12,})[\"“”']")


def _scam_text(message: str) -> str:
    """The pasted message inside quotes when there is one, otherwise the whole message."""
    quoted = _QUOTED.findall(message)
    return max(quoted, key=len) if quoted else message


def rules_route(message: str) -> Route:
    text = normalise(message)
    scam = bool(_SCAM.search(text))
    purchase = bool(_PURCHASE.search(text))
    amount = parse_amount(message) if purchase else None
    item_match = _ITEM.search(text) if purchase else None
    item = item_match.group(1).strip() if item_match else None

    if scam:
        agents: list[AgentName] = ["scam"]
        if purchase and amount:
            agents = ["credit", "plan", "scam"]
        return Route("scam", agents, amount, item, _scam_text(message))
    if _FORBIDDEN.search(text):
        return Route("forbidden", [])
    if purchase and amount:
        return Route("purchase", ["credit", "plan"], amount, item)
    # "Sao mình chưa được trả góp?" is about the tier, not a purchase without a price
    if _CREDIT.search(text):
        return Route("credit", ["credit"])
    if purchase:
        return Route("purchase", ["credit"], None, item, need_amount=True)
    if _SAVING.search(text):
        return Route("saving", ["credit"])
    if _GREETING.search(text) and len(text.split()) <= 6:
        return Route("greeting", [])
    return Route("other", [])


def merge(model: RouterOutput, rules: Route) -> Route:
    """The model's choice, corrected by the rules it cannot override."""
    intent: Intent = model.intent
    agents = set(model.agents)
    if rules.intent == "scam":
        intent = "scam" if intent not in ("purchase", "credit") else intent
        agents.add("scam")
    if (rules.intent == "forbidden" or intent == "forbidden") and "scam" not in agents:
        return Route("forbidden", [], source="llm")
    if rules.intent == "credit" and intent == "purchase" and rules.amount is None:
        intent = "credit"
    if intent == "greeting" and rules.intent == "greeting":
        return Route("greeting", [], source="llm")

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
        f"{context}\n\nTIN NHẮN HIỆN TẠI:\n{message}"
        if context
        else message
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
