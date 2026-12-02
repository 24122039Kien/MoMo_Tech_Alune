"""
Middleware tầng HTTP cho Alune:
  1. RequestID  — gán ID duy nhất mỗi request để trace log xuyên suốt. Lỗi bất ngờ cũng
     được trả ở đây (500 cùng ID, đi qua CORS), để trình duyệt đọc được mã hỗ trợ.
  2. RateLimit  — giới hạn request theo IP, bảo vệ khỏi spam và lạm dụng LLM quota.
  3. SecurityHeaders — header bảo mật OWASP cho một API JSON (không cache, không nhúng
     khung, không đoán kiểu nội dung).

Render Free: rate limit chạy in-process (không cần Redis).
Render Standard/Scale: thay _IPStore bằng Redis store (interface giống nhau).
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from alune import observability
from alune.config import get_settings
from alune.errors import UNEXPECTED_MESSAGE, error_body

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
        except Exception:
            # Starlette would answer a crash outside every middleware: no CORS header (the
            # browser only says "Failed to fetch") and no request id to report. Answered here
            # it goes back through CORS with the same id as the log line below.
            logger.exception("api_crash request_id=%s path=%s", req_id, request.url.path)
            response = JSONResponse(
                status_code=500, content=error_body("internal_error", UNEXPECTED_MESSAGE, req_id)
            )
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
        """Số hit của IP trong cửa sổ `window_s` giây gần nhất. Không tạo khóa mới."""
        win = self._data.get(ip)
        if win is None:
            return 0
        cutoff = time.monotonic() - window_s
        win.hits = [t for t in win.hits if t > cutoff]
        return len(win.hits)

    def __len__(self) -> int:
        return len(self._data)

    def record(self, ip: str) -> None:
        self._data[ip].hits.append(time.monotonic())

    def cleanup(self, window_s: float) -> None:
        """Xóa IP không còn activity để tránh memory leak."""
        cutoff = time.monotonic() - window_s
        dead = [ip for ip, w in self._data.items() if not any(t > cutoff for t in w.hits)]
        for ip in dead:
            del self._data[ip]


_store = _IPStore()

# Giới hạn mặc định: 120 request / phút / IP cho mọi endpoint,
# và 20 request / phút / IP cho các đường gọi LLM (/api/chat, quét hóa đơn, quét chuyển khoản).
# Giám khảo hay khán giả demo thường dùng chung một IP (wifi hội trường, NAT): 10 lần/phút
# chặn họ sau vài câu hỏi. Tiền LLM vẫn bị chặn bởi DAILY_BUDGET_USD và MAX_CONCURRENT_CHATS.
_GLOBAL_LIMIT = 120
_CHAT_LIMIT = 20
_WINDOW_S = 60.0
# Mỗi chừng ấy request thì xóa IP đã im lặng hết một cửa sổ: không thì mỗi IP từng ghé
# (một lần quét từ nhiều IP) nằm trong RAM tới khi server khởi động lại
_CLEANUP_EVERY = 256
_LLM_PATHS = ("/api/chat", "/api/receipt/scan", "/api/transfer/scan")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding window rate limit per IP.

    Render Free:  limits thấp hơn để tránh hết tiền LLM khi bị quét.
    Render Paid:  tăng limits qua env RATE_LIMIT_GLOBAL / RATE_LIMIT_CHAT.
    Production:   kết hợp với Cloudflare WAF hoặc Nginx rate_limit phía trước.

    Env vars:
      RATE_LIMIT_GLOBAL (default 120): request/min toàn app per IP
      RATE_LIMIT_CHAT   (default 20): request/min riêng các đường gọi LLM per IP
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
        self._seen = 0

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        ip = request.client.host if request.client else "unknown"
        path = request.url.path

        # Preflight của trình duyệt không phải một yêu cầu của người dùng
        if request.method == "OPTIONS":
            return await call_next(request)

        self._seen += 1
        if self._seen % _CLEANUP_EVERY == 0:
            _store.cleanup(self.window_s)

        # Các đường gọi LLM (chat, quét hóa đơn bằng Gemini Vision) đếm riêng với giới hạn
        # chat: mở vài màn hình không làm hết lượt hỏi, và quét ảnh không đốt quota không giới hạn
        buckets = [(ip, self.global_limit)]
        if path.startswith(_LLM_PATHS):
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


# ---------------------------------------------------------------------------
# 3. Security headers (pure ASGI: no buffering, works for every response)
# ---------------------------------------------------------------------------

# A JSON API loads nothing and is never framed. Swagger's pages (only outside prod) need
# scripts, so they skip the content security policy.
_DOCS = ("/docs", "/redoc", "/openapi.json")
_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", b"camera=(), geolocation=(), microphone=(), payment=()"),
    (b"cross-origin-opener-policy", b"same-origin"),
)
_CSP = (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")
# Wallet balances, transactions and tokens must not stay in a browser or proxy cache
_NO_STORE = (b"cache-control", b"no-store")
# Only over HTTPS (RFC 6797 7.2). Behind a proxy the scheme is the one uvicorn trusted
# (--proxy-headers with FORWARDED_ALLOW_IPS), never a header any client can send.
_HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")


class SecurityHeadersMiddleware:
    """Adds the headers above unless the route already set one with the same name."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        extra = list(_HEADERS)
        extra.append(_NO_STORE)
        if not path.startswith(_DOCS):
            extra.append(_CSP)
        if scope.get("scheme") == "https":
            extra.append(_HSTS)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {name.lower() for name, _ in headers}
                headers.extend(h for h in extra if h[0] not in present)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
