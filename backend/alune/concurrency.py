"""
Concurrency utilities: semaphore for LLM, threadpool for CPU-bound ML, and
TTL cache for demo personas — these are the 3 core load-control mechanisms.

Design philosophy (see Docs/SCALING.md):
  - Render Free (512MB, 0.1 vCPU shared): semaphore=1, workers=1 — app stays alive.
  - Render Starter ($7, 512MB, 0.5 vCPU): semaphore=3, workers=1.
  - Render Standard ($25, 2GB, 1 vCPU): semaphore=5, workers=2.
  - Render Pro/Scale-out: semaphore per-pod × N pods behind CDN/load balancer.
Just change env MAX_CONCURRENT_CHATS and WORKERS — no code changes needed.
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
# 1. CPU-bound threadpool (for LightGBM, TreeSHAP)
# ---------------------------------------------------------------------------
# A single ThreadPoolExecutor, reused across the entire app.
# max_workers=None → Python picks min(32, os_cpu_count + 4) — safe on every Render tier.
_CPU_POOL: ThreadPoolExecutor | None = None


def get_cpu_pool() -> ThreadPoolExecutor:
    """Return the shared thread pool. Call after app startup."""
    global _CPU_POOL
    if _CPU_POOL is None:
        _CPU_POOL = ThreadPoolExecutor(thread_name_prefix="alune-cpu")
    return _CPU_POOL


def shutdown_cpu_pool() -> None:
    """Call on app shutdown (lifespan)."""
    global _CPU_POOL
    if _CPU_POOL is not None:
        _CPU_POOL.shutdown(wait=False)
        _CPU_POOL = None


async def run_in_thread(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """
    Run a CPU-heavy synchronous function (scoring, SHAP, datagen) in the thread pool
    to avoid blocking the asyncio event loop — essential on single-worker Render Free.

    Usage:
        result = await run_in_thread(calculate_shap, user_id)
        # instead of: result = calculate_shap(user_id)  ← blocks the event loop!
    """
    loop = asyncio.get_running_loop()
    fn_with_kwargs = functools.partial(fn, *args, **kwargs) if kwargs else None
    return await loop.run_in_executor(
        get_cpu_pool(),
        fn_with_kwargs if fn_with_kwargs else fn,
        *(args if not kwargs else ()),
    )


# ---------------------------------------------------------------------------
# 2. LLM Semaphore — limits concurrent LLM requests
# ---------------------------------------------------------------------------
_LLM_SEM: asyncio.Semaphore | None = None


def _get_llm_semaphore(limit: int) -> asyncio.Semaphore:
    global _LLM_SEM
    if _LLM_SEM is None:
        _LLM_SEM = asyncio.Semaphore(limit)
        logger.info("llm_semaphore limit=%d", limit)
    return _LLM_SEM


def reset_llm_semaphore() -> None:
    """Reset the global semaphore — used in tests to avoid state leaks between test cases."""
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
    Run an LLM coroutine under a semaphore. If all slots are busy, new requests
    queue (without rejecting) for up to `timeout` seconds.

    limit=None → read from get_settings().max_concurrent_chats (default 3).
    Render Free (slot=1): 2nd request queues → no extra RAM, no crash.
    Render Starter (slot=3): 3 concurrent chats comfortably.
    Render Pro: increase slots in proportion to vCPU count.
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
    Soft-queue a chat turn using max_concurrent_chats from Settings.

    Replaces the hard-503 pattern of Orchestrator (self._active >= limit → raise AluneError).
    Requests queue for up to timeout_s (default = turn_deadline_s) instead of rejecting immediately.

    Usage:
        result = await queue_chat_turn(orchestrator.run(messages))
        # instead of: raise AluneError("busy", status_code=503)
    """
    from alune.config import get_settings

    settings = get_settings()
    effective_timeout = timeout_s if timeout_s is not None else settings.turn_deadline_s
    return await with_llm_slot(coro, limit=settings.max_concurrent_chats, timeout=effective_timeout)


# ---------------------------------------------------------------------------
# 3. TTL In-Memory Cache — for demo responses (Render Free safe)
# ---------------------------------------------------------------------------
@dataclass
class _CacheEntry:
    value: Any
    expires_at: float


@dataclass
class TTLCache:
    """
    Simple thread-safe (asyncio) TTL cache with no Redis dependency.
    Render Free: this is the only way caching works (no external service).
    Paid Render: can be swapped for Redis by replacing this class
    (same interface: get / set / delete / clear).

    max_size: caps entry count to prevent memory leaks on the Free tier (512MB RAM).
    """

    ttl_s: float = 300.0  # 5 minutes default
    max_size: int = 200  # max 200 keys — each chat response is ~5–20KB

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
        # LRU-lite: if full, evict the oldest entry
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


# App-wide singleton caches
_DEMO_CACHE = TTLCache(ttl_s=600.0, max_size=100)  # demo questions cached 10 minutes
_CREDIT_CACHE = TTLCache(ttl_s=120.0, max_size=200)  # credit result cached 2 minutes


def demo_cache() -> TTLCache:
    """Cache for demo answers (persona + sample question → frozen response)."""
    return _DEMO_CACHE


def credit_cache() -> TTLCache:
    """Cache for per-user credit scoring results (invalidated on session reset)."""
    return _CREDIT_CACHE
