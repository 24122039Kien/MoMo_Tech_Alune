# DECISIONS 28/11 — What to do, who does it, what to cut (5 days left)

> Written 28/11/2026. Submission deadline: **23:59 03/12**, internal team target deadline: 18:00 03/12.
> Flow diagrams and test scenarios: [flows.md](flows.md).
> This file **takes precedence over** plan.md and implementation_plan.md in case of conflict. If anyone disagrees with any line, message the group today. If there are no objections, consider it finalized.

---

## 0. Current status (codebase read on 28/11)

| Component | Status |
|---|---|
| LLM gateway, judge, eval harness | Merged into `main` |
| Graph agent (router, 3 sub-agents, composer, verifier) | Done, 102 tests passing, branch `feat/kien/agent-graph` waiting for Tu's review |
| Rate limit, cache, semaphore | Branch `feat/tai/backend-scaling`, **conflicts** with Kiên's branch in `config.py` and `.env.example` |
| `/api/chat`, session | **Not yet implemented** |
| Real ML (features, model, SHAP, what-if) | **Not yet implemented**, currently using `DemoToolbox` (mock numbers) |
| Real Scam Guard | **Not yet implemented**, currently using temporary regex |
| **UI (`web/`)** | **No screens yet**, highest risk |
| Deploy | Not yet implemented |

## 1. Finalized scope

**Do not add new agents.** Keep the 3 sub-agents: Credit, Plan, Scam. What is missing right now is real data and the UI, not more agents.

| Priority | Work items |
|---|---|
| **P0, cannot submit without** | `/api/chat` + session; 4 UI screens (persona picker, wallet, chat with evidence chips, transfer + Scam Guard); real models replacing `DemoToolbox`; autonomy levels A–D + confirmation cards; deploy; slides, video, guide, README |
| **P1, should have** | Exit ladder + `meta.exit`; 4-part notification template; judge validation (section 4 of judge_rules.md); PSI monitoring; TF-IDF + SVM for scam |
| **P2, if time permits** | PhoBERT int8 (experiment only, for slides); Berka and UCI Taiwan as benchmarks |
| **Cut** | multiple free Render backends + self-ping; Alfa, GRU, CatBoost; Ops cockpit; persona Dũng |

> **Update 30/11 (Kiên):** the graph has been rewritten using **LangGraph** (`StateGraph`, fan-out via `Send`, `recursion_limit`), preserving exact behavior and all tests. Rationale and measurements: [Docs/report04.md](../Docs/report04.md).

## 2. Technical decisions

### 2.1 Graph
Keep Kiên's graph (DAG skeleton, with bounded agent loop and self-correction loop inside). Additions:
- **Maximum 2 self-correction attempts**, stopping early if the next attempt does not reduce the error count.
- **6 exit paths**, recorded in `meta.exit`:

| Exit | When |
|---|---|
| `answered` | Both verifier and judge pass immediately |
| `revised` | Passes after revision |
| `partial` | Drop invalid blocks, keep the valid parts |
| `clarify` | Missing item price or name: ask the user to clarify (requires session) |
| `template` | LLM error or budget exhausted |
| `handoff` | High-risk scam or out-of-scope query: block, provide hotline |

### 2.2 Risk-based autonomy levels
The assistant **never executes a money-moving action on its own**. It returns a `pending_action`, and **code** assigns the level according to rules in `backend/alune/policy.yaml`:

| Level | Condition | Handling |
|---|---|---|
| **A. Automatic** | Read-only data; top up own piggy bank ≤ 200.000đ | Execute immediately, show **Hoàn tác** (Undo) button for 10 seconds |
| **B. 1-tap confirmation** | Transfer to a previous recipient ≤ 2.000.000đ; installments within limit | Confirmation card: amount, recipient, fee, term |
| **C. Enhanced confirmation** | First-time recipient; amount > 3x usual transfer size; scam `medium` | Ask transfer reason, 10-second countdown, enter simulated confirmation PIN |
| **D. Block** | Scam `high`; account on reported list | Do not allow; show warning signs, hotline, safe options |

- `pending_action` contains `action_id`, `type`, `amount`, `recipient`, `level`, `expires_at` (5 minutes), `reasons_vi`.
- Clicking confirm calls `POST /api/actions/{action_id}/confirm`. **The backend re-evaluates the level from scratch**, never trusting frontend data. Each `action_id` can only be used once (idempotency).
- Update `schemas.py`: add `pending_action` to `ChatResponse`; add `exit` and `steps` (list of steps: agent name, status, duration, already available in `TurnState.timeline`) to `ChatMeta`, so the "Cách Alune hoạt động" (How Alune works) panel and the "Đang kiểm tra…" ("Checking…") row in DESIGN.md have data. **Finalized in this file**, Kiên will update in 1 PR along with `types.gen.ts`.

### 2.3 Notification template
Every notification and important response has 4 parts:
1. **What happened:** 1 sentence, decision first.
2. **Why:** 1–3 signs or figures, with evidence chips.
3. **What to do:** exactly 1 primary button.
4. **Way out:** safe alternative, or Undo.

3 display levels, Tài builds the UI:

| Level | Used when | Color |
|---|---|---|
| Info | Results, tips | Neutral |
| Warning | Level C; over affordability threshold | Amber/Yellow |
| Danger | Level D | Red |

Red is reserved exclusively for Level D so users do not suffer alert fatigue and ignore it. Copy describes behavior with numbers and never judges the user (judge rule R8).

### 2.4 Judge
See [judge_rules.md](judge_rules.md): 9 rules R1–R9, Critical/Major/Minor severities, manual-label validation procedure, release gates. Already implemented in `judge.py` (rubric v2).

### 2.5 Models and data (Tu)

