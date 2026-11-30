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
