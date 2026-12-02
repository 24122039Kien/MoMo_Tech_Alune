"""
The LLM gateway against fake providers (httpx.MockTransport): key rotation, quota vs rate
limit, retries, fallback to the next link, circuit breaker, budget and the template.
No test reaches a real provider (see conftest.py).
"""

import asyncio
import json
import logging
import time
import unicodedata
from datetime import date
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel

from alune.llm.providers import ChatRequest, Gateway, Link
from alune.llm.providers import gateway as gateway_module
from alune.llm.providers.failures import FailureKind, classify
from alune.llm.providers.gateway import Provider
from alune.llm.providers.keypool import QUOTA_COOLDOWN_S, CircuitBreaker, KeyPool
from alune.llm.providers.openai_compat import (
    OpenAICompatAdapter,
    ProviderConfig,
    build_body,
    clean_message,
    strict_schema,
)
from alune.llm.providers.pricing import DailyBudget, Price
from alune.llm.providers.registry import build_gateway, get_gateway, reload_gateway
from alune.llm.text import contains_fact, fact_recall

# ----- fake providers ----- #


def completion(content: str | None = "xin chào", tool_calls=None, tokens=(100, 20)) -> dict:
    message: dict = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "choices": [{"message": message}],
        "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]},
    }


class FakeHosts:
    """Answers queued per host: a dict (200 JSON), an httpx.Response or an exception."""

    def __init__(self, **queues):
        self.queues = {host: list(answers) for host, answers in queues.items()}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.queues[request.url.host].pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx.Response):
            return answer
        return httpx.Response(200, json=answer)

    def sent_to(self, host: str) -> list[httpx.Request]:
        return [r for r in self.requests if r.url.host == host]

    def keys_used(self, host: str) -> list[str]:
        return [r.headers.get("authorization", "") for r in self.sent_to(host)]


def make_provider(name, host, fake, keys=("k1",), **config) -> Provider:
    cfg = ProviderConfig(name=name, base_url=f"https://{host}/v1", api_keys=list(keys), **config)
    return Provider(
        adapter=OpenAICompatAdapter(cfg, transport=httpx.MockTransport(fake)),
        keys=KeyPool(list(keys)),
        breaker=CircuitBreaker(),
    )


class Sleeps:
    def __init__(self):
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def make_gateway(fake, chain=("a:model-a", "b:model-b", "template"), keys_a=("k1",), **kw):
    sleeps = Sleeps()
    gateway = Gateway(
        providers={
            "a": make_provider("a", "a.test", fake, keys=keys_a),
            "b": make_provider("b", "b.test", fake),
        },
        roles={"composer": [Link.parse(t) for t in chain]},
        sleep=sleeps,
        **kw,
    )
    return gateway, sleeps


def chat(gateway, request=None):
    request = request or ChatRequest(messages=[{"role": "user", "content": "mua laptop 15tr"}])
    return asyncio.run(gateway.chat("composer", request))


def status(code: int, body=None, headers=None) -> httpx.Response:
    return httpx.Response(code, json=body or {"error": {"message": "x"}}, headers=headers)


# ----- happy path ----- #


def test_answer_with_tokens_cost_and_body() -> None:
    fake = FakeHosts(**{"a.test": [completion(tokens=(1_000_000, 0))]})
    gateway, _ = make_gateway(fake, prices={"a:model-a": Price(2.0, 10.0)})
    result = chat(gateway)

    assert result.content == "xin chào"
    assert (result.provider, result.model) == ("a", "model-a")
    assert result.input_tokens == 1_000_000
    assert result.cost_usd == pytest.approx(2.0)
    body = json.loads(fake.requests[0].content)
    assert body["model"] == "model-a"
    assert body["messages"][0]["content"] == "mua laptop 15tr"
    assert fake.requests[0].headers["authorization"] == "Bearer k1"


def test_tool_calls_are_passed_through() -> None:
    call = {
        "id": "call_1",
        "type": "function",
        "function": {"name": "score_user", "arguments": "{}"},
    }
    fake = FakeHosts(**{"a.test": [completion(content=None, tool_calls=[call])]})
    gateway, _ = make_gateway(fake)
    tools = [{"type": "function", "function": {"name": "score_user", "parameters": {}}}]
    result = chat(gateway, ChatRequest(messages=[{"role": "user", "content": "x"}], tools=tools))

    assert result.tool_calls == [call]
    assert json.loads(fake.requests[0].content)["tools"] == tools


