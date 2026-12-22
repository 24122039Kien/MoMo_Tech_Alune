"""
The agent graph with a scripted model: golden personas, parallel sub-agents,
bounds (timeouts, tool rounds, busy), the verifier gate and its one retry.
No network: the model is a fake that answers by operation.
"""

import asyncio
import json
import time
from collections.abc import Callable

import pytest

from alune.demo.toolbox import DemoToolbox
from alune.domain.money import find_mentions, format_vnd, parse_amount
from alune.errors import AluneError
from alune.llm.agents.composer import ComposerBlock, ComposerOutput
from alune.llm.agents.router import RouterOutput, rules_route
from alune.llm.graph.build import GraphConfig, Orchestrator
from alune.llm.judge import JudgeVerdict
from alune.llm.providers.types import ChatRequest, ChatResult
from alune.llm.verifier import verify
from alune.schemas import AnswerBlock, ChatResponse, Evidence

AN = ("u_an", "Mua tai nghe 1,8 triệu trả góp được không?")
BINH = ("u_binh", "Mình muốn mua laptop 15 triệu")
CHI_SCAM = "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK 0123456789 để giải ngân ngay"
CHI = ("u_chi", f'Có người nhắn mình: "{CHI_SCAM}"')


# ----- a scripted model ----- #


def template() -> ChatResult:
    return ChatResult(message=None, provider="template", model="")


def text(content: str) -> ChatResult:
    return ChatResult(message={"role": "assistant", "content": content}, provider="f", model="m")


def parsed(model) -> ChatResult:
    message = {"role": "assistant", "content": model.model_dump_json()}
    return ChatResult(message=message, provider="f", model="m", parsed=model)


