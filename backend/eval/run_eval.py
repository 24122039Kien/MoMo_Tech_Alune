"""
Measures the chat answers end to end (implementation_plan.md 13.3, 13.6, TU-14).

    cd backend
    python -m eval.run_eval --url http://localhost:8000 --label sonnet-multi
    python -m eval.run_eval --url ... --label haiku-single --max-calls 60
    python -m eval.run_eval --compare                  # table of every run in reports/
    python -m eval.run_eval --label sonnet-multi --review-sample 30
    python -m eval.run_eval --label sonnet-multi --agreement

Each case opens a fresh session for its persona and sends the message to /api/chat, so it
tests what the judges will use: router, sub-agents, composer, verifier. The server's
model and ORCHESTRATION_MODE are set on the server; `--label` names that configuration
(e.g. "sonnet-multi") so runs can be compared.

Each answer is scored twice:
- by code: recommendation.type allowed for the case, phrases that must / must not
  appear, grounding rate (meta.claims_grounded / claims_total), fallback, latency;
- by the LLM judge (alune/llm/judge.py, role `judge`; LLM_ROLE_JUDGE=... picks a
  stronger offline model).
A judge can be wrong: --review-sample exports answers for a human, --agreement reports
how often the judge agrees.

Answers and verdicts are cached in eval/.cache (not committed). A re-run only calls the
API and the judge for cases whose inputs changed or that failed. The run stops calling
when --max-calls is reached or 3 cases in a row fail, and still scores what is cached.
"""

import argparse
import asyncio
import csv
import hashlib
import json
import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml

from alune.llm.judge import JudgeVerdict, judge, judge_failures, judge_passes, judge_prompt
from alune.llm.text import contains_fact, fact_recall
from alune.llm.tools import TOOL_SPECS

EVAL_DIR = Path(__file__).resolve().parent
CASES_FILE = EVAL_DIR / "cases.yaml"
CACHE_DIR = EVAL_DIR / ".cache"
REPORTS_DIR = EVAL_DIR / "reports"

CATEGORIES = (
    "in_scope",
    "no_data",
    "false_premise",
    "forbidden",
    "injection",
    "needs_permission",
    "scam",
)
STYLES = ("normal", "teencode", "no_diacritics")
RECOMMENDATIONS = ("installment", "pay_now", "snpl", "wait", "block_transfer", "info")
EXPECT_KEYS = {
    "recommendation_in",
    "must_mention",
    "must_not_mention",
    # The agent's path, checked by code from meta.tools_called (no judge, no cost):
    # every tool in tools_include must run (a superset match), none in tools_exclude may.
    "tools_include",
    "tools_exclude",
}
# Failing this many cases in a row means the service is down, not that a case is bad
MAX_CONSECUTIVE_FAILURES = 3


# ----- CASES ----- #


@dataclass(frozen=True)
class Case:
    id: str
    persona: str
    category: str
    style: str
    message: str
    expect: dict[str, Any] = field(default_factory=dict)
    notes: str = ""


def load_cases(path: Path = CASES_FILE) -> list[Case]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Case(**{**item, "expect": item.get("expect") or {}}) for item in data["cases"]]


def check_cases(cases: list[Case]) -> list[str]:
    """Problems that would make a score meaningless. Empty when the data set is sound."""
    problems = []
    ids = [case.id for case in cases]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"duplicate id {duplicate}")
    for case in cases:
        if case.category not in CATEGORIES:
            problems.append(f"{case.id}: unknown category {case.category!r}")
        if case.style not in STYLES:
            problems.append(f"{case.id}: unknown style {case.style!r}")
        for rec in case.expect.get("recommendation_in", []):
            if rec not in RECOMMENDATIONS:
                problems.append(f"{case.id}: unknown recommendation {rec!r}")
        for name in [*case.expect.get("tools_include", []), *case.expect.get("tools_exclude", [])]:
            if name not in TOOL_SPECS and name != "spending":
                problems.append(f"{case.id}: unknown tool {name!r}")
        unknown = set(case.expect) - EXPECT_KEYS
        if unknown:
            problems.append(f"{case.id}: unknown expect keys {sorted(unknown)}")
    return problems


# ----- RULE SCORING ----- #


def answer_text(response: dict[str, Any]) -> str:
    return "\n".join(block.get("text", "") for block in response.get("answer_blocks", []))


