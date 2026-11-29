"""Scam Guard: how the LLM and the small model raise, never lower, the rules' risk."""

import asyncio

import pytest

from alune.demo.toolbox import DemoToolbox
from alune.llm.providers import ChatResult
from alune.llm.tools import ToolResults, ToolRunner
from alune.scam import classifier, guard
from alune.scam.llm import Verdict

FRIEND = "Ê cho tao mượn đỡ ít, mai trả, gửi qua số 19033344455566 nha"
FEE = "Chuyển phí hồ sơ 500k để được giải ngân"


class FakeLLM:
    def __init__(self, verdict: Verdict | None):
        self.verdict = verdict
        self.seen: list[str] = []

    async def chat(self, role, request):
        self.seen.append(request.messages[-1]["content"])
        if self.verdict is None:
            return ChatResult(message=None, provider="template", model="")
        return ChatResult(
            message={"role": "assistant", "content": "{}"},
            provider="fake",
            model="m",
            parsed=self.verdict,
        )


def verdict(is_scam=True, risk="high", scam_type="hacked_friend", signals=("mượn đỡ",)):
    return Verdict(is_scam=is_scam, risk=risk, scam_type=scam_type, signals=list(signals))


def run(llm, text):
    return asyncio.run(guard.review(llm, None, text, guard.scam_check(text)))


def test_a_confident_llm_raises_to_high_with_verbatim_quotes():
    output = run(FakeLLM(verdict(signals=["mượn đỡ", "câu không có trong tin"])), FRIEND)
    result = output.data
    assert result.risk == "high" and result.safe_alternatives
    assert [s.quote for s in result.signals if s.source == "llm"] == ["mượn đỡ"]
    assert result.evidence_ids == [e.evidence_id for e in output.evidence]


def test_the_llm_never_lowers_the_rules_and_is_not_asked_about_a_high_alert():
    llm = FakeLLM(verdict(is_scam=False, risk="low", scam_type="none", signals=[]))
    assert run(llm, FEE).data.risk == "high" and llm.seen == []


def test_long_numbers_are_masked_before_the_llm_sees_them():
    llm = FakeLLM(verdict())
    run(llm, FRIEND)
    assert "19033344455566" not in llm.seen[0] and "[BANK_ACC]" in llm.seen[0]


@pytest.mark.parametrize(
    ("v", "level"),
    [
        (verdict(), "high"),
        (verdict(risk="medium"), "medium"),
        (verdict(risk="medium", scam_type="spam_ads"), "low"),
        (verdict(risk="high", scam_type="spam_ads"), "high"),
        (verdict(is_scam=False, risk="high"), "low"),
    ],
)
def test_llm_levels(v, level):
    assert guard.llm_level(v) == level


def test_without_an_llm_the_small_model_raises_only_to_medium(monkeypatch):
    monkeypatch.setattr(classifier, "score", lambda text: (0.93, True))
    output = run(FakeLLM(None), "Tin bình thường nhưng model nghi ngờ")
    assert output.data.risk == "medium" and not output.data.signals
    assert output.evidence[0].detail["probability"] == 0.93


def test_without_llm_or_model_the_rules_stand(monkeypatch):
    monkeypatch.setattr(classifier, "score", lambda text: None)
    assert run(FakeLLM(None), "Tối nay đi ăn không").data.risk == "low"


def test_the_exported_model_loads_and_scores():
    pytest.importorskip("sklearn")
    scam = classifier.score("Vay online duyệt nhanh, chuyển phí hồ sơ 500k vào STK để giải ngân")
    chat = classifier.score("mẹ chuyển tiền ăn rồi nhé con")
    assert scam is not None and scam[1] and scam[0] > chat[0]


def test_the_tool_runner_applies_the_review():
    async def go():
        llm = FakeLLM(verdict())
        results = ToolResults()
        runner = ToolRunner(
            DemoToolbox(),
            "u_chi",
            results,
            scam_review=lambda text, found: guard.review(llm, None, text, found),
        )
        await runner.call("scam_check", {"text": FRIEND})
        return results.scam

    assert asyncio.run(go()).risk == "high"
