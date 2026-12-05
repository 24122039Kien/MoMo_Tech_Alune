# Load-Bearing Architecture & Scaling Roadmap — Alune Backend

> This document explains **why** each solution was chosen, its **practical impact**, and the **scaling path** once the product moves beyond the competition phase.

---

## 1. Big Picture

```
                         ┌─────────────────────────────────────────┐
                         │  Render Free / Starter / Standard / Pro │
                         │                                         │
  User / Judge ───────▶  │  [Cloudflare CDN + WAF]  (outer layer)  │
                         │        │                                │
                         │        ▼                                │
                         │  ┌─────────────────────────────────┐    │
                         │  │        FastAPI Process(es)      │    │
                         │  │                                 │    │
                         │  │  RequestIDMiddleware            │    │
                         │  │  RateLimitMiddleware  ──────────┼──▶ 429 on spam
                         │  │  CORSMiddleware                 │    │
                         │  │        │                        │    │
                         │  │        ▼                        │    │
                         │  │  Router / Endpoint              │    │
                         │  │        │                        │    │
                         │  │  ┌─────┴──────┐                 │    │
                         │  │  │            │                 │    │
                         │  │  ▼            ▼                 │    │
                         │  │ [TTL Cache] [LLM Semaphore]     │    │
                         │  │  Hit: 50ms   Slot free:         │    │
                         │  │  ▼           ▼                  │    │
                         │  │ Response  [LLM Gateway]         │    │
                         │  │           (circuit breaker,     │    │
                         │  │            key rotation,        │    │
                         │  │            fallback → template) │    │
                         │  │                                 │    │
                         │  │  [CPU Threadpool]               │    │
                         │  │  LightGBM / TreeSHAP            │    │
                         │  │  (non-blocking event loop)      │    │
                         │  └─────────────────────────────────┘    │
                         │                                         │
                         │  [Keepalive Task] ─── self-ping /health │
                         │  (Render Free only)                     │
                         └─────────────────────────────────────────┘
                                   │
                                   ▼
                         [PostgreSQL / SQLite]
```

---

## 2. Why Was Each Component Chosen?

### 2.1. FastAPI + Uvicorn (not Flask, not Django)

| Criterion | Flask | Django | **FastAPI** |
|---|---|---|---|
| Native async | ❌ | Partial | ✅ Full |
| Pydantic → automatic OpenAPI | ❌ | ❌ | ✅ (generates `types.gen.ts` for FE) |
| Same language as LightGBM/SHAP | ✅ | ✅ | ✅ |
| I/O-bound performance | Low | Medium | **High** |

**Core reason:** Alune's real bottleneck is **waiting for LLM API responses** (2–8 seconds/request), not raw computation. FastAPI + asyncio handles dozens of requests waiting on the LLM concurrently with just 1 worker — something Flask cannot do.

### 2.2. Single Worker on Render Free (no multi-process Gunicorn)

Render Free only provides **512MB of shared RAM**. Each Python worker needs ~100–200MB:
- 2 workers × 150MB model RAM = 300MB → fine on Render Starter (512MB)
- On the Free tier, however, 1 worker is the safest option, paired with an LLM Semaphore to queue requests instead of spawning multiple processes.

When upgrading to Render Starter/Standard: simply change the `WORKERS=2` environment variable — **no code changes required**.

### 2.3. LLM Semaphore (alune/concurrency.py)

**Problem:** If 10 judges click Chat at the same time → 10 concurrent requests hit the LLM API → easy to trigger provider rate limits or exhaust `DAILY_BUDGET_USD`.

**Solution:** `asyncio.Semaphore(N)` limits concurrent LLM requests to N at a time. The (N+1)th request is queued (not immediately rejected) for up to 30 seconds before returning a "busy" error.

**Practical impact:**
- Render Free (slot=1): Only 1 LLM call at a time, so the server **never OOMs** or hits provider rate limits.
- Render Starter (slot=3): 3 concurrent chats comfortably, with most judges waiting < 2 seconds.
- Budget protection: Capping concurrency directly caps the API spend rate.

