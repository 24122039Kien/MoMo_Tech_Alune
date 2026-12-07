"""
FastAPI entrypoint.

Chạy local:
  uvicorn alune.main:app --reload

Chạy production (Render / Railway) — cấu hình trong render.yaml / Dockerfile:
  uvicorn alune.main:app --host 0.0.0.0 --port $PORT --workers $WORKERS
  Render Free:     WORKERS=1 (mặc định, 0.1 vCPU chia sẻ)
  Render Starter:  WORKERS=1 (0.5 vCPU)
  Render Standard: WORKERS=2 (1 vCPU)

Kiến trúc chịu tải — xem Docs/SCALING.md:
  - Middleware: RequestID, RateLimit (in-process sliding window)
  - Concurrency: LLM Semaphore (giới hạn request LLM đồng thời)
  - Threadpool: CPU-bound ML (LightGBM, SHAP) không chặn event loop
  - Cache: TTL in-memory cho demo persona (không cần Redis)
  - Keepalive: self-ping để Render Free không bị cold start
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
from alune.ml.category import model as category
from alune.routers import actions, assistant, insights, meta, session, transfer, voice, wallet


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ── Startup ──────────────────────────────────────────────────────────────
    # Prod refuses SQLite and the stub model: better not to start than to serve fake data
    problems = get_settings().production_problems()
    if problems:
        raise RuntimeError("; ".join(problems))
    # Keepalive: giữ Render Free sống, tắt tự động trên Render Starter+
    _keepalive_task = start_keepalive()
    # Database: apply the Alembic migrations (a fresh server or SQLite file is ready)
    if get_settings().db_auto_migrate:
        await run_in_threadpool(migrate)
    tts.warm_up()  # no-op unless TTS_ENGINE=vieneu
    await run_in_threadpool(category.warm_up)

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    if _keepalive_task is not None:
        _keepalive_task.cancel()

    # Đóng HTTP connections của LLM provider pool
    if get_gateway.cache_info().currsize:
        await get_gateway().aclose()

    # Dừng CPU threadpool (LightGBM, SHAP)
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

    # ── Middleware: cái thêm SAU nằm NGOÀI cùng ──────────────────────────────
    # 1. Rate Limit — RATE_LIMIT_* để chỉnh theo gói Render (alune/config.py)
    app.add_middleware(
        RateLimitMiddleware,
        global_limit=settings.rate_limit_global,
        chat_limit=settings.rate_limit_chat,
        window_s=settings.rate_limit_window,
    )
    # 2. Request ID — gán X-Request-ID cho mọi request (trace log)
    app.add_middleware(RequestIDMiddleware)
    # 3. Header bảo mật — bọc cả 429 và 500 ở trên (alune/middleware.py)
    app.add_middleware(SecurityHeadersMiddleware)
    # 4. CORS thêm cuối để bọc ngoài cùng: cả phản hồi 429 cũng có header CORS,
    # nếu không trình duyệt chỉ báo "Failed to fetch"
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
