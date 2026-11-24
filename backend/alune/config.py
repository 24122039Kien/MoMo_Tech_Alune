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

    # Chuỗi provider theo thứ tự fallback, luôn kết thúc bằng "template" (answer.md mục 4).
    llm_chain: str = "template"
    llm_disabled: bool = False
    daily_budget_usd: float = 5.0

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