| Problem | Dataset | Model | Ships in app |
|---|---|---|---|
| Credit | Home Credit (Kaggle) | Logistic regression (scorecard) vs. LightGBM; isotonic calibration; TreeSHAP | LightGBM if clearly better, otherwise scorecard |
| Credit, benchmark | UCI Taiwan, Berka (P2) | Same model suite | No, slides only |
| Scam | Vietnamese SMS 2026 (CC BY 4.0) + 2017 set + custom messages across 6 scenarios | Rule, TF-IDF + SVM, LLM; PhoBERT int8 if time permits | Rule + TF-IDF/SVM + LLM when uncertain |

- Personas An/Bình/Chi: generate 9 months of transactions, **matching the numbers currently in `DemoToolbox`**, so the graph and tests do not drift.
- Real models plug into the app via `MLToolbox` (same `Toolbox` interface). Selected with `ML_IMPL=real`. Keep `DemoToolbox` for tests.
- Every training run is logged with local MLflow: same data split, same seed, same metrics (AUC, PR-AUC, KS, Brier).

### 2.6 Monitoring
Write `backend/alune/ml/monitoring.py` + a script to export reports.

| Metric | Alert when |
|---|---|
| Per-feature PSI (vs. training data) | > 0.2 |
| T0/T1/T2 tier distribution | Shift > 10 percentage points |
| Grounding rate | < 95% |
| Judge pass | < 90% |
| Fallback | > 10% |
| Latency p95 | > 15 seconds |
| Cost | > 80% `DAILY_BUDGET_USD` |
| Scam recall on test set | < 90% |

### 2.7 Deploy
- **Backend:**
  1. Prefer **AWS Free plan** for new accounts ($100–200 credits, no charge unless upgraded): 2 GB EC2 in Singapore, Docker, Caddy for `https`.
  2. Fallback **Render Starter** ($7/month, billed per second, ~$2–3 for the competition period).
  3. **Only 1 backend.** Do not use Render free (sleeps after 15 minutes, 750 hours/month across the workspace).
- **Frontend:** Vercel.
- **LLM:** current gateway. Try adding Bedrock as a provider if the AWS account has access to Claude.
- Keep 1 concurrency-limiting mechanism: the graph's `MAX_CONCURRENT_CHATS`. Only keep the LLM semaphore from Tài's branch if measurements show it is needed.
- **Hard deadline:** live URL must be up by the evening of 30/11. If AWS is not ready, switch immediately to Render Starter.

### 2.8 UI design
- Design system lives at [web/DESIGN.md](../web/DESIGN.md), following the DESIGN.md format (inspired by awesome-design-md, MIT): colors, typography, spacing, components, confirmation levels A–D, notification template, Vietnamese tone.
- Tokens are wired into `web/app/globals.css` (Tailwind v4 `@theme`). Components use utility classes (`bg-brand`, `bg-danger-bg`...), **never hard-code hex colors**.
- `web/AGENTS.md` points to DESIGN.md, so when Tài asks AI to generate screens, the UI automatically stays consistent.
- Brand color is jade green, **no MoMo pink and no MoMo logo**, to avoid being seen as impersonation.
- Desktop uses a 2-column layout: the app on the left, the "Cách Alune hoạt động" (How Alune works) panel on the right (agents that ran, tools called, evidence, verifier result), so judges reviewing on laptops can see what the AI is doing.

## 3. Task assignments and schedule

| Date | Kiên | Tu | Tài |
|---|---|---|---|
| **28/11** | Resolve conflicts with Tài's branch, merge graph; start session + `/api/chat` | Review and merge Kiên's graph; generate transactions for 3 personas; download Home Credit | **Switch to frontend**: persona picker, wallet (mock data), chat shell |
| **29/11** | Finish `/api/chat`; update schema (`pending_action`, `exit`); exit ladder | Features + `tx_ids`; scorecard + LightGBM + calibration + SHAP | Chat calling real `/api/chat`; evidence chips; cards (credit, plan, scam, what-if) |
| **30/11** | Autonomy levels A–D + `/api/actions/.../confirm`; Scam Guard (rule + classifier); **deploy** | `MLToolbox` (decide, what-if); TF-IDF + SVM; 6-scenario scam dataset | Transfer screen + Scam Guard; A–D confirmation cards; notification template |
| **01/12** | Fix integration bugs; test with real keys | **Run real eval** + judge validation; PSI; model card | Responsive polish, UX refinement; test video recording |
| **02/12** | Technical README, AI tool disclosure | ML/AI slides, eval numbers | Slides, 1-page guide, **video** |
| **03/12** | Release gate (judge_rules.md section 5), **freeze deploy**, submit before 18:00 | | |

**Working rules for these 5 days:**
- Any change to `schemas.py` must be announced to the team and include the regenerated `types.gen.ts` in the same PR.
- Keep PRs small, review within 2 hours. If the reviewer does not respond in time, the author may self-merge provided CI is green and the team was notified.
- Daily 15-minute sync at 21:00 sharp: each person shares what they finished, what they will do tomorrow, and any blockers.
- If blocked for more than 1 hour, ask immediately—do not sit on it alone.

## 4. Tasks requiring a human

- [ ] Someone who has never had an AWS account signs up for the **Free plan** (card entry and OTP must be done manually).
- [ ] Tu logs into Kaggle and **accepts the rules** for Home Credit before downloading.
- [ ] Team finalizes Chi's scenario: keep "phí hồ sơ vay" ("loan application fee") or switch to "giả danh công an" ("police impersonation", D5 in painpoint_analysis.md). **Default if not finalized tonight: keep "phí hồ sơ vay"**, since code and tests already run on this scenario; put "giả danh công an" into the eval set.
- [ ] Send out the user survey if there is still time, to gather evidence for P6 (users not trusting AI).
