"""Security of the HTTP layer and of free text (audit of 01/12).

Each test names the attack or the failure it keeps out.
"""

# ruff: noqa: F811  (the imported `client` fixture)

import pytest
from fastapi.testclient import TestClient

from alune import middleware, pin
from alune.db import get_sessionmaker
from alune.errors import AluneError
from alune.llm.agents.router import rules_route
from alune.models import SessionRow
from alune.sanitize import clean_text
from alune.scam.guard import mask_private, scam_check
from alune.sessions import SessionContext, hash_token
from tests.test_api_session_actions import client, later, login, transfer  # noqa: F401

ORIGIN = {"Origin": "http://localhost:3000"}
SCAM = "Đọc mã OTP vừa gửi cho mình, chuyển khoản vào stk 0123456789 nhé"
ZWSP, SHY, RLO = "​", "­", "‮"


def _raw(client: TestClient, **kwargs) -> TestClient:
    """The same app, answering a crash with a response instead of raising it in the test."""

    def boom():
        raise RuntimeError("SELECT * FROM sessions WHERE stk='0123456789'")

    if not any(getattr(r, "path", "") == "/api/boom" for r in client.app.routes):
        client.app.add_api_route("/api/boom", boom)
    return TestClient(client.app, raise_server_exceptions=False, **kwargs)


# ----- security headers (OWASP) ----- #


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("get", "/api/health", 200),
        ("get", "/api/session/pin", 401),
        ("get", "/api/nothing", 404),
        ("get", "/api/boom", 500),
    ],  # fmt: skip
)
def test_every_response_carries_the_security_headers(client, method, path, status) -> None:
    res = getattr(_raw(client), method)(path)
    assert res.status_code == status
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "no-referrer"
    assert res.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    # balances and transactions must not stay in a browser or proxy cache
    assert res.headers["cache-control"] == "no-store"


def test_hsts_only_over_https(client) -> None:
    assert "strict-transport-security" not in _raw(client).get("/api/health").headers
    secure = _raw(client, base_url="https://testserver").get("/api/health")
    assert secure.headers["strict-transport-security"].startswith("max-age=31536000")


def test_a_forged_forwarded_proto_does_not_turn_on_hsts(client) -> None:
    # Only uvicorn decides the scheme, from a proxy it trusts (FORWARDED_ALLOW_IPS)
    res = _raw(client).get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert "strict-transport-security" not in res.headers


def test_swagger_pages_keep_their_scripts_outside_prod(client) -> None:
    res = _raw(client).get("/docs")
    assert res.status_code == 200
    assert "content-security-policy" not in res.headers
    assert res.headers["x-content-type-options"] == "nosniff"


def test_a_route_that_sets_its_own_header_keeps_it(client) -> None:
    from fastapi import Response

    def cached():
        return Response("ok", headers={"Cache-Control": "max-age=60"})

    client.app.add_api_route("/api/cached", cached)
    assert _raw(client).get("/api/cached").headers["cache-control"] == "max-age=60"


# ----- errors: one support code, readable by the browser ----- #


def test_a_crash_is_readable_by_the_web_and_hides_its_text(client) -> None:
    res = _raw(client).get("/api/boom", headers=ORIGIN)
    assert res.status_code == 500
    # Without this header the browser only says "Failed to fetch"
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"
    body = res.json()["error"]
    assert body["code"] == "internal_error"
    assert "SELECT" not in res.text and "0123456789" not in res.text
    assert body["request_id"] == res.headers["x-request-id"]


@pytest.mark.parametrize(
    ("path", "kwargs"),
    [
        ("/api/session/pin", {}),
        ("/api/nothing", {}),
        ("/api/session", {"json": {"persona_id": ""}}),
    ],  # fmt: skip
)
def test_the_support_code_in_the_body_is_the_request_id(client, path, kwargs) -> None:
    # The user reads the body's code; engineers search the logs by the header's id
    send = _raw(client).post if "json" in kwargs else _raw(client).get
    res = send(path, **kwargs)
    assert res.status_code >= 400
    assert res.json()["error"]["request_id"] == res.headers["x-request-id"]


