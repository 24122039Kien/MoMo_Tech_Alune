"""
Middleware tầng HTTP cho Alune:
  1. RequestID  — gán ID duy nhất mỗi request để trace log xuyên suốt.
  2. RateLimit  — giới hạn request theo IP, bảo vệ khỏi spam và lạm dụng LLM quota.
  3. BudgetHeader — trả X-Budget-Remaining để FE/admin biết ngân sách LLM còn lại.

Render Free: rate limit chạy in-process (không cần Redis).
Render Standard/Scale: thay _IPStore bằng Redis store (interface giống nhau).
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from alune import observability
from alune.config import get_settings

logger = logging.getLogger("alune.middleware")

# ---------------------------------------------------------------------------
# 1. Request ID
# ---------------------------------------------------------------------------


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Thêm X-Request-ID vào request (nếu chưa có) và response."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        req_id = observability.new_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = req_id
        settings = get_settings()
        id_token = observability.request_id.set(req_id)
        debug_token = observability.show_debug.set(
            observability.may_see_debug(
                settings.app_env, settings.admin_key, request.headers.get("X-Admin-Key")
            )
        )
        try:
            response = await call_next(request)
        finally:
            observability.request_id.reset(id_token)
            observability.show_debug.reset(debug_token)
        response.headers["X-Request-ID"] = req_id
        return response


# ---------------------------------------------------------------------------
# 2. In-Process Rate Limiter (sliding window per IP)
# ---------------------------------------------------------------------------


@dataclass
class _Window:
    hits: list[float] = field(default_factory=list)


class _IPStore:
    """
    Lưu sliding window cho từng IP trong memory.
    Render Free: không cần Redis, đơn giản và đủ dùng.
    Scale-out (nhiều pod): thay bằng RedisStore với cùng interface (get/record).
    """

    def __init__(self) -> None:
        self._data: dict[str, _Window] = defaultdict(_Window)

    def count(self, ip: str, window_s: float) -> int:
        """Số hit của IP trong cửa sổ `window_s` giây gần nhất."""
        cutoff = time.monotonic() - window_s
        win = self._data[ip]
        win.hits = [t for t in win.hits if t > cutoff]
        return len(win.hits)

    def record(self, ip: str) -> None:
        self._data[ip].hits.append(time.monotonic())

    def cleanup(self, window_s: float) -> None:
        """Xóa IP không còn activity để tránh memory leak."""
        cutoff = time.monotonic() - window_s
        dead = [ip for ip, w in self._data.items() if not any(t > cutoff for t in w.hits)]
        for ip in dead:
            del self._data[ip]


_store = _IPStore()

# Giới hạn mặc định: 60 request / phút / IP cho mọi endpoint,
# và 10 request / phút / IP cho endpoint /api/chat (LLM-heavy).
_GLOBAL_LIMIT = 60
_CHAT_LIMIT = 10
_WINDOW_S = 60.0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding window rate limit per IP.

    Render Free:  limits thấp hơn để tránh hết tiền LLM khi bị quét.
    Render Paid:  tăng limits qua env RATE_LIMIT_GLOBAL / RATE_LIMIT_CHAT.
    Production:   kết hợp với Cloudflare WAF hoặc Nginx rate_limit phía trước.

    Env vars:
      RATE_LIMIT_GLOBAL (default 60): request/min toàn app per IP
      RATE_LIMIT_CHAT   (default 10): request/min riêng /api/chat per IP
      RATE_LIMIT_WINDOW (default 60): cửa sổ tính theo giây
    """

    def __init__(
        self,
        app: ASGIApp,
        global_limit: int = _GLOBAL_LIMIT,
        chat_limit: int = _CHAT_LIMIT,
        window_s: float = _WINDOW_S,
    ) -> None:
        super().__init__(app)
        self.global_limit = global_limit
        self.chat_limit = chat_limit
        self.window_s = window_s

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        ip = request.client.host if request.client else "unknown"
        path = request.url.path

        # Preflight của trình duyệt không phải một yêu cầu của người dùng
        if request.method == "OPTIONS":
            return await call_next(request)

        # /api/chat đếm riêng: mở vài màn hình không được làm hết lượt hỏi chat
        buckets = [(ip, self.global_limit)]
        if path.startswith("/api/chat"):
            buckets = [(f"{ip}|chat", self.chat_limit)]

        for key, limit in buckets:
            count = _store.count(key, self.window_s)
            if count >= limit:
                logger.warning("rate_limit ip=%s path=%s count=%d limit=%d", ip, path, count, limit)
                return Response(
                    content='{"detail":"Quá nhiều yêu cầu, vui lòng thử lại sau."}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": "60"},
                )
            _store.record(key)

        return await call_next(request)
