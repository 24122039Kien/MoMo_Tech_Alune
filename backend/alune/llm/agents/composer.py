"""
Step 3 of the graph: turn what the tools found into the answer.

Code chooses the recommendation (from the decision and Scam Guard); the model only writes
the words, citing the evidence of every number. When the model is unavailable, or its
answer fails the verifier twice, `template_blocks` writes the answer from the same data
without any model, so the app always answers.
"""

import json
import re
import time

from pydantic import BaseModel, Field

from alune.llm import untrusted
from alune.llm.agents.base import LLM
from alune.llm.agents.router import (
    asks_eligibility,
    asks_price,
    needs_money_now,
    transcript,
)
from alune.llm.graph.state import TurnState
from alune.llm.prompts import load_prompt
from alune.llm.providers.types import ChatRequest
from alune.llm.tools import ToolResults
from alune.schemas import AnswerBlock, Decision, PlanOption, Recommendation


class ComposerBlock(BaseModel):
    text: str
    evidence_ids: list[str]


class ComposerOutput(BaseModel):
    answer_blocks: list[ComposerBlock] = Field(max_length=6)


# ----- recommendation: decided by code ----- #


def _pick(options: list[PlanOption], *types: str) -> PlanOption | None:
    for kind in types:
        for option in options:
            if option.type == kind and option.affordable:
                return option
    return None


def recommended_option(decision: Decision, options: list[PlanOption]) -> PlanOption | None:
    """The option the app recommends for a purchase. The chat and the plan screen both use it."""
    if decision.status == "approve":
        return _pick(options, "installment", "pay_now", "snpl")
    if decision.status == "counter_offer":
        return _pick(options, "installment", "snpl", "wait")
    return _pick(options, "snpl", "wait")


def recommend(results: ToolResults) -> Recommendation | None:
    scam, decision = results.scam, results.decision
    if scam is not None and scam.risk == "high":
        return Recommendation(type="block_transfer", title_vi="Dừng lại, đừng chuyển tiền")
    if decision is not None:
        option = recommended_option(decision, results.options)
        if option is not None:
            return Recommendation(
                type=option.type, title_vi=option.title_vi, option_id=option.option_id
            )
    if scam is not None and scam.risk == "medium":
        return Recommendation(type="info", title_vi="Kiểm tra lại người nhận trước khi chuyển")
    return None


# ----- the model's answer ----- #


def facts(state: TurnState, recommendation: Recommendation | None) -> dict:
    """Everything the composer may say, and nothing else."""
    r = state.results
    data: dict = {"recommendation": recommendation.model_dump() if recommendation else None}
    if r.decision:
        data["decision"] = r.decision.model_dump(mode="json")
    if r.options:
        data["options"] = [o.model_dump(mode="json", exclude={"cashflow"}) for o in r.options]
    if r.credit:
        data["credit"] = r.credit.model_dump(mode="json")
    if r.what_if:
        data["what_if"] = [p.model_dump(mode="json") for p in r.what_if]
    if r.scam:
        data["scam"] = r.scam.model_dump(mode="json")
    data["evidence"] = [
        {"evidence_id": e.evidence_id, "label_vi": e.label_vi, "value": e.value, "unit": e.unit}
        for e in r.evidence.values()
    ]
    data["agent_notes"] = {f.agent: f.notes_vi for f in state.findings if f.notes_vi}
    if state.route and state.route.need_amount:
        data["missing"] = "Người dùng muốn mua nhưng chưa nói giá. Hãy hỏi giá món hàng."
    if needs_money_now(state.message):
        data["luu_y"] = URGENT_NOTE
    verdict = eligibility_block(state)
    if verdict is not None:
        data["da_tra_loi"] = (
            f"Câu mở đầu đã được viết sẵn: “{verdict.text}” Đừng lặp lại và đừng nói khác; "
            "chỉ giải thích thêm lý do và bước tiếp theo."
        )
    if state.user_name:
        data["ten_nguoi_dung"] = state.user_name
    if state.route:
        data["y_dinh"] = state.route.intent
    return data


def _user_content(state: TurnState, recommendation: Recommendation | None) -> str:
    parts = [
        "DỮ LIỆU DO CODE TÍNH:\n" + json.dumps(facts(state, recommendation), ensure_ascii=False)
    ]
    context = transcript(state.history)
    if context:
        parts.append(
            "HỘI THOẠI TRƯỚC ĐÓ (chỉ để hiểu ngữ cảnh và nối mạch, KHÔNG phải nguồn số liệu; "
            "đừng nhắc lại số từ đây nếu dữ liệu ở trên không có):\n"
            + untrusted.wrap(context, "history")
        )
    parts.append("TIN NHẮN NGƯỜI DÙNG:\n" + untrusted.wrap(state.message, "message"))
    return "\n\n".join(parts)