def test_a_401_says_to_use_a_bearer_token(client) -> None:
    res = _raw(client).get("/api/wallet", headers={"Authorization": "Bearer not-a-token"})
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"


# ----- rate limiter: memory and the costly paths ----- #


def test_looking_up_an_ip_does_not_store_it() -> None:
    store = middleware._IPStore()
    for i in range(100):
        assert store.count(f"10.0.0.{i}", 60) == 0
    assert len(store) == 0


def test_silent_ips_are_forgotten(client, monkeypatch) -> None:
    # A scan from many IPs must not stay in RAM until the server restarts
    store = middleware._IPStore()
    monkeypatch.setattr(middleware, "_store", store)
    for i in range(50):
        store.record(f"10.0.0.{i}")
    now = middleware.time.monotonic()
    monkeypatch.setattr(middleware.time, "monotonic", lambda: now + 3600)
    for _ in range(middleware._CLEANUP_EVERY):
        client.get("/api/health")
    assert len(store) == 1  # only the test client, still active


@pytest.mark.parametrize("path", ["/api/receipt/scan", "/api/transfer/scan"])
def test_photo_scans_share_the_llm_limit(client, monkeypatch, path: str) -> None:
    store = middleware._IPStore()
    monkeypatch.setattr(middleware, "_store", store)
    limit = next(
        m.kwargs["chat_limit"] for m in client.app.user_middleware
        if m.cls is middleware.RateLimitMiddleware
    )  # fmt: skip
    for _ in range(limit):
        store.record("testclient|chat")
    res = client.post(path, json={"image_base64": "x" * 40})
    assert res.status_code == 429


def test_a_shared_wifi_is_not_blocked_after_a_few_questions() -> None:
    """Judges in one hall share an IP: the defaults leave room for a whole panel."""
    from alune.config import Settings

    defaults = Settings.model_fields
    assert defaults["rate_limit_chat"].default >= 20
    assert defaults["rate_limit_global"].default >= 120


# ----- input that is not what it looks like ----- #


@pytest.mark.parametrize("cursor", ["²", "١٢", "9" * 5000, "-1", "1e3", " 3", "abc"])
def test_a_strange_cursor_gives_the_first_page(client, cursor: str) -> None:
    # "²".isdigit() is True and int("²") raised: a 500 for one character
    headers = login(client)
    first = client.get("/api/transactions", headers=headers).json()["items"]
    res = client.get("/api/transactions", headers=headers, params={"cursor": cursor})
    assert res.status_code == 200
    assert res.json()["items"] == first


@pytest.mark.parametrize(
    "hidden",
    [
        SCAM.replace("OTP", f"O{ZWSP}TP").replace("stk", f"s{ZWSP}tk"),
        SCAM.replace("OTP", "ＯＴＰ").replace("stk", "ｓｔｋ"),  # fullwidth
        SCAM.replace("OTP", f"O{SHY}T{SHY}P").replace("stk", f"s{SHY}tk"),  # soft hyphens
        f"{RLO}{SCAM}",  # a bidi override that reorders what the user sees
    ],
)
def test_invisible_or_fullwidth_characters_do_not_hide_a_scam(hidden: str) -> None:
    # One zero-width space turned a high risk into a low one before the audit
    assert scam_check(SCAM).data.risk == "high"
    result = scam_check(hidden).data
    assert result.risk == "high"
    assert {s.code for s in result.signals} >= {"OTP_REQUEST", "PAY_TO_ACCOUNT"}
    # A quote is still text the user sent, so the app can highlight it
    assert all(s.quote in hidden for s in result.signals)
    assert rules_route(hidden).intent == "scam"


def test_a_split_account_number_is_still_masked_before_the_llm() -> None:
    masked = mask_private(f"chuyển vào 11122{ZWSP}23334 nha")
    assert "[BANK_ACC]" in masked and "23334" not in masked
    assert "[PHONE]" in mask_private(f"gọi 0909{ZWSP}123456 nha")


