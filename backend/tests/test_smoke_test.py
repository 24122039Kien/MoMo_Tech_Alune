"""The smoke test's own logic, against a fake API (it never runs in CI against a server)."""

import httpx

from scripts.smoke_test import SCAM_MESSAGE, STEPS, SmokeTest


def fake_api(chat_fallback=False, scam_risk="high", quote="phí hồ sơ 500k"):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        answers = {
            "/api/health": {"ok": True, "version": "0.1.0", "ml_impl": "stub"},
            "/api/personas": [{"persona_id": "p_an"}],
            "/api/session": {"token": "t"},
            "/api/wallet": {"balance": 1_250_000},
            "/api/chat": {
                "answer_blocks": [{"text": "Bạn trả góp 3 kỳ được."}],
                "meta": {"fallback": chat_fallback, "claims_total": 2, "claims_grounded": 2},
                "plan": {"summary_vi": "Bạn mua được.", "steps": [{"text_vi": "Chọn 3 kỳ"}]},
            },
            "/api/transfer/scan": {
                "amount": 250_000,
                "recipient_account": "1031234567",
                "reader": "rules",
                "action": {"action_id": "a1", "status": "pending", "level": "C"},
            },
            "/api/actions/a1/cancel": {"action_id": "a1", "status": "cancelled"},
            "/api/scam/check": {
                "risk": scam_risk,
                "scam_type": "advance_fee_loan",
                "signals": [{"quote": quote}],
            },
            "/api/session/reset": {"ok": True},
        }
        if path not in ("/api/health", "/api/personas", "/api/session"):
            assert request.headers.get("authorization") == "Bearer t"
        return httpx.Response(200, json=answers[path])

    return httpx.MockTransport(handler)


def test_full_flow_passes() -> None:
    assert SmokeTest("http://alune.test", transport=fake_api()).run(list(STEPS))


def test_template_answer_fails_unless_allowed(capsys) -> None:
    assert not SmokeTest("http://alune.test", transport=fake_api(chat_fallback=True)).run(
        ["session", "chat"]
    )
    assert "template" in capsys.readouterr().out
    smoke = SmokeTest("http://alune.test", allow_fallback=True, transport=fake_api(True))
    assert smoke.run(["session", "chat"])


def test_scam_must_be_high_and_quotes_verbatim() -> None:
    assert not SmokeTest("http://alune.test", transport=fake_api(scam_risk="low")).run(
        ["session", "scam"]
    )
    assert "hồ sơ 500k" in SCAM_MESSAGE
    invented = fake_api(quote="lãi suất 0%")
    assert not SmokeTest("http://alune.test", transport=invented).run(["session", "scam"])


def test_http_error_fails_the_step() -> None:
    broken = httpx.MockTransport(lambda r: httpx.Response(503, json={}))
    assert not SmokeTest("http://alune.test/api", transport=broken).run(["health"])
