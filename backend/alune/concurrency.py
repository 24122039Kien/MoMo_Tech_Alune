"""
Concurrency utilities: semaphore cho LLM, threadpool cho CPU-bound ML, và
TTL cache cho demo personas — đây là 3 cơ chế kiểm soát tải cốt lõi.

Triết lý thiết kế (xem docs/SCALING.md):
  - Render Free (512MB, 0.1 vCPU shared): semaphore=1, workers=1 — app vẫn sống.
  - Render Starter ($7, 512MB, 0.5 vCPU): semaphore=3, workers=1.
  - Render Standard ($25, 2GB, 1 vCPU): semaphore=5, workers=2.
  - Render Pro/Scale-out: semaphore per-pod × N pods sau CDN/load balancer.
Chỉ cần thay env MAX_CONCURRENT_CHATS và WORKERS — không sửa code.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import time
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, TypeVar

logger = logging.getLogger("alune.concurrency")

# ---------------------------------------------------------------------------
# 1. CPU-bound threadpool (cho LightGBM, TreeSHAP)
# ---------------------------------------------------------------------------
# Một ThreadPoolExecutor duy nhất, tái dùng toàn app.
# max_workers=None → Python chọn min(32, os_cpu_count + 4) — an toàn trên mọi Render tier.
_CPU_POOL: ThreadPoolExecutor | None = None


def get_cpu_pool() -> ThreadPoolExecutor:
    """Trả về thread pool dùng chung. Gọi sau khi app khởi động."""
    global _CPU_POOL
    if _CPU_POOL is None:
        _CPU_POOL = ThreadPoolExecutor(thread_name_prefix="alune-cpu")
    return _CPU_POOL


def shutdown_cpu_pool() -> None:
    """Gọi khi app tắt (lifespan)."""
    global _CPU_POOL
    if _CPU_POOL is not None:
        _CPU_POOL.shutdown(wait=False)
        _CPU_POOL = None


async def run_in_thread(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """
    Chạy hàm đồng bộ nặng CPU (scoring, SHAP, datagen) trong thread pool,
    tránh chặn event loop của asyncio — điều bắt buộc trên single-worker Render Free.

    Dùng:
        result = await run_in_thread(calculate_shap, user_id)
        # thay vì: result = calculate_shap(user_id)  ← chặn event loop!
    """
    loop = asyncio.get_running_loop()
    fn_with_kwargs = functools.partial(fn, *args, **kwargs) if kwargs else None
    return await loop.run_in_executor(
        get_cpu_pool(),
        fn_with_kwargs if fn_with_kwargs else fn,
        *(args if not kwargs else ()),
    )


# ---------------------------------------------------------------------------
# 2. LLM Semaphore — giới hạn số request LLM đồng thời
# ---------------------------------------------------------------------------
_LLM_SEM: asyncio.Semaphore | None = None


def _get_llm_semaphore(limit: int) -> asyncio.Semaphore:
    global _LLM_SEM
    if _LLM_SEM is None:
        _LLM_SEM = asyncio.Semaphore(limit)
        logger.info("llm_semaphore limit=%d", limit)
    return _LLM_SEM


def reset_llm_semaphore() -> None:
    """Reset semaphore toàn cục — dùng trong tests để tránh state leak giữa các test case."""
    global _LLM_SEM
    _LLM_SEM = None


T = TypeVar("T")


async def with_llm_slot[T](
    coro: Coroutine[Any, Any, T],
    *,
    limit: int | None = None,
    timeout: float = 30.0,
) -> T:
    """
    Chạy coroutine LLM dưới semaphore. Nếu tất cả slot đang bận, request mới xếp
    hàng chờ (không reject) tối đa `timeout` giây.

    limit=None → đọc từ get_settings().max_concurrent_chats (mặc định 3).
    Render Free (slot=1): request thứ 2 xếp hàng → không tốn thêm RAM, không sập.
    Render Starter (slot=3): 3 chat đồng thời thoải mái.
    Render Pro: tăng slot tương ứng số vCPU.
    """
    if limit is None:
        from alune.config import get_settings

        limit = get_settings().max_concurrent_chats
    sem = _get_llm_semaphore(limit)
    try:
        await asyncio.wait_for(sem.acquire(), timeout=timeout)
    except TimeoutError:
        coro.close()
        logger.warning("llm_semaphore queue_timeout_s=%s limit=%d", timeout, limit)
        raise RuntimeError("Trợ lý đang bận, vui lòng thử lại sau vài giây.") from None
    try:
        return await coro
    finally:
        sem.release()


async def queue_chat_turn[T](coro: Coroutine[Any, Any, T], timeout_s: float | None = None) -> T:
    """
    Soft-queue một chat turn dùng max_concurrent_chats từ Settings.

    Thay thế pattern hard-503 của Orchestrator (self._active >= limit → raise AluneError).
    Request sẽ xếp hàng chờ tối đa timeout_s (mặc định = turn_deadline_s) thay vì reject ngay.

    Dùng:
        result = await queue_chat_turn(orchestrator.run(messages))
        # thay vì: raise AluneError("busy", status_code=503)
    """
    from alune.config import get_settings

    settings = get_settings()
    effective_timeout = timeout_s if timeout_s is not None else settings.turn_deadline_s
    return await with_llm_slot(coro, limit=settings.max_concurrent_chats, timeout=effective_timeout)


# ---------------------------------------------------------------------------
# 3. TTL In-Memory Cache — dành cho câu trả lời demo (Render Free safe)
# ---------------------------------------------------------------------------
@dataclass
class _CacheEntry:
    value: Any
    expires_at: float


@dataclass
class TTLCache:
    """
    Thread-safe (asyncio) TTL cache đơn giản, không phụ thuộc Redis.
    Render Free: đây là cách duy nhất cache hoạt động (không có external service).
    Render trả phí: có thể hoán đổi sang Redis bằng cách thay thế class này
    (interface giống nhau: get / set / delete / clear).

    max_size: giới hạn số entry để tránh memory leak trên Free tier (512MB RAM).
    """

    ttl_s: float = 300.0  # 5 phút mặc định
    max_size: int = 200  # tối đa 200 key — mỗi chat response ~5–20KB

    _store: dict[str, _CacheEntry] = field(default_factory=dict, init=False, repr=False)

    def _evict_expired(self) -> None:
        now = time.monotonic()
        expired = [k for k, v in self._store.items() if v.expires_at <= now]
        for k in expired:
            del self._store[k]

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None or entry.expires_at <= time.monotonic():
            return None
        return entry.value

    def set(self, key: str, value: Any, ttl_s: float | None = None) -> None:
        self._evict_expired()
        # LRU-lite: nếu đầy, xóa entry cũ nhất
        if key not in self._store and len(self._store) >= self.max_size:
            oldest = min(self._store, key=lambda k: self._store[k].expires_at)
            del self._store[oldest]
            logger.debug("ttl_cache evicted_key=%s", oldest)
        self._store[key] = _CacheEntry(
            value=value,
            expires_at=time.monotonic() + (ttl_s if ttl_s is not None else self.ttl_s),
        )

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    @property
    def size(self) -> int:
        self._evict_expired()
        return len(self._store)


# Singleton cache dùng toàn app
_DEMO_CACHE = TTLCache(ttl_s=600.0, max_size=100)  # demo câu hỏi cache 10 phút
_CREDIT_CACHE = TTLCache(ttl_s=120.0, max_size=200)  # credit result cache 2 phút


def demo_cache() -> TTLCache:
    """Cache cho câu trả lời demo (persona + câu hỏi mẫu → frozen response)."""
    return _DEMO_CACHE


def credit_cache() -> TTLCache:
    """Cache cho kết quả chấm điểm per-user (invalidate khi session reset)."""
    return _CREDIT_CACHE