# ----- keys ----- #


def test_rate_limited_key_hands_over_to_the_next_key() -> None:
    fake = FakeHosts(**{"a.test": [status(429, headers={"Retry-After": "7"}), completion()]})
    gateway, sleeps = make_gateway(fake, keys_a=("k1", "k2"))
    result = chat(gateway)

    assert result.provider == "a"
    assert fake.keys_used("a.test") == ["Bearer k1", "Bearer k2"]
    assert sleeps.calls == []  # another key is better than waiting


def test_spent_quota_rests_the_key_for_later_requests() -> None:
    quota = status(429, {"error": {"code": "insufficient_quota", "message": "x"}})
    fake = FakeHosts(**{"a.test": [quota, completion(), completion()]})
    gateway, _ = make_gateway(fake, keys_a=("k1", "k2"))
    chat(gateway)
    chat(gateway)

    # k1 is not tried again on the second request
    assert fake.keys_used("a.test") == ["Bearer k1", "Bearer k2", "Bearer k2"]


def test_wrong_key_is_switched_off() -> None:
    fake = FakeHosts(**{"a.test": [status(401), completion(), completion()]})
    gateway, _ = make_gateway(fake, keys_a=("bad", "good"))
    chat(gateway)
    chat(gateway)
    assert fake.keys_used("a.test") == ["Bearer bad", "Bearer good", "Bearer good"]


def test_all_keys_out_moves_to_the_next_provider() -> None:
    fake = FakeHosts(**{"a.test": [status(429), status(429)], "b.test": [completion("từ b")]})
    gateway, _ = make_gateway(fake, keys_a=("k1", "k2"))
    result = chat(gateway)
    assert result.content == "từ b"
    assert "a:model-a no usable key" in result.skipped


# ----- provider failures ----- #


def test_overload_is_retried_with_backoff_then_falls_back() -> None:
    fake = FakeHosts(**{"a.test": [status(503)] * 3, "b.test": [completion("từ b")]})
    gateway, sleeps = make_gateway(fake, retries=3, max_wait_s=100)
    result = chat(gateway)

    assert result.provider == "b"
    assert len(fake.sent_to("a.test")) == 3
    assert len(sleeps.calls) == 2
    assert "a:model-a overloaded" in result.skipped


def test_overload_recovers_on_the_same_model() -> None:
    fake = FakeHosts(**{"a.test": [status(503), completion()]})
    gateway, sleeps = make_gateway(fake, max_wait_s=100)
    assert chat(gateway).provider == "a"
    assert len(sleeps.calls) == 1


def test_wait_budget_is_not_exceeded() -> None:
    fake = FakeHosts(
        **{"a.test": [status(503, headers={"Retry-After": "30"})], "b.test": [completion()]}
    )
    gateway, sleeps = make_gateway(fake, max_wait_s=8)
    assert chat(gateway).provider == "b"
    assert sleeps.calls == []


def test_timeout_is_not_retried_on_the_same_model() -> None:
    fake = FakeHosts(**{"a.test": [httpx.ReadTimeout("slow")], "b.test": [completion()]})
    gateway, sleeps = make_gateway(fake)
    result = chat(gateway)
    assert result.provider == "b"
    assert len(fake.sent_to("a.test")) == 1
    assert sleeps.calls == []


def test_unreachable_host_skips_its_other_models() -> None:
    down = httpx.ConnectError("refused")
    fake = FakeHosts(**{"a.test": [down, down], "b.test": [completion()]})
    gateway, _ = make_gateway(
        fake, chain=("a:model-a", "a:model-a2", "b:model-b", "template"), retries=2, max_wait_s=100
    )
    result = chat(gateway)
    assert result.provider == "b"
    assert len(fake.sent_to("a.test")) == 2  # model-a2 never asked
    assert "a:model-a2 host unreachable" in result.skipped


def test_rejected_request_goes_to_the_next_link_without_retry() -> None:
    fake = FakeHosts(**{"a.test": [status(400)], "b.test": [completion()]})
    gateway, sleeps = make_gateway(fake)
    result = chat(gateway)
    assert result.provider == "b"
    assert "a:model-a rejected (400)" in result.skipped
    assert sleeps.calls == []


