# Alune

An evidence-first AI finance assistant for students. It answers "yes", "not yet" or "don't", and shows the data behind the answer.

**Live demo:** https://alune-web-gdv0.onrender.com (simulated wallet, no real money or personal data). It runs on a free plan that sleeps when idle, so the first load can take about a minute.

Built by a team of three in 2026, starting as a hackathon entry. The UI and most internal documents are in Vietnamese.

## What it does

- **Chat assistant** over the user's own spending: a LangGraph pipeline with a router, parallel sub-agents, an evidence verifier and a revise loop.
- **Scam Guard** for suspicious messages: regex rules, then an LLM that may only raise the risk, then a small classifier when no LLM answers.
- **Credit readiness**: a LightGBM model plus explicit responsible-lending rules.
- **Spending categories** from free-text notes, **month-end forecast** and unusual-spend detection.
- **Voice**: Vietnamese text-to-speech with VieNeu (needs about 700 MB of RAM; the free demo uses the browser's voice).

## Design rules

1. **Numbers come from code, not from the model.** A deterministic verifier rejects any answer whose numbers do not match the cited evidence.
2. **The assistant never moves money.** It proposes; the user confirms; the server re-classifies the risk level at confirmation time.
3. **Every step works without an LLM.** Provider chains end in a code-built template.
4. **User text is data, not instructions** (prompt-injection boundary).

Details: [ARCHITECTURE.md](ARCHITECTURE.md) (Vietnamese).

## Architecture

```
Next.js 16 (web/)  --HTTPS-->  FastAPI (backend/)  -->  PostgreSQL / SQLite
                                  |-- LangGraph agents --> LLM gateway (fallback, key rotation, budget cap)
                                  |-- Scam Guard (rules -> LLM -> scikit-learn)
                                  |-- ML (LightGBM, TF-IDF + logistic regression)
```

## Measured results

| Component | Result | Read with care |
|---|---|---|
| Spending-category model | 89.0% accuracy (95% CI 85.3–92.3) vs 46.0% for keyword rules, 300 notes | Notes are synthetic, from a generator separate from the training data |
| Scam Guard, rules + LLM, high alert | precision 0.77, recall 0.84, false positives 5.0% on 504 SMS | The test set had been seen in earlier measurements; label 1 also includes spam |
| Month-end forecast | 8.3% MAPE in a backtest | A plain median of past months reaches 5.1% on this simulated data |
| Category inference latency | p50 0.51 ms, p99 0.99 ms | In process, without HTTP |

The credit model was trained on Taiwanese credit-card data (2005): its output is a ranking signal, not a real default probability for Vietnamese students. Full reports: [docs/model_results/](docs/model_results/).

## MLOps

For the category model ([backend/mlops/](backend/mlops/README.md)): MLflow tracking and registry, a quality gate in CI with a paired bootstrap interval, leak-free grouped cross-validation (the naive split reported 0.98, the grouped one 0.72 macro-F1), latency percentiles, an opt-in prediction log that never stores the user's text, PSI drift checks and model warm-up at startup.

## Quality

GitHub Actions runs linting, tests, the API contract check, a model quality gate, an agent harness gate, promptfoo safety tests, data checks and a Docker boot test.

## Run locally

Both services at once, from the repository root (after installing the dependencies below):

```bash
python dev.py
```

Backend (Python 3.12):

```bash
cd backend
python -m venv .venv          # then activate it
pip install -c requirements-lock.txt -e ".[dev]"
cp .env.example .env          # set LLM_DISABLED=1 to run without any API key
uvicorn alune.main:app --reload
pytest -q && ruff check .
```

Web (Node.js 24):

```bash
cd web
npm ci
cp .env.example .env.local
npm run dev                   # http://localhost:3000
```

Deployment: [DEPLOY.md](DEPLOY.md).

## Repository layout

| Path | Content |
|---|---|
| `backend/` | API, agents, Scam Guard, ML, evaluation, MLOps, tests |
| `web/` | Next.js + TypeScript + Tailwind |
| `notebooks/` | Model training experiments |
| `docs/` | Flows, judge rules, model reports |

## Team

| Member | Main area |
|---|---|
| Tran Trong Tu | ML, evaluation, MLOps |
| Kien | Backend, deployment |
| Tai | Web frontend |

AI coding assistants were used during development.
