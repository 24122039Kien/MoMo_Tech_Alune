# ruff: noqa: E501 (inline CSV fixtures)
"""The scam LLM benchmark with a fake LLM and a fake data server: no network, no keys."""

import asyncio
import json
import re
from pathlib import Path

import httpx

from alune.llm.providers import ChatResult
from eval.scam_llm_benchmark import (
    SETS_FILE,
    Verdict,
    build_sets,
    classify_all,
    dotted,
    evaluate,
    load_sms,
    near_duplicate_filter,
    render,
    scores,
    strip_diacritics,
)

SCAM = "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k để giải ngân"
LEGIT = "Mẹ chuyển tiền ăn tháng này rồi nhé con"


class FakeGateway:
    """Says scam when the message mentions a fee; no answer for messages with 'TEMPLATE'."""

    def __init__(self):
        self.calls = []

    async def chat(self, role, request):
        message = request.messages[-1]["content"]
        self.calls.append((role, message))
        if "TEMPLATE" in message:
            return ChatResult(message=None, provider="template", model="")
        scam = "phí" in message or "phi" in message
        verdict = Verdict(
            is_scam=scam,
            risk="high" if scam else "low",
            scam_type="advance_fee_loan" if scam else "none",
            signals=["phí hồ sơ"] if scam else [],
        )
        return ChatResult(
            message={"role": "assistant", "content": verdict.model_dump_json()},
            provider="fake",
            model="m",
            cost_usd=0.001,
            parsed=verdict,
        )


def test_scores_count_no_answer_as_not_scam():
    s = scores([(1, True), (1, None), (0, False), (0, True)])
    assert (s["tp"], s["fn"], s["fp"], s["tn"]) == (1, 1, 1, 1)
    assert s["no_answer"] == 1 and s["precision"] == 0.5 and s["recall"] == 0.5


def test_near_duplicates_of_train_are_removed():
    kept = near_duplicate_filter([SCAM], [(SCAM + "!", 1), (LEGIT, 0)])
    assert kept == [(LEGIT, 0)]


def test_robustness_rewrites():
    assert strip_diacritics("phí hồ sơ đã duyệt") == "phi ho so da duyet"
    assert dotted("phí hồ sơ ngay") == "p.h.í hồ sơ n.g.a.y"


def test_sets_and_metrics_with_a_fake_llm(tmp_path):
    sets = build_sets(
        [(SCAM, 1), (LEGIT, 0)],
        [
            {"message": "TEMPLATE phí", "label": 1, "scenario": "x"},
            {"message": LEGIT, "label": 0, "scenario": "family"},
        ],
    )
    assert len(sets["robust_no_diacritics"]) == 1 and len(sets["scenarios"]) == 2
    messages = [m for rows in sets.values() for m, _ in rows]
    gateway, cache = FakeGateway(), {}
    answers = asyncio.run(classify_all(gateway, messages, cache, ["fake:m", "template"], 2, None))
    assert len(gateway.calls) == len(set(messages)) and all(
        role == "scam" for role, _ in gateway.calls
    )
    results = evaluate(sets, answers)
    assert (
        results["sms_clean"]["recall"] == 1.0 and results["sms_clean"]["false_positive_rate"] == 0.0
    )
    assert results["scenarios"]["no_answer"] == 1 and results["scenarios"]["recall"] == 0.0
    assert results["sms_clean"]["quotes_verbatim"] == 1.0
    report = render("fake", ["fake:m", "template"], results, {"fake:m": 1})
    assert "| LLM `fake` |" in report and "sms_clean" in report

    again = asyncio.run(classify_all(gateway, messages, cache, ["fake:m", "template"], 2, None))
    assert again == answers  # from the cache, except the unanswered message, asked again
    assert len(gateway.calls) == len(set(messages)) + 1
    assert gateway.calls[-1][1] == "TEMPLATE phí"


def test_max_calls_limits_new_calls():
    gateway = FakeGateway()
    asyncio.run(classify_all(gateway, [SCAM, LEGIT, "another phí"], {}, ["fake:m"], 4, max_calls=2))
    assert len(gateway.calls) == 2


def test_sms_download_reads_bom_csv():
    files = {
        "/trannguyenthaituan251209/vietnamese_sms_dataset/main/train.csv": f'﻿message,label\n"{SCAM}",1\n',
        "/trannguyenthaituan251209/vietnamese_sms_dataset/main/test.csv": f'﻿message,label\n"{LEGIT}",0\n"{SCAM}",1\n',
    }
    transport = httpx.MockTransport(lambda r: httpx.Response(200, text=files[r.url.path]))
    assert load_sms(transport=transport) == [(LEGIT, 0)]


def test_notebook_copies_match_the_shared_sets():
    shared = json.loads(SETS_FILE.read_text(encoding="utf-8"))
    nb = Path(__file__).resolve().parents[2] / "notebooks" / "scam_sms"
    for name in ("scam_sms_classic.py", "scam_sms_phobert.py"):
        src = (nb / name).read_text(encoding="utf-8")
        ns: dict = {}
        exec(
            src[
                src.index("ALUNE_SCENARIOS = [") : src.index(
                    "]  # fmt: skip", src.index("ALUNE_SCENARIOS = [")
                )
                + 1
            ],
            ns,
        )
        assert [
            {"message": m, "label": lab, "scenario": s} for m, lab, s in ns["ALUNE_SCENARIOS"]
        ] == shared["scenarios"], name
    classic = (nb / "scam_sms_classic.py").read_text(encoding="utf-8")
    for key in ("CHAT_LEGIT", "CHAT_SCAM"):
        block = re.search(rf"{key} = \[(.*?)\]  # fmt: skip", classic, re.S).group(0)
        ns = {}
        exec(block, ns)
        assert ns[key] == shared[key.lower()]