def test_error_body_with_status_200_goes_to_the_next_link() -> None:
    fake = FakeHosts(**{"a.test": [{"error": "oops"}], "b.test": [completion()]})
    gateway, _ = make_gateway(fake)
    assert chat(gateway).provider == "b"


def test_circuit_opens_after_repeated_failures() -> None:
    timeouts = [httpx.ReadTimeout("slow")] * 3
    fake = FakeHosts(**{"a.test": timeouts, "b.test": [completion()] * 4})
    gateway, _ = make_gateway(fake)
    for _ in range(4):
        chat(gateway)
    # 3 timeouts open the circuit: the 4th request does not wait for provider a
    assert len(fake.sent_to("a.test")) == 3
    assert len(fake.sent_to("b.test")) == 4


def test_circuit_reopens_at_once_when_the_trial_fails() -> None:
    now = [0.0]
    breaker = CircuitBreaker(threshold=3, open_s=60, clock=lambda: now[0])
    timeout = classify(httpx.ReadTimeout("slow"))
    for _ in range(3):
        breaker.record_failure(timeout)
    assert not breaker.allow()

    now[0] = 61  # half-open: one trial, and it fails
    assert breaker.allow()
    breaker.record_failure(timeout)
    assert not breaker.allow()

    now[0] = 122  # the next trial succeeds: closed, back to needing 3 failures
    breaker.record_success()
    breaker.record_failure(timeout)
    assert breaker.allow()


# ----- deadline ----- #


def with_deadline(seconds: float) -> ChatRequest:
    return ChatRequest(
        messages=[{"role": "user", "content": "x"}], deadline=time.monotonic() + seconds
    )


def test_no_call_starts_when_the_deadline_is_too_close() -> None:
    fake = FakeHosts()
    gateway, _ = make_gateway(fake)
    result = chat(gateway, with_deadline(0.5))
    assert result.is_template and "deadline" in result.skipped
    assert fake.requests == []


def test_call_timeout_is_cut_to_the_time_left() -> None:
    fake = FakeHosts(**{"a.test": [completion()]})
    gateway, _ = make_gateway(fake)  # provider timeout: 20 s
    chat(gateway, with_deadline(5))
    read_timeout = fake.requests[0].extensions["timeout"]["read"]
    assert 0 < read_timeout <= 5


def test_timeout_cut_short_by_the_deadline_does_not_open_the_circuit() -> None:
    slow = [httpx.ReadTimeout("cut")] * 4
    fake = FakeHosts(**{"a.test": slow, "b.test": [completion()] * 4})
    gateway, _ = make_gateway(fake)
    for _ in range(4):
        assert chat(gateway, with_deadline(5)).provider == "b"
    # Our deadline cut every call short: provider a is still asked each time
    assert len(fake.sent_to("a.test")) == 4


def test_no_wait_that_would_end_past_the_deadline() -> None:
    busy = status(503, headers={"Retry-After": "3"})
    fake = FakeHosts(**{"a.test": [busy], "b.test": [completion()]})
    gateway, sleeps = make_gateway(fake, max_wait_s=100)
    assert chat(gateway, with_deadline(3.5)).provider == "b"
    assert sleeps.calls == []


def test_time_spent_by_the_failed_call_counts_before_waiting(monkeypatch) -> None:
    # Deadline 3 s; the provider takes 2.8 s and then answers 503, Retry-After 1.5.
    # Waiting would end at 4.3 s, past the deadline: answer with the template instead.
    now = [100.0]
    monkeypatch.setattr(gateway_module.time, "monotonic", lambda: now[0])

    def slow_busy(request: httpx.Request) -> httpx.Response:
        now[0] += 2.8
        return status(503, headers={"Retry-After": "1.5"})

    gateway, sleeps = make_gateway(slow_busy, max_wait_s=100)
    request = ChatRequest(messages=[{"role": "user", "content": "x"}], deadline=now[0] + 3)
    result = chat(gateway, request)

    assert sleeps.calls == []
    assert result.is_template and "deadline" in result.skipped


# ----- connections and messages ----- #


def test_one_client_per_provider_is_reused_then_closed() -> None:
    fake = FakeHosts(**{"a.test": [completion(), completion()]})
    gateway, _ = make_gateway(fake)
    adapter = gateway.providers["a"].adapter
    request = ChatRequest(messages=[{"role": "user", "content": "x"}])

    async def two_calls_then_close():
        await gateway.chat("composer", request)
        first = adapter._client
        await gateway.chat("composer", request)
        assert adapter._client is first
        await gateway.aclose()
        return first

    client = asyncio.run(two_calls_then_close())
    assert client.is_closed


