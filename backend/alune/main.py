"""
FastAPI entrypoint.

Local dev:
  uvicorn alune.main:app --reload

Production (Render / Railway) — configured in render.yaml / Dockerfile:
  uvicorn alune.main:app --host 0.0.0.0 --port $PORT --workers $WORKERS
  Render Free:     WORKERS=1 (default, 0.1 shared vCPU)
  Render Starter:  WORKERS=1 (0.5 vCPU)
  Render Standard: WORKERS=2 (1 vCPU)

Load-handling architecture — see Docs/SCALING.md:
  - Middleware: RequestID, RateLimit (in-process sliding window)
  - Concurrency: LLM Semaphore (limits concurrent LLM requests)
  - Threadpool: CPU-bound ML (LightGBM, SHAP) does not block the event loop
  - Cache: in-memory TTL for demo personas (no Redis needed)
  - Keepalive: self-ping to prevent Render Free cold starts
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from alune import __version__, observability, tts
from alune.concurrency import shutdown_cpu_pool
from alune.config import get_settings
from alune.db import migrate
from alune.errors import install_error_handlers
from alune.keepalive import start_keepalive
from alune.llm.providers.registry import get_gateway
from alune.middleware import RateLimitMiddleware, RequestIDMiddleware, SecurityHeadersMiddleware
from alune.routers import actions, assistant, insights, meta, session, transfer, voice, wallet


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ── Startup ──────────────────────────────────────────────────────────────
    # Prod refuses SQLite and the stub model: better not to start than to serve fake data
    problems = get_settings().production_problems()
    if problems:
        raise RuntimeError("; ".join(problems))
    # Keepalive: keeps Render Free awake, automatically disabled on Render Starter+
    _keepalive_task = start_keepalive()
    # Database: apply the Alembic migrations (a fresh server or SQLite file is ready)
    if get_settings().db_auto_migrate:
        await run_in_threadpool(migrate)
    tts.warm_up()  # no-op unless TTS_ENGINE=vieneu

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    if _keepalive_task is not None:
        _keepalive_task.cancel()

    # Close HTTP connections of the LLM provider pool
    if get_gateway.cache_info().currsize:
        await get_gateway().aclose()

    # Shut down the CPU threadpool (LightGBM, SHAP)
    shutdown_cpu_pool()


def create_app() -> FastAPI:
    settings = get_settings()
    default_format = "json" if settings.app_env == "prod" else "text"
    observability.setup_logging(settings.log_format or default_format)
    # The interactive docs list every endpoint: only outside prod
    public_docs = settings.app_env != "prod"
    app = FastAPI(
        title="Alune API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if public_docs else None,
        redoc_url="/redoc" if public_docs else None,
        openapi_url="/openapi.json" if public_docs else None,
    )

    # ── Middleware: added LAST wraps OUTERMOST ───────────────────────────────
    # 1. Rate Limit — tune RATE_LIMIT_* per Render tier (alune/config.py)
    app.add_middleware(
        RateLimitMiddleware,
        global_limit=settings.rate_limit_global,
        chat_limit=settings.rate_limit_chat,
        window_s=settings.rate_limit_window,
    )
    # 2. Request ID — assign X-Request-ID to every request (log tracing)
    app.add_middleware(RequestIDMiddleware)
    # 3. Security headers — wraps 429 and 500 responses above too (alune/middleware.py)
    app.add_middleware(SecurityHeadersMiddleware)
    # 4. CORS added last to wrap outermost: even 429 responses get CORS headers,
    # otherwise the browser only reports "Failed to fetch"
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        # the web shows it as the support code of a failed request
        expose_headers=["X-Request-ID"],
    )

    install_error_handlers(app)
    app.include_router(meta.router, prefix="/api")
    for module in (session, wallet, assistant, actions, transfer, voice, insights):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