```python
# Usage in router (when adding /api/chat):
from alune.concurrency import with_llm_slot, demo_cache

async def chat_endpoint(req: ChatRequest) -> ChatResponse:
    # 1. Check cache first (avoid consuming a slot)
    cache_key = f"{session.persona_id}:{req.message}"
    if cached := demo_cache().get(cache_key):
        return cached

    # 2. Acquire an LLM slot, queuing if busy
    result = await with_llm_slot(
        _run_llm_pipeline(session, req),
        limit=get_settings().llm_concurrency,
    )
    demo_cache().set(cache_key, result)
    return result
```

### 2.4. CPU Threadpool (run_in_thread)

**Problem:** Python asyncio is single-threaded. Calling `model.predict()` (LightGBM) directly inside an async function **blocks the event loop**, freezing the entire server for 50–200ms on every scoring call.

**Solution:** `asyncio.to_thread` / `loop.run_in_executor` offloads heavy computation to a dedicated ThreadPoolExecutor, allowing the event loop to keep serving other requests.

```python
# router/credit.py (when adding the scoring endpoint):
from alune.concurrency import run_in_thread

@router.get("/api/credit")
async def get_credit(session: Session = Depends(get_session)) -> CreditResult:
    # Do NOT write: return ml_service.score(session.user_id)  ← blocks the event loop!
    return await run_in_thread(ml_service.score, session.user_id)
```

### 2.5. TTL In-Memory Cache

**Problem:** 90% of judges will test the 3 built-in personas using the same suggested prompts. Calling the LLM every time wastes both money and time.

**Solution:** TTLCache caches results for 10 minutes. A cache hit returns in **50ms** and costs zero LLM API spend.

**Why not use Redis right away?**
- Redis requires an external service (paid on Render).
- Render Free does not include a Redis add-on.
- TTLCache with `max_size=100` uses only ~2MB of RAM — completely safe.

**Path to swapping in Redis:** The `get/set/delete/clear` interface is identical. When scaling to Render Standard + multiple instances, simply replace `TTLCache` with a `RedisCache` class implementing the same interface.

### 2.6. Keepalive (alune/keepalive.py)

**Problem:** Render Free automatically sleeps an instance after **15 minutes of inactivity**. When a judge visits, a **50–90 second** cold start creates a poor impression or makes the app look "down."

**Solution:** A background task inside the FastAPI process self-pings `/api/health` every 10 minutes. Cost: a few KB per request, ~6 requests/hour.

