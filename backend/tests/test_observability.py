"""Who reads what: request ids, JSON logs, technical fields hidden from the public."""

import json
import logging

from fastapi.testclient import TestClient

from alune import observability
from alune.config import get_settings
from alune.main import create_app
from alune.schemas import ChatMeta, ChatResponse

META = ChatMeta(
    claims_total=3,
    claims_grounded=3,
    regenerated=True,
    fallback=True,
    tools_called=["score_user"],
    latency_ms=1234,
)


def client(monkeypatch, env: str, admin_key: str = "") -> TestClient:
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("ADMIN_KEY", admin_key)
    get_settings.cache_clear()
    app = create_app()

    @app.get("/api/_probe", response_model=ChatResponse)
    def probe() -> ChatResponse:
        logging.getLogger("alune.agents").info("agent_turn intent=%s latency_ms=%d", "scam", 12)
        return ChatResponse(conversation_id="c", answer_blocks=[], meta=META)

    return TestClient(app)


def get_meta(c: TestClient, **headers) -> dict:
    try:
        return c.get("/api/_probe", headers=headers).json()["meta"]
    finally:
        get_settings.cache_clear()


def test_prod_hides_technical_fields_from_the_public(monkeypatch):
    meta = get_meta(client(monkeypatch, "prod", "secret"))
    assert meta["tools_called"] == [] and meta["latency_ms"] == 0 and not meta["regenerated"]
    # what the user's screen needs stays
    assert meta["fallback"] and meta["claims_grounded"] == 3


def test_prod_shows_them_with_the_admin_key_only(monkeypatch):
    c = client(monkeypatch, "prod", "secret")
    assert c.get("/api/_probe", headers={"X-Admin-Key": "wrong"}).json()["meta"]["latency_ms"] == 0
    assert get_meta(c, **{"X-Admin-Key": "secret"})["tools_called"] == ["score_user"]


def test_prod_without_an_admin_key_shows_nobody(monkeypatch):
    assert get_meta(client(monkeypatch, "prod"), **{"X-Admin-Key": ""})["latency_ms"] == 0


def test_dev_and_scripts_see_everything(monkeypatch):
    assert get_meta(client(monkeypatch, "dev"))["latency_ms"] == 1234
    assert META.model_dump()["tools_called"] == ["score_user"]


def test_a_request_id_comes_back_and_unsafe_ones_are_replaced(monkeypatch):
    c = client(monkeypatch, "dev")
    assert (
        c.get("/api/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"]
        == "abc-123"
    )
    bad = c.get("/api/health", headers={"X-Request-ID": 'x" level=ERROR'}).headers["X-Request-ID"]
    assert bad != 'x" level=ERROR' and len(bad) == 8
    get_settings.cache_clear()


def test_log_lines_are_json_with_the_request_id(monkeypatch):
    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record):
            lines.append(observability.JsonFormatter().format(record))

    c = client(monkeypatch, "prod")
    handler = Capture()
    logging.getLogger("alune").addHandler(handler)
    try:
        c.get("/api/_probe", headers={"X-Request-ID": "req-42"})
    finally:
        logging.getLogger("alune").removeHandler(handler)
        get_settings.cache_clear()
    line = next(json.loads(x) for x in lines if "agent_turn" in x)
    assert line["request_id"] == "req-42" and line["event"] == "agent_turn"
    assert line["intent"] == "scam" and line["latency_ms"] == 12


def test_setup_logging_does_not_stack_handlers():
    observability.setup_logging("text")
    observability.setup_logging("json")
    ours = [h for h in logging.getLogger("alune").handlers if getattr(h, "_alune", False)]
    assert len(ours) == 1


def test_hiding_fields_does_not_change_the_api_contract():
    sent, received = (
        ChatMeta.model_json_schema(mode=m)["properties"] for m in ("serialization", "validation")
    )
    assert sent == received
