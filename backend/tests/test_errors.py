from fastapi import FastAPI
from fastapi.testclient import TestClient

from alune.errors import NotFound, install_error_handlers


def make_client() -> TestClient:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise RuntimeError("SELECT * FROM users WHERE stk='0123456789'")

    @app.get("/missing")
    def missing():
        raise NotFound("Không tìm thấy bằng chứng này.")

    return TestClient(app, raise_server_exceptions=False)


def test_unexpected_error_hides_its_text() -> None:
    res = make_client().get("/boom")
    assert res.status_code == 500
    assert "0123456789" not in res.text and "SELECT" not in res.text
    body = res.json()["error"]
    assert body["code"] == "internal_error"
    assert len(body["request_id"]) == 12


def test_expected_error_keeps_its_message() -> None:
    res = make_client().get("/missing")
    assert res.status_code == 404
    assert res.json()["error"]["message_vi"] == "Không tìm thấy bằng chứng này."
