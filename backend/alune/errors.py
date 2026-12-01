"""
Errors the API may answer with, in one shape: {"error": {"code", "message_vi", "request_id"}}.

Rule: an unexpected exception never reaches the client as text. Its
message can hold SQL, a file path, a provider's error that quotes the user's message, or
an account number. The client gets a generic Vietnamese message and a request id; the
full traceback goes to the server log under the same id.
"""

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("alune.errors")


class AluneError(Exception):
    """An error we expect and can explain to the user."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message_vi: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message_vi)
        self.message_vi = message_vi
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class NotFound(AluneError):
    status_code = 404
    code = "not_found"


class Unauthorized(AluneError):
    status_code = 401
    code = "unauthorized"


class TooManyRequests(AluneError):
    status_code = 429
    code = "too_many_requests"


class ServiceBusy(AluneError):
    """MAX_CONCURRENT_CHATS reached (implementation_plan.md 13.4)."""

    status_code = 503
    code = "busy"


UNEXPECTED_MESSAGE = "Có lỗi bất ngờ ở máy chủ. Bạn thử lại sau ít phút nhé."


def error_body(code: str, message_vi: str, request_id: str) -> dict:
    return {"error": {"code": code, "message_vi": message_vi, "request_id": request_id}}


def _request_id(request: Request) -> str:
    """The id of this request (RequestIDMiddleware): the support code the user reads is the
    one in the X-Request-ID header and in every log line. A new one only without it."""
    return getattr(request.state, "request_id", None) or uuid.uuid4().hex[:12]


# RFC 6750 3: a 401 says which scheme to authenticate with
_BEARER = {"WWW-Authenticate": "Bearer"}


_HTTP_ERRORS = {
    404: ("not_found", "Không tìm thấy đường dẫn này."),
    405: ("method_not_allowed", "Phương thức này không được hỗ trợ."),
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Bad input, in the same shape. Only the field names, never the input itself."""
        request_id = _request_id(request)
        fields = sorted({".".join(str(p) for p in e.get("loc", ())[1:]) for e in exc.errors()})
        logger.info("api_invalid request_id=%s path=%s fields=%s", request_id,
                    request.url.path, fields)  # fmt: skip
        body = error_body("invalid_request", "Dữ liệu gửi lên chưa hợp lệ.", request_id)
        body["error"]["fields"] = fields
        return JSONResponse(status_code=422, content=body)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """404, 405... from the framework, in the same shape as every other error."""
        request_id = _request_id(request)
        code, message = _HTTP_ERRORS.get(
            exc.status_code, ("http_error", "Yêu cầu không thực hiện được.")
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(code, message, request_id),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(AluneError)
    async def expected(request: Request, exc: AluneError) -> JSONResponse:
        request_id = _request_id(request)
        logger.info(
            "api_error request_id=%s path=%s code=%s", request_id, request.url.path, exc.code
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message_vi, request_id),
            headers=_BEARER if exc.status_code == 401 else None,
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        request_id = _request_id(request)
        # The traceback stays on the server; never in the response
        logger.exception("api_crash request_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(
            status_code=500,
            content=error_body("internal_error", UNEXPECTED_MESSAGE, request_id),
        )
