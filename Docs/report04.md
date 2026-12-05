# REPORT 04 — Migrating the Agent Graph to LangGraph (30/11/2026)

> Author: Kiên (working with Claude Code).
> Audience: Tu, Tài, and Mentor.
> Branch: `feat/kien/langgraph`. Follow-up to [report03.md](report03.md).

---

## Summary

| | |
|---|---|
| What was done | Rewrote the graph in `backend/alune/llm/graph/build.py` as a **LangGraph `StateGraph`** |
| Behavior | **Unchanged**: 6 exit paths, up to 2 self-revisions with early stopping, per-agent timeouts, overall turn deadline, `ensure`, concurrent chat cap |
| Interface | Unchanged: `Orchestrator.run()` / `run_turn()`. No changes needed in API, router, or frontend |
| `schemas.py` contract | Unchanged (regenerated `openapi.json` is identical) |
| Tests | **463/463 passing**: all 460 existing tests pass without changing a single line, plus 3 new tests specifically for LangGraph |
| Additional overhead | About **3 ms per turn** (median 1.3 ms → 4.6 ms), negligible compared to several seconds of LLM latency |
| New library | `langgraph 1.2.24` (+ 23 transitive packages, version-pinned in `requirements-lock.txt`) |

---

## 1. Rationale

- Section 2 of `answer.md` (24/11) proposed LangGraph for a bounded-loop graph. On 28/11, `decisions_2811` temporarily cut this item out of concern about schedule constraints. On 30/11, Kiên decided to implement it because:
  - The graph becomes **explicitly declarative**: nodes, edges, and conditional edges. Code readers and judges can immediately see the flow, and a **Mermaid diagram can be auto-exported** directly from the live production code (Section 3).
  - It uses an industry-standard tool for multi-agent systems (fan-out via `Send`, `recursion_limit`) instead of hand-rolled orchestration.
  - It paves the way for next steps: streaming per-node progress to the UI (the `"Đang kiểm tra…"` ("Checking…") status line, UI-04) via `astream`, and a checkpointer if long-term conversation memory is needed.
- Updated [decisions_2811.md](../plan_and_report/decisions_2811.md) (removed LangGraph from the `"Cắt"` ("Cut") line and added a dated note) and [flows.md](../plan_and_report/flows.md) (Section 2).

---

## 2. Graph Structure

| Node | Responsibility | Outgoing Edges |
|---|---|---|
| `router` | LLM selects intent and agents; code enforces rules the LLM cannot override (amounts, always checking for scams, asking follow-up questions if price is missing) | With agents: **`Send`** once per agent to `subagent`, running in parallel. Without agents (greetings, prohibited queries): straight to `compose` |
| `subagent` | Runs once per agent (credit, plan, scam, or `single` in single-agent mode): tool-calling loop of up to 4 rounds, with timeout, followed by `ensure` | `compose`; LangGraph **waits for all agents to finish** before proceeding to the next step |
| `compose` | Code selects the recommendation; LLM writes the blocks (or uses a template if no LLM is available) | Template: `finalize`. Blocks generated: `check` |
| `check` | Verifier (code), then judge if `JUDGE_ONLINE` is enabled and the verifier passed | No errors left, already revised twice, or revision did not reduce errors: `finalize`. Otherwise: `revise` |
| `revise` | Composer rewrites based on the list of errors | New version produced: `check`. No LLM response: `finalize` |
| `finalize` | Selects the final response (`revised` / `partial` / `template`…), computes `meta.exit`, attaches cards, adds hotline when scam risk is high | `END` |

**Graph State** (`GraphState`, TypedDict):
- `findings` are merged from parallel-running agents using the `operator.add` reducer.
- `TurnState` and `ToolResults` are shared objects updated in place by the nodes. **No checkpointer is used**, so no user data is persisted externally.