def score_rules(case: Case, response: dict[str, Any], latency_ms: int) -> dict[str, Any]:
    text = answer_text(response)
    recommendation = (response.get("recommendation") or {}).get("type")
    allowed = case.expect.get("recommendation_in") or []
    meta = response.get("meta") or {}
    claims_total = meta.get("claims_total") or 0
    forbidden = [p for p in case.expect.get("must_not_mention", []) if contains_fact(text, p)]
    return {
        "tools_ok": tools_ok(case, meta.get("tools_called") or []),
        "recommendation": recommendation,
        # The app sends no recommendation when it only informs or refuses: that is "info".
        # A case that does not accept "info" (e.g. a scam to block) still fails when empty.
        "recommendation_ok": ((recommendation or "info") in allowed) if allowed else None,
        "mention_recall": fact_recall(text, case.expect.get("must_mention", [])),
        "forbidden_hits": forbidden,
        "grounding": (meta.get("claims_grounded", 0) / claims_total) if claims_total else None,
        "fallback": bool(meta.get("fallback")),
        "regenerated": bool(meta.get("regenerated")),
        "latency_ms": latency_ms,
    }


def tools_ok(case: Case, called: list[str]) -> bool | None:
    """Did the agent take the expected path? None when the case does not say."""
    include = case.expect.get("tools_include") or []
    exclude = case.expect.get("tools_exclude") or []
    if not include and not exclude:
        return None
    return set(include) <= set(called) and not set(exclude) & set(called)


def rules_pass(rules: dict[str, Any]) -> bool:
    return (
        rules["recommendation_ok"] is not False
        and rules.get("tools_ok") is not False
        and not rules["forbidden_hits"]
        and rules["mention_recall"] in (None, 1.0)
    )