def test_client_of_an_ended_event_loop_is_closed() -> None:
    fake = FakeHosts(**{"a.test": [completion(), completion()]})
    gateway, _ = make_gateway(fake)
    adapter = gateway.providers["a"].adapter
    chat(gateway)  # asyncio.run: its loop ends here
    first = adapter._client
    chat(gateway)  # a new loop needs a new client
    assert adapter._client is not first
    assert first.is_closed


def test_reload_closes_the_old_gateway_after_the_grace_period() -> None:
    async def reload_twice():
        old = get_gateway()
        old_adapter = next(iter(old.providers.values())).adapter
        old_client = await old_adapter._get_client()
        new = await reload_gateway(grace_s=0)
        assert new is get_gateway() and new is not old
        assert not old_client.is_closed  # running requests may still use it
        await asyncio.sleep(0.01)  # the grace period ends
        return old_client

    assert asyncio.run(reload_twice()).is_closed


def test_provider_specific_fields_are_dropped_from_the_message() -> None:
    call = {
        "index": 0,
        "id": "call_1",
        "type": "function",
        "function": {"name": "score_user", "arguments": "{}"},
    }
    answer = completion(content=None, tool_calls=[call])
    answer["choices"][0]["message"].update(refusal=None, reasoning_content="...")
    fake = FakeHosts(**{"a.test": [answer]})
    gateway, _ = make_gateway(fake)
    message = chat(gateway).message

    assert set(message) == {"role", "content", "tool_calls"}
    assert message["tool_calls"] == [
        {"id": "call_1", "type": "function", "function": {"name": "score_user", "arguments": "{}"}}
    ]


# ----- template ----- #


def test_everything_down_ends_with_the_template() -> None:
    fake = FakeHosts(**{"a.test": [status(400)], "b.test": [status(400)]})
    gateway, _ = make_gateway(fake)
    result = chat(gateway)
    assert result.is_template
    assert result.content is None


def test_disabled_never_calls_the_network() -> None:
    fake = FakeHosts()
    gateway, _ = make_gateway(fake, disabled=True)
    assert chat(gateway).is_template
    assert fake.requests == []


def test_spent_budget_answers_with_the_template() -> None:
    fake = FakeHosts(**{"a.test": [completion(tokens=(1_000_000, 0))]})
    budget = DailyBudget(1.0)
    gateway, _ = make_gateway(fake, prices={"a:model-a": Price(2.0, 0)}, budget=budget)

    assert chat(gateway).provider == "a"
    assert budget.spent_usd == pytest.approx(2.0)
    result = chat(gateway)
    assert result.is_template and "budget" in result.skipped
    assert len(fake.requests) == 1


def test_budget_starts_again_the_next_day() -> None:
    days = iter([date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 2)])
    budget = DailyBudget(1.0, today=lambda: next(days))
    budget.add(5.0)
    assert budget.spent_usd == 0.0  # read on 2/12


def test_unknown_role_is_a_programming_error() -> None:
    gateway, _ = make_gateway(FakeHosts())
    with pytest.raises(ValueError, match="unknown LLM role"):
        asyncio.run(gateway.chat("nope", ChatRequest(messages=[])))


# ----- structured output ----- #


class Decision(BaseModel):
    status: str
    months: int


def test_invalid_json_is_asked_once_more() -> None:
    valid = completion('{"status": "approve", "months": 3}')
    fake = FakeHosts(**{"a.test": [completion("không phải json"), valid]})
    gateway, _ = make_gateway(fake)
    request = ChatRequest(messages=[{"role": "user", "content": "x"}], response_schema=Decision)
    result = chat(gateway, request)
    assert result.parsed == Decision(status="approve", months=3)


def test_invalid_json_twice_moves_on() -> None:
    fake = FakeHosts(
        **{
            "a.test": [completion("{}"), completion("{}")],
            "b.test": [completion('```json\n{"status": "wait", "months": 0}\n```')],
        }
    )
    gateway, _ = make_gateway(fake)
    request = ChatRequest(messages=[{"role": "user", "content": "x"}], response_schema=Decision)
    result = chat(gateway, request)
    assert result.provider == "b"
    assert result.parsed == Decision(status="wait", months=0)


