"""Rules every route keeps, checked over the whole API so a new route cannot forget them.

A test per endpoint only covers the endpoints someone remembered to test. These walk every
operation in the OpenAPI schema: a new `/api` route that answers without a session token
fails here until it is protected or added to PUBLIC with the reason it may be open.
"""

import re

from fastapi.testclient import TestClient

from alune.main import create_app

# Open on purpose. Each entry says why; anything else must answer 401 without a token.
PUBLIC = {
    ("GET", "/api/health"): "uptime checks and the Docker health check",
    ("GET", "/api/personas"): "the login screen lists the demo personas before any session",
    ("POST", "/api/session"): "creates the session, so it cannot require one",
}


def _operations(schema: dict) -> list[tuple[str, str]]:
    return [
        (method.upper(), path)
        for path, item in schema["paths"].items()
        if path.startswith("/api")
        for method in item
        if method in ("get", "post", "put", "patch", "delete")
    ]


def test_every_api_route_needs_a_session_unless_listed_as_public() -> None:
    client = TestClient(create_app(), raise_server_exceptions=False)
    operations = _operations(client.app.openapi())
    assert set(PUBLIC) <= set(operations), "a PUBLIC entry no longer exists: update PUBLIC"
    answered = []
    for method, path in operations:
        if (method, path) in PUBLIC:
            continue
        url = re.sub(r"\{[^}]+\}", "x", path)
        res = client.request(method, url, json={})
        if res.status_code != 401:
            answered.append(f"{method} {path} -> {res.status_code}")
    assert not answered, (
        "These routes answer without a session token. Protect them (ctx: CurrentSession) or "
        f"list them in PUBLIC with a reason: {answered}"
    )


def test_no_request_body_carries_the_user() -> None:
    # The user comes from the token (alune/sessions.py), never from what the client sends
    schema = create_app().openapi()
    bodies = {
        ref.rsplit("/", 1)[-1]
        for item in schema["paths"].values()
        for operation in item.values()
        if isinstance(operation, dict)
        for content in operation.get("requestBody", {}).get("content", {}).values()
        if (ref := content.get("schema", {}).get("$ref"))
    }
    components = schema["components"]["schemas"]
    carrying = [name for name in bodies if "user_id" in components[name].get("properties", {})]
    assert not carrying, f"request bodies with user_id: {carrying}"
