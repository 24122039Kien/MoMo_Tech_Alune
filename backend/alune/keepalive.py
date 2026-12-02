"""
Keepalive: giải quyết vấn đề Render Free bị sleep sau 15 phút không có request.

Giải pháp: một background task trong chính process FastAPI tự ping /api/health
mỗi N phút. Không cần external service, không tốn thêm RAM đáng kể.

Hạn chế & lộ trình:
  - Render Free: self-ping hoạt động nhưng không đáng tin 100% (Render vẫn có thể
    sleep nếu không có traffic thật từ người dùng bên ngoài trong 30 phút).
  - Render Starter trở lên: tắt keepalive (KEEPALIVE_ENABLED=0), dùng Render's
    "Always On" hoặc UptimeRobot ping từ bên ngoài.
  - Production: load balancer health check từ hosting platform thay thế hoàn toàn.

Xem thêm: docs/SCALING.md — mục "Cold Start & Keepalive".
"""

from __future__ import annotations

import asyncio
import logging

from alune.config import get_settings

logger = logging.getLogger("alune.keepalive")


_PING_TIMEOUT_S = 5.0


async def _ping_loop(url: str, interval_s: float) -> None:
    """Vòng lặp vô hạn: ngủ → ping → lặp lại."""
    try:
        import httpx  # lazy import: httpx có sẵn trong venv/Docker, bỏ qua khi test local
    except ModuleNotFoundError:
        logger.warning("keepalive httpx_not_installed — task exits")
        return

    async with httpx.AsyncClient(timeout=_PING_TIMEOUT_S) as client:
        while True:
            await asyncio.sleep(interval_s)
            try:
                resp = await client.get(url)
                logger.debug("keepalive ping=%s status=%d", url, resp.status_code)
            except Exception as exc:
                # Ping thất bại không ảnh hưởng app — chỉ log warning
                logger.warning("keepalive ping_failed url=%s error=%r", url, exc)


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

    url = f"http://127.0.0.1:{port or settings.port}/api/health"
    interval_s = settings.keepalive_interval_s

    logger.info("keepalive starting url=%s interval_s=%s", url, interval_s)
    return asyncio.create_task(_ping_loop(url, interval_s), name="alune-keepalive")
