"""
Keepalive: Render Free puts a service to sleep after 15 minutes without a request from the
internet, and the first visitor then waits 30-50 s.

A background task pings the service's PUBLIC address every KEEPALIVE_INTERVAL_S. It must go
through Render's edge: a ping to 127.0.0.1 never leaves the container and Render does not
count it. Render sets RENDER_EXTERNAL_URL for each web service; KEEPALIVE_URLS adds others
(the web front end sleeps too). Without a public address it falls back to the local one,
which only proves the process is alive.

Render Starter and up, or a VM: turn it off (KEEPALIVE_ENABLED=0).
"""

from __future__ import annotations

import asyncio
import logging

from alune.config import get_settings

logger = logging.getLogger("alune.keepalive")


_PING_TIMEOUT_S = 5.0


async def _ping_loop(urls: list[str], interval_s: float) -> None:
    """Forever: sleep, then ping each URL. A failed ping is logged, never raised."""
    try:
        import httpx  # lazy import: httpx có sẵn trong venv/Docker, bỏ qua khi test local
    except ModuleNotFoundError:
        logger.warning("keepalive httpx_not_installed — task exits")
        return

    async with httpx.AsyncClient(timeout=_PING_TIMEOUT_S) as client:
        while True:
            await asyncio.sleep(interval_s)
            for url in urls:
                try:
                    resp = await client.get(url)
                    logger.debug("keepalive ping=%s status=%d", url, resp.status_code)
                except Exception as exc:
                    logger.warning("keepalive ping_failed url=%s error=%r", url, exc)


def targets(port: int | None = None) -> list[str]:
    """The public health URL when the platform gives one, plus KEEPALIVE_URLS."""
    settings = get_settings()
    own = settings.render_external_url.rstrip("/")
    urls = [f"{own}/api/health" if own else f"http://127.0.0.1:{port or settings.port}/api/health"]
    extra = [u.strip() for u in settings.keepalive_urls.split(",") if u.strip()]
    return list(dict.fromkeys([*urls, *extra]))


def start_keepalive(port: int | None = None) -> asyncio.Task[None] | None:
    """
    Khởi động background task keepalive.

    Tự động bật khi: APP_ENV=prod VÀ KEEPALIVE_ENABLED != '0'.
    Tắt khi: local dev (tránh nhiễu log) hoặc Render Starter (không cần).

    Trả về asyncio.Task để app có thể cancel khi shutdown, hoặc None nếu không bật.
    """
    settings = get_settings()
    enabled = settings.keepalive_enabled
    # Mặc định: bật trên prod, tắt trên dev/test
    if enabled is False or (enabled is None and settings.app_env != "prod"):
        logger.debug("keepalive disabled app_env=%s", settings.app_env)
        return None

    urls = targets(port)
    interval_s = settings.keepalive_interval_s
    logger.info("keepalive starting urls=%s interval_s=%s", urls, interval_s)
    return asyncio.create_task(_ping_loop(urls, interval_s), name="alune-keepalive")
