"""Cấu hình đọc từ biến môi trường (hoặc file .env). Xem .env.example."""

from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Lộ ADMIN_KEY là lộ thông tin kỹ thuật của mọi câu trả lời: không cho đặt key dễ đoán
MIN_ADMIN_KEY_LEN = 24
# Mật khẩu trong DATABASE_URL mẫu (.env.example, chạy local): không được dùng trên prod
_EXAMPLE_DB_PASSWORD = "://alune:alune@"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    # Kỹ sư gửi header X-Admin-Key bằng giá trị này để thấy thông tin kỹ thuật trên prod.
    # Để trống: prod không ai thấy qua API (chỉ còn trong log).
    admin_key: str = ""
    # "" = json khi APP_ENV=prod, chữ thường khi dev/test
    log_format: Literal["", "json", "text"] = ""

    # Postgres khi deploy (bắt buộc với APP_ENV=prod, xem production_problems).
    # SQLite chỉ để dev nhanh và chạy test; test chạy được trên Postgres qua TEST_DATABASE_URL.
    database_url: str = "sqlite:///./data/dev.db"
    db_auto_migrate: bool = True  # alembic upgrade head lúc khởi động (alune/db.py)

    # Danh sách origin cách nhau bởi dấu phẩy.
    allowed_origins: str = "http://localhost:3000"

    # "real": model tín dụng thật (alune/ml). "stub": số cố định cho test; prod không được dùng.
    ml_impl: Literal["stub", "real"] = "stub"

    # Dự báo chi tiêu phần còn lại của tháng (alune/insights/forecast.py). "stats": bootstrap
    # các tuần của chính người dùng. "lgbm": model LightGBM trong ml/artifacts/forecast/.
    # "remote": POST tới FORECAST_URL. Model lỗi hoặc thiếu file thì tự quay về stats.
    forecast_impl: Literal["stats", "lgbm", "remote"] = "stats"
    forecast_url: str = ""
    forecast_timeout_s: float = 2.0

    # LLM gateway (implementation_plan.md 13.5). Provider và chuỗi fallback theo role nằm
    # trong alune/llm/llm_providers.yaml; key nằm trong env (*_API_KEY_1, *_API_KEY_2...).
    llm_providers_file: str = ""  # trống = alune/llm/llm_providers.yaml
    llm_disabled: bool = False  # true: mọi role trả template, không gọi mạng
    daily_budget_usd: float = 5.0
    llm_timeout_s: float = 20.0  # cho mỗi lần gọi
    llm_retries: int = 3  # số lần thử cho lỗi quá tải / mạng, mỗi mắt xích
    llm_max_retry_wait_s: float = 8.0  # tổng thời gian chờ giữa các lần thử, mỗi request

    # Giọng đọc lại khi chuyển tiền bằng giọng nói (alune/tts.py). "browser" = giọng có sẵn
    # của trình duyệt. "vieneu" cần ~1 GB RAM và `pip install vieneu`; chưa cài hoặc lỗi thì tự
    # quay về giọng trình duyệt.
    tts_engine: Literal["browser", "vieneu"] = "vieneu"
    tts_voice: str = "Ái Hân"
    tts_steps: int = 8  # 8 nhanh gần gấp đôi 16, nghe vẫn rõ

    # ── Agent-graph orchestration (feat/kien/agent-graph) ─────────────────
    # Các field này được thêm để tránh merge conflict khi agent-graph merge vào main.
    # single: gọi thẳng 1 LLM; multi: router → subagents → composer → verifier.
    orchestration_mode: Literal["single", "multi"] = "multi"
    subagent_timeout_s: float = 10.0  # timeout mỗi subagent (router/analyzer/...)
    turn_deadline_s: float = 25.0  # deadline toàn bộ 1 turn chat
    max_tool_rounds: int = 4  # số vòng tool-call tối đa trong 1 turn
    judge_online: bool = False  # bật judge LLM thật (tốn token hơn)

    # ── Concurrency & Rate Limit ───────────────────────────────────────────
    # Render Free (0.1 vCPU, 512MB):  MAX_CONCURRENT_CHATS=1
    # Render Starter (0.5 vCPU):      MAX_CONCURRENT_CHATS=3  (mặc định)
    # Render Standard (1 vCPU, 2GB):  MAX_CONCURRENT_CHATS=5
    # Giới hạn số chat turn đồng thời — dùng chung giữa scaling branch và agent-graph.
    # agent-graph Orchestrator và with_llm_slot đều đọc field này.
    max_concurrent_chats: int = 3
    # Rate limit theo IP trong mỗi cửa sổ (alune/middleware.py). Đường gọi LLM đếm riêng.
    # Giám khảo dùng chung IP (wifi hội trường): đừng để 10 lần/phút chặn họ.
    rate_limit_global: int = 120
    rate_limit_chat: int = 20
    rate_limit_window: float = 60.0

    # Tự ping /api/health để gói miễn phí của Render không ngủ (alune/keepalive.py).
    # None = bật khi APP_ENV=prod; true/false để ép bật hoặc tắt.
    keepalive_enabled: bool | None = None
    keepalive_interval_s: float = 600.0
    # Thêm URL cần ping, cách nhau bởi dấu phẩy (vd. https://alune-web.onrender.com)
    keepalive_urls: str = ""
    # Render tự đặt biến này cho mỗi web service: keepalive ping qua địa chỉ công khai
    render_external_url: str = ""
    # Cổng uvicorn nghe; Render và Docker đặt PORT
    port: int = 8000

    # Render Free: 1 worker (uvicorn). Render Standard+: set qua CLI --workers.
    # Env var này chỉ dùng để log / health response — uvicorn đọc --workers từ CLI.
    workers: int = 1

    # "Hôm nay" của ví demo (alune/clock.py today). Lịch sử 3 persona kết thúc 30/11/2026 và
    # web cũng lấy ngày này (web/lib/format.ts SIM_TODAY): nếu dùng ngày thật, từ 01/12 câu
    # "tháng này chi bao nhiêu" sẽ không còn giao dịch nào. Để trống = dùng ngày thật.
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
