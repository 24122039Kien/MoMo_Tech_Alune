"""
Runs the real demo flow against a running Alune API and fails on the first broken step.

    python scripts/smoke_test.py --url https://<backend>
    python scripts/smoke_test.py --url http://localhost:8000 --steps health personas

Unit tests mock the LLM, so they cannot show that the keys, the budget and the deployed
database work. This script can, from any network (02/12: "check from another machine").
From 04/12 to 11/12 the code must not change (rule 31.4) but this may run every day:
it only reads, and resets the demo session it created.

Steps fail on an error status, and also on an answer that is "successful" but empty or
degraded: a chat answered by the template means the LLM chain is down or out of budget.
Exit code 0 = every step passed.
"""

import argparse
import sys
import time

import httpx

STEPS = ("health", "personas", "session", "wallet", "chat", "scam", "transfer", "reset")

SCAM_MESSAGE = (
    "Vay online duyệt 5 phút, không cần thế chấp. Chuyển phí hồ sơ 500k vào "
    "STK 0123456789 để được giải ngân ngay hôm nay."
)


# A pasted message: read by rules, no model needed. Not a reported account (alune/policy.yaml)
TRANSFER_MESSAGE = "STK 1031234567 Vietcombank NGUYEN VAN A, ck giúp 250k tiền sách"


class SmokeTestFailure(Exception):
    pass


class SmokeTest:
    def __init__(
        self,
        base_url: str,
        persona: str = "p_an",
        question: str = "Mua tai nghe 1,8 triệu trả góp được không?",
        timeout: float = 60,
        allow_fallback: bool = False,
        transport: httpx.BaseTransport | None = None,
    ):
        root = base_url.rstrip("/")
        self.api = root if root.endswith("/api") else f"{root}/api"
        self.persona = persona
        self.question = question
        self.allow_fallback = allow_fallback
        self.client = httpx.Client(timeout=timeout, transport=transport)
        self.token: str | None = None

    # ----- helpers ----- #

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _call(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = self.client.request(
                method, f"{self.api}{path}", headers=self.headers, **kwargs
            )
        except httpx.HTTPError as e:
            raise SmokeTestFailure(f"{method} {path}: {type(e).__name__}: {e}") from e
        if response.status_code >= 400:
            raise SmokeTestFailure(f"{method} {path}: HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as e:
            raise SmokeTestFailure(f"{method} {path}: the body is not JSON") from e

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise SmokeTestFailure(message)

    # ----- steps ----- #

    def step_health(self) -> str:
        body = self._call("GET", "/health")
        self._require(body.get("ok") is True, "health: ok is not true")
        return f"version {body.get('version')}, ml_impl={body.get('ml_impl')}"

    def step_personas(self) -> str:
        body = self._call("GET", "/personas")
        ids = [p.get("persona_id") for p in body] if isinstance(body, list) else []
        self._require(self.persona in ids, f"personas: {self.persona} missing from {ids}")
        return f"{len(ids)} personas"

    def step_session(self) -> str:
        body = self._call("POST", "/session", json={"persona_id": self.persona})
        self.token = body.get("token")
        self._require(bool(self.token), "session: no token")
        return f"session for {self.persona}"

    def step_wallet(self) -> str:
        body = self._call("GET", "/wallet")
        self._require(isinstance(body.get("balance"), int), "wallet: balance is not an int")
        return f"balance {body['balance']:,} VND"

    def step_chat(self) -> str:
        body = self._call("POST", "/chat", json={"message": self.question})
        blocks = body.get("answer_blocks") or []
        self._require(
            any((b.get("text") or "").strip() for b in blocks), "chat: empty answer_blocks"
        )
        meta = body.get("meta") or {}
        if meta.get("fallback") and not self.allow_fallback:
            raise SmokeTestFailure(
                "chat: answered by the template (LLM chain down or daily budget spent)"
            )
        plan = body.get("plan") or {}
        self._require(
            bool(plan.get("summary_vi")) and bool(plan.get("steps")),
            "chat: a purchase question got no plan (summary and dated steps)",
        )
        grounded = f"{meta.get('claims_grounded', '?')}/{meta.get('claims_total', '?')}"
        return (
            f"{len(blocks)} blocks, grounded {grounded}, plan of {len(plan['steps'])} steps, "
            f"{meta.get('latency_ms', '?')} ms"
        )

    def step_scam(self) -> str:
        body = self._call("POST", "/scam/check", json={"text": SCAM_MESSAGE})
        self._require(body.get("risk") == "high", f"scam: risk is {body.get('risk')}, not high")
        for signal in body.get("signals") or []:
            self._require(
                signal.get("quote", "") in SCAM_MESSAGE,
                f"scam: quote {signal.get('quote')!r} is not in the message",
            )
        return f"{body.get('scam_type')}, {len(body.get('signals') or [])} signals"

    def step_transfer(self) -> str:
        body = self._call("POST", "/transfer/scan", json={"text": TRANSFER_MESSAGE})
        self._require(
            (body.get("amount"), body.get("recipient_account")) == (250_000, "1031234567"),
            f"transfer: read {body.get('amount')} to {body.get('recipient_account')}",
        )
        action = body.get("action") or {}
        self._require(
            action.get("status") == "pending" and action.get("level") in ("B", "C"),
            f"transfer: action {action.get('status')} at level {action.get('level')}",
        )
        self._call("POST", f"/actions/{action['action_id']}/cancel")  # nothing is sent
        return f"read by {body.get('reader')}, level {action['level']}, cancelled"

    def step_reset(self) -> str:
        self._call("POST", "/session/reset")
        return "demo session reset"

    # ----- run ----- #

    def run(self, steps: list[str]) -> bool:
        ok = True
        for number, name in enumerate(steps, 1):
            started = time.monotonic()
            try:
                detail = getattr(self, f"step_{name}")()
            except SmokeTestFailure as e:
                print(f"[{number}/{len(steps)}] FAIL {name}: {e}")
                ok = False
                break
            elapsed = time.monotonic() - started
            print(f"[{number}/{len(steps)}] ok   {name} ({elapsed:.1f}s): {detail}")
        self.client.close()
        return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test of a running Alune API")
    parser.add_argument("--url", required=True, help="backend root, e.g. https://api.example")
    parser.add_argument("--persona", default="p_an")
    parser.add_argument("--steps", nargs="+", choices=STEPS, default=list(STEPS))
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument(
        "--allow-fallback", action="store_true", help="accept a template answer from /chat"
    )
    args = parser.parse_args()

    steps = list(args.steps)
    # Everything after "session" needs its token
    needs_session = ("wallet", "chat", "scam", "transfer", "reset")
    if any(s in steps for s in needs_session) and "session" not in steps:
        steps.insert(0, "session")
    smoke = SmokeTest(
        args.url, args.persona, timeout=args.timeout, allow_fallback=args.allow_fallback
    )
    return 0 if smoke.run(steps) else 1


if __name__ == "__main__":
    sys.exit(main())
