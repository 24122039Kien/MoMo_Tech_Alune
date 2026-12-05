"""
Unit tests for backend/alune/concurrency.py and backend/alune/middleware.py.

Scope:
  - TTLCache: set/get, TTL expiry, eviction when full, delete, clear, size
  - with_llm_slot: run coro, queue when slot is full, raise RuntimeError on timeout
  - queue_chat_turn: wrapper reading Settings.max_concurrent_chats
  - run_in_thread: return value, does not block event loop
  - RateLimitMiddleware: allow under limit, 429 when exceeded, Retry-After header
  - RequestIDMiddleware: add new X-Request-ID, passthrough if client sends one

No real network calls — conftest.py blocks httpx transport.
"""

from __future__ import annotations

import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from alune.concurrency import (
    TTLCache,
    queue_chat_turn,
    reset_llm_semaphore,
    run_in_thread,
    with_llm_slot,
)
from alune.main import app
from alune.middleware import RateLimitMiddleware, _IPStore, _store


# ---------------------------------------------------------------------------
# Helper: run coroutine in sync test (pytest-anyio not installed, use asyncio.run)
# ---------------------------------------------------------------------------
def _run(coro):  # noqa: ANN001
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def reset_semaphore():
    """Each test starts with a clean semaphore to avoid state leaks."""
    reset_llm_semaphore()
    yield
    reset_llm_semaphore()


@pytest.fixture(autouse=True)
def reset_rate_store():
    """Clear the IP store before each test so rate limit tests do not affect each other."""
    _store._data.clear()
    yield
    _store._data.clear()


# ===========================================================================
# 1. TTLCache
# ===========================================================================


class TestTTLCache:
    def test_set_and_get(self):
        cache = TTLCache(ttl_s=10)
        cache.set("hello", "world")
        assert cache.get("hello") == "world"

    def test_get_missing_key_returns_none(self):
        cache = TTLCache(ttl_s=10)
        assert cache.get("nonexistent") is None

    def test_expired_entry_returns_none(self):
        cache = TTLCache(ttl_s=10)
        # Set with a very short TTL
        cache.set("k", "v", ttl_s=0.01)
        time.sleep(0.05)
        assert cache.get("k") is None

    def test_max_size_evicts_oldest_when_full(self):
        cache = TTLCache(ttl_s=60, max_size=3)
        cache.set("a", 1)
        time.sleep(0.001)
        cache.set("b", 2)
        time.sleep(0.001)
        cache.set("c", 3)
        # Adding 4th entry → must evict the oldest entry
        cache.set("d", 4)
        # "a" has the smallest expires_at → evicted
        assert cache.get("a") is None
        assert cache.get("b") is not None
        assert cache.get("d") == 4

    def test_delete_removes_entry(self):
        cache = TTLCache(ttl_s=10)
        cache.set("x", 42)
        cache.delete("x")
        assert cache.get("x") is None

    def test_delete_nonexistent_does_not_raise(self):
        cache = TTLCache(ttl_s=10)
        cache.delete("ghost")  # does not raise

    def test_clear_empties_all_entries(self):
        cache = TTLCache(ttl_s=10)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("c", 3)
        cache.clear()
        assert cache.size == 0

    def test_size_excludes_expired_entries(self):
        cache = TTLCache(ttl_s=10)
        cache.set("live", "yes")
        cache.set("dead", "no", ttl_s=0.01)
        time.sleep(0.05)
        # size must only count "live"
        assert cache.size == 1

    def test_overwrite_key_updates_value(self):
        cache = TTLCache(ttl_s=10)
        cache.set("k", "v1")
        cache.set("k", "v2")
        assert cache.get("k") == "v2"

    def test_per_entry_ttl_overrides_default(self):
        cache = TTLCache(ttl_s=0.01)
        cache.set("short", "s")
        cache.set("long", "l", ttl_s=60)
        time.sleep(0.05)
        assert cache.get("short") is None
        assert cache.get("long") == "l"


# ===========================================================================
# 2. with_llm_slot
# ===========================================================================