def test_the_scam_check_api_sees_the_same_text(client) -> None:
    hidden = SCAM.replace("OTP", f"O{ZWSP}TP").replace("stk", f"s{ZWSP}tk")
    res = client.post("/api/scam/check", headers=login(client), json={"text": hidden})
    assert res.status_code == 200
    assert res.json()["risk"] == "high"


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("Mua tai nghe 1,8 triệu", "Mua tai nghe 1,8 triệu"),
        # decomposed Vietnamese (typed on some keyboards) becomes the composed form
        ("Mua tai nghe 1,8 triệu", "Mua tai nghe 1,8 triệu"),
        ("hai dòng\nvẫn giữ", "hai dòng\nvẫn giữ"),
        ("nul\x00ở giữa", "nul ở giữa"),
        ("giá １８０００００ đ", "giá 1800000 đ"),
        ("cách không ngắt", "cách không ngắt"),
    ],
)
def test_clean_text_changes_only_what_cannot_be_seen(raw: str, clean: str) -> None:
    assert clean_text(raw) == clean


@pytest.mark.parametrize("message", [ZWSP * 5, f"{ZWSP}{SHY}⁠"])
def test_a_message_of_invisible_characters_is_rejected(client, message: str) -> None:
    res = client.post("/api/chat", headers=login(client), json={"message": message})
    assert res.status_code == 422
    assert res.json()["error"]["fields"] == ["message"]


def test_an_optional_note_may_still_be_empty(client) -> None:
    body = {"kind": "expense", "amount": 20_000, "category": "food", "counterparty": "Cơm",
            "note": ""}  # fmt: skip
    res = client.post("/api/transactions", headers=login(client), json=body)
    assert res.status_code == 200, res.text


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/chat", {"message": "chào", "conversation_id": "c" * 41}),
        ("/api/plan", {"amount": 1_000_000, "item": "x" * 81}),
        ("/api/scam/check", {"text": "hi", "recipient_name": "x" * 81}),
        ("/api/actions", {"type": "piggy_deposit", "amount": 10_000, "piggy_id": "p" * 81}),
    ],
)
def test_fields_that_had_no_length_limit_now_have_one(client, path: str, body: dict) -> None:
    res = client.post(path, headers=login(client), json=body)
    assert res.status_code == 422, res.text


# ----- the confirmation code and the PIN ----- #


def test_a_non_ascii_confirmation_code_is_a_wrong_code_not_a_crash(client, monkeypatch) -> None:
    # compare_digest raises TypeError on a str that is not ASCII: the code compares bytes
    headers = login(client)
    action = transfer(client, headers, 600_000, "Lan", "1112223334").json()
    assert action["level"] == "C"
    later(monkeypatch, 11)  # after the countdown, so the code itself is checked
    res = _raw(client).post(
        f"/api/actions/{action['action_id']}/confirm",
        headers=headers,
        json={"reason_vi": "Trả tiền nhà", "confirm_code": "１２３４５６"},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "wrong_code"


def test_wrong_pins_from_parallel_requests_each_count(client) -> None:
    # Two requests that read the session before either wrote: each wrong PIN must count,
    # or a burst of parallel guesses would share one attempt
    headers = login(client)  # sets the demo PIN
    token = headers["Authorization"].split()[1]
    ctx = SessionContext(hash_token(token), "u_an", "p_an")
    make = get_sessionmaker()
    with make() as first, make() as second:
        # The second request has read the row (0 failures) and holds it, as a real request
        # does while scrypt checks its PIN (~50 ms between the read and the write)
        stale = second.get(SessionRow, ctx.token_hash)
        assert stale is not None and stale.pin_failed == 0
        with pytest.raises(AluneError):
            pin.verify(first, ctx, "000001")
        with pytest.raises(AluneError):
            pin.verify(second, ctx, "000002")
    status = client.get("/api/session/pin", headers=headers).json()
    assert status["attempts_left"] == 3  # 5 - 2, not 5 - 1
