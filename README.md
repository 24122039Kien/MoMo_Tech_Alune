# Alune

AI financial assistant for students: willing to say "yes", "not yet", or "don't", and always proves why. Entry for **MoMo Tech Contest 2026**.

> Status: **baseline** (monorepo scaffold). The full submission README required by competition rules will be written in task KI-12, covering: pre-existing assets, OSS libraries, AI tools used, and data sources.

## Structure

```
├── plan_and_report/   # plan, implementation plan, team Q&A, git conventions
├── backend/           # FastAPI (Python 3.12): API, LLM, Scam Guard, ML (alune/ml)
├── web/               # Next.js 16 + TypeScript + Tailwind
├── notebooks/         # EDA, ML experiments (not deployed)
├── submission/        # slide sources, guide, video script
└── Docs/              # HLBVN reference documents (read-only)
```

See [plan_and_report/implementation_plan.md](plan_and_report/implementation_plan.md) for details.

**Read before coding:**
- [plan_and_report/flows.md](plan_and_report/flows.md): flow diagrams (simple → detailed) and test scenarios
- [plan_and_report/decisions_2811.md](plan_and_report/decisions_2811.md): decisions, scope, and schedule through 03/12
- [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md): LLM judge rules and thresholds
- [web/DESIGN.md](web/DESIGN.md): UI design system

## Running Locally

**Backend** (requires Python 3.12):

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -c requirements-lock.txt -e ".[dev]"
cp .env.example .env
uvicorn alune.main:app --reload       # http://localhost:8000/api/health
pytest -q && ruff check . && ruff format --check .
```

**Web** (requires Node.js 24 LTS):

```bash
cd web
npm ci
cp .env.example .env.local
npm run dev                           # http://localhost:3000
```

## LLM Gateway, Eval, and Smoke Tests (Backend)

- **Gateway** (`backend/alune/llm/providers/`): every agent calls the LLM via `await get_gateway().chat(role, ChatRequest(...))`. Providers and per-role fallback chains live in `backend/alune/llm/llm_providers.yaml`, and keys live in `.env` (`*_API_KEY_1`, `*_API_KEY_2`…). Every chain ends with `template`: when all providers fail, the daily budget (`DAILY_BUDGET_USD`) is exhausted, or `LLM_DISABLED=1`, the result has `is_template = True` and code constructs the response directly.
- **Eval** (`backend/eval/`): `python -m eval.run_eval --url http://localhost:8000 --label <config>` runs `cases.yaml` against the real `/api/chat` endpoint, scores with code + LLM judge, and writes `eval/reports/<label>.md`. `--compare` outputs a comparison table across runs; `--review-sample 30` and `--agreement` measure judge-human agreement.
- **Harness gate** (`backend/eval/harness_gate.py`): runs the full case suite through the real graph without an LLM, scored by code, in CI on every PR. Any sensor that has passed cannot regress (ratchet). See [HARNESS.md](HARNESS.md).
- **External checks** (also run in CI, jobs `promptfoo` and `data-quality`; run manually as follows): `cd backend/promptfoo && npx promptfoo@latest eval -c promptfooconfig.yaml --no-cache` (8 safety tests over HTTP, requires API on :8000) and `python data_checks/validate_personas.py` (Great Expectations on demo data; install `data_checks/requirements.txt` first).
- **Smoke test**: `python scripts/smoke_test.py --url https://<backend>` runs the demo flow against a deployed instance. A manual "Smoke test (deployed API)" workflow is available on GitHub.
- **Docker**: `docker build -t alune-api backend` then `docker run --env-file backend/.env -p 8000:8000 alune-api`.

## API Contract Sync (Backend → Web)

After editing `backend/alune/schemas.py` or adding an endpoint:

```bash
cd backend && python scripts/export_openapi.py   # writes web/lib/openapi.json
cd ../web && npm run gen:types                   # writes web/lib/types.gen.ts
```

CI will fail if these two files are out of sync with the code.

## Contributing

Per [plan_and_report/branch_git.md](plan_and_report/branch_git.md) and [plan_and_report/rule.md](plan_and_report/rule.md):
- Name branches `<type>/<member>/<feature>`.
- Format commits as `type(scope): description`.
- Open PRs into `main`, with reviewers assigned per the rotation schedule in rule.md section 4.
- **No squash** when merging.

After cloning, install the git hooks once to validate branch names and commit messages:

```bash
git config core.hooksPath .githooks
```