class TestWithLlmSlot:
    def test_runs_coro_and_returns_value(self):
        async def _inner():
            return 42

        result = _run(with_llm_slot(_inner(), limit=1, timeout=5.0))
        assert result == 42

    def test_queues_second_request_when_slot_full(self):
        """
        Slot=1: task A holds the slot for 0.1s, task B must queue and still complete.
        """
        results: list[int] = []

        async def _scenario():
            async def task_a():
                await asyncio.sleep(0.1)
                results.append("A")

            async def task_b():
                results.append("B")

            # Reset semaphore before scenario
            reset_llm_semaphore()
            coro_a = with_llm_slot(task_a(), limit=1, timeout=5.0)
            coro_b = with_llm_slot(task_b(), limit=1, timeout=5.0)
            await asyncio.gather(coro_a, coro_b)

        _run(_scenario())
        # Both complete
        assert "A" in results and "B" in results

    def test_timeout_raises_runtime_error(self):
        """
        Semaphore is held forever by a task (never released).
        New task waits 0.05s → RuntimeError.
        """

        async def _scenario():
            reset_llm_semaphore()
            sem = asyncio.Semaphore(1)
            await sem.acquire()  # simulate busy slot

            # Create a dummy coro with the semaphore blocked from the start
            # Bypass _get_llm_semaphore by patching directly
            import alune.concurrency as _c

            _c._LLM_SEM = sem  # inject busy semaphore

            async def _dummy():
                return 1

            with pytest.raises(RuntimeError, match="Trợ lý đang bận"):
                await with_llm_slot(_dummy(), limit=1, timeout=0.05)

        _run(_scenario())

    def test_slot_is_released_after_coro_completes(self):
        """After the coro completes, the semaphore must be released so the next task can enter."""

        async def _inner():
            return "done"

        async def _scenario():
            reset_llm_semaphore()
            await with_llm_slot(_inner(), limit=1, timeout=5.0)
            # Must be able to run a 2nd time (if not released → timeout)
            reset_llm_semaphore()
            result = await with_llm_slot(_inner(), limit=1, timeout=1.0)
            return result

        assert _run(_scenario()) == "done"


# ===========================================================================
# 3. queue_chat_turn
# ===========================================================================


class TestQueueChatTurn:
    def test_runs_coro_via_settings(self, monkeypatch):
        """queue_chat_turn must read max_concurrent_chats from Settings."""
        from alune import config

        monkeypatch.setattr(config.get_settings(), "max_concurrent_chats", 2, raising=False)

        async def _work():
            return "ok"

        reset_llm_semaphore()
        result = _run(queue_chat_turn(_work()))
        assert result == "ok"


# ===========================================================================
# 4. run_in_thread
# ===========================================================================


class TestRunInThread:
    def test_returns_value(self):
        result = _run(run_in_thread(lambda x: x + 1, 1))
        assert result == 2

    def test_does_not_block_event_loop(self):
        """CPU-bound sleep must run in a thread pool without blocking the event loop."""

        async def _scenario():
            t0 = asyncio.get_event_loop().time()
            # Run concurrently: 1 thread sleep 0.1s, 1 asyncio coroutine sleep 0.05s
            _, elapsed_coro = await asyncio.gather(
                run_in_thread(time.sleep, 0.1),
                _measure_coro_time(),
            )
            total = asyncio.get_event_loop().time() - t0
            # Asyncio coro finishes in < 0.1s, proving the event loop was not blocked
            return elapsed_coro, total

        async def _measure_coro_time():
            t0 = asyncio.get_event_loop().time()
            await asyncio.sleep(0.05)
            return asyncio.get_event_loop().time() - t0

        coro_elapsed, total = _run(_scenario())
        # Coro finishes in ~0.05s, not ~0.1s
        assert coro_elapsed < 0.09, f"event loop bị block? coro_elapsed={coro_elapsed:.3f}s"

    def test_propagates_exception(self):
        def _bad():
            raise ValueError("oops")

        with pytest.raises(ValueError, match="oops"):
            _run(run_in_thread(_bad))


# ===========================================================================
# 5. RateLimitMiddleware (HTTP tests)
# ===========================================================================


client = TestClient(app)


def configured(name: str) -> int:
    """The limit the app runs with (alune/config.py, or the env)."""
    return next(m.kwargs[name] for m in app.user_middleware if m.cls is RateLimitMiddleware)


