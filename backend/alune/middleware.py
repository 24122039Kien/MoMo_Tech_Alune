"""
HTTP-layer middleware for Alune:
  1. RequestID  — assigns a unique ID per request for end-to-end log tracing. Unexpected
     errors are also returned here (500 with the same ID, going through CORS) so the
     browser can read the support code.
  2. RateLimit  — per-IP request rate limiting to protect against spam and LLM quota abuse.
  3. SecurityHeaders — OWASP security headers for a JSON API (no caching, no framing,
     no MIME sniffing).

Render Free: rate limiting runs in-process (no Redis needed).
Render Standard/Scale: replace _IPStore with a Redis store (same interface).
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
    """Add X-Request-ID to the request (if absent) and response."""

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
    Store a per-IP sliding window in memory.
    Render Free: no Redis needed, simple and sufficient.
    Scale-out (multiple pods): replace with RedisStore using the same interface (get/record).
    """

    def __init__(self) -> None:
        self._data: dict[str, _Window] = defaultdict(_Window)

    def count(self, ip: str, window_s: float) -> int:
        """Number of hits for an IP in the last `window_s` seconds (no new key created)."""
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
        """Remove IPs with no recent activity to prevent memory leaks."""
        cutoff = time.monotonic() - window_s
        dead = [ip for ip, w in self._data.items() if not any(t > cutoff for t in w.hits)]
        for ip in dead:
            del self._data[ip]


_store = _IPStore()

# Default limits: 120 requests / minute / IP across all endpoints,
# and 20 requests / minute / IP for LLM endpoints (/api/chat, receipt scan, transfer scan).
# Judges or demo audiences often share one IP (venue Wi-Fi, NAT): 10/min would block them
# after a few questions. LLM spend is still capped by DAILY_BUDGET_USD and MAX_CONCURRENT_CHATS.
_GLOBAL_LIMIT = 120
_CHAT_LIMIT = 20
_WINDOW_S = 60.0
# Every N requests, evict IPs that have been idle for a full window; otherwise every IP
# that ever visited (e.g. a distributed scan) stays in RAM until server restart
_CLEANUP_EVERY = 256
_LLM_PATHS = ("/api/chat", "/api/receipt/scan", "/api/transfer/scan")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding window rate limit per IP.

    Render Free:  lower limits to avoid burning LLM budget under scans.
    Render Paid:  raise limits via env RATE_LIMIT_GLOBAL / RATE_LIMIT_CHAT.
    Production:   combine with Cloudflare WAF or Nginx rate_limit in front.

    Env vars:
      RATE_LIMIT_GLOBAL (default 120): app-wide requests/min per IP
      RATE_LIMIT_CHAT   (default 20): LLM-endpoint requests/min per IP
      RATE_LIMIT_WINDOW (default 60): window size in seconds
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

        # Browser preflight requests are not user requests
        if request.method == "OPTIONS":
            return await call_next(request)

        self._seen += 1
        if self._seen % _CLEANUP_EVERY == 0:
            _store.cleanup(self.window_s)

        # LLM endpoints (chat, receipt scanning via Gemini Vision) are counted separately under
        # the chat limit: opening screens won't exhaust chat quota, and image scans stay capped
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
