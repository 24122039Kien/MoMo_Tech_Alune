"""Pre-deploy hardening: no API docs in prod, framework errors in the standard shape."""

import pytest
from fastapi.testclient import TestClient

from alune.config import get_settings


def app_for(env: str, monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'h.db'}")
    get_settings.cache_clear()
    from alune import db
    from alune.main import create_app

    db.get_engine.cache_clear()
    db.get_sessionmaker.cache_clear()
    return TestClient(create_app())


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_hidden_in_prod(path: str, monkeypatch, tmp_path) -> None:
    assert app_for("prod", monkeypatch, tmp_path).get(path).status_code == 404
    assert app_for("dev", monkeypatch, tmp_path).get(path).status_code == 200


def test_unknown_route_and_wrong_method_use_the_standard_error(monkeypatch, tmp_path) -> None:
    client = app_for("prod", monkeypatch, tmp_path)
    missing = client.get("/api/nope")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    assert missing.json()["error"]["request_id"]
    wrong = client.delete("/api/personas")
    assert wrong.status_code == 405 and wrong.json()["error"]["code"] == "method_not_allowed"


@pytest.mark.parametrize(
    "given",
    ["postgres://u:p@db:5432/alune", "postgresql://u:p@db:5432/alune"],
)
def test_hosted_postgres_urls_get_the_psycopg_driver(given: str, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", given)
    get_settings.cache_clear()
    assert get_settings().database_url == "postgresql+psycopg://u:p@db:5432/alune"


def test_prod_refuses_sqlite_and_the_stub_model(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("ML_IMPL", "stub")
    client = app_for("prod", monkeypatch, tmp_path)  # SQLite, stub model
    problems = get_settings().production_problems()
    assert any("Postgres" in p for p in problems) and any("ML_IMPL" in p for p in problems)
    with pytest.raises(RuntimeError, match="Postgres"), client:
        pass  # the app does not start


def test_prod_with_postgres_and_the_real_model_has_no_problem(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://alune.example.com")
    monkeypatch.setenv("ADMIN_KEY", "x" * 32)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/alune")
    monkeypatch.setenv("ML_IMPL", "real")
    get_settings.cache_clear()
    assert get_settings().production_problems() == []


def test_keepalive_pings_the_public_address_render_gives(monkeypatch) -> None:
    # A ping to 127.0.0.1 never reaches Render's edge, so it does not keep the service awake
    from alune import keepalive  # noqa: PLC0415
    from alune.config import get_settings  # noqa: PLC0415

    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://alune-api.onrender.com/")
    monkeypatch.setenv("KEEPALIVE_URLS", "https://alune-web.onrender.com, ")
    get_settings.cache_clear()
    assert keepalive.targets() == [
        "https://alune-api.onrender.com/api/health",
        "https://alune-web.onrender.com",
    ]
    monkeypatch.delenv("RENDER_EXTERNAL_URL")
    monkeypatch.delenv("KEEPALIVE_URLS")
    get_settings.cache_clear()
    assert keepalive.targets(9000) == ["http://127.0.0.1:9000/api/health"]


@pytest.mark.parametrize(
    ("env", "problem"),
    [
        ({"ALLOWED_ORIGINS": "*"}, "ALLOWED_ORIGINS"),
        ({"ALLOWED_ORIGINS": " , "}, "ALLOWED_ORIGINS"),
        ({"ADMIN_KEY": "admin123"}, "ADMIN_KEY"),
        ({"DATABASE_URL": "postgresql+psycopg://alune:alune@db:5432/alune"}, "mật khẩu mẫu"),
    ],
)
def test_prod_refuses_unsafe_settings(env: dict[str, str], problem: str, monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/alune")
    monkeypatch.setenv("ML_IMPL", "real")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://alune.example.com")
    monkeypatch.setenv("ADMIN_KEY", "")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    assert any(problem in p for p in get_settings().production_problems())