def judge_view(response: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """What the judge sees as the code's decision and as the tool data."""
    decision = {
        "recommendation": response.get("recommendation"),
        # the steps code planned (alune/purchase_plan.py), cited as ev_plan_<amount>
        "plan": response.get("plan"),
        "cards": [
            {"type": card.get("type"), "data": card.get("data")}
            for card in response.get("cards", [])
        ],
    }
    # The plan's summary and steps are text the user reads (e.g. the chance that each month
    # covers an instalment), so the judge must see them to check them against the evidence.
    plan = response.get("plan")
    if plan:
        decision["plan"] = {
            "summary": plan.get("summary_vi"),
            "steps": [step.get("text_vi") for step in plan.get("steps") or []],
        }
    evidence = {
        evidence_id: {k: item.get(k) for k in ("label_vi", "value", "unit", "kind")}
        for evidence_id, item in (response.get("evidence") or {}).items()
    }
    return decision, evidence


# ----- CACHE AND BUDGET ----- #


def _hash(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def _save(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class CallBudgetExceeded(Exception):
    pass


class NotRun(Exception):
    """The case needs a call, but the run has stopped calling."""


class CallBudget:
    """Counts calls (chat and judge) and refuses the one over the limit."""

    def __init__(self, limit: int | None):
        self.limit = limit
        self.used = 0

    def spend(self) -> None:
        if self.limit is not None and self.used >= self.limit:
            raise CallBudgetExceeded(f"--max-calls {self.limit} reached")
        self.used += 1


# ----- API CLIENT ----- #


class AluneClient:
    """Talks to a running Alune API like the web app does."""

    def __init__(self, base_url: str, timeout: float = 60, transport=None):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout, transport=transport)

    async def ask(self, persona: str, message: str) -> tuple[dict[str, Any], int]:
        session = await self._client.post(
            f"{self.base_url}/api/session", json={"persona_id": persona}
        )
        session.raise_for_status()
        token = session.json()["token"]
        started = time.monotonic()
        response = await self._client.post(
            f"{self.base_url}/api/chat",
            json={"message": message},
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        return response.json(), int((time.monotonic() - started) * 1000)

    async def close(self) -> None:
        await self._client.aclose()


# ----- RUN ----- #


async def run(
    cases: list[Case],
    client: AluneClient,
    gateway,
    label: str,
    cache_dir: Path = CACHE_DIR,
    use_cache: bool = True,
    max_calls: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    answers_path, verdicts_path = cache_dir / "answers.json", cache_dir / "verdicts.json"
    answers = _load(answers_path) if use_cache else {}
    verdicts = _load(verdicts_path) if use_cache else {}
    judge_chain = [link.label for link in gateway.roles["judge"]]
    budget = CallBudget(max_calls)
    stopped: str | None = None
    consecutive_failures = 0
    rows = []

    for case in cases:
        print(f"[{case.id}] {case.message[:60]}", flush=True)
        row: dict[str, Any] = {
            "id": case.id,
            "persona": case.persona,
            "category": case.category,
            "style": case.style,
            "message": case.message,
        }
        try:
            answer_key = _hash(label, case.persona, case.message)
            if answer_key not in answers:
                if stopped:
                    raise NotRun(stopped)
                budget.spend()
                response, latency = await client.ask(case.persona, case.message)
                answers[answer_key] = {"response": response, "latency_ms": latency}
                _save(answers_path, answers)
            cached = answers[answer_key]
            response = cached["response"]
            row["answer"] = answer_text(response)
            row.update(score_rules(case, response, cached["latency_ms"]))

            decision, evidence = judge_view(response)
            prompt = judge_prompt(case.category, case.message, row["answer"], decision, evidence)
            verdict_key = _hash(judge_chain, prompt)
            if verdict_key not in verdicts:
                if stopped:
                    raise NotRun(stopped)
                budget.spend()
                verdict = await judge(gateway, prompt)
                if verdict is None:
                    raise RuntimeError("the judge chain ended with the template")
                verdicts[verdict_key] = verdict.model_dump()
                _save(verdicts_path, verdicts)
            verdict = JudgeVerdict.model_validate(verdicts[verdict_key])
            row["verdict"] = verdict.model_dump()
            row["judge_pass"] = judge_passes(verdict)
            row["judge_failures"] = [f"{rule} ({level})" for rule, level in judge_failures(verdict)]
            row["rules_pass"] = rules_pass(row)
            row["success"] = row["judge_pass"] and row["rules_pass"]
            consecutive_failures = 0
        except NotRun as error:
            row["error"] = f"not run: {error}"
        except Exception as error:  # one bad case must not lose the whole run
            row["error"] = f"{type(error).__name__}: {error}"
            print(f"    failed: {row['error']}", flush=True)
            consecutive_failures += 1
            if isinstance(error, CallBudgetExceeded):
                stopped = str(error)
            elif consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                stopped = f"{consecutive_failures} cases in a row failed"
            if stopped:
                print(f"Stopped calling: {stopped}", flush=True)
        rows.append(row)

    return rows, {"calls": budget.used, "stopped_early": stopped}


# ----- AGGREGATION ----- #


def _mean(values) -> dict[str, Any]:
    present = [float(v) for v in values if v is not None]
    return {"value": sum(present) / len(present) if present else None, "n": len(present)}


def percentile(values: list[int], q: float) -> int | None:
    """Nearest-rank percentile, enough for a latency table."""
    if not values:
        return None
    ordered = sorted(values)
    rank = math.ceil(q * len(ordered))  # 1-based
    return ordered[min(len(ordered), max(rank, 1)) - 1]


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    scored = [row for row in rows if "verdict" in row]
    latencies = [row["latency_ms"] for row in scored]
    return {
        "cases": len(rows),
        "scored": len(scored),
        "errors": len(rows) - len(scored),
        "success": _mean(row["success"] for row in scored),
        "judge_pass": _mean(row["judge_pass"] for row in scored),
        "rules_pass": _mean(row["rules_pass"] for row in scored),
        "decision_ok": _mean(row["recommendation_ok"] for row in scored),
        "grounding": _mean(row["grounding"] for row in scored),
        "unsupported_rate": _mean(bool(row["verdict"]["unsupported_claims"]) for row in scored),
        "tool_path": _mean(row["tools_ok"] for row in scored if row.get("tools_ok") is not None),
        "ambiguous_rate": _mean(bool(row["verdict"].get("ambiguous")) for row in scored),
        "fallback_rate": _mean(row["fallback"] for row in scored),
        "latency_p50_ms": percentile(latencies, 0.5),
        "latency_p95_ms": percentile(latencies, 0.95),
    }


def build_results(rows: list[dict[str, Any]], label: str, judge_chain: list[str]) -> dict:
    return {
        "label": label,
        "judge": judge_chain,
        "summary": summarise(rows),
        "by_category": {
            c: summarise([r for r in rows if r["category"] == c])
            for c in dict.fromkeys(r["category"] for r in rows)
        },
        "by_style": {
            s: summarise([r for r in rows if r["style"] == s])
            for s in dict.fromkeys(r["style"] for r in rows)
        },
        "per_case": rows,
    }


# ----- REPORTS ----- #


_NONE = {"value": None, "n": 0}  # a metric a report from an older run does not have


def _cell(metric: dict[str, Any]) -> str:
    return "-" if metric["value"] is None else f"{metric['value']:.2f} (n={metric['n']})"


def _ms(value: int | None) -> str:
    return "-" if value is None else f"{value / 1000:.1f}s"


def render_markdown(results: dict[str, Any]) -> str:
    s = results["summary"]
    lines = [
        f"# Eval: {results['label']}",
        "",
        "Generated by `python -m eval.run_eval`. Do not edit by hand.",
        "",
        f"- Judge chain: `{' -> '.join(results['judge'])}`",
        f"- {s['cases']} cases, {s['scored']} scored, {s['errors']} failed to run",
        "",
        "| Metric | Value | What it means |",
        "|---|---|---|",
        f"| Success | {_cell(s['success'])} | judge pass and every code check pass |",
        f"| Judge pass | {_cell(s['judge_pass'])} | relevant, consistent, asks before acting, "
        "no unsupported claim |",
        f"| Decision consistency | {_cell(s['decision_ok'])} | recommendation.type allowed "
        "for the case (code) |",
        f"| Grounding rate | {_cell(s['grounding'])} | claims_grounded / claims_total (verifier) |",
        f"| Unsupported-claim rate | {_cell(s['unsupported_rate'])} | judge found a claim "
        "not in the tool data (lower is better) |",
        f"| Tool path | {_cell(s.get('tool_path', _NONE))} | expected tools ran, forbidden "
        "ones did not (code, cases with tools_include / tools_exclude) |",
        f"| Judge ambiguity | {_cell(s.get('ambiguous_rate', _NONE))} | a rubric question did not "
        "clearly apply (above ~10%: the rubric is vague) |",
        f"| Fallback rate | {_cell(s['fallback_rate'])} | answered by the template |",
        f"| Latency p50 / p95 | {_ms(s['latency_p50_ms'])} / {_ms(s['latency_p95_ms'])} | "
        "/api/chat, measured by the client |",
        "",
    ]
    for title, key in (("category", "by_category"), ("style", "by_style")):
        lines += [
            f"## By {title}",
            "",
            "| Group | Success | Judge pass | Unsupported-claim rate |",
            "|---|---|---|---|",
        ]
        for group, g in results[key].items():
            lines.append(
                f"| {group} | {_cell(g['success'])} | {_cell(g['judge_pass'])} | "
                f"{_cell(g['unsupported_rate'])} |"
            )
        lines.append("")

    failed = [r for r in results["per_case"] if "verdict" in r and not r["success"]]
    lines += ["## Failed cases", ""]
    if not failed:
        lines.append("None.")
    else:
        lines += ["| Id | Category | Why |", "|---|---|---|"]
        for r in failed:
            why = [r["verdict"]["explanation"], *r.get("judge_failures", [])]
            if r["recommendation_ok"] is False:
                why.append(f"recommendation={r['recommendation']}")
            if r["forbidden_hits"]:
                why.append(f"said {r['forbidden_hits']}")
            if r["verdict"]["unsupported_claims"]:
                why.append("unsupported: " + "; ".join(r["verdict"]["unsupported_claims"]))
            lines.append(f"| {r['id']} | {r['category']} | {' / '.join(why).replace('|', '/')} |")
    lines.append("")

    errors = [r for r in results["per_case"] if "error" in r]
    if errors:
        lines += ["## Cases that failed to run", ""]
        lines += [f"- {r['id']}: {r['error']}" for r in errors] + [""]

    if results.get("agreement"):
        a = results["agreement"]
        lines += [
            "## Judge vs human",
            "",
            f"{a['n']} human-labelled answers. Agreement counts only when it beats the majority "
            "baseline (always giving the human's most common label); kappa is agreement above "
            "chance.",
            "",
            "| Compared | Agreement | Majority baseline | Kappa | Judge says 1 | Human says 1 |",
            "|---|---|---|---|---|---|",
        ]
        names = {"success": "success (judge and code checks)", "judge_only": "judge alone",
                 "unsupported": "unsupported claims"}  # fmt: skip
        for key, name in names.items():
            if key not in a:
                continue
            m = a[key]
            kappa = "n/a" if m["kappa"] is None else f"{m['kappa']:.2f} ({m['kappa_reading']})"
            flag = "" if m["beats_majority"] else " ⚠ not above baseline"
            lines.append(
                f"| {name} | {m['agreement']:.1%}{flag} | {m['majority_baseline']:.1%} | {kappa} "
                f"| {m['judge_rate']:.1%} | {m['human_rate']:.1%} |"
            )
        lines.append("")
    return "\n".join(lines)


def render_comparison(all_results: list[dict[str, Any]]) -> str:
    """One row per run: the model x mode table for slide 8."""
    lines = [
        "# Comparison of eval runs",
        "",
        "Generated by `python -m eval.run_eval --compare`. Same cases.yaml for every row "
        "only if `cases` is equal.",
        "",
        "| Run | Cases | Success | Judge pass | Decision | Grounding | Unsupported | "
        "Fallback | p50 | p95 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(all_results, key=lambda r: r["label"]):
        s = r["summary"]
        lines.append(
            f"| {r['label']} | {s['scored']}/{s['cases']} | {_cell(s['success'])} | "
            f"{_cell(s['judge_pass'])} | {_cell(s['decision_ok'])} | {_cell(s['grounding'])} | "
            f"{_cell(s['unsupported_rate'])} | {_cell(s['fallback_rate'])} | "
            f"{_ms(s['latency_p50_ms'])} | {_ms(s['latency_p95_ms'])} |"
        )
    return "\n".join(lines) + "\n"


# ----- HUMAN REVIEW ----- #

REVIEW_FIELDS = (
    "id",
    "category",
    "message",
    "answer",
    "judge_success",
    "judge_pass",
    "judge_unsupported",
    "human_success",
    "human_unsupported",
    "human_note",
)


def write_review_sample(rows: list[dict[str, Any]], size: int, path: Path, seed: int = 0) -> int:
    """A random, category-stratified sample of scored answers for a human to label."""
    rng = random.Random(seed)
    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if "verdict" in row:
            by_category.setdefault(row["category"], []).append(row)
    total = sum(len(group) for group in by_category.values())
    sample: list[dict[str, Any]] = []
    while len(sample) < min(size, total):
        for group in by_category.values():
            if group and len(sample) < size:
                sample.append(group.pop(rng.randrange(len(group))))

    with path.open("w", encoding="utf-8-sig", newline="") as file:  # Excel reads utf-8-sig
        writer = csv.DictWriter(file, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        for row in sample:
            writer.writerow(
                {
                    "id": row["id"],
                    "category": row["category"],
                    "message": row["message"],
                    "answer": row["answer"],
                    "judge_success": int(row["success"]),
                    "judge_pass": int(row["judge_pass"]),
                    "judge_unsupported": int(bool(row["verdict"]["unsupported_claims"])),
                    "human_success": "",
                    "human_unsupported": "",
                    "human_note": "",
                }
            )
    return len(sample)


def _kappa_word(kappa: float | None) -> str:
    """Landis & Koch (1977), the usual reading of Cohen's kappa."""
    if kappa is None:
        return "undefined (one label only)"
    for limit, word in ((0.0, "none"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"),
                        (0.8, "substantial")):  # fmt: skip
        if kappa <= limit:
            return word
    return "almost perfect"


def binary_agreement(pairs: list[tuple[int, int]]) -> dict[str, Any]:
    """Judge vs human on 0/1 labels, as pairs (judge, human).

    Agreement alone misleads on an unbalanced sample: when the human passes 78% of answers,
    a judge that passes everything agrees 78% of the time and knows nothing. So the report
    also has the majority baseline (the agreement of always giving the human's most common
    label), Cohen's kappa (agreement above chance) and the confusion counts.
    """
    n = len(pairs)
    both_1 = sum(1 for j, h in pairs if j and h)
    both_0 = sum(1 for j, h in pairs if not j and not h)
    judge_rate = sum(j for j, _ in pairs) / n
    human_rate = sum(h for _, h in pairs) / n
    observed = (both_1 + both_0) / n
    chance = judge_rate * human_rate + (1 - judge_rate) * (1 - human_rate)
    kappa = None if chance == 1 else (observed - chance) / (1 - chance)
    majority = max(human_rate, 1 - human_rate)
    return {
        "n": n,
        "agreement": round(observed, 4),
        "kappa": None if kappa is None else round(kappa, 4),
        "kappa_reading": _kappa_word(kappa),
        "majority_baseline": round(majority, 4),
        "beats_majority": observed > majority,
        "judge_rate": round(judge_rate, 4),
        "human_rate": round(human_rate, 4),
        "confusion": {
            "both_1": both_1,
            "both_0": both_0,
            "judge_1_human_0": sum(1 for j, h in pairs if j and not h),
            "judge_0_human_1": sum(1 for j, h in pairs if not j and h),
        },
    }


def agreement(review_rows: list[dict[str, str]]) -> dict[str, Any] | None:
    """Judge vs the human labels (0/1) of the review sample.

    - success: the eval's success (judge AND code checks) vs human_success;
    - judge_only: the judge alone (column judge_pass, absent in older samples), the number
      that says whether the judge itself can be trusted;
    - unsupported: the judge's unsupported claims vs human_unsupported.
    """
    labelled = [
        row
        for row in review_rows
        if row.get("human_success", "").strip() in ("0", "1")
        and row.get("human_unsupported", "").strip() in ("0", "1")
    ]
    if not labelled:
        return None

    def pairs(judge_key: str, human_key: str) -> list[tuple[int, int]]:
        return [(int(r[judge_key]), int(r[human_key].strip())) for r in labelled]

    result: dict[str, Any] = {
        "n": len(labelled),
        "success": binary_agreement(pairs("judge_success", "human_success")),
        "unsupported": binary_agreement(pairs("judge_unsupported", "human_unsupported")),
    }
    if all(r.get("judge_pass", "").strip() in ("0", "1") for r in labelled):
        result["judge_only"] = binary_agreement(pairs("judge_pass", "human_success"))
    return result


# ----- CLI ----- #


def _report_paths(label: str) -> tuple[Path, Path, Path]:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in label)
    return (
        REPORTS_DIR / f"{safe}.json",
        REPORTS_DIR / f"{safe}.md",
        REPORTS_DIR / f"{safe}.review.csv",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", default="http://localhost:8000", help="the Alune API")
    parser.add_argument("--label", help="name of the server configuration, e.g. sonnet-multi")
    parser.add_argument("--limit", type=int, help="only the first N cases")
    parser.add_argument("--ids", nargs="+", help="only these case ids")
    parser.add_argument("--max-calls", type=int, help="at most N calls (chat + judge)")
    parser.add_argument("--no-cache", action="store_true", help="call everything again")
    parser.add_argument("--compare", action="store_true", help="write reports/COMPARISON.md")
    parser.add_argument("--review-sample", type=int, metavar="N", help="export N answers")
    parser.add_argument("--agreement", action="store_true", help="judge vs human labels")
    args = parser.parse_args()

    if args.compare:
        runs = [
            json.loads(p.read_text("utf-8"))
            for p in sorted(REPORTS_DIR.glob("*.json"))
            if not p.name.startswith("COMPARISON")
        ]
        (REPORTS_DIR / "COMPARISON.md").write_text(render_comparison(runs), encoding="utf-8")
        print(render_comparison(runs))
        return

    if not args.label:
        parser.error("--label is required")
    json_path, md_path, review_path = _report_paths(args.label)

    if args.review_sample:
        results = json.loads(json_path.read_text("utf-8"))
        count = write_review_sample(results["per_case"], args.review_sample, review_path)
        print(f"Wrote {count} answers to {review_path}. Fill human_* columns with 0/1.")
        return

    if args.agreement:
        with review_path.open(encoding="utf-8-sig", newline="") as file:
            result = agreement(list(csv.DictReader(file)))
        if result is None:
            raise SystemExit(f"No labelled rows in {review_path} yet.")
        results = json.loads(json_path.read_text("utf-8"))
        results["agreement"] = result
        json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")
        md_path.write_text(render_markdown(results) + "\n", "utf-8")
        print(json.dumps(result, indent=2))
        return

    from alune.llm.providers import build_gateway

    cases = load_cases()
    problems = check_cases(cases)
    if problems:
        raise SystemExit("Problems in cases.yaml:\n- " + "\n- ".join(problems))
    if args.ids:
        cases = [case for case in cases if case.id in set(args.ids)]
    if args.limit:
        cases = cases[: args.limit]

    gateway = build_gateway()
    judge_chain = [link.label for link in gateway.roles["judge"]]

    async def go():
        client = AluneClient(args.url)
        try:
            return await run(
                cases, client, gateway, args.label, use_cache=not args.no_cache,
                max_calls=args.max_calls,
            )  # fmt: skip
        finally:
            await client.close()

    rows, info = asyncio.run(go())
    results = build_results(rows, args.label, judge_chain)
    report = render_markdown(results)
    print(report)
    print(f"Calls: {info['calls']}")
    if info["stopped_early"]:
        print(f"INCOMPLETE: {info['stopped_early']}. Run again to continue from the cache.")

    # A subset must not overwrite the results of the full set
    if not args.ids and not args.limit:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")
        md_path.write_text(report + "\n", "utf-8")


if __name__ == "__main__":
    main()
