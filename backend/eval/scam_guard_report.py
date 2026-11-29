# ruff: noqa: E501 (Markdown table rows)
"""
The whole Scam Guard (alune/scam/guard.py) on the clean test split and the 22 scenarios,
in three situations: rules only, rules + LLM, rules + small model (LLM down). The code
that runs is the app's; the LLM's verdicts come from the benchmark's cache, so run
`python -m eval.scam_llm_benchmark` first. No new LLM call.

    cd backend
    python -m eval.scam_guard_report

Writes eval/reports/scam_guard.md.
"""

import asyncio
import json

from alune.llm.providers import ChatResult
from alune.scam import guard
from alune.scam.llm import Verdict
from eval.scam_llm_benchmark import (
    CACHE_FILE,
    REPORTS,
    SETS_FILE,
    cache_key,
    load_sms,
    scores,
)

CHAIN = ["gemini:gemini-3.5-flash-lite", "template"]


class CachedLLM:
    """Answers with the cached verdict of the message being checked; None = no answer."""

    def __init__(self, verdict: dict | None):
        self.verdict = verdict

    async def chat(self, role, request):
        if self.verdict is None:
            return ChatResult(message=None, provider="template", model="")
        return ChatResult(
            message={"role": "assistant", "content": "{}"},
            provider="cache",
            model="gemini-3.5-flash-lite",
            parsed=Verdict(**self.verdict),
        )


async def risks(rows: list[tuple[str, int]], cache: dict) -> dict[str, list[tuple[int, str]]]:
    out: dict[str, list[tuple[int, str]]] = {
        "rules only": [],
        "rules + LLM": [],
        "rules + small model (LLM down)": [],
    }
    for message, label in rows:
        entry = cache.get(cache_key(CHAIN, message))
        if not entry or not entry["verdict"]:
            raise SystemExit("A message has no cached verdict: run eval.scam_llm_benchmark first.")
        found = guard.scam_check(message)
        out["rules only"].append((label, found.data.risk))
        full = await guard.review(CachedLLM(entry["verdict"]), None, message, found)
        out["rules + LLM"].append((label, full.data.risk))
        down = await guard.review(CachedLLM(None), None, message, found)
        out["rules + small model (LLM down)"].append((label, down.data.risk))
    return out


def table(result: dict) -> str:
    lines = [
        "| Situation | High alert: precision / recall / false positive rate | Medium or high: precision / recall / false positive rate |",
        "|---|---|---|",
    ]
    for name, rows in result.items():
        cells = []
        for hit in (lambda r: r == "high", lambda r: r != "low"):
            s = scores([(label, hit(r)) for label, r in rows])
            cells.append(f"{s['precision']:.3f} / {s['recall']:.3f} / {s['false_positive_rate']}")
        lines.append(f"| {name} | {cells[0]} | {cells[1]} |")
    return "\n".join(lines)


def main() -> None:
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    sms = load_sms()
    scenarios = [
        (s["message"], s["label"])
        for s in json.loads(SETS_FILE.read_text(encoding="utf-8"))["scenarios"]
    ]
    test, scen = asyncio.run(risks(sms, cache)), asyncio.run(risks(scenarios, cache))
    report = f"""# Scam Guard: the whole pipeline

LLM verdicts: gemini-3.5-flash-lite, from the benchmark cache (28/11). How the verdict
raises the risk was chosen on a training sample (`scam_policy.md`).

## Test split without near-duplicates ({len(sms)} messages, {sum(label for _, label in sms)} scam or spam)

{table(test)}

## 22 Alune scenarios (13 scams)

{table(scen)}

Limits: label 1 of the dataset is "scam or spam"; the scenarios are few and written by the
team; the test split was looked at before (rules and LLM measured on it separately), so
these are not fully blind numbers; the cached verdicts saw the scenarios' account numbers,
which the app now masks.
"""
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "scam_guard.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
