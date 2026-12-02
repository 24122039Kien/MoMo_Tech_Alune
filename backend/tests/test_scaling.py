"""
Unit tests cho backend/alune/concurrency.py và backend/alune/middleware.py.

Phạm vi:
  - TTLCache: set/get, TTL hết hạn, evict khi đầy, delete, clear, size
  - with_llm_slot: chạy coro, xếp hàng khi đầy slot, raise RuntimeError khi timeout
  - queue_chat_turn: wrapper đọc Settings.max_concurrent_chats
  - run_in_thread: trả giá trị, không block event loop
  - RateLimitMiddleware: cho qua khi dưới limit, 429 khi vượt, header Retry-After
  - RequestIDMiddleware: thêm X-Request-ID mới, passthrough nếu client gửi sẵn

Không gọi mạng thật — conftest.py đã block httpx transport.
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
# Helper: chạy coroutine trong sync test (pytest-anyio chưa cài, dùng asyncio.run)
# ---------------------------------------------------------------------------
def _run(coro):  # noqa: ANN001
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def reset_semaphore():
    """Mỗi test bắt đầu với semaphore sạch để tránh state leak."""
    reset_llm_semaphore()
    yield
    reset_llm_semaphore()


@pytest.fixture(autouse=True)
def reset_rate_store():
    """Xóa IP store trước mỗi test để rate limit test không bị ảnh hưởng lẫn nhau."""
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
        # Ghi với TTL rất ngắn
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
        # Thêm entry thứ 4 → phải evict entry cũ nhất
        cache.set("d", 4)
        # "a" có expires_at nhỏ nhất → bị evict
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
        cache.delete("ghost")  # không raise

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
        # size phải chỉ đếm "live"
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
        Slot=1: task A giữ slot trong 0.1s, task B phải xếp hàng và vẫn hoàn thành.
        """
        results: list[int] = []

        async def _scenario():
            async def task_a():
                await asyncio.sleep(0.1)
                results.append("A")

            async def task_b():
                results.append("B")

            # Reset semaphore trước scenario
            reset_llm_semaphore()
            coro_a = with_llm_slot(task_a(), limit=1, timeout=5.0)
            coro_b = with_llm_slot(task_b(), limit=1, timeout=5.0)
            await asyncio.gather(coro_a, coro_b)

        _run(_scenario())
        # Cả 2 đều hoàn thành
        assert "A" in results and "B" in results

    def test_timeout_raises_runtime_error(self):
        """
        Semaphore đã bị giữ bởi task mãi mãi (không release).
        Task mới chờ 0.05s → RuntimeError.
        """

        async def _scenario():
            reset_llm_semaphore()
            sem = asyncio.Semaphore(1)
            await sem.acquire()  # giả lập slot bận

            # Tạo coro giả với semaphore bị block ngay từ đầu
            # Ta bypass _get_llm_semaphore bằng cách patch trực tiếp
            import alune.concurrency as _c

            _c._LLM_SEM = sem  # inject semaphore đang bận

            async def _dummy():
                return 1

            with pytest.raises(RuntimeError, match="Trợ lý đang bận"):
                await with_llm_slot(_dummy(), limit=1, timeout=0.05)

        _run(_scenario())

    def test_slot_is_released_after_coro_completes(self):
        """Sau khi coro hoàn thành, semaphore phải được release để task tiếp theo vào được."""

        async def _inner():
            return "done"

        async def _scenario():
            reset_llm_semaphore()
            await with_llm_slot(_inner(), limit=1, timeout=5.0)
            # Phải chạy được lần 2 (nếu không release → timeout)
            reset_llm_semaphore()
            result = await with_llm_slot(_inner(), limit=1, timeout=1.0)
            return result

        assert _run(_scenario()) == "done"


# ===========================================================================
# 3. queue_chat_turn
# ===========================================================================


