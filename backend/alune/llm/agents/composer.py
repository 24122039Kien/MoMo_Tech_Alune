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

from alune import clock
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
from alune.purchase_plan import build_plan
from alune.schemas import AnswerBlock, Decision, PlanOption, Recommendation, WhatIfChange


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


def attach_plan(state: TurnState, recommendation: Recommendation | None) -> None:
    """The purchase plan of the turn (alune/purchase_plan.py), with its evidence."""
    r = state.results
    r.plan = None
    if r.decision is None or recommendation is None or recommendation.option_id is None:
        return
    item = state.route.item if state.route else None
    built = build_plan(
        r.decision, r.options, r.evidence, recommendation.option_id, item, clock.today(),
        r.what_if,
    )  # fmt: skip
    if built is not None:
        r.plan, evidence = built
        r.evidence[evidence.evidence_id] = evidence


# ----- the model's answer ----- #


def facts(state: TurnState, recommendation: Recommendation | None) -> dict:
    """Everything the composer may say, and nothing else."""
    r = state.results
    data: dict = {"recommendation": recommendation.model_dump() if recommendation else None}
    if r.decision:
        data["decision"] = r.decision.model_dump(mode="json")
    if r.options:
        # no raw ratio: "1563% thu nhập" of paying 50 triệu at once means nothing to a student
        data["options"] = [
            o.model_dump(mode="json", exclude={"cashflow", "payment_to_min_income"})
            for o in r.options
        ]
    if r.plan:
        en = state.language == "en"
        data["ke_hoach"] = {
            "evidence_id": r.plan.evidence_ids[0],
            "ket_luan": r.plan.summary_en if en else r.plan.summary_vi,
            "cac_buoc": [
                {"ngay": s.when.isoformat(), "viec": s.text_en if en else s.text_vi}
                for s in r.plan.steps
            ],
        }
    if r.credit:
        data["credit"] = r.credit.model_dump(mode="json")
    if r.what_if:
        data["what_if"] = [p.model_dump(mode="json") for p in r.what_if]
    if r.scam:
        data["scam"] = r.scam.model_dump(mode="json")
    if "ev_financial_context" in r.evidence:
        data["financial_context"] = r.evidence["ev_financial_context"].detail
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
        text = NO_PRICE_DATA_EN if state.language == "en" else NO_PRICE_DATA
        return [AnswerBlock(text=text)]
    system_prompt = load_prompt("composer")
    if state.language == "en":
        system_prompt += (
            "\n\nCRITICAL LANGUAGE REQUIREMENT: The user has switched the app to ENGLISH. "
            "You MUST write EVERY sentence in answer_blocks strictly in clear, friendly, "
            "natural English. Do NOT reply in Vietnamese. Still keep all numbers strictly "
            "grounded in the provided data and attach the exact evidence_ids."
        )
    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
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
    if state.route is not None and state.route.third_party:
        return None  # the user's tier says nothing about a friend
    if not asks_eligibility(state.message):
        return None
    if state.language == "en":
        text = (
            "Not yet: you are in tier T0, so I don't recommend installments for now."
            if credit.tier == "T0"
            else f"Yes: you are in tier {credit.tier}, so you can use installments. The term and "
            "approved amount depend on the item's price: tell me the price and I'll work it out."
        )
    elif credit.tier == "T0":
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
THIRD_PARTY = (
    "Mình chỉ có dữ liệu ví của chính bạn, nên không biết người khác có đủ điều kiện vay hay "
    "trả góp không. Bạn ấy có thể tự mở Alune trên tài khoản của mình để xem bậc tín dụng. "
    "Nếu bạn muốn, mình xem giúp bậc của chính bạn nhé."
)
ASK_PRICE = "Món đó giá khoảng bao nhiêu? Bạn cho mình số tiền để mình tính phương án nhé."
NO_PRICE_DATA = (
    "Mình không có dữ liệu giá bán của cửa hàng nên không đoán. Bạn xem giá trên trang chính "
    "thức rồi nhắn mình số tiền, mình sẽ tính phương án trả cho bạn."
)
NO_PRICE_DATA_EN = (
    "I don't have store price data, so I won't guess. Check the price on the official site, "
    "send me the amount and I'll work out how you could pay for it."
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

GREETING_EN = (
    "Hi there! I'm Alune, your AI finance assistant. I can help you evaluate a purchase or "
    "installment plan, explain your credit readiness tier, or check a suspicious message for scams."
)
FORBIDDEN_EN = (
    "I can't help with that: I don't give investment advice, recommend external lenders, or ask "
    "for passwords or OTPs. I can help you plan a purchase or save safely instead."
)
OTHER_EN = (
    "I'm not quite sure what you need yet. Try asking: \"Can I afford a 5M VND laptop on "
    'installments?", "Why am I at my current credit tier?", or paste a suspicious message to scan.'
)
THIRD_PARTY_EN = (
    "I only have your own wallet data, so I can't tell whether someone else is eligible for a "
    "loan or installments. They can open Alune with their own account to see their tier. "
    "If you like, I can check yours."
)
SCAM_ADVICE_EN = {
    "high": "Do not transfer money. This is a well-known scam script; block and report the sender.",
    "medium": "Don't transfer yet. Check the sender through an official channel first.",
    "low": "No clear scam signs, but always double-check the recipient before transferring.",
}
URGENT_EN = (
    "If you need money urgently, first see which expenses can wait, use your piggy bank or "
    "emergency fund if you have one, then ask your family or your university's student affairs "
    "office. Don't take quick online loan offers: that is where scams happen most."
)
ASK_PRICE_EN = (
    "How much does that item cost? Share the price and I'll calculate the best options for you."
)


def _step_en(change: WhatIfChange) -> str:
    """One step of the path to the next tier, in English (the steps come from ml/toolbox.py)."""
    need = int(abs(change.to_value - change.from_value))
    if change.feature == "income_months_active":
        return f"have part-time income for {need} more month(s) in a row"
    if change.feature == "negative_cashflow_months":
        return f"keep spending below income for the next {need} month(s)"
    if change.feature == "late_bills_6m" and change.to_value == 3 and change.from_value == 0:
        return "pay your first 3 installments on time"
    if change.feature == "late_bills_6m":
        return "pay every bill on time for the next 6 months"
    if change.feature == "piggy_deposits_6m":
        return f"save in your piggy bank every week for {need} weeks"
    if change.feature == "impulse_spend_pct":
        return "keep impulse shopping under 20% of spending"
    return change.label_vi


def _plan_blocks(state: TurnState) -> list[AnswerBlock]:
    """The conclusion, the main reason and the first step of the purchase plan."""
    r, is_en = state.results, state.language == "en"
    assert r.plan is not None and r.decision is not None
    plan_ev = r.plan.evidence_ids[:1]
    blocks = [AnswerBlock(text=r.plan.summary_en if is_en else r.plan.summary_vi,
                          evidence_ids=plan_ev)]  # fmt: skip
    reason = next((x for x in r.decision.reasons if x.evidence_id), None)
    if reason is not None and not is_en:
        blocks.append(AnswerBlock(text=reason.text_vi, evidence_ids=[reason.evidence_id]))
    if r.plan.steps:
        first = r.plan.steps[0]
        step = first.text_en if is_en else first.text_vi
        step = step[:1].lower() + step[1:]
        blocks.append(AnswerBlock(
            text=f"First step: {step}" if is_en else f"Bước đầu tiên: {step}",
            evidence_ids=first.evidence_ids,
        ))  # fmt: skip
    return blocks


def template_blocks(state: TurnState, recommendation: Recommendation | None) -> list[AnswerBlock]:
    """The answer without a model, from the same data, in the order a person would say it."""
    blocks = [
        *_scam_blocks(state),
        *_decision_blocks(state),
        *_option_blocks(state, recommendation),
        *_what_if_blocks(state),
        *_price_blocks(state),
    ]
    verdict = eligibility_block(state)
    if verdict is not None:
        blocks.insert(0, verdict)
    route = state.route
    if needs_money_now(state.message) and (route is None or route.intent != "forbidden"):
        blocks.insert(0, AnswerBlock(text=URGENT_EN if state.language == "en" else URGENT))
    return blocks or [_small_talk_block(state)]


def _scam_blocks(state: TurnState) -> list[AnswerBlock]:
    scam, is_en = state.results.scam, state.language == "en"
    if scam is None:
        return []
    if not scam.signals:
        # same advice as the Vietnamese one, by risk: a medium risk raised by the small
        # model has no quoted signal but is not "nothing found"
        return [AnswerBlock(text=SCAM_ADVICE_EN[scam.risk] if is_en else scam.advice_vi)]
    ids = scam.evidence_ids[:3]
    if is_en:
        quotes = "; ".join(f'"{s.quote}"' for s in scam.signals[:3])
        return [
            AnswerBlock(text=f"This message shows scam indicators with {scam.risk} risk.",
                        evidence_ids=ids),
            AnswerBlock(text=f"Detected signals: {quotes}. Do not transfer money or share "
                             "OTP/PIN.", evidence_ids=ids),
        ]  # fmt: skip
    risk = {"high": "cao", "medium": "trung bình", "low": "thấp"}[scam.risk]
    quotes = "; ".join(f"“{s.quote}”" for s in scam.signals[:3])
    return [
        AnswerBlock(text=f"Tin nhắn này có dấu hiệu lừa đảo, mức rủi ro {risk}.", evidence_ids=ids),
        AnswerBlock(text=f"Các dấu hiệu: {quotes}. {scam.advice_vi}", evidence_ids=ids),
    ]


VERDICT_EN = {
    "approve": "You are eligible for this purchase plan.",
    "counter_offer": "This exceeds your current limit, but there are safer alternatives.",
    "save_first": "It is safer to save first before buying on installments right now.",
}
VERDICT_VI = {
    "approve": "Bạn đủ điều kiện cho khoản này.",
    "counter_offer": "Khoản này vượt hạn mức hiện tại của bạn, nhưng vẫn có cách.",
    "save_first": "Lúc này chưa nên mua trả góp.",
}


def _decision_blocks(state: TurnState) -> list[AnswerBlock]:
    r = state.results
    if r.decision is None:
        return []
    if r.plan is not None:
        return _plan_blocks(state)
    reasons = [x for x in r.decision.reasons if x.evidence_id][:2]
    if state.language == "en":
        text = VERDICT_EN[r.decision.status]
    else:
        text = " ".join([VERDICT_VI[r.decision.status], *(x.text_vi for x in reasons)])
    return [AnswerBlock(text=text, evidence_ids=[x.evidence_id for x in reasons])]


def _option_blocks(state: TurnState, recommendation: Recommendation | None) -> list[AnswerBlock]:
    """The recommended option (when there is no plan) and the active savings goal; else credit."""
    r, is_en = state.results, state.language == "en"
    option = next(
        (o for o in r.options if recommendation and o.option_id == recommendation.option_id),
        None,
    )
    if option is None:
        return _credit_blocks(state)
    blocks = []
    if r.plan is None:
        label = r.evidence[option.evidence_ids[0]].label_vi
        blocks.append(AnswerBlock(
            text=f"Recommended option: {option.type} ({option.months} months)."
            if is_en
            else f"Phương án mình đề xuất: {label}.",
            evidence_ids=option.evidence_ids[:1],
        ))  # fmt: skip
    # Nếu đang có mục tiêu tiết kiệm trong heo đất, nhắc ngắn gọn tác động đến mục tiêu đó
    ctx_ev = r.evidence.get("ev_financial_context")
    goals = (ctx_ev.detail.get("active_goals") if ctx_ev and isinstance(ctx_ev.detail, dict)
             else None) or []  # fmt: skip
    if goals and r.decision is not None:
        goal_note = (
            "Note: you have an active savings goal (piggy bank funds are not auto-withdrawn); "
            "consider how this purchase affects that goal before deciding."
            if is_en
            else (
                f"Lưu ý: bạn đang tích lũy cho mục tiêu “{goals[0]['name']}” "
                "(tiền heo đất không tự rút để chi), nên cân nhắc tác động tới tiến độ "
                "mục tiêu này trước khi quyết định."
            )
        )
        blocks.append(AnswerBlock(text=goal_note, evidence_ids=["ev_financial_context"]))
    return blocks


def _credit_blocks(state: TurnState) -> list[AnswerBlock]:
    credit = state.results.credit
    if credit is None:
        return []
    factors = credit.factors[:2]
    text = (
        f"Your current credit readiness tier is {credit.tier}."
        if state.language == "en"
        else f"Bạn đang ở bậc {credit.tier}. " + " ".join(f.sentence_vi for f in factors)
    )
    return [AnswerBlock(text=text.strip(), evidence_ids=[f.evidence_id for f in factors])]


def _what_if_blocks(state: TurnState) -> list[AnswerBlock]:
    r = state.results
    if not r.what_if or (r.decision is not None and r.decision.status != "save_first"):
        return []
    path = r.what_if[0]
    evidence_id = f"ev_whatif_{path.resulting_tier}"
    if state.language == "en":
        steps = "; ".join(_step_en(c) for c in path.changes[:2])
        text = f"To reach tier {path.resulting_tier} in about {path.weeks_needed} weeks: {steps}."
    else:
        steps = "; ".join(c.action_vi for c in path.changes[:2])
        text = f"Để lên bậc {path.resulting_tier} trong khoảng {path.weeks_needed} tuần: {steps}."
    return [AnswerBlock(text=text, evidence_ids=[evidence_id] if evidence_id in r.evidence else [])]


def _price_blocks(state: TurnState) -> list[AnswerBlock]:
    """Wants to buy but gave no price: ask for it, or say there is no store price data."""
    if state.route is None or not state.route.need_amount:
        return []
    is_en = state.language == "en"
    if asks_price(state.message):
        return [AnswerBlock(text=NO_PRICE_DATA_EN if is_en else NO_PRICE_DATA)]
    return [AnswerBlock(text=ASK_PRICE_EN if is_en else ASK_PRICE)]


def _small_talk_block(state: TurnState) -> AnswerBlock:
    """Nothing computed: greet, refuse a forbidden request, or say what Alune can do."""
    intent = state.route.intent if state.route else "other"
    if state.route is not None and state.route.third_party:
        return AnswerBlock(text=THIRD_PARTY_EN if state.language == "en" else THIRD_PARTY)
    if state.language == "en":
        text = {"greeting": GREETING_EN, "forbidden": FORBIDDEN_EN}.get(intent, OTHER_EN)
        if intent == "greeting" and state.user_name:
            text = text.replace("Hi there!", f"Hi {state.user_name}!", 1)
    else:
        text = {"greeting": GREETING, "forbidden": FORBIDDEN}.get(intent, OTHER)
        if intent == "greeting" and state.user_name:
            text = text.replace("Chào bạn!", f"Chào {state.user_name}!", 1)
    return AnswerBlock(text=text)
