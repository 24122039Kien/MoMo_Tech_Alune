"""Cấu hình đọc từ biến môi trường (hoặc file .env). Xem .env.example."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    # Kỹ sư gửi header X-Admin-Key bằng giá trị này để thấy thông tin kỹ thuật trên prod.
    # Để trống: prod không ai thấy qua API (chỉ còn trong log).
    admin_key: str = ""
    # "" = json khi APP_ENV=prod, chữ thường khi dev/test
    log_format: Literal["", "json", "text"] = ""

    # SQLite khi dev/test/CI, Postgres khi deploy (answer.md mục 7).
    database_url: str = "sqlite:///./data/dev.db"
    db_auto_migrate: bool = True  # alembic upgrade head lúc khởi động (alune/db.py)

    # Danh sách origin cách nhau bởi dấu phẩy.
    allowed_origins: str = "http://localhost:3000"

    # "stub" cho tới khi ML thật sẵn sàng (implementation_plan.md mục 3.3).
    ml_impl: Literal["stub", "real"] = "stub"

    # LLM gateway (implementation_plan.md 13.5). Provider và chuỗi fallback theo role nằm
    # trong alune/llm/llm_providers.yaml; key nằm trong env (*_API_KEY_1, *_API_KEY_2...).
    llm_providers_file: str = ""  # trống = alune/llm/llm_providers.yaml
    llm_disabled: bool = False  # true: mọi role trả template, không gọi mạng
    daily_budget_usd: float = 5.0
    llm_timeout_s: float = 20.0  # cho mỗi lần gọi
    llm_retries: int = 3  # số lần thử cho lỗi quá tải / mạng, mỗi mắt xích
    llm_max_retry_wait_s: float = 8.0  # tổng thời gian chờ giữa các lần thử, mỗi request

    # Giọng đọc lại khi chuyển tiền bằng giọng nói (alune/tts.py). "browser" = giọng có sẵn
    # của trình duyệt. "vieneu" cần ~1 GB RAM và `pip install vieneu`: chỉ dùng khi chạy local.
    tts_engine: Literal["browser", "vieneu"] = "browser"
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

    # Render Free: 1 worker (uvicorn). Render Standard+: set qua CLI --workers.
    # Env var này chỉ dùng để log / health response — uvicorn đọc --workers từ CLI.
    workers: int = 1

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