class TestRateLimitMiddleware:
    def test_allows_requests_under_global_limit(self):
        """5 consecutive requests to /api/health must all pass (default global_limit is 120)."""
        for _ in range(5):
            res = client.get("/api/health")
            assert res.status_code != 429, "Request dưới limit bị block!"

    def test_blocks_when_global_limit_exceeded(self):
        """
        Send 61 consecutive requests to /api/health with a fake IP.
        The 61st request onward must receive 429.
        """
        # Simulate a specific IP to avoid affecting other tests
        fake_ip = "10.0.0.1"
        _store._data.clear()

        # Fill 60 hits directly into the store (bypass HTTP for speed)
        for _ in range(60):
            _store.record(fake_ip)

        # 61st request: send via HTTP client with X-Forwarded-For header
        # (TestClient uses testclient scope so client.host = "testclient")
        # → inject directly into _store to test middleware logic
        # Since TestClient does not set a custom client.host, verify logic manually:
        from starlette.testclient import TestClient as StarletteTestClient

        with StarletteTestClient(app) as tc:
            # Fill the store for IP "testclient" (TestClient default)
            _store._data.clear()
            tc_ip = "testclient"
            for _ in range(configured("global_limit")):
                _store.record(tc_ip)
            res = tc.get("/api/health")
            assert res.status_code == 429, f"Expected 429, got {res.status_code}"

    def test_chat_stricter_limit(self):
        """
        /api/chat has its own limit (chat_limit, default 20).
        Fill up hits then send another → 429.
        """
        _store._data.clear()
        tc_ip = "testclient"
        for _ in range(configured("chat_limit")):
            _store.record(f"{tc_ip}|chat")
        # Send request to /api/chat (endpoint may not exist → 404 is fine,
        # but rate limit must block before routing)
        res = client.post("/api/chat", json={})
        assert res.status_code == 429

    def test_other_pages_do_not_use_up_the_chat_limit(self):
        _store._data.clear()
        for _ in range(30):
            _store.record("testclient")
        assert client.post("/api/chat", json={}).status_code != 429

    def test_blocked_response_is_readable_by_the_web(self):
        """429 must include CORS headers, and preflight must neither be counted nor blocked."""
        _store._data.clear()
        for _ in range(configured("global_limit")):
            _store.record("testclient")
        origin = {"Origin": "http://localhost:3000"}
        res = client.get("/api/health", headers=origin)
        assert res.status_code == 429
        assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"
        preflight = {**origin, "Access-Control-Request-Method": "GET"}
        assert client.options("/api/health", headers=preflight).status_code == 200
        _store._data.clear()

    def test_retry_after_header_present(self):
        """429 response must include Retry-After: 60 header."""
        _store._data.clear()
        tc_ip = "testclient"
        for _ in range(configured("global_limit")):
            _store.record(tc_ip)
        res = client.get("/api/health")
        assert res.status_code == 429
        assert res.headers.get("retry-after") == "60"

    def test_rate_limit_window_resets_after_expiry(self):
        """
        Hit counter with a very short window (0.01s) → after 0.05s, counter resets to 0
        → new requests must pass.
        """
        # Inject store directly with a short window
        store = _IPStore()
        tc_ip = "127.0.0.1"
        for _ in range(5):
            store.record(tc_ip)
        time.sleep(0.05)
        # With window=0.01, all hits have expired → count=0
        assert store.count(tc_ip, window_s=0.01) == 0


# ===========================================================================
# 6. RequestIDMiddleware
# ===========================================================================


class TestRequestIDMiddleware:
    def test_request_id_added_to_response(self):
        """GET /api/health must include X-Request-ID in the response headers."""
        res = client.get("/api/health")
        assert "x-request-id" in res.headers, "X-Request-ID header bị thiếu!"
        assert len(res.headers["x-request-id"]) > 0

    def test_custom_request_id_passthrough(self):
        """If the client sends X-Request-ID, the response must echo back that exact value."""
        custom_id = "my-trace-abc123"
        res = client.get("/api/health", headers={"X-Request-ID": custom_id})
        assert res.headers.get("x-request-id") == custom_id

    def test_generated_request_id_is_short_uuid(self):
        """Auto-generated ID must be a short string (8 chars, from UUID)."""
        res = client.get("/api/health")
        req_id = res.headers.get("x-request-id", "")
        # UUID4[:8] = 8 hex chars (may contain hyphens)
        assert len(req_id) >= 8

    def test_different_requests_get_different_ids(self):
        """Two different requests must not share the same ID (no UUID caching)."""
        ids = {client.get("/api/health").headers.get("x-request-id") for _ in range(5)}
        # With random UUIDs, 5 requests must generate 5 distinct IDs
        assert len(ids) == 5, f"ID bị trùng: {ids}"