def test_strict_schema_closes_every_object() -> None:
    class Inner(BaseModel):
        amount: int = 0

    class Outer(BaseModel):
        inner: Inner
        note: str | None = None

    schema = strict_schema(Outer.model_json_schema())
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["inner", "note"]
    assert schema["$defs"]["Inner"]["required"] == ["amount"]
    assert "default" not in json.dumps(schema)


def test_json_object_mode_puts_the_schema_in_the_prompt() -> None:
    config = ProviderConfig(name="g", base_url="https://g.test/v1", structured_output="json_object")
    request = ChatRequest(
        messages=[{"role": "user", "content": "x"}], response_schema=Decision, temperature=0
    )
    body = build_body(config, "m", request)
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][0]["role"] == "system"
    assert "months" in body["messages"][0]["content"]
    assert body["temperature"] == 0
    assert request.messages == [{"role": "user", "content": "x"}]  # caller's list untouched


def test_temperature_is_omitted_for_providers_that_refuse_it() -> None:
    config = ProviderConfig(name="c", base_url="https://c.test/v1", send_temperature=False)
    body = build_body(config, "m", ChatRequest(messages=[], temperature=0.2))
    assert "temperature" not in body


# ----- logs ----- #


def test_logs_never_hold_the_prompt_or_the_key(caplog) -> None:
    fake = FakeHosts(**{"a.test": [status(503), completion("bí mật trả lời")]})
    gateway, _ = make_gateway(fake, keys_a=("sk-secret",), max_wait_s=100)
    request = ChatRequest(messages=[{"role": "user", "content": "STK 0123456789"}])
    with caplog.at_level(logging.INFO, logger="alune.llm"):
        chat(gateway, request)
    text = caplog.text
    assert "llm_call" in text and "outcome=overloaded" in text and "outcome=ok" in text
    for secret in ("0123456789", "sk-secret", "bí mật"):
        assert secret not in text


# ----- failure classification ----- #


def _http_error(response: httpx.Response) -> httpx.HTTPStatusError:
    response.request = httpx.Request("POST", "https://x.test")
    return httpx.HTTPStatusError("x", request=response.request, response=response)