**Practical limitation:** Render Free may still spin down an instance if there is no genuine external traffic for 30+ minutes (depending on Render's policy). It is recommended to pair this with **UptimeRobot** (free, external ping every 5 minutes).

**Render Starter+:** Enable Render's "Always On" feature and disable keepalive (`KEEPALIVE_ENABLED=0`).

### 2.7. Rate Limit Middleware (sliding window per IP)

**Problem:** Bots or users repeatedly hitting F5 can drain `DAILY_BUDGET_USD` in minutes.

**Solution:** Sliding window: counts requests per IP over the past 60 seconds.
- `/api/chat`: 10 requests/minute (plenty for normal judging/testing)
- All endpoints: 60 requests/minute

**Render Free (in-process):** An in-memory dict, no Redis needed. Stale IP entries are automatically pruned to prevent memory leaks.

**Scale-out (multiple pods):** Swap `_IPStore` for a Redis store — the `count/record` interface stays the same, requiring no middleware changes.

---

## 3. Configuration by Render Tier — Env Changes Only, No Code Changes

| Tier | Price/month | RAM | vCPU | `WORKERS` | `LLM_CONCURRENCY` | `RATE_LIMIT_CHAT` | Keepalive |
|---|---|---|---|---|---|---|---|
| **Free** | \$0 | 512MB shared | 0.1 shared | 1 | 1 | 20 | Enabled (`=1`) |
| **Starter** | \$7 | 512MB | 0.5 | 1 | 3 | 20 | Disabled (`=0`) + UptimeRobot |
| **Standard** | \$25 | 2GB | 1 | 2 | 5 | 40 | Disabled |
| **Pro** | \$85 | 4GB | 2 | 4 | 8 | 30 | Disabled |
| **Scale-out** | Per pod | - | - | 1/pod | 5/pod | Redis global | Disabled |

> **Recommendation for MoMo Tech Contest 2026:** Render **Starter ($7)** + UptimeRobot (free). Easily handles 10–20 concurrent judges with no cold starts at the lowest cost.

---

## 4. Post-Competition Scaling Roadmap

### Phase 1: Production MVP (1–3 months post-competition)
- Transition from synthetic data → real user transaction data (opt-in).
- Add real authentication (OAuth2 / MoMo OAuth if partnered).
- Replace TTLCache with **Redis cache** once user count exceeds 1,000.
- Add a **Postgres Read Replica** for heavy queries (transaction history).

### Phase 2: Partner Integration (3–6 months)
- **API Gateway (Kong / AWS API Gateway):** Centralized auth, rate limiting, and versioning across multiple clients (web, mobile, B2B partners).
- **Webhook / Event Bus (Kafka or AWS EventBridge):** Ingest real-time transaction events from partner wallets → trigger automatic re-scoring instead of re-scoring only when the user opens the app.
- **ML Pipeline (MLflow / Metaflow):** Automated model retraining as new ground-truth labels arrive, with Champion–Challenger evaluation and continuous delivery.

### Phase 3: Full-System Scale (6–12 months)
- **Kubernetes (EKS/GKE) + HPA:** Auto-scale from 2 to 50 pods based on CPU / request queue depth.
- **Dedicated Inference Service (Triton / BentoML):** Split LightGBM and PhoBERT into a separate microservice, freeing the web server from ML computation.
- **Centralized LLM Gateway (LiteLLM Proxy):** Single control plane for all LLM providers, load balancing, centralized logging, and no scattered API keys.
- **Vector DB (Weaviate / Qdrant):** When expanding into financial product recommendations, enable semantic search over a banking product knowledge base.

### Direct Integration Path into the MoMo / Fintech Ecosystem
```
MoMo Super App
    └── Alune Mini App (WebView / React Native)
            │
            ├── /api/chat        ← AI Assistant (implemented)
            ├── /api/credit      ← Credit Readiness (implemented)
            ├── /api/scam/check  ← Scam Guard (implemented)
            │
            └── Inbound Webhook  ← MoMo Transaction Events (requires MoMo partnership)
                                 ← Automatic re-scoring on new transactions
```

**Current design advantage:** Because `schemas.py` already serves as the Pydantic + OpenAPI contract, any MoMo service can integrate directly by consuming `web/lib/openapi.json` — no need to rewrite the API spec.

---

## 5. Summary of Design Decisions

| Decision | Rejected Alternative | Rationale |
|---|---|---|
| In-process rate limit (`_IPStore` dict) | Redis from day one | Render Free has no Redis; identical interface → easy to swap |
| In-memory TTL cache | Redis Cache | Zero dependencies, 2MB RAM, sufficient for the 3-persona demo |
| `asyncio.Semaphore` for LLM | Message Queue (Celery) | Celery requires a Redis broker; Semaphore is sufficient with zero overhead |
| `run_in_executor` for ML | Separate ML microservice | Microservice adds deployment complexity; executor is enough for a 10-day contest |
| Self-ping keepalive | UptimeRobot only | UptimeRobot is external; self-ping works out of the box with no extra setup |
| Single Uvicorn worker (Free) | Gunicorn multi-worker | 512MB RAM on Free tier is not enough for 2 workers + models |
| FastAPI (async) | Flask (sync) | Flask blocks threads while waiting on the LLM; FastAPI queues without tying up threads |
