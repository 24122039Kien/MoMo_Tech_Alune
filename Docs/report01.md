# REPORT 01 — Kiên's Work (Backend & LLM), 23/11 → 27/11/2026

> Author: Kiên (working with Claude Code, declared in the Appendix).
> Audience: Tu, Tài, and Mentor.
> This report has 2 parts: **Part A** summarizes everything completed since the start of the competition, and **Part B** details the latest branch `feat/kien/agent-graph` (task **KI-06b**, agent graph).

---

## Summary

| | |
|---|---|
| Merged into `main` | Plan + answer, monorepo baseline (FastAPI + Next.js + CI), Tu's LLM gateway |
| Pending review | `docs/kien/painpoint-analysis`, `docs/kien/team-workflow`, `feat/kien/agent-graph` |
| Agent graph (KI-06b) | Runs end-to-end on demo data; all 3 golden scenarios pass, even with the LLM completely disabled |
| Backend tests | **102/102 passing** (65 existing tests + 37 new tests), ruff clean, OpenAPI contract unchanged |
| Not yet done | `/api/chat` endpoint (requires KI-03 session), real data and models, testing with real API keys |

---

# Part A — Summary of Completed Work

| Date | Task | Output | Status |
|---|---|---|---|
| 23/11 | Analyzed competition prompt, rules, and HLBVN docs; wrote 10-day plan | [plan.md](../plan_and_report/plan.md), [branch_git.md](../plan_and_report/branch_git.md) | Merged into `main` |
| 23–24/11 | Split work across 3 members, defined shared contracts (schema, API, ML interface) | [implementation_plan.md](../plan_and_report/implementation_plan.md) | Merged into `main` |
| 24/11 | Answered Tu's 11 questions (real data, multi-agent, eval, privacy, etc.) | [answer.md](../plan_and_report/answer.md) | Merged into `main` |
| 24/11 | Monorepo baseline: FastAPI (`/api/health`, `schemas.py`, OpenAPI export), Next.js 16 generating types from OpenAPI, CI (ruff, pytest, eslint, typecheck, build, contract drift check) | 8 commits on `chore/kien/monorepo-baseline` | Merged into `main` on 25/11 |
| 26/11 | Data-backed pain point analysis, comparison against existing MoMo features, proposed repositioning | [painpoint_analysis.md](../plan_and_report/painpoint_analysis.md) (branch `docs/kien/painpoint-analysis`) | Pending review |
| 27/11 | Reviewed, verified, and merged Tu's LLM gateway branch (ran tests, checked contract drift, scanned for secrets) | Merge `5ca2de4` | Merged into `main` |
| 27/11 | Team workflow: rotating reviews, git hooks enforcing conventions, PR template | `rule.md`, `.githooks/`, PR template (branch `docs/kien/team-workflow`) | Pending review |
| 27/11 | **Agent graph KI-06b** | 8 commits on `feat/kien/agent-graph`, detailed in Part B | Pending review |

### Three Key Findings from the Pain Point Analysis (26/11)
1. The pain point with the strongest evidence is **scams**. According to MoMo's CEO (05/2026), 50% of financial scam victims on MoMo in 2025 were students under 22 years old.
2. The claim that "students cannot borrow because they have no CIC history" no longer holds for MoMo: Ví Trả Sau (Postpaid Wallet) already lets students borrow up to 20 million VND. The real pain point is **borrowing too easily without knowing whether you can actually afford to repay**.
3. MoMo already has individual building blocks (Điểm Tin Cậy / Trust Score, recipient warning labels, etc.). The remaining gaps are **explanation**, **checking affordability before spending**, and **scam context**. Proposed positioning Alune as *an assistant at the moment of making a financial decision*.

### Proposed Team Workflow (27/11)
- No direct pushes to `main`; all changes go through PRs, with the author merging via "Create a merge commit".
- **Daily rotating review:** on even days Kiên → Tu → Tài → Kiên, reversed on odd days. Reviewers must run the code locally, write a 3-line summary, and present a 2-minute recap during sync.
- `commit-msg` and `pre-push` hooks block: invalid commit formats, AI tool `Co-authored-by` trailers, pushes to `main`, and invalid branch names.
- Biggest risk: `main` is not yet protected. Private repos require GitHub Pro to enable branch protection; it can be obtained for free via the GitHub Student Developer Pack.

---

# Part B — Agent Graph (KI-06b), branch `feat/kien/agent-graph`

## B1. Goal and Definition of Done

Per [implementation_plan.md](../plan_and_report/implementation_plan.md) sections 13.2 and 13.7:

> **KI-06b** — Graph 13.2: router, 3 parallel sub-agents, composer, verifier integration; `ORCHESTRATION_MODE`.
> **DoD:** All 3 golden prompts (An/Bình/Chi) pass; logs show the 3 sub-agents running with overlapping execution times.

| Criterion | Result |
|---|---|
| An's sample prompt | ✅ T1, `approve`, 3-installment plan `affordable = true` |
| Bình's sample prompt | ✅ T0, `save_first`, roadmap to T1 in 6 weeks (≤ 8 weeks) |
| Chi's sample prompt | ✅ `risk = high`, `advance_fee_loan`, 3 verbatim indicators extracted, includes `safe_alternatives` |
| Overlapping sub-agent execution | ✅ Test: 3 agents taking 0.3s each complete the whole turn in under 0.75s. Log `agent_turn ... timeline=` records start/end timestamps per step |
| `ORCHESTRATION_MODE` | ✅ `single` (1 agent holding all tools) and `multi` (router + 3 sub-agents) |
| Verifier integration | ✅ Initial version (to be expanded in KI-07) |

## B2. Context: Built Before Other Components Existed

When work started, `main` only had `/api/health`, Tu's gateway, and the judge. The ML stub (TU-01), plan calculator (KI-05), Scam Guard (KI-08), session (KI-03), and fixtures **did not exist yet**. Therefore, following the **mock-first** principle (implementation_plan section 0):
- The graph only accesses data through **a single `Toolbox` interface**. Once the real implementations are ready, they can be plugged in without modifying the graph.
- `alune/demo/toolbox.py` is a **mock** implementation for the 3 golden personas. Numbers are still computed in code from a few base metrics so every answer remains traceable to evidence.

## B3. Single-Turn Request Flow

```
message
   │
   ▼
[1] Router ── LLM selects intent + agents; CODE extracts amount and enforces safety rules
   │
   ▼
[2] Credit Agent ─┐
    Plan Agent  ──┼── run in PARALLEL, each agent: LLM calls tools (≤ 4 rounds, with timeout)
    Scam Agent  ──┘   then CODE invokes mandatory tools if the LLM missed them ("ensure")
   │
   ▼
    CODE selects recommendation from decision and Scam Guard output
   │
   ▼
[3] Composer ── LLM writes 2–4 blocks; every number must point to an evidence_id
   │
   ▼
[4] Verifier (code) ── invalid → 1 retry ── still invalid → drop invalid blocks ── nothing left → template
   │
   ▼
[5] Judge (optional, JUDGE_ONLINE=1) ── shares the single retry budget with verifier
   │
   ▼
ChatResponse (matches contract 3.7)
```

## B4. Files Added

| File | Lines | Contents |
|---|---|---|
| `alune/domain/money.py` | 106 | Parses Vietnamese monetary amounts (`"1,8 triệu"` / 1.8M, `"1.8tr"`, `"1.800.000đ"`, `"500k"`), percentages, and counts (`"6/6 tháng"` / 6/6 months, `"3 kỳ"` / 3 installments). Each value preserves **rounding tolerance based on how it was written**: `"1,8 triệu"` accepts ±50,000, while `"1.800.000đ"` requires an exact match |
| `alune/llm/tools.py` | 231 | `Toolbox` interface (6 tools), tool definitions for the LLM, per-turn `ToolRunner` |
| `alune/demo/toolbox.py` | 398 | **Demo data** for An, Bình, Chi; temporary Scam Guard rules |
| `alune/llm/verifier.py` | 156 | Verification gate: numbers not matching evidence, nonexistent `evidence_id`, claims like `"đã chuyển tiền"` ("transferred the money"), recommendation contradicting the decision |
| `alune/llm/prompts/*.md` | 6 files | Vietnamese prompts with version headers on line 1 (`<!-- router v1 -->`) |
| `alune/llm/agents/router.py` | 145 | LLM router + code rules that the LLM cannot override |
| `alune/llm/agents/base.py` | 75 | Bounded tool-calling loop shared by all sub-agents |
| `alune/llm/agents/subagents.py` | 79 | Configuration for the 3 sub-agents + single-agent mode, and mandatory tools (`ensure`) |
| `alune/llm/agents/composer.py` | 218 | Code selects recommendation; LLM writes prose; deterministic LLM-free template |
| `alune/llm/graph/state.py` | 66 | Per-turn state and step execution timeline |
| `alune/llm/graph/build.py` | 289 | `Orchestrator`: wires steps together, enforces timeouts, 1-retry limit, and concurrent chat cap |
| `tests/test_agent_graph.py` | 372 | 37 tests |

Minor edits: `config.py` and `.env.example` (6 new environment variables), `pyproject.toml` (bundles prompts into the package since Docker installs in non-editable mode; verified prompts are included in the wheel).