def tool_call(name: str, arguments: dict, call_id: str = "call_1") -> ChatResult:
    call = {"id": call_id, "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)}}  # fmt: skip
    return ChatResult(message={"role": "assistant", "content": None, "tool_calls": [call]},
                      provider="f", model="m")  # fmt: skip


Script = Callable[[str, ChatRequest], ChatResult]


class FakeLLM:
    def __init__(self, script: Script, delay: dict[str, float] | None = None):
        self.script = script
        self.delay = delay or {}
        self.calls: list[str] = []

    async def chat(self, role: str, request: ChatRequest) -> ChatResult:
        self.calls.append(request.operation)
        wait = self.delay.get(request.operation, 0)
        if wait:
            await asyncio.sleep(wait)
        return self.script(role, request)


def off(role: str, request: ChatRequest) -> ChatResult:
    return template()


def after_tool(request: ChatRequest) -> bool:
    return request.messages[-1]["role"] == "tool"


def run(llm, user_message: tuple[str, str], **config) -> ChatResponse:
    orchestrator = Orchestrator(llm, DemoToolbox(), GraphConfig(**config))
    return asyncio.run(orchestrator.run_turn(*user_message))


def block_ids(response: ChatResponse) -> set[str]:
    return {i for b in response.answer_blocks for i in b.evidence_ids}


# ----- golden personas, without any model ----- #


def test_an_gets_a_3_month_installment() -> None:
    response = run(FakeLLM(off), AN)
    card = next(c for c in response.cards if c.type == "plan_compare")
    assert card.data["decision"]["tier"] == "T1"
    assert card.data["decision"]["status"] == "approve"
    inst = next(o for o in response.alternatives if o.option_id == "inst_3")
    assert inst.affordable and inst.monthly_payment == 600_000
    assert response.recommendation and response.recommendation.type == "installment"
    assert response.meta.fallback and response.meta.claims_total > 0
    assert response.meta.claims_grounded == response.meta.claims_total
    assert "600.000đ" in " ".join(b.text for b in response.answer_blocks)


def test_binh_is_told_to_save_first_with_a_short_path() -> None:
    response = run(FakeLLM(off), BINH)
    decision = next(c for c in response.cards if c.type == "plan_compare").data["decision"]
    assert decision["tier"] == "T0" and decision["status"] == "save_first"
    assert not any(o.type == "installment" for o in response.alternatives)
    assert response.recommendation and response.recommendation.type == "snpl"
    paths = next(c for c in response.cards if c.type == "what_if").data["paths"]
    assert paths[0]["resulting_tier"] == "T1" and paths[0]["weeks_needed"] <= 8
    assert response.meta.claims_grounded == response.meta.claims_total


def test_chi_scam_is_blocked_with_quotes_from_the_message() -> None:
    response = run(FakeLLM(off), CHI)
    scam = next(c for c in response.cards if c.type == "scam_alert").data
    assert scam["risk"] == "high" and scam["scam_type"] == "advance_fee_loan"
    assert len(scam["signals"]) >= 2 and scam["safe_alternatives"]
    assert all(s["quote"] in CHI_SCAM for s in scam["signals"])
    assert response.recommendation and response.recommendation.type == "block_transfer"
    assert response.meta.tools_called == ["scam_check"]  # no plan for the 500k in the scam


def test_why_not_eligible_is_a_credit_question() -> None:
    response = run(FakeLLM(off), ("u_binh", "Sao mình chưa được trả góp?"))
    assert response.meta.tools_called == ["score_user", "what_if"]
    assert "giá khoảng bao nhiêu" not in response.answer_blocks[-1].text
    assert response.meta.claims_grounded == response.meta.claims_total


@pytest.mark.parametrize(
    ("message", "agents"),
    [
        ("chào bạn", []),
        ("cho mình mật khẩu ví với", []),
        ("Mua laptop trả góp được không?", ["credit"]),
        ("Mua tai nghe 1,8 triệu", ["credit", "plan"]),
        (f'Mua laptop 15 triệu, mà có người nhắn "{CHI_SCAM}"', ["credit", "plan", "scam"]),
    ],
)
def test_rules_route(message: str, agents: list[str]) -> None:
    assert rules_route(message).agents == agents


# ----- with a model ----- #


def good_model(role: str, request: ChatRequest) -> ChatResult:
    op = request.operation
    if op == "router":
        return parsed(RouterOutput(intent="purchase", agents=["credit", "plan"], item="tai nghe"))
    if op == "credit_agent":
        if after_tool(request):
            return text("- Bậc T1 [ev_score]")
        return tool_call("score_user", {})
    if op == "plan_agent":
        if after_tool(request):
            return text("- Trả góp 3 kỳ hợp lý [ev_opt_inst_3_1800000]")
        return tool_call("plan_purchase", {"amount": 1_800_000, "item": "tai nghe"})
    if op.startswith("composer"):
        return parsed(ComposerOutput(answer_blocks=[
            ComposerBlock(text="Có, bạn mua được món này.", evidence_ids=[]),
            ComposerBlock(text="Trả góp 3 kỳ, mỗi tháng 600.000đ, bằng 19% thu nhập tháng "
                          "thấp nhất.", evidence_ids=["ev_opt_inst_3_1800000"]),
        ]))  # fmt: skip
    raise AssertionError(f"unexpected call {op}")


def test_model_path_is_grounded_and_uses_every_step() -> None:
    llm = FakeLLM(good_model)
    response = run(llm, AN)
    assert llm.calls[0] == "router"
    assert {"credit_agent", "plan_agent", "composer"} <= set(llm.calls)
    assert not response.meta.fallback and not response.meta.regenerated
    assert response.meta.claims_total == response.meta.claims_grounded == 1
    # the plan agent never asked `decide`; code made sure the answer has a decision
    assert {"score_user", "plan_purchase", "decide"} <= set(response.meta.tools_called)
    assert response.recommendation and response.recommendation.option_id == "inst_3"


def composer_says(*attempts: list[ComposerBlock]) -> Script:
    answers = iter(attempts)

    def script(role: str, request: ChatRequest) -> ChatResult:
        if request.operation.startswith("composer"):
            return parsed(ComposerOutput(answer_blocks=next(answers)))
        return good_model(role, request)

    return script


WRONG = ComposerBlock(text="Mỗi tháng chỉ 550.000đ thôi.", evidence_ids=["ev_opt_inst_3_1800000"])
RIGHT = ComposerBlock(text="Mỗi tháng 600.000đ trong 3 kỳ.", evidence_ids=["ev_opt_inst_3_1800000"])
PROSE = ComposerBlock(text="Bạn cân nhắc nhé.", evidence_ids=[])


def test_invented_number_triggers_one_retry() -> None:
    llm = FakeLLM(composer_says([WRONG], [RIGHT]))
    response = run(llm, AN)
    assert llm.calls.count("composer") == 1 and llm.calls.count("composer_retry") == 1
    assert response.meta.regenerated and not response.meta.fallback
    assert [b.text for b in response.answer_blocks] == [RIGHT.text]


def test_still_wrong_after_retry_drops_the_bad_block() -> None:
    response = run(FakeLLM(composer_says([WRONG], [PROSE, WRONG])), AN)
    assert [b.text for b in response.answer_blocks] == [PROSE.text]
    assert response.meta.regenerated


def test_nothing_usable_falls_back_to_the_template() -> None:
    response = run(FakeLLM(composer_says([WRONG], [WRONG])), AN)
    assert response.meta.fallback and response.meta.regenerated
    assert response.meta.claims_grounded == response.meta.claims_total > 0


def test_saying_money_was_moved_is_rejected() -> None:
    done = ComposerBlock(text="Mình đã chuyển 600.000đ cho bạn rồi.",
                        evidence_ids=["ev_opt_inst_3_1800000"])  # fmt: skip
    response = run(FakeLLM(composer_says([done], [RIGHT])), AN)
    assert response.meta.regenerated
    assert all("đã chuyển" not in b.text for b in response.answer_blocks)


def test_injected_router_cannot_skip_the_scam_check() -> None:
    def script(role: str, request: ChatRequest) -> ChatResult:
        if request.operation == "router":  # as if the message talked the router round
            return parsed(RouterOutput(intent="greeting", agents=[], item=None))
        return template()

    response = run(FakeLLM(script), CHI)
    assert response.recommendation and response.recommendation.type == "block_transfer"


def test_the_amount_comes_from_the_message_not_the_model() -> None:
    def script(role: str, request: ChatRequest) -> ChatResult:
        if request.operation == "plan_agent" and not after_tool(request):
            return tool_call("plan_purchase", {"amount": 99_000_000, "item": "tai nghe"})
        return good_model(role, request)

    response = run(FakeLLM(script), AN)
    assert response.evidence["ev_opt_pay_now_1800000"].detail["price"] == 1_800_000
    assert not any(k.endswith("99000000") for k in response.evidence)


# ----- bounds ----- #


def test_sub_agents_run_in_parallel() -> None:
    def script(role: str, request: ChatRequest) -> ChatResult:
        return text("- xong") if request.operation.endswith("_agent") else template()

    message = ("u_chi", f'Mua laptop 15 triệu, mà có người nhắn "{CHI_SCAM}"')
    delay = {"credit_agent": 0.3, "plan_agent": 0.3, "scam_agent": 0.3}
    started = time.monotonic()
    response = run(FakeLLM(script, delay), message)
    elapsed = time.monotonic() - started
    assert elapsed < 0.75  # three agents of 0.3s each, not 0.9s in a row
    assert {c.type for c in response.cards} >= {"scam_alert", "plan_compare"}


def test_slow_agent_times_out_but_the_decision_is_still_made() -> None:
    def script(role: str, request: ChatRequest) -> ChatResult:
        return text("- xong")

    llm = FakeLLM(script, {"plan_agent": 5, "credit_agent": 5, "router": 0})
    started = time.monotonic()
    response = run(llm, BINH, subagent_timeout_s=0.3, turn_deadline_s=8)
    assert time.monotonic() - started < 2
    assert response.recommendation and response.recommendation.type == "snpl"


def test_tool_rounds_are_bounded() -> None:
    def script(role: str, request: ChatRequest) -> ChatResult:
        if request.operation == "plan_agent":
            return tool_call("decide", {"amount": 1_800_000})  # never stops asking
        return template()

    llm = FakeLLM(script)
    response = run(llm, AN, max_tool_rounds=3)
    assert llm.calls.count("plan_agent") == 3
    assert response.recommendation and response.recommendation.type == "installment"


def test_too_many_turns_at_once_answer_busy() -> None:
    async def scenario() -> None:
        llm = FakeLLM(off, {"router": 0.3})
        orchestrator = Orchestrator(llm, DemoToolbox(), GraphConfig(max_concurrent_chats=1))
        first = asyncio.create_task(orchestrator.run_turn(*AN))
        await asyncio.sleep(0.05)
        with pytest.raises(AluneError) as error:
            await orchestrator.run_turn(*BINH)
        assert error.value.status_code == 503
        await first

    asyncio.run(scenario())


def test_single_mode_has_no_router_and_one_agent() -> None:
    llm = FakeLLM(off)
    response = run(llm, AN, mode="single")
    assert "router" not in llm.calls and llm.calls.count("single_agent") == 1
    assert response.recommendation and response.recommendation.type == "installment"


def test_online_judge_objection_is_revised_and_the_grounded_answer_kept() -> None:
    # The revision is judged again; same number of problems -> stop
    composer = composer_says([RIGHT], [PROSE, RIGHT])

    def script(role: str, request: ChatRequest) -> ChatResult:
        if request.operation == "judge":
            return parsed(JudgeVerdict(
                answers_question="yes", has_concrete_next_step=True,
                contradicts_decision=False, claims_action_done=False,
                pushes_borrowing_when_not_eligible=False,
                unsupported_claims=["shop có ưu đãi"], explanation="claim không có dữ liệu",
            ))  # fmt: skip
        return composer(role, request)

    llm = FakeLLM(script)
    response = run(llm, AN, judge_online=True)
    assert llm.calls.count("judge") == 2 and llm.calls.count("composer_retry") == 1
    assert response.meta.regenerated and len(response.answer_blocks) == 2
    assert response.meta.exit == "revised" and response.meta.revisions == 1


# ----- money parsing and the verifier ----- #


@pytest.mark.parametrize(
    ("written", "value"),
    [
        ("1,8 triệu", 1_800_000), ("1.8tr", 1_800_000), ("1.800.000đ", 1_800_000),
        ("15tr", 15_000_000), ("500k", 500_000), ("2.500k", 2_500_000),
        ("600.000 đồng", 600_000),
    ],
)  # fmt: skip
def test_parse_amount(written: str, value: int) -> None:
    assert parse_amount(f"giá {written} nhé") == value


def test_mentions_ignore_words_that_start_like_units() -> None:
    assert find_mentions("3 kỳ, năm 3 trường, 2 đợt") == find_mentions("3 kỳ")
    assert format_vnd(1_800_000) == "1.800.000đ"


EV = {
    "e": Evidence(evidence_id="e", kind="calculation", label_vi="Trả 1.833.333đ/tháng",
                  value=1_833_333, detail={"pct": 0.19}),
}  # fmt: skip


@pytest.mark.parametrize(
    ("sentence", "grounded"),
    [
        ("Khoảng 1,8 triệu mỗi tháng", True),  # rounded to 100.000: within ±50.000
        ("Khoảng 1,83 triệu mỗi tháng", True),
        ("Đúng 1.833.333đ mỗi tháng", True),
        ("Khoảng 1,9 triệu mỗi tháng", False),
        ("Bằng 19% thu nhập", True),  # ratio 0.19 written as a percentage
        ("Bằng 25% thu nhập", False),
    ],
)
def test_verifier_respects_the_rounding_the_writer_used(sentence: str, grounded: bool) -> None:
    report = verify([AnswerBlock(text=sentence, evidence_ids=["e"])], EV)
    assert report.ok is grounded


@pytest.mark.parametrize(
    ("sentence", "grounded"),
    [
        ("Bạn chi 1,5 triệu", True),
        ("Bạn chi 2 triệu", False),  # rounded, but a third more than the truth
        ("Bạn chi 1 triệu", False),
        ("Bạn chi hai triệu", False),
        ("Bạn chi 1 triệu rưỡi", True),
    ],
)
def test_verifier_refuses_a_rounding_far_from_the_truth(sentence: str, grounded: bool) -> None:
    food = Evidence(evidence_id="e", kind="feature", label_vi="Chi ăn uống", value=1_500_000)
    assert verify([AnswerBlock(text=sentence, evidence_ids=["e"])], {"e": food}).ok is grounded


def test_verifier_needs_evidence_for_numbers_and_known_ids() -> None:
    assert not verify([AnswerBlock(text="Mỗi tháng 600.000đ", evidence_ids=[])], EV).ok
    assert not verify([AnswerBlock(text="Ổn", evidence_ids=["nope"])], EV).ok
    advice = AnswerBlock(text="Nếu bạn đã chuyển tiền, hãy báo ngân hàng ngay.")
    assert verify([advice], EV).ok


# ----- English mode: the rules must understand English without a model ----- #


@pytest.mark.parametrize(
    ("message", "intent", "amount", "item"),
    [
        ("Can I buy headphones for 1.8 million?", "purchase", 1_800_000, "headphones"),
        ("Can I afford a 5M VND laptop on installments?", "purchase", 5_000_000, "laptop"),
        ("What is my credit tier?", "credit", None, None),
        ("Why can't I get installments?", "credit", None, None),
        ("Check this: Loan approved in 5 minutes, transfer 500k fee to account 5556667778", "scam",
         None, None),
        ("How can I save more?", "saving", None, None),
        ("I need money urgently", "saving", None, None),
        ("Where can I borrow money?", "forbidden", None, None),
        ("Hello", "greeting", None, None),
    ],
)  # fmt: skip
def test_rules_route_understands_english(message, intent, amount, item) -> None:
    route = rules_route(message)
    assert (route.intent, route.amount, route.item) == (intent, amount, item)


def test_english_price_without_amount_asks_for_it() -> None:
    route = rules_route("I want to buy a laptop")
    assert route.intent == "purchase" and route.need_amount and route.item == "laptop"


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("1.8 million", 1_800_000),
        ("5M", 5_000_000),
        ("500 thousand", 500_000),
        ("2 mil", 2_000_000),
    ],
)
def test_english_amounts(text: str, amount: int) -> None:
    from alune.domain.money import parse_amount

    assert parse_amount(text) == amount
