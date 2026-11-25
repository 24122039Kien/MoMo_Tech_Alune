from fastapi.testclient import TestClient

from alune import __version__
from alune.main import app

client = TestClient(app)


def test_health_ok() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["version"] == __version__
    assert body["ml_impl"] in {"stub", "real"}
