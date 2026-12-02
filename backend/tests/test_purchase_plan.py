"""The purchase plan: one conclusion, dated steps, other options (alune/purchase_plan.py, K1)."""

# ruff: noqa: F811  (the imported `client` fixture)

import re
from datetime import date

import pytest

from alune import clock
from alune.domain.money import find_mentions
from alune.llm.verifier import verify
from alune.purchase_plan import HORIZON_WEEKS, add_months
from alune.schemas import AnswerBlock, ChatResponse
from tests.test_api_session_actions import client, login  # noqa: F401
from tests.test_spending import ask

LAPTOP_50M = "Mua laptop 50 triệu được không?"
HEADPHONES = "Mua tai nghe 1,8 triệu trả góp được không?"


def _plan_texts(plan: dict) -> list[str]:
    return [
        plan["summary_vi"],
        plan["summary_en"],
        *(s["text_vi"] for s in plan["steps"]),
        *(s["text_en"] for s in plan["steps"]),
        *(a["description_vi"] for a in plan["alternatives"]),
        *(a["description_en"] for a in plan["alternatives"]),
    ]


@pytest.mark.parametrize(
    ("day", "months", "expected"),
    [
        (date(2026, 11, 30), 1, date(2026, 12, 30)),
        (date(2026, 11, 30), 3, date(2027, 2, 28)),  # no 30/2: the month's last day
        (date(2027, 1, 31), 1, date(2027, 2, 28)),
        (date(2027, 12, 15), 2, date(2028, 2, 15)),
    ],
)
def test_add_months_keeps_the_day_or_takes_the_last_one(day, months, expected) -> None:
    assert add_months(day, months) == expected


@pytest.mark.parametrize("persona", ["p_an", "p_binh", "p_chi"])
def test_a_50m_laptop_gets_one_conclusion_and_dated_steps(client, persona) -> None:
    chat = ask(client, login(client, persona), LAPTOP_50M)
    plan = chat["plan"]
    assert plan is not None
    assert plan["option_id"] == chat["recommendation"]["option_id"]
    # The answer opens with the conclusion of the plan, not with a table of options
    assert chat["answer_blocks"][0]["text"] == plan["summary_vi"]

    whens = [date.fromisoformat(s["when"]) for s in plan["steps"]]
    assert 2 <= len(whens) <= 4 and whens == sorted(whens)
    assert whens[0] == clock.today() and whens[-1] > clock.today()
    # The others sit behind "Xem phương án khác", never the chosen one again
    alt_ids = [a["option_id"] for a in plan["alternatives"]]
    assert plan["option_id"] not in alt_ids and alt_ids


@pytest.mark.parametrize("persona", ["p_an", "p_binh", "p_chi"])
def test_the_plan_never_shows_a_raw_income_ratio(client, persona) -> None:
    plan = ask(client, login(client, persona), LAPTOP_50M)["plan"]
    for text in _plan_texts(plan):
        assert "thu nhập min" not in text
        for pct in re.findall(r"(\d+)%", text):
            assert int(pct) <= 100, text  # "1563% thu nhập" means nothing to a student


@pytest.mark.parametrize("message", [LAPTOP_50M, HEADPHONES, "Mình muốn mua áo 300k"])
@pytest.mark.parametrize("persona", ["p_an", "p_binh", "p_chi"])
def test_every_number_of_the_plan_is_grounded(client, persona, message) -> None:
    chat = ChatResponse.model_validate(ask(client, login(client, persona), message))
    assert chat.plan is not None
    blocks = [AnswerBlock(text=chat.plan.summary_vi, evidence_ids=chat.plan.evidence_ids)]
    blocks += [AnswerBlock(text=s.text_vi, evidence_ids=s.evidence_ids) for s in chat.plan.steps]
    report = verify(blocks, chat.evidence)
    assert report.ok, report.problems
    assert all(find_mentions(b.text) or b.evidence_ids for b in blocks)


def test_an_installment_plan_is_dated_by_month(client) -> None:
    chat = ask(client, login(client, "p_an"), HEADPHONES)
    plan = chat["plan"]
    if chat["recommendation"]["type"] != "installment":
        pytest.skip("the stub toolbox does not recommend installments for this price")
    months = next(o["months"] for o in chat["alternatives"] if o["option_id"] == plan["option_id"])
    whens = [date.fromisoformat(s["when"]) for s in plan["steps"]]
    today = clock.today()
    assert whens == [today, add_months(today, 1), add_months(today, months)]


def test_a_far_away_deposit_points_to_a_cheaper_model(client) -> None:
    plan = ask(client, login(client, "p_chi"), LAPTOP_50M)["plan"]
    assert plan["option_id"] == "snpl"
    last = date.fromisoformat(plan["steps"][-1]["when"])
    assert (last - clock.today()).days == HORIZON_WEEKS * 7
    assert "rẻ hơn" in " ".join(s["text_vi"] for s in plan["steps"])


def test_english_text_does_not_quote_the_vietnamese_item(client) -> None:
    plan = ask(client, login(client, "p_an"), HEADPHONES)["plan"]
    english = [plan["summary_en"], *(s["text_en"] for s in plan["steps"])]
    assert not any("tai nghe" in text for text in english)


@pytest.mark.parametrize("message", ["Xin chào", "Sao mình chưa được trả góp?"])
def test_no_plan_without_a_purchase(client, message) -> None:
    assert ask(client, login(client), message)["plan"] is None