**Bounds:**
- The revision loop is controlled by conditional edges (counting `revisions`, early stopping).
- `recursion_limit = 12` serves as the final safety net: a normal turn takes at most 9 super-steps. If the limit is reached, the system still responds with a template rather than returning a 500 error (covered by tests).
- Per-agent timeouts and the overall turn deadline remain inside the nodes, just as before.

**Not using `interrupt()`:** The assistant never executes monetary actions on its own. Confirmation lives at `/api/actions/{id}/confirm`, where the backend re-evaluates the risk tier and each action is single-use (report02). `interrupt()` only pauses and resumes the graph and cannot replace those checks.

---

## 3. Diagram (Auto-exported via `Orchestrator.mermaid()`)

```mermaid
graph TD;
	__start__([__start__]):::first
	router(router)
	subagent(subagent)
	compose(compose)
	check(check)
	revise(revise)
	finalize(finalize)
	__end__([__end__]):::last
	__start__ --> router;
	router -.-> subagent;
	router -.-> compose;
	subagent --> compose;
	compose -.-> check;
	compose -.-> finalize;
	check -.-> revise;
	check -.-> finalize;
	revise -.-> check;
	revise -.-> finalize;
	finalize --> __end__;
```

Dashed lines represent conditional edges. The `router -.-> subagent` edge uses `Send`, executing 1–3 times in parallel depending on the query.

---

## 4. Verification

| Check | Result |
|---|---|
| 460 existing tests (graph, API, action, ML, gateway…) | **Pass, zero tests modified** |
| 3 new tests (`tests/test_langgraph.py`) | Nodes and edges match `flows.md`; Mermaid export works; hitting `recursion_limit` still produces a response and preserves the decision |
| Parallel execution (AG-01) | 3 agents taking 0.3 s each complete the whole step in under 0.75 s, same as before |
| `ruff check`, `ruff format --check` | Clean |
| API contract | Unchanged |
| Clean install from `requirements-lock.txt` | Complete, no conflicts |

**Orchestration overhead benchmark** (200 turns, no LLM calls, on Kiên's machine):

| Graph | Median | p95 |
|---|---|---|
| `asyncio` (version on `main`) | 1.33 ms | 1.90 ms |
| LangGraph | 4.59 ms | 5.66 ms |

Graph compilation runs only **once** when instantiating `Orchestrator` (3.5 ms). A real chat turn takes several seconds for the LLM, so the ~3 ms difference has no impact on user-perceived latency.

---

## 5. What the Team Needs to Know

1. **24 new dependencies added** (`langgraph`, `langchain-core`, `langsmith`…). CI and Docker install from `requirements-lock.txt`, so versions are pinned. Anyone working on the backend should re-run `pip install -c requirements-lock.txt -e ".[dev]"`.
2. **LangSmith tracing must remain disabled** (`LANGSMITH_TRACING=false`, already set in `.env.example`). If enabled, traces would send conversation contents to an external service, violating the privacy principle (`answer.md` Section 7).
3. **No changes required in other modules:** router, sub-agent, composer, verifier, judge, ToolRunner, and Scam Guard remain the same functions; LangGraph only replaces the orchestration layer.
4. This change lands **close to feature freeze (22:00 30/11)**. Risk is low since behavior is locked down by 460 passing tests, but the team should still run through the 3 demo scenarios after merging.

---

## 6. Possible Follow-ups (if time permits, after the live URL is up)

| Task | Benefit |
|---|---|
| `POST /api/chat/stream` (SSE) using `graph.astream(stream_mode="updates")` | Real per-node `"Đang kiểm tra…"` ("Checking…") status updates (UI-04) without waiting for the entire turn |
| Include the Mermaid diagram from Section 3 in the architecture slide | Lets judges see the actual live graph |

## Appendix: AI Tools Used
- **Claude Code** (Anthropic): assisted with rewriting the graph, writing tests, benchmarking performance, and drafting this report. Kiên ran the full test suite before committing.
