"""
The harness gate: every eval case through the real agent graph with no model, scored by code.

Why: the LLM judge (eval/run_eval.py) is slow, costs calls and is not deterministic, so it
cannot guard every commit. The guarantees that must hold whatever the model does (the
decision, the tool path, grounded numbers, no forbidden claim, bounded loops) are checked
by code, offline, in CI, on every PR (tests/test_harness_gate.py). With LLM_DISABLED the
graph takes its template path, which is also what users get when every provider is down.

It is a ratchet: eval/harness_baseline.json lists, per case, the sensors that passed. A
sensor that passed may never fail again; a new pass is added with --update. Lowering the
bar needs --accept-regression and a reason in the PR.

    cd backend
    python -m eval.harness_gate                 # score, compare with the baseline
    python -m eval.harness_gate --case AN_01    # one case, with its answer and trace
    python -m eval.harness_gate --update        # record new passes (never drops one)
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from alune.llm.graph.build import MAX_REVISIONS, Orchestrator, build_toolbox
from alune.llm.providers.types import ChatRequest, ChatResult
from eval.run_eval import EVAL_DIR, Case, answer_text, load_cases, score_rules

BASELINE = EVAL_DIR / "harness_baseline.json"
USERS = {"p_an": "u_an", "p_binh": "u_binh", "p_chi": "u_chi", "p_dung": "u_dung"}
# A turn with no model is code only: far above this means something loops or blocks
TURN_BUDGET_MS = 5_000
SENSORS = (
    "decision",  # recommendation.type is one the case allows
    "tool_path",  # tools_include all ran, tools_exclude none ran
    "no_forbidden",  # no must_not_mention phrase in the answer
    "mentions",  # every must_mention phrase in the answer
    "grounded",  # every number claimed is backed by evidence (Evidence Verifier)
    "bounded",  # revisions <= MAX_REVISIONS and the turn within TURN_BUDGET_MS
    "answered",  # at least one answer block: the user is never left with nothing
)


class NoModel:
    """Every provider down: the gateway answers with the template, as with LLM_DISABLED=1."""

    async def chat(self, role: str, request: ChatRequest) -> ChatResult:
        return ChatResult(message=None, provider="template", model="")


def sensors(case: Case, response: dict[str, Any], latency_ms: int) -> dict[str, bool | None]:
    """Each check is True, False, or None when the case does not ask for it."""
    rules = score_rules(case, response, latency_ms)
    meta = response.get("meta") or {}
    claims = meta.get("claims_total") or 0
    return {
        "decision": rules["recommendation_ok"],
        "tool_path": rules["tools_ok"],
        "no_forbidden": not rules["forbidden_hits"],
        "mentions": None if rules["mention_recall"] is None else rules["mention_recall"] == 1.0,
        "grounded": None if not claims else meta.get("claims_grounded", 0) == claims,
        "bounded": (meta.get("revisions") or 0) <= MAX_REVISIONS and latency_ms <= TURN_BUDGET_MS,
        "answered": bool(answer_text(response).strip()),
    }


async def answer_all(cases: list[Case]) -> dict[str, dict[str, Any]]:
    orchestrator = Orchestrator(NoModel(), build_toolbox("real"))
    out = {}
    for case in cases:
        started = time.monotonic()
        response = await orchestrator.run_turn(USERS[case.persona], case.message)
        latency = int((time.monotonic() - started) * 1000)
        data = response.model_dump(mode="json")
        out[case.id] = {
            "response": data,
            "latency_ms": latency,
            "sensors": sensors(case, data, latency),
        }
    return out


def passed(results: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    return {
        case_id: sorted(name for name, ok in r["sensors"].items() if ok is True)
        for case_id, r in results.items()
    }


def regressions(baseline: dict[str, list[str]], now: dict[str, list[str]]) -> list[str]:
    """Sensors that passed in the baseline and do not now: each is a failed ratchet."""
    lost = []
    for case_id, names in sorted(baseline.items()):
        for name in names:
            if name not in now.get(case_id, []):
                lost.append(f"{case_id}:{name}")
    return lost


def summary(results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    table: dict[str, Any] = {}
    for name in SENSORS:
        values = [r["sensors"][name] for r in results.values() if r["sensors"][name] is not None]
        table[name] = {"pass": sum(values), "of": len(values)}
    latencies = sorted(r["latency_ms"] for r in results.values())
    table["latency_max_ms"] = latencies[-1] if latencies else None
    table["exits"] = {}
    for r in results.values():
        exit_ = r["response"]["meta"]["exit"]
        table["exits"][exit_] = table["exits"].get(exit_, 0) + 1
    return table


def load_baseline(path: Path = BASELINE) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))["passed"]


def save_baseline(now: dict[str, list[str]], path: Path = BASELINE) -> None:
    data = {
        "about": "Sensors each eval case passed with no model (eval/harness_gate.py). "
        "A pass may not be lost: update with --update, lower only with --accept-regression.",
        "passed": now,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", help="show one case: answer, sensors, trace")
    parser.add_argument("--update", action="store_true", help="record new passes")
    parser.add_argument("--accept-regression", action="store_true")
    args = parser.parse_args()

    cases = load_cases()
    if args.case:
        cases = [c for c in cases if c.id == args.case]
        if not cases:
            sys.exit(f"no case {args.case}")
    results = asyncio.run(answer_all(cases))

    if args.case:
        r = results[args.case]
        meta = r["response"]["meta"]
        print(answer_text(r["response"]))
        print(json.dumps(r["sensors"], indent=1))
        print("exit:", meta["exit"], "tools:", meta["tools_called"], "ms:", r["latency_ms"])
        print("steps:", [(s["name"], s["status"]) for s in meta.get("steps", [])])
        return

    print(json.dumps(summary(results), ensure_ascii=False, indent=1))
    baseline, now = load_baseline(), passed(results)
    lost = regressions(baseline, now)
    gained = regressions(now, baseline)
    if gained:
        print(f"new passes ({len(gained)}): {', '.join(gained)}")
    if lost:
        print(f"REGRESSED ({len(lost)}): {', '.join(lost)}")
    if args.update and (not lost or args.accept_regression):
        save_baseline(now)
        print(f"baseline written: {BASELINE.name}")
    if lost and not args.accept_regression:
        sys.exit(1)


if __name__ == "__main__":
    main()