**Contract unchanged** in `schemas.py`: regenerated `web/lib/openapi.json` has zero diff.

## B5. Safety Mechanisms

| Risk | Mitigation | Tested |
|---|---|---|
| LLM hallucinates or mistypes the amount | Amount is parsed from the user message in code; any different `amount` argument passed by the LLM to a tool is replaced with the code-parsed value | ✅ |
| LLM fabricates numbers in the response | Verifier checks every number against the evidence referenced by its block, respecting rounding tolerance | ✅ |
| LLM alters the decision on its own | Recommendation is chosen by **code**; verifier re-checks consistency with `decision.status` and scam risk | ✅ |
| Assistant claims it already executed an action (`"mình đã chuyển..."` / "I have transferred...") | Verifier rejects it. Conditional advice like `"nếu bạn đã chuyển tiền thì..."` ("if you have already transferred the money...") remains allowed | ✅ |
| Prompt injection telling the router to skip scam checks | Code always adds Scam Agent when scam indicators are detected, regardless of LLM output | ✅ |
| LLM tampers with `user_id` | No tool accepts `user_id` from the LLM; always sourced from the session | By design |
| Sub-agent hangs | Dedicated timeout (default 10s); on timeout, code still runs mandatory tools → a decision is still produced | ✅ |
| Sub-agent loops tool calls indefinitely | Capped at `MAX_TOOL_ROUNDS` rounds (default 4) | ✅ |
| Infinite composer ↔ verifier/judge loop | Strictly 1 retry per turn, counted in code | ✅ |
| Entire turn takes too long | Overall deadline (default 25s) propagated to every LLM call | By design |
| Overload | Exceeding `MAX_CONCURRENT_CHATS` immediately returns 503 `"đang bận"` ("busy") | ✅ |
| LLM outage, budget exhausted, `LLM_DISABLED=1` | Every step has an LLM-free fallback path; responses still include full numbers and evidence (`meta.fallback = true`) | ✅ |
| Same tool called by 2 agents | Executed once per turn with caching | By design |

## B6. Test Run Results for the 3 Golden Prompts with LLM Disabled

This is the worst-case fallback path (no model at all). With an LLM enabled, phrasing is more natural while all numbers and decisions remain identical.

**An — `"Mua tai nghe 1,8 triệu trả góp được không?"`** *(Can I buy 1.8M VND headphones on installments?)*
> You are eligible for this amount. You have consistent income for 6/6 months. Your Tier T1 credit limit is 3,000,000 VND.
> Recommended option: 3-installment plan at 600,000 VND/month, equal to 19% of your lowest monthly income.

`recommendation = installment (inst_3)`, 2/2 claims backed by evidence.

**Bình — `"Mình muốn mua laptop 15 triệu"`** *(I want to buy a 15M VND laptop)*
> Buying on installments is not recommended right now. You are currently at Tier T0, so you should save first before using installments. In 2 of the last 6 months, your spending exceeded your income.
> Recommended option: Save 4,500,000 VND (30% of the price) over 34 weeks, at 135,000 VND per week.
> To reach Tier T1 in about 6 weeks: Deposit 100,000 VND into your piggy bank every week for 6 weeks; keep impulse purchases below 20% of spending.

`recommendation = snpl`, 3/3 claims backed by evidence. The 34-week figure is honest: code caps weekly savings at 30% of the user's lowest monthly income.

**Chi — pasted message `"Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK ... để giải ngân ngay"`** *(Online loan approved in 5 minutes, transfer a 500k processing fee to bank account ... for immediate disbursement)*
> This message shows signs of a scam, high risk level.
> Indicators: `"phí hồ sơ"` (processing fee); `"duyệt 5 phút"` (approved in 5 minutes); `"chuyển phí hồ sơ 500k vào STK"` (transfer 500k processing fee to bank account). Do not transfer any money. This is a common scam pattern; block the sender and report the message.

`recommendation = block_transfer`. The router does not mistake `"500k"` in the scam message for a product purchase price.

## B7. Tests

37 new tests in `tests/test_agent_graph.py`:
- **Golden** (4): An, Bình, Chi, plus `"Sao mình chưa được trả góp?"` ("Why am I not eligible for installments yet?") must be classified as a tier inquiry rather than a purchase intent.
- **Router** (5): greeting, disallowed prompt, purchase without price, purchase with price, purchase combined with a scam message (all 3 agents invoked).
- **LLM-enabled paths** (7): full flow, 1 retry on mismatched numbers, dropping invalid blocks if still wrong, falling back to template if no blocks remain, rejecting `"đã chuyển tiền"` ("already transferred"), enforcing scam check despite router prompt injection, using code-parsed amount instead of LLM-provided amount.
- **Limits & modes** (6): parallel execution, timeout, tool round limit, `"đang bận"` ("busy") overload response, single-agent mode, online judge.
- **Number parsing & verifier** (15): 7 monetary formats, unit-confusable phrases (`"3 kỳ"` / 3 installments, `"năm 3"` / 3rd year, `"2 đợt"` / 2 batches), rounding tolerance, allowed conditional advice.

