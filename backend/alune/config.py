"""Cấu hình đọc từ biến môi trường (hoặc file .env). Xem .env.example."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"

    # SQLite khi dev/test/CI, Postgres khi deploy (answer.md mục 7).
    database_url: str = "sqlite:///./data/dev.db"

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

    # Agent graph (implementation_plan.md 13.2, 13.4)
    orchestration_mode: Literal["single", "multi"] = "multi"
    subagent_timeout_s: float = 10.0
    turn_deadline_s: float = 25.0
    max_concurrent_chats: int = 10
    max_tool_rounds: int = 4
    judge_online: bool = False  # chấm mỗi câu trả lời bằng judge (tốn thêm 1 lần gọi LLM)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
