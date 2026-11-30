"""
The demo PIN at confirm (alune/pin.py): levels B and C need it, level A does not, wrong
attempts lock the session for a while. Same fixtures as the action tests.
"""

from tests.test_api_session_actions import client, later, transfer  # noqa: F401

PIN = "246810"


def session(client, pin: str | None = PIN) -> dict[str, str]:  # noqa: F811
    token = client.post("/api/session", json={"persona_id": "p_an"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    if pin:
        answer = client.post("/api/session/pin", headers=headers, json={"pin": pin})
        assert answer.status_code == 200
    return headers


def first_c(client, headers, monkeypatch) -> dict:  # noqa: F811
    """A first transfer to Lan: level C, waiting (countdown passed)."""
    action = transfer(client, headers, 300_000, "Lan", "1112223334").json()
    assert action["level"] == "C", action
    later(monkeypatch, 11)
    return action


def c_body(action: dict) -> dict:
    return {"reason_vi": "Trả tiền nhà", "confirm_code": action["confirm_code"]}


def known_transfer(client, headers, monkeypatch) -> dict:  # noqa: F811
    """Level B: Lan is a known recipient once the first transfer is done."""
    first = first_c(client, headers, monkeypatch)
    assert confirm(client, headers, first, **c_body(first), pin=PIN).status_code == 200
    action = transfer(client, headers, 200_000, "Lan", "1112223334").json()
    assert action["level"] == "B" and action["requires_pin"], action
    return action


def confirm(client, headers, action: dict, **body):  # noqa: F811
    return client.post(f"/api/actions/{action['action_id']}/confirm", headers=headers, json=body)


def test_a_new_pin_must_be_six_digits_and_not_easy(client) -> None:  # noqa: F811
    headers = session(client, pin=None)
    status = client.get("/api/session/pin", headers=headers).json()
    assert status == {"pin_set": False, "locked_until": None, "attempts_left": 5}
    for bad, code in (("12345", "pin_format"), ("12a456", "pin_format"), ("111111", "pin_too_easy"),
                      ("123456", "pin_too_easy")):  # fmt: skip
        answer = client.post("/api/session/pin", headers=headers, json={"pin": bad})
        assert answer.status_code == 422 and answer.json()["error"]["code"] == code
    ok = client.post("/api/session/pin", headers=headers, json={"pin": PIN})
    assert ok.json()["pin_set"] and PIN not in ok.text


def test_changing_the_pin_needs_the_current_one(client) -> None:  # noqa: F811
    headers = session(client)
    url = "/api/session/pin"
    assert client.post(url, headers=headers, json={"pin": "135790"}).json()["error"]["code"] == (
        "wrong_pin"
    )
    changed = client.post(url, headers=headers, json={"pin": "135790", "current_pin": PIN})
    assert changed.status_code == 200
    # reset clears the session's actions, not its PIN
    client.post("/api/session/reset", headers=headers)
    assert client.get(url, headers=headers).json()["pin_set"]


def test_confirming_before_a_pin_is_set_asks_for_one(client, monkeypatch) -> None:  # noqa: F811
    headers = session(client, pin=None)
    action = first_c(client, headers, monkeypatch)
    no_pin = confirm(client, headers, action, **c_body(action))
    assert no_pin.status_code == 428 and no_pin.json()["error"]["code"] == "pin_not_set"


def test_level_b_needs_the_pin(client, monkeypatch) -> None:  # noqa: F811
    headers = session(client)
    action = known_transfer(client, headers, monkeypatch)
    assert confirm(client, headers, action).json()["error"]["code"] == "wrong_pin"
    done = confirm(client, headers, action, pin=PIN)
    assert done.status_code == 200 and done.json()["action"]["status"] == "done"
    assert not done.json()["action"]["requires_pin"]


def test_five_wrong_pins_lock_confirmation_for_five_minutes(client, monkeypatch) -> None:  # noqa: F811
    headers = session(client)
    action = known_transfer(client, headers, monkeypatch)
    for left in (4, 3, 2, 1):
        wrong = confirm(client, headers, action, pin="999998")
        assert wrong.json()["error"]["code"] == "wrong_pin"
        assert f"còn {left} lần" in wrong.json()["error"]["message_vi"]
    assert confirm(client, headers, action, pin="999998").status_code == 423
    locked = confirm(client, headers, action, pin=PIN)  # even the right PIN waits
    assert locked.status_code == 423 and locked.json()["error"]["code"] == "pin_locked"
    status = client.get("/api/session/pin", headers=headers).json()
    assert status["locked_until"] and status["attempts_left"] == 0
    later(monkeypatch, 290)  # the clock moves on from here; the lock lasts 300 s
    fresh = transfer(client, headers, 200_000, "Lan", "1112223334").json()
    assert confirm(client, headers, fresh, pin=PIN).status_code == 423
    later(monkeypatch, 15)
    assert confirm(client, headers, fresh, pin=PIN).status_code == 200


def test_a_right_pin_clears_earlier_mistakes(client, monkeypatch) -> None:  # noqa: F811
    headers = session(client)
    action = known_transfer(client, headers, monkeypatch)
    confirm(client, headers, action, pin="999998")
    assert confirm(client, headers, action, pin=PIN).status_code == 200
    assert client.get("/api/session/pin", headers=headers).json()["attempts_left"] == 5


def test_level_c_needs_reason_code_and_pin(client, monkeypatch) -> None:  # noqa: F811
    headers = session(client)
    action = first_c(client, headers, monkeypatch)
    assert action["requires_pin"]
    assert confirm(client, headers, action, **c_body(action)).json()["error"]["code"] == "wrong_pin"
    assert confirm(client, headers, action, **c_body(action), pin=PIN).status_code == 200


def test_level_a_runs_without_a_pin(client) -> None:  # noqa: F811
    headers = session(client, pin=None)
    action = client.post(
        "/api/actions", headers=headers, json={"type": "piggy_deposit", "amount": 50_000}
    ).json()
    assert action["level"] == "A" and action["status"] == "done" and not action["requires_pin"]