Tests use a scripted mock LLM—**no network calls, zero cost**.

**How to run:**
```bash
cd backend
.venv/Scripts/python -m pytest -q                 # all: 102 tests
.venv/Scripts/python -m pytest -q tests/test_agent_graph.py
```

**Try a single prompt locally** (no API key required, uses demo data):
```python
import asyncio
from alune.llm.graph.build import Orchestrator
from alune.demo.toolbox import DemoToolbox
from alune.llm.providers.registry import get_gateway   # LLM_DISABLED=1 → template

r = asyncio.run(Orchestrator(get_gateway(), DemoToolbox()).run_turn(
    "u_an", "Mua tai nghe 1,8 triệu trả góp được không?"))
print([b.text for b in r.answer_blocks], r.meta)
```
On Windows, set `PYTHONIOENCODING=utf-8` to print Vietnamese text properly.

## B8. Key Decisions for the Team

1. **Not using LangGraph**, written in plain `asyncio`. `answer.md` section 2 mentions LangGraph, while section 13.2 left it open. Reasons:
   - The graph is a fixed DAG, and the only cycle is the bounded retry loop. LangGraph adds nothing for this topology.
   - Requesting confirmation before money-related actions is handled via frontend confirmation cards (the assistant never executes actions itself), so `interrupt()` is unnecessary.
   - Fewer dependencies and easier to explain to judges.

   If the team still wants LangGraph, the internals of `build.py` can be swapped out without changing the interface.
2. **Code picks the recommendation; the LLM only writes the copy.** This is the most reliable way to guarantee `recommendation.type` always matches `decision.status`.
3. **The LLM remains the core**: routing, sub-agent tool selection, and response composition are LLM-driven. The `"ensure"` layer is purely a safety net, so an LLM failure only degrades phrasing smoothness without losing the decision.
4. **Router does not treat amounts inside scam messages as product prices**: it only extracts purchase amounts when shopping keywords (`"mua"` / buy, `"trả góp"` / installment, `"sắm"` / shop) are present.

## B9. Current Limitations (Candid Assessment)

- **Demo data is mocked**, covering only 3 users (`u_an`, `u_binh`, `u_chi`). Scam Guard rules in demo mode are temporary, not the real KI-08.
- **No `/api/chat` endpoint yet**: requires persona-based sessions (KI-03). Tài cannot call the graph from the frontend yet, and Tu's eval suite cannot run against it yet.
- **Not yet tested against real LLMs**: no API keys on this machine. Needs a smoke test of 1 prompt per provider, especially Claude via the OpenAI-compatible endpoint with strict JSON schema.
- **Verifier is only v1**: does not yet log grounding rate to `llm_logs` and does not yet cover all Vietnamese number forms (e.g., `"một triệu rưỡi"` / 1.5 million). This belongs to KI-07.
- **Contract does not yet include `pending_action`** (confirmation card) or the trace fields from section 13.2 (`agents_called`, `provider`, cost). These are currently logged only. Exposing them to the frontend requires editing `schemas.py`, which needs team sign-off.
- **Large PR**: ~2,250 lines, well above the ~400-line guideline in `rule.md`. Split into 8 layered commits to make incremental review easier.

## B10. Next Steps

| Priority | Task | Owner |
|---|---|---|
| 1 | KI-03: persona-based sessions + `POST /api/chat` wired to the graph | Kiên |
| 2 | Replace `DemoToolbox` with real ML via `ml/service.py` once TU-01..07 are done; keep demo for tests | Tu + Kiên |
| 3 | Real KI-05 plan calculator, real KI-08 Scam Guard (rules + classifier + quote verification) | Kiên |
| 4 | KI-07: expand verifier, log grounding rate | Kiên |
| 5 | Test with real API keys; add Gemini pricing to `llm_providers.yaml` (currently calculated as 0 USD) | Kiên |
| 6 | Update task table 13.7: KI-06a (gateway) was completed by Tu | Whole team |
| 7 | Finalize proposals D1–D8 in `painpoint_analysis.md` (positioning, Chi's scenario) | Whole team |

---

## Appendix: AI Tools Used (for README, Clause 28.4)

- **Claude Code** (Anthropic): assisted with reading documentation, looking up statistics, and writing code, tests, and documentation for Kiên's workstreams. Kiên takes full responsibility for all content, ran the tests, and reviewed everything before committing.
