"""Configuration loaded from environment variables (or .env file). See .env.example."""

from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Leaking ADMIN_KEY exposes technical details of every answer: disallow easily guessed keys
MIN_ADMIN_KEY_LEN = 24
# Sample password from .env.example (local dev): must not be used in prod
_EXAMPLE_DB_PASSWORD = "://alune:alune@"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    # Engineers send the X-Admin-Key header with this value to see technical details in prod.
    # Leave empty: nobody sees them via the API in prod (logs only).
    admin_key: str = ""
    # "" = json when APP_ENV=prod, plain text in dev/test
    log_format: Literal["", "json", "text"] = ""

    # Postgres on deploy (required for APP_ENV=prod; see production_problems).
    # SQLite is only for quick local dev and tests; tests can run on Postgres via TEST_DATABASE_URL.
    database_url: str = "sqlite:///./data/dev.db"
    db_auto_migrate: bool = True  # alembic upgrade head on startup (alune/db.py)

    # Comma-separated list of origins.
    allowed_origins: str = "http://localhost:3000"

    # "real": real credit model (alune/ml). "stub": fixed numbers for tests; disallowed in prod.
    ml_impl: Literal["stub", "real"] = "stub"

    # End-of-month spending forecast (alune/insights/forecast.py). "stats": bootstrap
    # the user's own weeks. "lgbm": LightGBM model in ml/artifacts/forecast/.
    # "remote": POST to FORECAST_URL. Falls back to stats if the model fails or files are missing.
    forecast_impl: Literal["stats", "lgbm", "remote"] = "stats"
    forecast_url: str = ""
    forecast_timeout_s: float = 2.0

    # LLM gateway (implementation_plan.md 13.5). Providers and fallback chains per role live
    # in alune/llm/llm_providers.yaml; keys live in env (*_API_KEY_1, *_API_KEY_2...).
    llm_providers_file: str = ""  # empty = alune/llm/llm_providers.yaml
    llm_disabled: bool = False  # true: every role returns template, no network calls
    daily_budget_usd: float = 5.0
    llm_timeout_s: float = 20.0  # per call
    llm_retries: int = 3  # retries for overload / network errors, per link in the chain
    llm_max_retry_wait_s: float = 8.0  # total wait time between retries, per request

    # Voice readback for voice transfers (alune/tts.py). "browser" = built-in browser voice.
    # "vieneu" needs ~1 GB RAM and `pip install vieneu`; falls back to browser voice if not
    # installed or on error.
    tts_engine: Literal["browser", "vieneu"] = "vieneu"
    tts_voice: str = "Ái Hân"
    tts_steps: int = 8  # 8 is nearly twice as fast as 16 and still sounds clear

    # ── Agent-graph orchestration (feat/kien/agent-graph) ─────────────────
    # These fields were added to avoid merge conflicts when agent-graph merges into main.
    # single: call 1 LLM directly; multi: router → subagents → composer → verifier.
    orchestration_mode: Literal["single", "multi"] = "multi"
    subagent_timeout_s: float = 10.0  # timeout per subagent (router/analyzer/...)
    turn_deadline_s: float = 25.0  # deadline for an entire chat turn
    max_tool_rounds: int = 4  # max tool-call rounds in a single turn
    judge_online: bool = False  # enable real LLM judge (uses more tokens)

    # ── Concurrency & Rate Limit ───────────────────────────────────────────
    # Render Free (0.1 vCPU, 512MB):  MAX_CONCURRENT_CHATS=1
    # Render Starter (0.5 vCPU):      MAX_CONCURRENT_CHATS=3  (default)
    # Render Standard (1 vCPU, 2GB):  MAX_CONCURRENT_CHATS=5
    # Max concurrent chat turns — shared between the scaling branch and agent-graph.
    # Both agent-graph Orchestrator and with_llm_slot read this field.
    max_concurrent_chats: int = 3
    # Per-IP rate limit per window (alune/middleware.py). LLM endpoints are counted separately.
    # Judges share an IP (venue Wi-Fi): do not let 10 req/min block them.
    rate_limit_global: int = 120
    rate_limit_chat: int = 20
    rate_limit_window: float = 60.0

    # Self-ping /api/health to keep Render Free awake (alune/keepalive.py).
    # None = enabled when APP_ENV=prod; true/false to force on or off.
    keepalive_enabled: bool | None = None
    keepalive_interval_s: float = 600.0
    # Extra URLs to ping, comma-separated (e.g. https://alune-web.onrender.com)
    keepalive_urls: str = ""
    # Render sets this automatically per web service: keepalive pings via the public URL
    render_external_url: str = ""
    # Port uvicorn listens on; Render and Docker set PORT
    port: int = 8000

    # Render Free: 1 worker (uvicorn). Render Standard+: set via CLI --workers.
    # This env var is only used for logs / health response — uvicorn reads --workers from CLI.
    workers: int = 1

    # "Today" for the demo wallet (alune/clock.py today). The 3 personas' histories end 2026-11-30
    # and web uses the same date (web/lib/format.ts SIM_TODAY): with the real date, from Dec 1
    # onward "how much did I spend this month" would have no transactions. Empty = real date.
    demo_today: date | None = date(2026, 11, 30)

    @field_validator("demo_today", mode="before")
    @classmethod
    def _empty_is_real_date(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("keepalive_enabled", mode="before")
    @classmethod
    def _empty_is_auto(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, url: str) -> str:
        """Render, Railway... give postgres:// URLs; SQLAlchemy needs the psycopg 3 driver."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    def production_problems(self) -> list[str]:
        """What stops this configuration from serving real users (checked at startup)."""
        if self.app_env != "prod":
            return []
        problems = []
        if not self.database_url.startswith("postgresql"):
            problems.append("APP_ENV=prod cần Postgres: đặt DATABASE_URL=postgresql+psycopg://...")
        if self.ml_impl != "real":
            problems.append("APP_ENV=prod cần model thật: đặt ML_IMPL=real")
        if not self.cors_origins or "*" in self.cors_origins:
            problems.append(
                "APP_ENV=prod cần ALLOWED_ORIGINS là URL của web, không để trống, không *"
            )
        if self.admin_key and len(self.admin_key) < MIN_ADMIN_KEY_LEN:
            problems.append(
                f"ADMIN_KEY quá ngắn (cần >= {MIN_ADMIN_KEY_LEN} ký tự): openssl rand -hex 24"
            )
        if _EXAMPLE_DB_PASSWORD in self.database_url:
            problems.append("DATABASE_URL đang dùng mật khẩu mẫu của .env.example: đổi mật khẩu")
        return problems

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
