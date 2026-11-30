"""Chat memory and tone: follow-up questions keep their subject, the user is called by name."""

# ruff: noqa: F811  (the imported `client` fixture)

import asyncio

import pytest

from alune.chat import contextualize
from alune.demo.toolbox import DemoToolbox
from alune.llm.agents.composer import ComposerBlock, ComposerOutput
from alune.llm.graph.build import GraphConfig, Orchestrator
from alune.llm.providers.types import ChatRequest, ChatResult
from tests.test_api_session_actions import client, login  # noqa: F401
from tests.test_spending import ask, text_of

LAPTOP = "Mua laptop 15 triệu trả góp được không?"


def history(*texts: str) -> list[dict[str, str]]:
    return [
        {"role": "user" if i % 2 == 0 else "assistant", "text": t} for i, t in enumerate(texts)
    ]


# ----- contextualize ----- #


def test_a_follow_up_inherits_the_purchase_before_it() -> None:
    merged = contextualize(history(LAPTOP, "Được nha."), "Thế còn trả 6 kỳ thì sao?")
    assert merged.startswith(LAPTOP) and merged.endswith("trả 6 kỳ thì sao?")


@pytest.mark.parametrize(
    "message",
    [
        "Cảm ơn nha",
        "Xin chào",
        "Mình muốn mua tai nghe 2 triệu",  # stands on its own
        "Sao mình chưa được trả góp?",  # already a credit question
        "Chiều nay mình nên ăn gì với số tiền còn lại ở ví của mình nhỉ hả bạn ơi",  # too long
    ],
)
def test_a_message_that_stands_alone_is_left_as_it_is(message: str) -> None:
    assert contextualize(history(LAPTOP, "Được nha."), message) == message


def test_without_history_nothing_changes() -> None:
    assert contextualize([], "Thế còn trả 6 kỳ thì sao?") == "Thế còn trả 6 kỳ thì sao?"


def test_a_purchase_without_a_price_is_not_inherited() -> None:
    assert contextualize(history("Mình muốn mua laptop", "Giá bao nhiêu?"), "Thế còn 6 kỳ?") == (
        "Thế còn 6 kỳ?"
    )


# ----- through the API ----- #


def test_the_second_turn_of_a_conversation_is_planned_from_the_first(client) -> None:
    headers = login(client, "p_an")
    first = ask(client, headers, LAPTOP)
    second = client.post(
        "/api/chat",
        headers=headers,
        json={"conversation_id": first["conversation_id"], "message": "Thế còn trả 6 kỳ thì sao?"},
    ).json()
    assert any(card["type"] == "plan_compare" for card in second["cards"]), text_of(second)


def test_a_new_conversation_does_not_inherit(client) -> None:
    headers = login(client, "p_an")
    ask(client, headers, LAPTOP)
    alone = ask(client, headers, "Thế còn trả 6 kỳ thì sao?")  # no conversation_id
    assert not any(card["type"] == "plan_compare" for card in alone["cards"])


def test_the_template_greeting_uses_the_name(client) -> None:
    headers = login(client, "p_an")
    name = next(p["display_name"] for p in client.get("/api/personas").json() if p["persona_id"] == "p_an")
    assert text_of(ask(client, headers, "Xin chào")).startswith(f"Chào {name}!")


# ----- the model sees the context ----- #


def _parsed(blocks: list[ComposerBlock]) -> ChatResult:
    model = ComposerOutput(answer_blocks=blocks)
    message = {"role": "assistant", "content": model.model_dump_json()}
    return ChatResult(message=message, provider="f", model="m", parsed=model)


class Recorder:
    def __init__(self) -> None:
        self.requests: list[ChatRequest] = []

    async def chat(self, role: str, request: ChatRequest) -> ChatResult:
        self.requests.append(request)
        if request.operation == "composer":
            return _parsed([ComposerBlock(text="Chào An, hôm nay bạn cần mình giúp gì nhỉ?",
                                          evidence_ids=[])])  # fmt: skip
        return ChatResult(message=None, provider="template", model="")


def test_small_talk_is_written_by_the_composer_with_name_and_history() -> None:
    llm = Recorder()
    orchestrator = Orchestrator(llm, DemoToolbox(), GraphConfig())
    past = history(LAPTOP, "Được nha, mình thấy trả góp ngắn kỳ là nhẹ nhất.")
    response = asyncio.run(
        orchestrator.run_turn("u_an", "Xin chào", None, past, "An")
    )
    composer = next(r for r in llm.requests if r.operation == "composer")
    prompt = composer.messages[1]["content"]
    assert "An" in prompt and "HỘI THOẠI TRƯỚC ĐÓ" in prompt and "laptop" in prompt
    assert response.meta.exit == "answered" and not response.meta.fallback
    assert response.answer_blocks[0].text.startswith("Chào An")


def test_small_talk_cannot_smuggle_in_a_number() -> None:
    class Inventive(Recorder):
        async def chat(self, role: str, request: ChatRequest) -> ChatResult:
            if request.operation.startswith("composer"):
                return _parsed([ComposerBlock(text="Bạn còn 5.000.000đ trong ví nhé.",
                                              evidence_ids=[])])  # fmt: skip
            return ChatResult(message=None, provider="template", model="")

    orchestrator = Orchestrator(Inventive(), DemoToolbox(), GraphConfig())
    response = asyncio.run(orchestrator.run_turn("u_an", "Xin chào", None, [], "An"))
    assert "5.000.000" not in " ".join(b.text for b in response.answer_blocks)


# ----- unaccented & abbreviated Vietnamese ----- #


@pytest.mark.parametrize(
    ("message", "expected_tool"),
    [
        ("mua tai nghe 1,8 trieu tra gop dc ko", "plan_purchase"),
        ("sao minh chua dc tra gop", "score_user"),
        ("tiet kiem heo dat nhu the nao", "score_user"),
        ("co nguoi nhan dong phi ho so 500k vao stk ca nhan", "scam_check"),
        ("thang nay minh chi bao nhieu", "spending"),
        ("so du vi con bn", "spending"),
        ("lam sao de danh 5 trieu trong 3 thang", "spending"),
    ],
)
def test_unaccented_and_abbreviated_vietnamese_is_understood(
    client, message: str, expected_tool: str
) -> None:
    headers = login(client, "p_an")
    res = ask(client, headers, message)
    assert expected_tool in res["meta"]["tools_called"], (message, res["meta"], text_of(res))


def test_unaccented_follow_up_keeps_subject() -> None:
    merged = contextualize(history("mua laptop 15 trieu dc ko", "Duoc nha."), "the con 6 ky thi sao")
    assert "15 trieu" in merged and "6 ky" in merged
