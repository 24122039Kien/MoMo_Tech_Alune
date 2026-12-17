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

```mermaid
flowchart TB
    web["Web app<br/>Next.js 16"]
    web -->|"HTTPS + session token"| api
    subgraph backend ["Backend: FastAPI"]
        api["API routes"]
        api --> agents["Chat agents<br/>LangGraph"]
        api --> scam["Scam Guard"]
        api --> ml["ML models<br/>credit, categories"]
        agents --> gateway["LLM gateway<br/>fallback, budget cap"]
        scam --> gateway
    end
    api --> db[("PostgreSQL<br/>SQLite in dev")]
    gateway --> llm["LLM provider"]
    gateway -.->|"no model answers"| template["Code-built fallback"]
    classDef fallback stroke-dasharray:5 5
    class template fallback
```

### One chat turn

```mermaid
flowchart TB
    q(["User message"]) --> router["Router<br/>code rules + LLM"]
    router -->|"agents needed"| agents["Sub-agents in parallel<br/>credit, plan, scam"]
    router -->|"none needed"| decide
    agents --> decide["Code picks the recommendation"]
    decide --> compose["Composer writes the answer"]
    compose -->|"LLM draft"| check{"Evidence verifier"}
    compose -.->|"code template"| done
    check -->|"problems"| revise["Revise<br/>at most 2 times"]
    revise --> check
    check -->|"passes"| done(["Answer"])
    check -.->|"gives up: keep verified<br/>parts, else template"| done
    revise -.->|"no draft"| done
```

### Scam Guard

```mermaid
flowchart TB
    msg(["Pasted message"]) --> rules["1. Regex rules"]
    rules -->|"high risk: final"| out(["Risk level + quoted signals"])
    rules -->|"otherwise"| llm{"2. LLM answers?"}
    llm -->|"yes: may only raise the risk"| out
    llm -.->|"no"| small["3. Small classifier<br/>may raise low to medium"]
    small -.-> out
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

The category model ([backend/mlops/](backend/mlops/README.md)):

```mermaid
flowchart TB
    notes[("Training notes")]
    notes -->|"experiments, by hand"| track["Grouped cross-validation<br/>MLflow tracking + registry"]
    notes -->|"training script"| file["Committed model file"]
    file --> gate{"CI gate: retrain and<br/>compare on 300 eval notes"}
    file --> app["App: load and warm up"]
    app -.->|"opt-in"| log["Prediction log<br/>no user text"]
    log -.-> drift["PSI drift check<br/>run by hand"]
```

The app does not load from the MLflow registry yet; it loads the committed model file. Cross-validation is grouped to avoid leakage: the naive split reported 0.98 macro-F1, the grouped one 0.72.

Separately, the Alfa credit experiments rebuild their feature step in [PySpark](notebooks/alfa_credit/SPARK.md) (local mode), checked against the numpy version. They are not used by the app.

## Quality and delivery

```mermaid
flowchart TB
    pr(["Pull request"]) --> jobs["GitHub Actions, 5 parallel jobs<br/><br/>Backend: lint, tests on Postgres, model gate, API contract<br/>Web: lint, types, tests, build<br/>Docker: boot and health check<br/>Data checks<br/>promptfoo safety tests"]
    jobs --> main["Merge to main"]
    main --> render["Render auto-deploys<br/>API and web"]
```

The backend tests include an agent harness gate: every eval case runs through the real graph without a model.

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
