# Alune Architecture

| | |
|---|---|
| Scope | Entire repo: web, backend, AI, Scam Guard, ML, data, testing, CI, deployment |
| Aligned with | `main` @ `02eabd5` (01/12/2026) |
| Audience | Team members, future maintainers, judges, AI coding tools |
| Update when | Adding or removing a module, changing a rule in Section 3, or resolving an item in the Technical Debt Register (Section 16) |

This document describes the **existing codebase**. Anything marked **(target)** is a desired convention that the code does not yet fully follow; every deviation is recorded in Section 16.

## Table of Contents

1. [Context](#1-context)
2. [Repository Map](#2-repository-map)
3. [Non-Negotiable Rules](#3-non-negotiable-rules)
4. [Runtime Components](#4-runtime-components)
5. [Backend: Layers](#5-backend-layers)
6. [Backend: Core Flows](#6-backend-core-flows)
7. [AI System: Graph, Agents, Prompts, Gateway](#7-ai-system-graph-agents-prompts-gateway)
8. [Scam Guard](#8-scam-guard)
9. [ML: From Notebook to API](#9-ml-from-notebook-to-api)
10. [Data and State](#10-data-and-state)
11. [Web](#11-web)
12. [Security](#12-security)
13. [Operations: Configuration, Logging, Load Limits](#13-operations-configuration-logging-load-limits)
14. [Quality: Tests, Eval, CI](#14-quality-tests-eval-ci)
15. [Where to Put New Things](#15-where-to-put-new-things)
16. [Technical Debt Register](#16-technical-debt-register)
17. [Related Documentation and Glossary](#17-related-documentation-and-glossary)

---

## 1. Context

Alune is a financial assistant for students inside a **demo** e-wallet. It answers questions about the user's own money, evaluates whether a purchase should be paid in installments, warns against scam messages, and **proposes** money-moving actions for the user to confirm themselves. All balances and transactions are simulated data.

```text
  User (student, judge)
        │ browser
        ▼
  ┌─────────────┐   HTTPS + bearer token   ┌──────────────────┐      ┌───────────────────────┐
  │ Web         │ ───────────────────────> │ API (FastAPI)    │ ───> │ Database              │
  │ Next.js 16  │                          │ backend/alune    │      │ SQLite dev / Postgres │
  └─────────────┘                          └──────────────────┘      └───────────────────────┘
        │ localStorage (self-created accounts,      │
        │ settings, local overlay)                  ├──> LLM provider (Gemini; Anthropic, OpenAI,
                                                    │    Groq, Ollama when configured) via gateway
                                                    └──> LangSmith (optional, tracing)
```

The system **does not** connect to banks, does not move real money, and does not store real identity information.

## 2. Repository Map

| Directory / file | Contents | Deployed? | Primary owner |
|---|---|---|---|
| `backend/alune/` | API source code | Yes (Docker image) | Kiên; ML and eval: Tú |
| `backend/tests/` | 30 pytest files | No | Entire team |
| `backend/eval/` | Agent eval (`run_eval.py`, `cases.yaml`), Scam Guard benchmark | No | Tú |
| `backend/data/` | `personas.json` (3 demo personas) and `PERSONAS.md` description | Yes (copied into image) | Tú |
| `backend/scripts/` | `export_openapi.py`, `smoke_test.py`, `build_personas.py` | No | Kiên, Tú |
| `backend/fixtures/`, `backend/knowledge/` | Currently empty (`.gitkeep`) | No | |
| `web/` | Next.js application | Yes | Tài |
| `notebooks/` | Training credit and scam-classification models; run on Kaggle | No | Tú |
| `plan_and_report/` | Plans, decisions, flows, judge rules, model results, git conventions | No | Entire team |
| `Docs/` | Reference documents and progress reports, read-only | No | |
| `Design/` | Design reference notes (NerdWallet, Revolut) | No | Tài |
| `submission/` | Location for submission package (currently empty) | No | Entire team |
| `.github/` | CI, dependency security checks, manual smoke test, PR template | | Kiên |
| `.githooks/` | Blocks pushes to `main`, validates branch names and commit messages | | |
| `dev.py` | Runs backend and web together, automatically selects free ports | | |

## 3. Non-Negotiable Rules

Each rule is enforced in code at a single place. Changing that enforcement requires team agreement.

| # | Rule | Enforced in | Tested |
|---|---|---|---|
| R1 | Numbers in answers come from code, not from the model; any block containing numbers must cite matching evidence | `llm/verifier.py` | Yes |
| R2 | Recommendations must never contradict decisions made by code or Scam Guard | `llm/verifier.py`, `llm/agents/composer.py` | Yes |
| R3 | The assistant only proposes; money only moves after user confirmation; upon confirmation the server re-classifies the tier and does not trust the tier sent by the client | `actions.py`, `policy.py`, `policy.yaml` | Yes |
| R4 | Every node can run without an LLM; every provider chain ends with `template` | `llm/providers/`, `llm_providers.yaml` | Yes |
| R5 | The user is identified by session token, never by client-supplied data; every `/api` route requires a session, except 3 justified public routes | `sessions.py` | `test_route_guards.py` |
| R6 | User-supplied text is data, not instructions; it is wrapped in `<untrusted_data>` before entering a prompt | `llm/untrusted.py`, `llm/prompts/__init__.py` | Yes |
| R7 | A high-risk Scam Guard regex match is final; the LLM may only escalate the risk level | `scam/guard.py` | Yes |
| R8 | Base persona data is never mutated; changes within a session live in that session's overlay | `wallet.py`, `session_events` table | Yes |
| R9 | "Today" for the demo wallet comes from `clock.today()`; sessions, PIN, quota, and logs use real time `clock.now()` | `clock.py`, `DEMO_TODAY` | Yes |
| R10 | API keys stay strictly on the server (`backend/.env`, environment variables); never in `web/`, git, or logs | `config.py`, `observability.py` | Partial |
| R11 | Production refuses to start with SQLite or stub models | `config.production_problems()` | Yes |

## 4. Runtime Components

| Component | Technology | Notes |
|---|---|---|
| Web | Next.js 16, React, TypeScript, Tailwind 4, Node 24 | Runs entirely in the browser for most screens (`"use client"`) |
| API | FastAPI, Python 3.12, uvicorn | `alune/main.py`; 1 worker by default |
| Database | SQLAlchemy 2, Alembic | SQLite in dev and tests, Postgres 16 in deployment and CI |
| Orchestration | LangGraph `StateGraph` | `llm/graph/build.py` |
| Credit model | Taiwan model: LightGBM (5-fold) + calibrator + scorecard | Files in `ml/artifacts/taiwan/` |
| Scam classifier | scikit-learn 1.6.1 (pinned version) | `scam/artifacts/` |
| Voice / TTS | VieNeu by default (`TTS_ENGINE=vieneu`, requires ~700 MB RAM); falls back to browser speech synthesis if not installed or on error | `tts.py` |

**Docker image** (`backend/Dockerfile`): 2-stage build, installs from `requirements-lock.txt`, runs as a non-root user (uid 10001), includes a `HEALTHCHECK` calling `/api/health`, and sets `APP_ENV=prod` and `ML_IMPL=real` by default. Non-Python files must be declared in `[tool.setuptools.package-data]` in `pyproject.toml`, otherwise they will be missing from the image.

**Deployment environment**: Render configuration, the web Dockerfile, and Docker Compose are on the `feat/tai/frontend-ui` branch and **not yet on `main`** (see D13).

## 5. Backend: Layers

### 5.1 Dependency Rule

**A module may only import modules in the same layer or lower layers.** Lower layers are unaware that higher layers exist.

| Layer | Name | Modules in `backend/alune/` |
|---|---|---|
| 5 | HTTP | `main`, `middleware`, `routers/` |
| 4 | Use case | `chat`, `actions`, `transfer_scan`, `voice`, `voice_records`, `keepalive` |
| 3 | Agent | `llm/` except `llm/providers/` |
| 2 | Domain / Business | `intent`, `receipts`, `transfer_read`, `vietqr`, `credit_plan`, `purchase_plan`, `spending`, `piggy_goal`, `policy`, `wallet`, `records`, `sessions`, `pin`, `personas`, `scam/`, `ml/`, `demo/`, `voice_amount`, `tts` |
| 1 | LLM Gateway | `llm/providers/` |
| 0 | Foundation | `config`, `clock`, `db`, `models`, `migrations/`, `schemas`, `domain/`, `errors`, `sanitize`, `observability`, `concurrency` |

The LLM Gateway sits **below** the Business layer because Scam Guard and receipt scanning (Layer 2) are allowed to call models. **There are no remaining upward imports**: `tests/test_layers.py` fails immediately if any new upward import is introduced.

### 5.2 Role of Each Module

**Layer 0 — Foundation**

| Module | Role |
|---|---|
| `config.py` | Single configuration source (pydantic-settings), read from environment variables; `production_problems()` blocks misconfiguration in prod |
| `clock.py` | `now()` real time, `today()` demo date, `wallet_now()` demo date with real wall-clock time |
| `db.py`, `models.py`, `migrations/` | Engine, session, 5 tables (Section 10.2), 3 Alembic migrations |
| `schemas.py` | All Pydantic request and response models; **serves as the API contract** |
| `domain/money.py` | Parsing and formatting Vietnamese currency amounts |
| `domain/text.py` | `normalise`, `fold_vi`: Unicode normalization and Vietnamese diacritic folding for all regex rules |
| `domain/tool_output.py` | `ToolOutput`: structured data and evidence returned by a tool |
| `domain/categories.py` | Display names for transaction categories (Vietnamese, English) |
| `errors.py` | `AluneError` (error code, HTTP status) and global error handler |
| `sanitize.py` | Strips invisible characters and normalizes Unicode for user text |
| `observability.py` | One-line structured event logging, request ID, hides technical fields in prod |
| `concurrency.py` | Threadpool for CPU-bound work (LightGBM, SHAP) |

**Layer 1 — LLM Gateway** (`llm/providers/`): `gateway.py` executes per-role fallback chains; `keypool.py` rotates multiple keys and circuit-breaks failing keys; `failures.py` classifies errors (quota, overload, timeout) and computes backoff; `pricing.py` tracks cost and blocks when exceeding `DAILY_BUDGET_USD`; `openai_compat.py` calls providers through OpenAI-compatible APIs; `registry.py` constructs the gateway from `llm_providers.yaml`.

**Layer 2 — Domain / Business**

| Module | Role |
|---|---|
| `intent.py` | Code-based intent classification (`rules_route`, `Route`): runs even without a model; reused by the agent router to override model choices |
| `receipts.py` | Converts receipt images into transaction drafts via the gateway (`vision` role); returns `receipt_unreadable` when unreadable rather than fabricating numbers |
| `credit_plan.py` | `PlanningToolbox`: installment decision, repayment options, Scam Guard; shared by both toolboxes |
| `purchase_plan.py` | Purchase plan returned in `ChatResponse.plan`: a single verdict, dated steps, and alternatives with rationale. If saving takes longer than 26 weeks, steers toward a cheaper model |
| `transfer_read.py` | Extracts bank, account number, recipient name, amount, and note from messages (rule-based, no model needed; model only fills missing fields and never sees the account number) or images (`vision` role), with per-field confidence |
| `vietqr.py` | Parses VietQR strings (EMVCo/NAPAS) decoded in the browser: verifies CRC-16, maps BIN → bank, account number, amount, note; returns an error on invalid CRC, malformed format, or non-VND currency without guessing. Does not include recipient name |
| `spending.py` | Deterministic answers to questions about the user's own money: where money went, how much is left to spend, upcoming bills, savings |
| `piggy_goal.py` | Parses chat requests like `"Tạo quỹ du lịch 5 triệu"` ("Create a 5M travel fund") into a piggy-bank name and target (rule-based, no model call) |
| `policy.py` + `policy.yaml` | Classifies money-moving actions into confirmation tiers A–D; thresholds live in YAML |
| `wallet.py` | Session wallet = persona base data + session overlay |
| `records.py` | Creates, edits, and deletes user-entered transactions (stored in overlay) |
| `sessions.py` | Session creation, token hashing, `CurrentSession` dependency |
| `pin.py` | Demo PIN: scrypt hashing, failed-attempt counter, temporary lockout |
| `personas.py` | Loads `data/personas.json` |
| `scam/` | Scam Guard (Section 8) |
| `ml/` | Credit model (Section 9) |
| `demo/toolbox.py` | `DemoToolbox`: fixed figures, scores, and plans used when `ML_IMPL=stub` and in graph tests. Real mode does not depend on this file |
| `voice_amount.py`, `tts.py` | Parses monetary amounts in spoken utterances; selects the TTS engine |

**Layer 3 — Agent** (`llm/`): see Section 7.

**Layer 4 — Use Case**

| Module | Role |
|---|---|
| `chat.py` | Wraps the graph: prepares the turn, persists history, stores evidence, turns recommendations into pending actions |
| `actions.py` | Money-moving action lifecycle: propose, confirm, cancel, undo |
| `transfer_scan.py` | `POST /api/transfer/scan`: image, message, or `qr_text` (VietQR) → Scam Guard → pending transfer (B, C) or blocked (D). Source message risk is stored in `params.source_risk` so it is still accounted for upon confirmation |
| `voice.py`, `voice_records.py` | Converts spoken input into a transfer draft or transaction draft |
| `keepalive.py` | Pings `/api/health` via public URLs (`RENDER_EXTERNAL_URL`, `KEEPALIVE_URLS`) so Render's free tier does not spin down |

**Layer 5 — HTTP**: `main.py` builds the app; `middleware.py` (rate limiting, request ID, security headers); `routers/` includes `session`, `wallet`, `assistant`, `actions`, `transfer`, `voice`, `meta`.

### 5.3 Conventions

- **Thin routers**: parse request, call a lower layer, return response. No queries or business logic in routers (no router queries the database or calls a provider directly).
- Blocking I/O (database, LightGBM) runs via `run_in_threadpool` so the event loop is never blocked.
- Business errors raise `AluneError(code, status)`; clients render messages based on `code`, not raw text.
- Every LLM call goes through `await get_gateway().chat(role, ChatRequest(...))`.
- Configuration is read via `get_settings()`, not scattered `os.environ` lookups. Intentional exception: `llm/providers/registry.py` discovers `*_API_KEY_n` variables dynamically from names in `llm_providers.yaml`.
- Comments and docstrings explain *why*, rather than repeating what the code does.

## 6. Backend: Core Flows

### 6.1 Single Request

```text
CORS → security headers → request id → rate limit → router → CurrentSession (token → user)
     → use case / business logic → response (errors converted to JSON via errors.py)
```

Middleware added later wraps outermost, so CORS wraps 429 and 500 responses as well.

### 6.2 Chat Turn (`POST /api/chat`)

1. `chat.prepare`: if the previous turn asked a clarifying question, merges the user's reply into that question.
2. `chat.answer_spending`: `spending.py` attempts to answer deterministically in code. If it can, saves the turn and returns immediately, **without calling a model**.
3. `chat.contextualize`: follow-up questions (`"thế còn…"` — "what about…") inherit the topic of the previous turn.
4. The graph runs (Section 7.1), terminating at one of six exits: `answered`, `revised`, `partial`, `clarify`, `template`, `handoff`.
5. `chat.finish`: stores evidence for `GET /api/evidence/{id}`, logs seen scam messages, and converts recommendations into pending actions.
6. `chat.remember_turn`: persists the turn to conversation history.

### 6.3 Money-Moving Actions

```text
propose (assistant or user) → classify tier A–D via policy.yaml → pending (expires after 5 minutes)
   A: executes immediately, undoable within 10 seconds
   B: requires PIN
   C: requires reason, 10-second countdown, confirmation code, PIN
   D: blocked (e.g. high scam risk)
confirm → RE-CLASSIFY tier from stored request and current state → verify PIN → conditional UPDATE
   (each action id can only be consumed once) → write session_event
```

### 6.4 API Map

| Router | Endpoints |
|---|---|
| `meta` | `GET /api/health` (public) |
| `session` | `GET /api/personas` (public), `POST /api/session` (public), `POST /api/session/reset`, `GET`/`POST /api/session/pin` |
| `wallet` | `GET /api/wallet`, `GET`/`POST /api/transactions`, `PUT`/`DELETE /api/transactions/{id}`, `GET /api/evidence/{id}` |
| `assistant` | `POST /api/chat`, `GET /api/credit`, `GET /api/credit/readiness`, `POST /api/plan`, `POST /api/scam/check`, `POST /api/receipt/scan` |
| `actions` | `POST /api/actions`, `POST /api/actions/{id}/confirm`, `/cancel`, `/undo` |
| `voice` | `POST /api/voice/parse`, `POST /api/voice/record`, `GET /api/voice/contacts`, `GET /api/voice/speech` (active engine), `POST /api/voice/speech` (returns WAV file) |

`/docs` and `/openapi.json` are only enabled outside prod.

## 7. AI System: Graph, Agents, Prompts, Gateway

### 7.1 Graph

```text
router ──Send──> credit / plan / scam (parallel, bounded tool loop)
       └──────> compose ──> check (verifier; judge if JUDGE_ONLINE=1)
                               ├─ pass ─────────────> finalize
                               └─ fail ─> revise (up to 2 times, stops if error count does not decrease)
```

| Part | File | Notes |
|---|---|---|
| Router | `llm/agents/router.py` | Cheap model paired with code rules that the model cannot override |
| Subagents | `llm/agents/subagents.py`, `base.py` | Tool loop capped at `MAX_TOOL_ROUNDS`; repeating the same tool with identical arguments warns once then stops |
| Tools | `llm/tools.py` | `Toolbox` interface; `user_id` comes from the session, monetary amounts come from the user's text rather than the model; duplicate calls within a turn execute only once |
| Composer | `llm/agents/composer.py` | Code selects the recommendation, model writes the prose; without a model, code builds the response itself |
| Verifier | `llm/verifier.py` | Deterministically checks R1, R2, and false claims that a money-moving action was already executed |
| Judge | `llm/judge.py` | Rubric `judge-rubric v5`; used in eval and when `JUDGE_ONLINE` is enabled |
| State | `llm/graph/state.py` | `TurnState` for a single turn |
| Assembly | `llm/graph/build.py` | `Orchestrator`; `build_toolbox` picks `DemoToolbox` or `MLToolbox` based on `ML_IMPL` |

`ORCHESTRATION_MODE=single` replaces the graph with a single agent, used as a baseline for eval comparisons. Time limits: `SUBAGENT_TIMEOUT_S` per subagent, `TURN_DEADLINE_S` for the whole turn.

### 7.2 System Prompts

| File in `llm/prompts/` | Used for |
|---|---|
| `router.md` | Intent classification and agent selection |
| `composer.md` | Writing the answer: tone, number and evidence rules |
| `credit_agent.md`, `plan_agent.md`, `scam_agent.md` | The three subagents |
| `single_agent.md` | Single-agent mode |

Conventions:

- The first line is the version tag, e.g. `<!-- composer v3 -->`; `prompt_version()` reads it for logs and eval reports. **Bump the version whenever you change content.**
- `load_prompt()` automatically appends the untrusted-data rule (R6) to the end of every prompt.
- Prompts are guidance, **not a security boundary**. Any critical rule must be re-checked in code (verifier, policy, Scam Guard).
- After changing a prompt, run eval and compare against the previous run (Section 14.2).
- Prompts are authored in Vietnamese; replies follow the request's `language` (`vi` or `en`).

Outside the app itself, the repo contains instructions for AI coding tools: `web/AGENTS.md` (notes on Next.js version specifics) and this document. `CLAUDE.md` and `.claude/` are currently in `.gitignore`, so they only exist on individual machines (D14).

### 7.3 Gateway and Roles

`llm/llm_providers.yaml` declares providers, keys (`GEMINI_API_KEY_1..10`, …), JSON enforcement mode, and per-role fallback chains:

| Role | Current chain |
|---|---|
| `router`, `subagent`, `composer`, `scam` | `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `template` |
| `judge` | `gemini-4-hydrogen` → `gemini-3.1-flash-lite` → `template` |

Override a role via `LLM_ROLE_<ROLE>=...`. The pricing table in the same file is used for cost accounting. Gateway logs never contain prompts, completions, or keys.

## 8. Scam Guard

| Layer | File | Behavior |
|---|---|---|
| 1. Rules | `scam/rules.py`, `scam/rules.yaml` | Regex over diacritic-folded, sanitized text; high risk is final and skips the LLM |
| 2. LLM | `scam/llm.py` | Reads remaining messages; may only escalate the risk level |
| 3. Lightweight model | `scam/classifier.py` | When no LLM responds, may escalate low risk to medium |

Assembled in `scam/guard.py`. Results always include verbatim signal excerpts from the message and evidence. "Community-reported" accounts come from a mock list in `policy.yaml`. Evaluation metrics: [plan_and_report/model_results/SCAM_GUARD.md](plan_and_report/model_results/SCAM_GUARD.md).

## 9. ML: From Notebook to API

```text
notebooks/ (Kaggle) ──train──> artifacts (5-fold LightGBM, calibrator, feature list)
        │                                   │ manually copied into backend/alune/ml/artifacts/<dataset>/
        └──> plan_and_report/model_results/ (reports, metrics, plots)
                                            ▼
     ml/features/core.py ──> ml/scoring/credit.py ──> ml/toolbox.py (MLToolbox) ──> agent tools
                             (artifacts/taiwan + 3 policy conditions ──> tier T0 / T1)
```

- The backend calls ML through the `Toolbox` interface (`llm/tools.py`). `ML_IMPL=stub` uses `DemoToolbox`, `ML_IMPL=real` uses `MLToolbox`; prod requires `real` (R11). `decide` and `plan_purchase` live in `credit_plan.py` and are shared across both modes.
- **The active model is the Taiwan model** (bill repayment behavior). The tier is decided by policy rules: passing all three responsible-lending conditions and having a predicted delinquency probability of at most 22.1%.
- **The Alfa model is not active in the app**: its 16 features only measure transaction cadence, so all three personas produce nearly identical probabilities. `ml/features/portable.py` and `ml/artifacts/alfa/` are kept for re-evaluation once real wallet data is available. Rationale and limitations: [plan_and_report/model_results/ML_IN_APP.md](plan_and_report/model_results/ML_IN_APP.md).
- `ml/datagen/personas.py` and `scripts/build_personas.py` generate `data/personas.json`.
- Every notebook run is logged in `notebooks/KAGGLE_RUNS.md`.
- There is currently **no** automated check verifying that artifacts match the notebook that produced them (D12).

## 10. Data and State

### 10.1 Data Sources

| Data | Location | Written by |
|---|---|---|
| Demo personas (transactions, piggy banks, bills) | `backend/data/personas.json` | Generator script; **read-only** at runtime |
| Per-session changes | `session_events` table (overlay) | `actions.py`, `records.py` |
| Self-created web accounts | Browser `localStorage` | `web/lib/profile.ts` |
| Web settings, notifications, chat history | `localStorage` | `web/lib/settings.ts`, `actions.ts`, `chatSessions.ts` |

### 10.2 Database Tables

| Table | Contents |
|---|---|
| `sessions` | Session (sha256 hash of token), persona, hashed PIN, failed-attempt count, lockout timestamp |
| `session_events` | Session overlay: added transactions, piggy-bank top-ups, confirmed transfers |
| `actions` | Pending actions and their lifecycle state |
| `conversations` | Conversation history for follow-up turns |
| `evidence` | Issued evidence records, retrievable via `GET /api/evidence/{id}` |

Sessions last 2 hours. `POST /api/session/reset` clears the session's overlay, actions, conversations, and evidence while keeping the session and PIN. Schema changes: update `models.py` and add a migration in `migrations/versions/`; the app runs migrations automatically on startup when `DB_AUTO_MIGRATE=true`.

### 10.3 Time

Persona data ends on 30/11/2026, so the backend defaults to `DEMO_TODAY=2026-11-30` and the web reads `NEXT_PUBLIC_DEMO_TODAY` (same value) into `SIM_TODAY`. `/api/health` returns `demo_today`; the web compares both values on every app load and logs a console warning if they diverge.

## 11. Web

### 11.1 Current Structure

| Directory | Contents |
|---|---|
| `app/` | Routes. `app/(app)/` contains screens with the tab bar: `wallet`, `transactions`, `transfer`, `chat`, `credit`, `plan`, `goal`, `subscriptions`, `analytics`, `profile`, `more`, `about`, `piggy`. Outside `(app)`: `app/page.tsx` (login), `app/onboarding/` |
| `components/` | App shell (`AppFrame`, `ContentColumn`, `TabBar`), shared UI (`ui.tsx`, `ConfirmDialog`, `PinPad`, `icons`, …) mixed with screen-specific components (`wallet/`, `chat/`, `profile/`, `TransactionsScreen`) |
| `lib/` | Flat folder of 18 files: API client, storage, formatting, i18n, plus web-side business logic |

| File in `lib/` | Role |
|---|---|
| `api.ts` | HTTP client, attaches token, maps errors; some types come from `types.gen.ts`, the rest are hand-written (D8) |
| `types.gen.ts`, `openapi.json` | Generated from backend, do not edit by hand |
| `data.ts` | Selects data source: demo personas read from server, self-created accounts read from browser |
| `actions.ts` | Local overlay: piggy banks, installments, reminders, notifications, subscriptions (D7) |
| `session.ts`, `profile.ts` | Active persona, self-created accounts (password hashed with PBKDF2 via Web Crypto) |
| `settings.ts`, `i18n.ts`, `serverText.ts` | Settings, `t(vi, en)` helper, translation of server error codes |
| `insights.ts`, `categories.ts`, `format.ts` | Client-side spending insights, categories, currency and date formatting |
| `useResource.ts`, `useVoice.ts` | Data-fetching hook, audio-recording hook |

**Responsive layout by viewport size** (Tailwind breakpoints):

| Size | Frame | Navigation | Dialogs (sheets) |
|---|---|---|---|
| Mobile (< 768px) | Full screen, max width 430px | 5-tab `TabBar` at the bottom; secondary pages accessed from the Overview screen | Slide up from bottom |
| Tablet (`md`, ≥ 768px) | Full screen; content inside `ContentColumn` max width 720px | `TabBar` becomes a left icon rail | Centered modal |
| Desktop (`lg`, ≥ 1024px) | Content column 780px, except `/wallet` at 1,040px in 2 columns | Labeled sidebar, plus a `"Thêm"` ("More") group linking to secondary pages | Same as tablet |

Login and onboarding live outside `(app)` and render as a centered card from tablet up. Every screen in navigation is declared once in `lib/routes.ts` (tabs, sidebar `"Thêm"` group, `/more` page); adding a new page only requires editing this file.

### 11.2 Rules Currently Upheld

- Only `lib/` calls the backend; `app/` and `components/` never call `fetch`.
- Only `lib/` reads or writes `localStorage` / `sessionStorage`.
- `lib/` never imports from `components/` or `app/`.
- No `any`, `@ts-ignore`, or `console.log`; ESLint and `tsc` are clean.
- No API keys in the web app; web only knows `NEXT_PUBLIC_API_URL`.

### 11.3 Structure (target)

```text
web/
  app/                     routes only: compose features, a few dozen lines per page
  features/<name>/         chat, wallet, transfer, goal, plan, credit, subscriptions, profile, ...
    components/            feature-specific UI
    hooks/                 state and data fetching
    logic.ts               pure functions, no React dependency, unit-testable
    copy.ts                Vietnamese and English copy
  components/ui/           shared buttons, cards, dialogs, PIN pad
  lib/                     api, storage, format, i18n: no business logic

Dependency direction: app -> features -> components/ui -> lib
Features do not import other features; shared code moves down to components/ui or lib.
```

Conventions for new code: a UI file should not exceed ~300 lines; calculation logic does not live inside `.tsx` files; new copy goes into the feature's `copy.ts` instead of inline `t("…", "…")` calls.

How to split an existing page, one small PR per step, running `npm run lint && npm run typecheck && npm run build` and smoke-testing the screen after each step:

1. Extract pure functions to `logic.ts`.
2. Extract copy to `copy.ts`.
3. Consolidate state and data fetching into hooks.
4. Break the UI into components.

Suggested split order (largest first): `components/profile/SettingsAccordion.tsx` (~1,700 lines), `app/(app)/chat/page.tsx` (~1,500 lines, 18 `useState`), `plan` (~1,030), `goal` (~1,020, 23 `useState`).

Design system, UI confirmation tiers A–D, and tone of voice: [web/DESIGN.md](web/DESIGN.md).

## 12. Security

| Concern | Mitigation | Where |
|---|---|---|
| Impersonating another user | Random token, only sha256 stored, user derived from token | `sessions.py` |
| Unauthenticated route access | Test scanning the entire OpenAPI spec | `test_route_guards.py` |
| Prompt injection via messages | Untrusted-data wrapping, prompt footer rule, verifier, code-enforced router | `llm/untrusted.py`, `verifier.py` |
| Invisible characters / fullwidth text bypassing regex | Sanitization and normalization before checking | `sanitize.py` |
| Unintended money transfer | Tiers A–D, re-classification on confirm, PIN, single-use action ID, 5-minute expiry | `actions.py`, `pin.py` |
| PIN brute-forcing | scrypt hashing, 5-minute lockout after 5 wrong attempts (a 6-digit PIN has only 1M combinations; rate-limiting attempts is the primary defense) | `pin.py`, `policy.yaml` |
| Technical info disclosure | `/docs` disabled in prod; debug fields hidden unless `X-Admin-Key` is sent; logs exclude prompts, keys, and account numbers | `main.py`, `observability.py` |
| API scraping draining LLM budget | Per-IP rate limit, concurrent chat cap, daily budget cap | `middleware.py`, `config.py`, `pricing.py` |
| Browser headers | `SecurityHeadersMiddleware` | `middleware.py` |
| Vulnerable dependencies | `pip-audit` and `npm audit` in CI | `.github/workflows/security.yml` |
| Container privilege escalation | Non-root user, no pip in final image | `Dockerfile` |

Known limitations: self-created accounts and their passwords exist only in the browser and are for demo purposes only; the PIN is not real identity verification (no eKYC).

## 13. Operations: Configuration, Logging, Load Limits

**Configuration**: every environment variable is listed in `backend/.env.example` and read via `alune/config.py`. Main groups: environment (`APP_ENV`, `ADMIN_KEY`, `LOG_FORMAT`), database (`DATABASE_URL`, `DB_AUTO_MIGRATE`), CORS (`ALLOWED_ORIGINS`), ML (`ML_IMPL`), LLM (`LLM_DISABLED`, `DAILY_BUDGET_USD`, `LLM_TIMEOUT_S`, `LLM_RETRIES`, `*_API_KEY_n`), graph (`ORCHESTRATION_MODE`, `SUBAGENT_TIMEOUT_S`, `TURN_DEADLINE_S`, `MAX_TOOL_ROUNDS`, `JUDGE_ONLINE`), load (`MAX_CONCURRENT_CHATS`, `RATE_LIMIT_*`), demo (`DEMO_TODAY`), voice (`TTS_ENGINE`).

**Logging**: one line per event, JSON in prod, with request ID. The error code shown to the user (`#a1b2c3d4`) links to every log line for that request. LangSmith is enabled via `LANGSMITH_TRACING`.

**Load limits**: rate limits, LLM budget, and caches all live **in memory within a single process**. Running multiple workers or multiple instances gives each process its own counters, multiplying the effective total limit. Therefore `WORKERS=1` is the default. Horizontal scaling requires moving these counters to Redis or the database. Details: [Docs/SCALING.md](Docs/SCALING.md).

**Health**: `GET /api/health` returns version, `ml_impl`, and `demo_today`; used by Docker `HEALTHCHECK` and CI. `keepalive.py` is only needed for Render's free tier.

## 14. Quality: Tests, Eval, CI

### 14.1 Tests

- 30 files in `backend/tests/`. Defaults to temporary SQLite; setting `TEST_DATABASE_URL` runs against Postgres (as CI does).
- Tests must never make real network calls; LLMs are replaced with fakes.
- Global invariant tests: `test_route_guards.py` (R5), `test_agent_guards.py` (tool loops, R6), `test_hardening.py`, `test_security.py`.
- Web: `npm test` (Vitest) for pure functions in `lib/` and `features/*/logic.ts`, run in CI alongside lint, typecheck, and build. No automated UI tests (Playwright) yet.

### 14.2 Agent Eval

`backend/eval/`: `cases.yaml` (47 cases) runs against live `/api/chat` or in-process (`run_inprocess.py`), scored deterministically (recommendation type, grounding, tool path, fallback, latency) and by an LLM judge. Supports comparing two runs, measuring judge-human agreement (Cohen's kappa), and McNemar's test. Judge rules: [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md). The `scam_*` scripts benchmark Scam Guard separately. Reports are written to `eval/reports/`.

### 14.3 CI (`.github/workflows/`)

| Workflow | Trigger | Checks |
|---|---|---|
| `ci.yml`: backend | Every PR and push to `main` | `ruff check`, `ruff format --check`, `pytest` on Postgres 16, `openapi.json` matches code |
| `ci.yml`: web | Same as above | `npm ci`, lint, typecheck, `types.gen.ts` matches `openapi.json`, build |
| `ci.yml`: docker | Same as above | Build image, run with Postgres and `LLM_DISABLED=1`, wait for `/api/health`, verify non-root user, smoke test |
| `security.yml` | PRs touching dependency lockfiles, or manual | `pip-audit`, `npm audit` |
| `smoke-test.yml` | Manual | Demo flow against a deployed URL |

Git hooks (`git config core.hooksPath .githooks`): block direct pushes to `main`, validate branch names `<type>/<member>/<feature>` and commit messages. Full conventions: [plan_and_report/rule.md](plan_and_report/rule.md).

**Not yet in place**: automated checks for layer dependency direction (Sections 5.1 and 11.3) and coverage measurement. Until added, reviewers verify these manually.

## 15. Where to Put New Things

| To add | Where to do it |
|---|---|
| Endpoint | Model in `schemas.py` → function in Business or Use Case layer → route in `routers/`. Any new `/api` route must require a session, or be added to `PUBLIC` in `test_route_guards.py` with a rationale. Then sync the API contract (below) |
| Code-answerable spending question | `spending.py`, plus a case in `eval/cases.yaml` |
| Agent tool | `Toolbox` and tool declaration in `llm/tools.py`; implementation in `ml/`, `scam/`, or `demo/` |
| New agent | New prompt in `llm/prompts/` (with version header), register in `llm/graph/build.py` |
| Change model or provider | `llm/llm_providers.yaml` (role chains and pricing table) |
| Scam rule | `scam/rules.yaml`, plus test samples in `eval/scam_sets.json` |
| Action confirmation threshold | `policy.yaml` |
| Table or column | `models.py` and a new migration |
| Environment variable | `config.py` and `.env.example` |
| Package data file | Declare in `pyproject.toml` |
| Screen | Route in `web/app/(app)/`, internals following Section 11.3 |
| New ML model | Notebook in `notebooks/`, results in `plan_and_report/model_results/`, artifacts in `ml/artifacts/` |

Sync the API contract after editing `schemas.py` or adding an endpoint (commit both generated files; CI fails if out of sync):

```bash
cd backend && python scripts/export_openapi.py
cd ../web && npm run gen:types
```

## 16. Technical Debt Register

Severity: **High** affects users or safety; **Medium** causes maintenance bugs; **Low** hurts readability.

| ID | Issue | Severity | Resolution |
|---|---|---|---|
| D1 | `scam/guard.py`, `ml/toolbox.py`, `demo/toolbox.py` imported `ToolOutput` from `llm/tools.py` (Layer 2 → 3) | Medium | **Resolved 02/12**: `domain/tool_output.py` |
| D2 | `domain/money.py` and `spending.py` imported `normalise`, `fold_vi` from `llm/text.py` (Layers 0 and 2 → 3) | Medium | **Resolved 02/12**: `domain/text.py` |
| D3 | `spending.py` imported `rules_route` from `llm/agents/router.py` (2 → 3) | Medium | **Resolved 02/12**: `intent.py` (Business layer) |
| D4 | `spending.py` imported `CATEGORY_VI` from `voice_records.py` (2 → 4) | Low | **Resolved 02/12**: `domain/categories.py` |
| D5 | Receipt scanning called Gemini directly from the router: bypassed gateway (no budget tracking, no key rotation, errors swallowed unlogged) and returned **hardcoded mock figures** when unreadable | High | **Resolved 02/12**: `receipts.py`, `vision` role; `receipt_unreadable` (422) error |
| D6 | `main.py` (rate limit), `keepalive.py`, `routers/assistant.py` read `os.environ` directly; `KEEPALIVE_ENABLED` missing from `.env.example` | Medium | **Resolved 02/12**: rate limit, keepalive, `PORT` in `config.py` and `.env.example` |
| D7 | Web has two sources of truth: server overlay (`session_events`) and `localStorage` overlay (`lib/actions.ts`, ~970 lines); piggy banks, installments, and subscriptions exist only in the browser so chat cannot see them | High | Gradually migrate to server APIs; keep only UI settings on web |
| D8 | `lib/api.ts` had 22 hand-written interfaces duplicating `types.gen.ts`; backend schema changes went undetected by TypeScript | Medium | **Resolved 02/12**: aliases of `types.gen.ts`; response models mark fields with defaults as required (`schemas.Model`) |
| D9 | Web had no automated tests | Medium | **Partial 02/12**: Vitest for pure functions (`web/tests/`), running in CI; still missing Playwright flow tests |
| D10 | Hand-written persona list in `web/lib/data.ts` duplicates `GET /api/personas`; `SIM_TODAY` duplicates `DEMO_TODAY` | Low | **Partial 02/12**: demo date from env + validated against `/api/health`; persona list remains on web because `usePersona()` is synchronous |
| D11 | Oversized web pages mixing logic and UI, ~600 inline `t(vi, en)` calls | Medium | **Started 02/12**: `features/credit/logic.ts` (step 1 for the Credit page); other pages not yet split |
| D12 | ML artifacts copied manually with no check that they match the notebook | Low | Record artifact hashes and notebook commits in `KAGGLE_RUNS.md`, add hash-verification test |
| D13 | Deployment config (Render, web Docker, Compose) not yet merged into `main` | High | **Resolved 02/12**: `render.yaml`, `docker-compose.prod.yml`, `Caddyfile`, `web/Dockerfile`, `DEPLOY.md` merged into `main` |
| D14 | AI coding tool instructions (`CLAUDE.md`, `.claude/`) are gitignored; each member has their own copy | Low | Standardize and commit one copy, or rely on this document |
| D15 | Overly complex functions: `gateway.chat` (86 statements), `composer.template_blocks`, `verifier.verify`, `policy.classify`, `scam/rules.fold` | Low | **Resolved 02/12**: split `gateway.chat`, `policy.classify`, `rules.fold`, `composer.template_blocks` (one function per block type), `verifier.verify` (`_block_problems`, `_number_problems`, `_recommendation_problems`) |
| D16 | Docs out of sync with code: `ml/service.py` referenced non-existent `service_stub.py`; `main.py` linked `docs/SCALING.md` while the file is in `Docs/`; rules in `composer.md` numbered out of order | Low | **Partial 02/12**: `ml/service.py` removed, `Docs/SCALING.md` path fixed; rule numbering in `composer.md` still pending |
| D17 | Rate limits, LLM budget, and caches live in process memory | Low (for demo) | Only needs addressing when running multiple workers |
| D18 | `README.md` still reports status as "baseline" | Medium | Rewrite before submission |
| D19 | Navigation list declared in multiple places: `TABS` and `MORE_LINKS` in `TabBar.tsx`, `/more` page, `also` array controlling active tab highlight | Low | **Resolved 02/12**: `web/lib/routes.ts` |
| D20 | `MLService` (`ml/service.py`) was unused while `ml/__init__.py` claimed the backend only called ML through it; `MLToolbox` inherited from `DemoToolbox` so real mode depended on demo code | Medium | **Resolved 02/12**: removed `ml/service.py`; shared logic moved to `credit_plan.py` |
| D21 | `active_week_ratio` in `portable.py` counts `(year, week)` pairs while the notebook counts week numbers; diverges on 84/2,000 random wallets. Current test only checks 6/16 features on uniform data | Low (unused by app) | Count by week numbers; add test comparing directly against the notebook function |

## 17. Related Documentation and Glossary

| Document | Contents |
|---|---|
| [README.md](README.md) | Local setup and running instructions |
| [plan_and_report/flows.md](plan_and_report/flows.md) | Flow diagrams and test scenarios |
| [plan_and_report/decisions_2811.md](plan_and_report/decisions_2811.md) | Technical decisions and scope |
| [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md) | LLM judge rules and thresholds |
| [plan_and_report/backlog.md](plan_and_report/backlog.md) | Deferred and out-of-scope items with rationale |
| [plan_and_report/rule.md](plan_and_report/rule.md) | Git and team workflow conventions |
| [plan_and_report/model_results/](plan_and_report/model_results/ML_IN_APP.md) | Model results and how they are used in the app |
| [backend/data/PERSONAS.md](backend/data/PERSONAS.md) | The three demo personas |
| [web/DESIGN.md](web/DESIGN.md) | UI design system |
| [web/AGENTS.md](web/AGENTS.md) | Notes for AI tools editing the web app |

| Term | Meaning |
|---|---|
| Persona | A simulated student with transaction history (An, Bình, Chi) |
| Session | One selection of a persona; has its own token, lives for 2 hours |
| Overlay | Changes made within a session, layered on top of base data without mutating it |
| Evidence | A fact computed by code, with an ID, cited by an answer |
| Tier A–D | Confirmation tier for a money-moving action, from immediate execution with undo (A) to blocked (D) |
| Template | A response built deterministically by code when no LLM is available |
| Exit | How a chat turn ends: `answered`, `revised`, `partial`, `clarify`, `template`, `handoff` |
| Grounding | Proportion of numbers in an answer that match cited evidence |