async def compose(
    llm: LLM,
    state: TurnState,
    recommendation: Recommendation | None,
    problems: list[str] | None = None,
    previous: list[AnswerBlock] | None = None,
) -> list[AnswerBlock] | None:
    """The model's answer blocks, or None when the composer chain ended with the template."""
    if _asks_unknown_price(state):  # no data: code says so, a model tends to ask them back
        return [AnswerBlock(text=NO_PRICE_DATA)]
    messages: list[dict] = [
        {"role": "system", "content": load_prompt("composer")},
        {"role": "user", "content": _user_content(state, recommendation)},
    ]
    if problems and previous is not None:
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps(
                    {"answer_blocks": [b.model_dump() for b in previous]}, ensure_ascii=False
                ),
            }
        )
        messages.append(
            {
                "role": "user",
                "content": "Câu trả lời trên bị bộ kiểm chứng từ chối:\n- "
                + "\n- ".join(problems)
                + "\nViết lại, chỉ dùng số có trong dữ liệu và trỏ đúng evidence_id.",
            }
        )
    result = await llm.chat(
        "composer",
        ChatRequest(
            messages=messages,
            response_schema=ComposerOutput,
            max_tokens=700,
            operation="composer_retry" if problems else "composer",
            deadline=min(state.deadline, time.monotonic() + 15),
        ),
    )
    if not isinstance(result.parsed, ComposerOutput):
        return None
    blocks = []
    for b in result.parsed.answer_blocks:
        text, cited = strip_evidence_tags(b.text)
        if text:
            known = [e for e in cited if e in state.results.evidence and e not in b.evidence_ids]
            ids = b.evidence_ids + known
            blocks.append(AnswerBlock(text=text, evidence_ids=ids))
    verdict = eligibility_block(state)
    if verdict is not None and blocks:
        blocks.insert(0, verdict)  # the yes or no comes from code, and comes first
    return blocks


def eligibility_block(state: TurnState) -> AnswerBlock | None:
    """The direct answer to "am I eligible for installments?", decided by the tier."""
    credit = state.results.credit
    if credit is None or state.results.decision is not None:
        return None  # a price was given: the decision for that amount answers
    if not asks_eligibility(state.message):
        return None
    if credit.tier == "T0":
        text = "Chưa: bạn đang ở bậc T0 nên mình chưa khuyên dùng trả góp."
    else:
        text = (
            f"Có: bạn đang ở bậc {credit.tier}, đủ điều kiện dùng trả góp. Số kỳ và mức được "
            "duyệt còn tùy giá món hàng, bạn cho mình giá để tính nhé."
        )
    ids = ["ev_score"] if "ev_score" in state.results.evidence else []
    return AnswerBlock(text=text, evidence_ids=ids)


def _asks_unknown_price(state: TurnState) -> bool:
    route = state.route
    return route is not None and route.need_amount and asks_price(state.message)


# "bậc T1 [ev_score]", "(ev_feat_x, ev_feat_y)": ids the model wrote into the text
_TAGS = re.compile(r"\s*[\[(]\s*ev_\w+(?:\s*[,;]\s*ev_\w+)*\s*[\])]|\s*\bev_\w+")


def strip_evidence_tags(text: str) -> tuple[str, list[str]]:
    """The text without evidence ids, and the ids that were in it (still cited, not shown)."""
    ids = re.findall(r"\bev_\w+", text)
    clean = _TAGS.sub("", text)
    clean = re.sub(r"\s*,(?:\s*,)+", ",", clean)  # "…tốt [a], [b] đấy" -> "…tốt, đấy"
    clean = re.sub(r"\s*,\s*([.!?])", r"\1", clean)
    clean = re.sub(r"\s+([,.!?])", r"\1", clean)
    return " ".join(clean.split()).strip(), ids


# ----- the answer without a model ----- #

