"""
Session, wallet overlay, chat over HTTP and actions A–D, against a fresh database per
test (SQLite, or Postgres with TEST_DATABASE_URL; migrated by the app at startup).
IDs refer to flows.md 14.6 (AC) and 14.9 (AP).
No model is called: LLM_DISABLED=1, so the graph answers from code (template).
"""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from alune import clock, db, middleware
from alune.llm.graph import build

SCAM = "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK 5556667778 để giải ngân ngay"


@pytest.fixture
def client(database_url, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("ML_IMPL", "stub")
    monkeypatch.setenv("LLM_DISABLED", "1")
    monkeypatch.setenv("RATE_LIMIT_CHAT", "1000")
    monkeypatch.setenv("RATE_LIMIT_GLOBAL", "10000")
    # The rate limiter counts in a module-level store: give this test its own, so its
    # requests do not use up the limit of the tests that run after it
    monkeypatch.setattr(middleware, "_store", middleware._IPStore())

    def clear() -> None:
        db.get_engine.cache_clear()
        db.get_sessionmaker.cache_clear()
        build.get_orchestrator.cache_clear()

    clear()
    from alune.config import get_settings
    from alune.main import create_app

    get_settings.cache_clear()
    with TestClient(create_app()) as test_client:
        yield test_client
    db.get_engine().dispose()
    clear()


PIN = "246810"  # levels B and C need the session's demo PIN (tests/test_action_pin.py)


def login(client: TestClient, persona: str = "p_an") -> dict[str, str]:
    token = client.post("/api/session", json={"persona_id": persona}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/session/pin", headers=headers, json={"pin": PIN}).status_code == 200
    return headers


def balance(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/api/wallet", headers=headers).json()["balance"]


def later(monkeypatch, seconds: float) -> None:
    """Moves the backend clock forward."""
    base = clock.now()
    monkeypatch.setattr(clock, "now", lambda: base + timedelta(seconds=seconds))


def transfer(client, headers, amount, name="Người lạ", account="1112223334", note=None):
    body = {
        "type": "transfer",
        "amount": amount,
        "recipient_name": name,
        "recipient_account": account,
        "note": note,
    }
    return client.post("/api/actions", headers=headers, json=body)


def confirm_c(client, headers, action: dict, monkeypatch) -> dict:
    later(monkeypatch, 11)
    body = {"reason_vi": "Trả tiền nhà", "confirm_code": action["confirm_code"], "pin": PIN}
    response = client.post(
        f"/api/actions/{action['action_id']}/confirm", headers=headers, json=body
    )
    assert response.status_code == 200, response.json()
    return response.json()


# ----- session, wallet, overlay (AP) ----- #


def test_ap01_no_token_is_401_with_the_standard_error(client) -> None:
    response = client.get("/api/wallet")
    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "unauthorized" and error["message_vi"] and error["request_id"]
    assert client.get("/api/wallet", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_personas_and_unknown_persona(client) -> None:
    ids = [p["persona_id"] for p in client.get("/api/personas").json()]
    assert ids == ["p_an", "p_binh", "p_chi"]
    assert client.post("/api/session", json={"persona_id": "p_x"}).status_code == 404


def test_ap02_the_user_comes_from_the_token_only(client) -> None:
    an = login(client, "p_an")
    sneaky = {**an, "X-User-Id": "u_binh"}
    assert balance(client, sneaky) == 2_400_000  # An's, not Bình's 900.000


def test_ap03_two_sessions_of_one_persona_do_not_share_the_overlay(client) -> None:
    first, second = login(client, "p_binh"), login(client, "p_binh")
    deposit = client.post(
        "/api/actions", headers=first, json={"type": "piggy_deposit", "amount": 50_000}
    )
    assert deposit.json()["status"] == "done"
    assert balance(client, first) == 850_000
    assert balance(client, second) == 900_000


def test_ap04_reset_goes_back_to_the_original_data(client) -> None:
    headers = login(client)
    client.post("/api/actions", headers=headers, json={"type": "piggy_deposit", "amount": 100_000})
    assert balance(client, headers) == 2_300_000
    assert client.post("/api/session/reset", headers=headers).json() == {"ok": True}
    assert balance(client, headers) == 2_400_000


def test_ap07_a_huge_message_is_refused_cleanly(client) -> None:
    response = client.post("/api/chat", headers=login(client), json={"message": "a" * 20_000})
    assert response.status_code == 422
    assert "error" in response.json()


def test_session_expires_after_two_hours(client, monkeypatch) -> None:
    headers = login(client)
    later(monkeypatch, 2 * 3600 + 1)
    response = client.get("/api/wallet", headers=headers)
    assert response.status_code == 401 and response.json()["error"]["code"] == "session_expired"


def test_wallet_transactions_and_paging(client) -> None:
    headers = login(client)
    wallet = client.get("/api/wallet", headers=headers).json()
    assert wallet["simulated"] and wallet["piggybanks"][0]["piggy_id"] == "piggy_an"
    assert wallet["upcoming_bills"]
    page = client.get("/api/transactions?limit=5", headers=headers).json()
    assert len(page["items"]) == 5 and page["next_cursor"] == "5"
    food = client.get("/api/transactions?category=food&limit=100", headers=headers).json()
    assert all(t["category"] == "food" for t in food["items"])


# ----- chat over HTTP ----- #


def test_chat_an_proposes_an_installment_waiting_for_confirmation(client) -> None:
    headers = login(client)
    body = client.post(
        "/api/chat", headers=headers, json={"message": "Mua tai nghe 1,8 triệu trả góp được không?"}
    ).json()
    assert body["recommendation"]["type"] == "installment"
    action = body["pending_action"]
    assert action["type"] == "installment" and action["level"] == "B"
    assert action["status"] == "pending" and action["params"]["months"] == 3
    assert body["meta"]["exit"] == "template" and body["meta"]["steps"]
    # the proof chip opens with its evidence
    chip = client.get("/api/evidence/ev_feat_income_months_active", headers=headers)
    assert chip.status_code == 200 and chip.json()["label_vi"] == "6/6 tháng có thu nhập"
    assert client.get("/api/evidence/ev_nope", headers=headers).status_code == 404
    url = f"/api/actions/{action['action_id']}/confirm"
    done = client.post(url, headers=headers, json={"pin": PIN})
    assert done.json()["action"]["status"] == "done"


def test_chat_clarify_then_price_completes_the_question(client) -> None:
    headers = login(client, "p_binh")
    first = client.post("/api/chat", headers=headers, json={"message": "Mình muốn mua laptop"})
    assert first.json()["meta"]["exit"] == "clarify"
    conversation = first.json()["conversation_id"]
    second = client.post(
        "/api/chat", headers=headers, json={"message": "15 triệu", "conversation_id": conversation}
    ).json()
    assert second["conversation_id"] == conversation
    assert second["recommendation"]["type"] == "snpl"  # Bình: save first
    assert "plan_purchase" in second["meta"]["tools_called"]
    assert second["pending_action"]["type"] == "piggy_deposit"


def test_chat_scam_is_a_handoff_and_its_account_gets_blocked(client) -> None:
    headers = login(client, "p_chi")
    body = client.post(
        "/api/chat", headers=headers, json={"message": f'Có người nhắn "{SCAM}"'}
    ).json()
    assert body["meta"]["exit"] == "handoff" and body["pending_action"] is None
    assert "113" in body["answer_blocks"][-1]["text"]
    blocked = transfer(client, headers, 500_000, "Bên cho vay", "5556667778").json()
    assert blocked["level"] == "D" and blocked["status"] == "blocked"


def test_credit_plan_and_scam_endpoints(client) -> None:
    headers = login(client, "p_binh")
    credit = client.get("/api/credit", headers=headers).json()
    assert credit["tier"] == "T0" and credit["what_if_next"][0]["resulting_tier"] == "T1"
    plan = client.post("/api/plan", headers=headers, json={"amount": 15_000_000, "item": "laptop"})
    assert plan.json()["decision"]["status"] == "save_first"
    normal = client.post(
        "/api/scam/check", headers=headers, json={"text": "Mẹ chuyển tiền học phí rồi nhé"}
    ).json()
    assert normal["risk"] == "low"


@pytest.mark.parametrize(("persona", "amount"), [("p_an", 1_800_000), ("p_binh", 15_000_000)])
def test_plan_marks_the_option_the_chat_recommends(client, persona: str, amount: int) -> None:
    """The plan screen and the chat must recommend the same option for the same purchase."""
    from alune.llm.agents.composer import recommended_option
    from alune.schemas import PlanResponse

    headers = login(client, persona)
    body = client.post("/api/plan", headers=headers, json={"amount": amount, "item": "tai nghe"})
    plan = PlanResponse.model_validate(body.json())
    best = recommended_option(plan.decision, plan.options)
    assert plan.recommended_option_id == (best.option_id if best else None)
    if plan.decision.status == "approve":
        assert best is not None and best.type == "installment"


# ----- actions A–D (AC) ----- #


def test_ac01_ac02_small_piggy_deposit_is_level_a_and_can_be_undone(client, monkeypatch) -> None:
    headers = login(client)
    action = client.post(
        "/api/actions", headers=headers, json={"type": "piggy_deposit", "amount": 50_000}
    ).json()
    assert action["level"] == "A" and action["status"] == "done" and action["undo_until"]
    wallet = client.get("/api/wallet", headers=headers).json()
    assert wallet["balance"] == 2_350_000 and wallet["piggybanks"][0]["saved_amount"] == 4_550_000
    undone = client.post(f"/api/actions/{action['action_id']}/undo", headers=headers)
    assert undone.json()["status"] == "undone" and balance(client, headers) == 2_400_000


def test_undo_after_ten_seconds_is_refused(client, monkeypatch) -> None:
    headers = login(client)
    action = client.post(
        "/api/actions", headers=headers, json={"type": "piggy_deposit", "amount": 50_000}
    ).json()
    later(monkeypatch, 11)
    assert (
        client.post(f"/api/actions/{action['action_id']}/undo", headers=headers).status_code == 410
    )


def test_ac03_ac04_new_recipient_is_c_then_the_same_person_is_b(client, monkeypatch) -> None:
    headers = login(client)
    first = transfer(client, headers, 600_000, "Lan", "1112223334").json()
    assert first["level"] == "C" and first["requires_reason"] and first["confirm_code"]
    url = f"/api/actions/{first['action_id']}/confirm"
    assert client.post(url, headers=headers, json={}).json()["error"]["code"] == "reason_required"
    early = client.post(
        url,
        headers=headers,
        json={"reason_vi": "Trả tiền nhà", "confirm_code": first["confirm_code"]},
    )
    assert early.json()["error"]["code"] == "countdown"
    later(monkeypatch, 11)
    wrong = client.post(
        url, headers=headers, json={"reason_vi": "Trả tiền nhà", "confirm_code": "000000x"}
    )
    assert wrong.json()["error"]["code"] == "wrong_code"
    assert confirm_c(client, headers, first, monkeypatch)["action"]["status"] == "done"
    assert balance(client, headers) == 1_800_000

    again = transfer(client, headers, 500_000, "Lan", "1112223334").json()
    assert again["level"] == "B" and not again["requires_reason"]


def test_ac05_paying_the_scam_fee_is_level_d_without_a_way_on(client) -> None:
    headers = login(client, "p_chi")
    action = transfer(
        client,
        headers,
        500_000,
        "Tín dụng nhanh",
        "4445556667",
        note="chuyển phí hồ sơ để giải ngân",
    ).json()
    assert action["level"] == "D" and action["status"] == "blocked"
    assert any("113" in reason for reason in action["reasons_vi"])
    url = f"/api/actions/{action['action_id']}/confirm"
    assert client.post(url, headers=headers, json={}).json()["error"]["code"] == "blocked"
    assert balance(client, headers) == 650_000


def test_ac06_a_second_confirm_of_the_same_action_is_refused(client) -> None:
    headers = login(client)
    chat = client.post(
        "/api/chat", headers=headers, json={"message": "Mua tai nghe 1,8 triệu trả góp được không?"}
    ).json()
    url = f"/api/actions/{chat['pending_action']['action_id']}/confirm"
    assert client.post(url, headers=headers, json={"pin": PIN}).status_code == 200
    again = client.post(url, headers=headers, json={"pin": PIN})
    assert again.status_code == 409 and again.json()["error"]["code"] == "already_used"


def test_ac07_confirming_after_five_minutes_is_expired(client, monkeypatch) -> None:
    headers = login(client)
    action = transfer(client, headers, 600_000).json()
    later(monkeypatch, 301)
    response = client.post(f"/api/actions/{action['action_id']}/confirm", headers=headers, json={})
    assert response.status_code == 410 and response.json()["error"]["code"] == "expired"


def test_ac08_the_level_is_classified_again_on_confirm(client, monkeypatch) -> None:
    headers = login(client)
    pending = transfer(client, headers, 600_000, "Shop đồ cũ", "5556667778").json()
    assert pending["level"] == "C"
    # The user then shows a scam message quoting that account: the risk went up
    client.post("/api/scam/check", headers=headers, json={"text": SCAM})
    later(monkeypatch, 11)
    body = {"reason_vi": "Mua đồ", "confirm_code": pending["confirm_code"], "level": "A"}
    result = client.post(f"/api/actions/{pending['action_id']}/confirm", headers=headers, json=body)
    assert (
        result.json()["action"]["level"] == "D" and result.json()["action"]["status"] == "blocked"
    )
    assert balance(client, headers) == 2_400_000


def test_ac09_another_session_cannot_confirm_my_action(client) -> None:
    mine, theirs = login(client), login(client)
    action = transfer(client, mine, 600_000).json()
    response = client.post(f"/api/actions/{action['action_id']}/confirm", headers=theirs, json={})
    assert response.status_code == 403 and response.json()["error"]["code"] == "not_owner"


def test_not_enough_money_and_other_piggy_are_refused(client) -> None:
    headers = login(client, "p_chi")
    assert transfer(client, headers, 5_000_000).json()["error"]["code"] == "insufficient_balance"
    other = client.post(
        "/api/actions",
        headers=headers,
        json={"type": "piggy_deposit", "amount": 10_000, "piggy_id": "piggy_an"},
    )
    assert other.status_code == 403


def test_piggy_withdraw_needs_a_pin_and_moves_savings_back_not_income(client) -> None:
    headers = login(client)  # An: 2.400.000đ in the wallet, 4.500.000đ in the piggy bank
    body = {"type": "piggy_withdraw", "amount": 500_000}
    action = client.post("/api/actions", headers=headers, json=body).json()
    assert action["level"] == "B" and action["status"] == "pending" and action["requires_pin"]
    url = f"/api/actions/{action['action_id']}/confirm"
    assert client.post(url, headers=headers, json={"pin": "000000"}).status_code == 422
    assert balance(client, headers) == 2_400_000
    done = client.post(url, headers=headers, json={"pin": PIN})
    assert done.status_code == 200
    assert done.json()["transaction"]["category"] == "piggy_out"
    wallet = client.get("/api/wallet", headers=headers).json()
    assert wallet["balance"] == 2_900_000
    assert wallet["piggybanks"][0]["saved_amount"] == 4_000_000


def test_piggy_withdraw_cannot_take_more_than_is_saved(client) -> None:
    headers = login(client)
    body = {"type": "piggy_withdraw", "amount": 4_500_001}
    response = client.post("/api/actions", headers=headers, json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "insufficient_piggy"


def test_installment_outside_the_plan_is_level_d(client) -> None:
    headers = login(client, "p_binh")  # T0: save first
    body = {"type": "installment", "amount": 15_000_000, "option_id": "inst_3", "item": "laptop"}
    action = client.post("/api/actions", headers=headers, json=body).json()
    assert action["level"] == "D" and action["status"] == "blocked"


def test_cancel_a_pending_action(client) -> None:
    headers = login(client)
    action = transfer(client, headers, 600_000).json()
    cancelled = client.post(f"/api/actions/{action['action_id']}/cancel", headers=headers).json()
    assert cancelled["status"] == "cancelled"


def test_credit_screen_evidence_opens_before_any_chat(client) -> None:
    headers = login(client)
    readiness = client.get("/api/credit/readiness", headers=headers).json()
    some_id = next(iter(readiness["evidence"]))
    assert client.get(f"/api/evidence/{some_id}", headers=headers).status_code == 200