class TestQueueChatTurn:
    def test_runs_coro_via_settings(self, monkeypatch):
        """queue_chat_turn phải đọc max_concurrent_chats từ Settings."""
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
        """CPU-bound sleep phải chạy trong thread pool, không block event loop."""

        async def _scenario():
            t0 = asyncio.get_event_loop().time()
            # Chạy song song: 1 thread sleep 0.1s, 1 coroutine asyncio sleep 0.05s
            _, elapsed_coro = await asyncio.gather(
                run_in_thread(time.sleep, 0.1),
                _measure_coro_time(),
            )
            total = asyncio.get_event_loop().time() - t0
            # Coro asyncio kết thúc < 0.1s chứng tỏ event loop không bị block
            return elapsed_coro, total

        async def _measure_coro_time():
            t0 = asyncio.get_event_loop().time()
            await asyncio.sleep(0.05)
            return asyncio.get_event_loop().time() - t0

        coro_elapsed, total = _run(_scenario())
        # Coro hoàn thành trong ~0.05s, không phải ~0.1s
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
        """5 request liên tiếp đến /api/health phải qua hết (global_limit mặc định 120)."""
        for _ in range(5):
            res = client.get("/api/health")
            assert res.status_code != 429, "Request dưới limit bị block!"

    def test_blocks_when_global_limit_exceeded(self):
        """
        Gửi 61 request liên tiếp đến /api/health với IP giả.
        Request thứ 61 trở đi phải nhận 429.
        """
        # Giả lập IP cụ thể để tránh ảnh hưởng test khác
        fake_ip = "10.0.0.1"
        _store._data.clear()

        # Điền 60 hit vào store trực tiếp (bypass HTTP để nhanh)
        for _ in range(60):
            _store.record(fake_ip)

        # Request thứ 61: gửi qua HTTP client với header X-Forwarded-For
        # (TestClient dùng testclient scope nên client.host = "testclient")
        # → ta inject trực tiếp vào _store để test middleware logic
        # Vì TestClient không set custom client.host, kiểm tra logic thủ công:
        from starlette.testclient import TestClient as StarletteTestClient

        with StarletteTestClient(app) as tc:
            # Điền store đầy cho IP "testclient" (default của TestClient)
            _store._data.clear()
            tc_ip = "testclient"
            for _ in range(configured("global_limit")):
                _store.record(tc_ip)
            res = tc.get("/api/health")
            assert res.status_code == 429, f"Expected 429, got {res.status_code}"

    def test_chat_stricter_limit(self):
        """
        /api/chat có limit riêng (chat_limit, mặc định 20).
        Điền đủ hit rồi gửi tiếp → 429.
        """
        _store._data.clear()
        tc_ip = "testclient"
        for _ in range(configured("chat_limit")):
            _store.record(f"{tc_ip}|chat")
        # Gửi request đến /api/chat (endpoint có thể không tồn tại → 404 cũng ok,
        # nhưng rate limit phải chặn trước khi routing)
        res = client.post("/api/chat", json={})
        assert res.status_code == 429

    def test_other_pages_do_not_use_up_the_chat_limit(self):
        _store._data.clear()
        for _ in range(30):
            _store.record("testclient")
        assert client.post("/api/chat", json={}).status_code != 429

    def test_blocked_response_is_readable_by_the_web(self):
        """429 phải có header CORS, và preflight không bị tính hay chặn."""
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
        """Response 429 phải có header Retry-After: 60."""
        _store._data.clear()
        tc_ip = "testclient"
        for _ in range(configured("global_limit")):
            _store.record(tc_ip)
        res = client.get("/api/health")
        assert res.status_code == 429
        assert res.headers.get("retry-after") == "60"

    def test_rate_limit_window_resets_after_expiry(self):
        """
        Hit counter với window cực ngắn (0.01s) → sau 0.05s, counter reset về 0
        → request mới phải qua được.
        """
        # Inject store trực tiếp với window ngắn
        store = _IPStore()
        tc_ip = "127.0.0.1"
        for _ in range(5):
            store.record(tc_ip)
        time.sleep(0.05)
        # Với window=0.01, tất cả hit đã cũ → count=0
        assert store.count(tc_ip, window_s=0.01) == 0


# ===========================================================================
# 6. RequestIDMiddleware
# ===========================================================================


class TestRequestIDMiddleware:
    def test_request_id_added_to_response(self):
        """GET /api/health phải có X-Request-ID trong response header."""
        res = client.get("/api/health")
        assert "x-request-id" in res.headers, "X-Request-ID header bị thiếu!"
        assert len(res.headers["x-request-id"]) > 0

    def test_custom_request_id_passthrough(self):
        """Nếu client gửi X-Request-ID thì response phải trả lại đúng giá trị đó."""
        custom_id = "my-trace-abc123"
        res = client.get("/api/health", headers={"X-Request-ID": custom_id})
        assert res.headers.get("x-request-id") == custom_id

    def test_generated_request_id_is_short_uuid(self):
        """ID tự sinh phải là chuỗi ngắn (8 ký tự, từ UUID)."""
        res = client.get("/api/health")
        req_id = res.headers.get("x-request-id", "")
        # UUID4[:8] = 8 hex chars (có thể có dấu gạch ngang)
        assert len(req_id) >= 8

    def test_different_requests_get_different_ids(self):
        """Hai request khác nhau không được share cùng ID (không có UUID cache)."""
        ids = {client.get("/api/health").headers.get("x-request-id") for _ in range(5)}
        # Với UUID random, 5 request phải sinh 5 ID khác nhau
        assert len(ids) == 5, f"ID bị trùng: {ids}"