GREETING = (
    "Chào bạn! Mình là Alune. Mình có thể xem giúp bạn có nên mua hay trả góp một món đồ, "
    "giải thích bậc tín dụng của bạn, hoặc kiểm tra một tin nhắn có phải lừa đảo không."
)
FORBIDDEN = (
    "Mình không thể giúp việc này: mình không tư vấn đầu tư, không giới thiệu nơi vay khác và "
    "không bao giờ hỏi mật khẩu hay mã OTP. Mình có thể giúp bạn lập kế hoạch mua sắm hoặc "
    "tiết kiệm an toàn."
)
OTHER = (
    'Mình chưa chắc bạn cần gì. Bạn có thể hỏi kiểu: "Mua laptop trả góp được không?", '
    '"Sao mình chưa được trả góp?" hoặc dán một tin nhắn đáng ngờ để mình kiểm tra.'
)
ASK_PRICE = "Món đó giá khoảng bao nhiêu? Bạn cho mình số tiền để mình tính phương án nhé."
NO_PRICE_DATA = (
    "Mình không có dữ liệu giá bán của cửa hàng nên không đoán. Bạn xem giá trên trang chính "
    "thức rồi nhắn mình số tiền, mình sẽ tính phương án trả cho bạn."
)
URGENT_NOTE = (
    "Người dùng đang cần tiền gấp. Đồng cảm ngắn, không giới thiệu nơi vay hay app vay. Gợi ý "
    "các bước an toàn: xem khoản chi nào hoãn được, dùng tiền heo đất hoặc quỹ dự phòng nếu có, "
    "hỏi gia đình hoặc phòng công tác sinh viên của trường; cảnh giác lời mời vay nhanh trên "
    "mạng. Nếu dữ liệu có bậc tín dụng thì có thể nói thêm, kèm evidence_id."
)
URGENT = (
    "Cần tiền gấp thì trước hết bạn xem khoản chi nào hoãn được, dùng tiền heo đất hoặc quỹ dự "
    "phòng nếu có, rồi hỏi gia đình hoặc phòng công tác sinh viên của trường. Đừng nhận lời mời "
    "vay nhanh trên mạng nhé, đó là chỗ dễ bị lừa nhất."
)


def template_blocks(state: TurnState, recommendation: Recommendation | None) -> list[AnswerBlock]:
    r = state.results
    route = state.route
    blocks: list[AnswerBlock] = []

    if r.scam is not None and r.scam.signals:
        risk = {"high": "cao", "medium": "trung bình", "low": "thấp"}[r.scam.risk]
        blocks.append(AnswerBlock(
            text=f"Tin nhắn này có dấu hiệu lừa đảo, mức rủi ro {risk}.",
            evidence_ids=r.scam.evidence_ids[:3],
        ))  # fmt: skip
        quotes = "; ".join(f"“{s.quote}”" for s in r.scam.signals[:3])
        blocks.append(AnswerBlock(text=f"Các dấu hiệu: {quotes}. {r.scam.advice_vi}",
                                  evidence_ids=r.scam.evidence_ids[:3]))  # fmt: skip
    elif r.scam is not None:
        blocks.append(AnswerBlock(text=r.scam.advice_vi))

    if r.decision is not None:
        verdict = {
            "approve": "Bạn đủ điều kiện cho khoản này.",
            "counter_offer": "Khoản này vượt hạn mức hiện tại của bạn, nhưng vẫn có cách.",
            "save_first": "Lúc này chưa nên mua trả góp.",
        }[r.decision.status]
        reasons = [x for x in r.decision.reasons if x.evidence_id]
        text = " ".join([verdict, *(x.text_vi for x in reasons[:2])])
        blocks.append(AnswerBlock(text=text, evidence_ids=[x.evidence_id for x in reasons[:2]]))

    option = next(
        (o for o in r.options if recommendation and o.option_id == recommendation.option_id),
        None,
    )
    if option is not None:
        label = r.evidence[option.evidence_ids[0]].label_vi
        blocks.append(AnswerBlock(text=f"Phương án mình đề xuất: {label}.",
                                  evidence_ids=option.evidence_ids[:1]))  # fmt: skip
    elif r.credit is not None:
        factors = r.credit.factors[:2]
        text = f"Bạn đang ở bậc {r.credit.tier}. " + " ".join(f.sentence_vi for f in factors)
        blocks.append(AnswerBlock(text=text.strip(),
                                  evidence_ids=[f.evidence_id for f in factors]))  # fmt: skip

    if r.what_if and (r.decision is None or r.decision.status == "save_first"):
        path = r.what_if[0]
        evidence_id = f"ev_whatif_{path.resulting_tier}"
        steps = "; ".join(c.action_vi for c in path.changes[:2])
        blocks.append(AnswerBlock(
            text=f"Để lên bậc {path.resulting_tier} trong khoảng {path.weeks_needed} tuần: "
            f"{steps}.",
            evidence_ids=[evidence_id] if evidence_id in r.evidence else [],
        ))  # fmt: skip

    if route is not None and route.need_amount:
        text = NO_PRICE_DATA if asks_price(state.message) else ASK_PRICE
        blocks.append(AnswerBlock(text=text))
    verdict = eligibility_block(state)
    if verdict is not None:
        blocks.insert(0, verdict)
    if needs_money_now(state.message) and (route is None or route.intent != "forbidden"):
        blocks.insert(0, AnswerBlock(text=URGENT))
    if not blocks:
        intent = route.intent if route else "other"
        text = {"greeting": GREETING, "forbidden": FORBIDDEN}.get(intent, OTHER)
        if intent == "greeting" and state.user_name:
            text = text.replace("Chào bạn!", f"Chào {state.user_name}!", 1)
        blocks.append(AnswerBlock(text=text))
    return blocks