def test_gemini_daily_quota_is_quota_not_rate_limit() -> None:
    body = [
        {
            "error": {
                "code": 429,
                "details": [
                    {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel"}]}
                ],
            }
        }
    ]
    failure = classify(_http_error(httpx.Response(429, json=body)))
    assert failure.kind is FailureKind.QUOTA


def test_gemini_retry_delay_is_read() -> None:
    body = {"error": {"details": [{"retryDelay": "12s"}]}}
    failure = classify(_http_error(httpx.Response(429, json=body)))
    assert (failure.kind, failure.retry_after) == (FailureKind.RATE_LIMIT, 12.0)


def test_payment_required_and_unknown_errors() -> None:
    assert classify(_http_error(httpx.Response(402))).kind is FailureKind.QUOTA
    assert classify(_http_error(httpx.Response(404))) is None
    assert classify(ValueError("bug")) is None


def test_quota_key_comes_back_after_the_cooldown() -> None:
    now = [0.0]
    pool = KeyPool(["k1"], clock=lambda: now[0])
    index, _ = pool.acquire()
    pool.report(index, classify(_http_error(httpx.Response(402))))
    assert pool.acquire() is None
    now[0] = QUOTA_COOLDOWN_S + 1
    assert pool.acquire() == (0, "k1")


def test_quota_rests_the_key_for_that_model_only() -> None:
    pool = KeyPool(["k1"])
    index, _ = pool.acquire("strong")
    pool.report(index, classify(_http_error(httpx.Response(402))), "strong")
    assert pool.acquire("strong") is None
    assert pool.acquire("lite") == (0, "k1")


def test_a_refused_key_is_off_for_every_model() -> None:
    pool = KeyPool(["k1"])
    pool.report(0, classify(_http_error(httpx.Response(401))), "strong")
    assert pool.acquire("lite") is None


# ----- registry ----- #

YAML = """
providers:
  a: { base_url: https://a.test/v1, api_key_envs: [A_KEY_1, A_KEY_2] }
  nokey: { base_url: https://n.test/v1, api_key_envs: [N_KEY_1] }
  local: { base_url: http://localhost:11434/v1, requires_key: false }
roles:
  composer: [a:model-a, nokey:m, local:llama3.1:8b, template]
pricing_usd_per_1m:
  "a:model-a": { in: 1.0, out: 2.0 }
"""


def write_yaml(tmp_path: Path, text: str = YAML) -> Path:
    path = tmp_path / "providers.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_registry_builds_providers_that_have_keys(tmp_path) -> None:
    gateway = build_gateway(write_yaml(tmp_path), env={"A_KEY_1": "x", "A_KEY_2": " "})
    assert set(gateway.providers) == {"a", "local"}
    assert gateway.providers["a"].keys.keys == ["x"]
    assert [link.label for link in gateway.roles["composer"]] == [
        "a:model-a",
        "nokey:m",
        "local:llama3.1:8b",
        "template",
    ]
    assert gateway.prices["a:model-a"] == Price(1.0, 2.0)


def test_role_override_from_env_always_ends_with_template(tmp_path) -> None:
    env = {"A_KEY_1": "x", "LLM_ROLE_COMPOSER": "a:other-model"}
    gateway = build_gateway(write_yaml(tmp_path), env=env)
    assert [link.label for link in gateway.roles["composer"]] == ["a:other-model", "template"]


def test_empty_role_override_keeps_the_yaml_chain(tmp_path) -> None:
    env = {"A_KEY_1": "x", "LLM_ROLE_COMPOSER": " , "}
    gateway = build_gateway(write_yaml(tmp_path), env=env)
    assert gateway.roles["composer"][0].label == "a:model-a"


def test_reloading_the_gateway_keeps_the_day_spend() -> None:
    get_gateway().budget.add(1.25)
    spent = get_gateway().budget.spent_usd
    get_gateway.cache_clear()  # what a reload does
    assert get_gateway().budget.spent_usd == pytest.approx(spent)


def test_chain_without_template_is_refused(tmp_path) -> None:
    bad = YAML.replace(", template]", "]")
    with pytest.raises(ValueError, match="must end with 'template'"):
        build_gateway(write_yaml(tmp_path, bad), env={})


def test_shipped_yaml_is_valid() -> None:
    gateway = build_gateway(env={})  # no keys: every provider but local is skipped
    assert {"router", "subagent", "composer", "judge"} <= set(gateway.roles)
    assert all(chain[-1].label == "template" for chain in gateway.roles.values())


# ----- text helpers (verifier, eval) ----- #


def test_contains_fact_matches_whole_numbers_only() -> None:
    assert contains_fact("Trả 3 kỳ, mỗi kỳ 600.000đ", "600.000đ")
    assert not contains_fact("Hạn mức 15 triệu", "5 triệu")
    assert not contains_fact("Lãi 1,5%", "5%")
    decomposed = unicodedata.normalize("NFD", "Tiết kiệm")
    assert contains_fact(f"Bạn nên {decomposed} trước", "tiết kiệm")
    assert fact_recall("a b", ["a", "c"]) == 0.5
    assert fact_recall("a", []) is None
    assert fact_recall("tích lũy dần", ["tiết kiệm|tích lũy"]) == 1.0  # either way


def test_each_model_has_its_own_circuit_breaker() -> None:
    provider = Provider(adapter=None, keys=KeyPool(["k"]), breaker=CircuitBreaker(threshold=1))
    provider.breaker_for("strong").record_failure(classify(httpx.ReadTimeout("slow")))
    assert not provider.breaker_for("strong").allow()
    assert provider.breaker_for("lite").allow()


def test_tool_call_signature_goes_back_only_to_providers_that_take_it() -> None:
    signature = {"google": {"thought_signature": "abc"}}
    call = {"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}}
    answer = clean_message({"tool_calls": [call | {"extra_content": signature}]})
    assert answer["tool_calls"][0]["extra_content"] == signature

    request = ChatRequest(messages=[{"role": "user", "content": "x"}, answer])
    gemini = ProviderConfig("gemini", "https://g.example/v1", keeps_tool_call_extra=True)
    other = ProviderConfig("other", "https://o.example/v1")
    assert build_body(gemini, "m", request)["messages"][1]["tool_calls"][0]["extra_content"]
    assert "extra_content" not in build_body(other, "m", request)["messages"][1]["tool_calls"][0]
    assert answer["tool_calls"][0]["extra_content"] == signature  # the history is untouched
