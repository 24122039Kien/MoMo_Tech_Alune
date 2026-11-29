"""
Who reads what: users read the app, engineers read the logs.

- Logs: one line per event, JSON in prod, each carrying the request's id, so a user's
  "error #a1b2c3d4" leads to every step of that request. The app's own log lines are
  written "event key=value ..."; in JSON they become fields.
- API answers: in prod the technical fields of a chat answer (tools, latency, retries)
  are blanked unless the caller sends the admin key (schemas.ChatMeta).

Logs never hold prompts, answers, keys or account numbers (see llm/providers/gateway.py).
"""

import hmac
import json
import logging
import re
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

# "-" outside a request (startup, scripts)
request_id: ContextVar[str] = ContextVar("request_id", default="-")
# False only inside a public request: tests, eval and scripts see everything
show_debug: ContextVar[bool] = ContextVar("show_debug", default=True)

_SAFE_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")
_FIELD = re.compile(r"(?<!\S)([A-Za-z_]\w*)=(\S*)")
_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def new_request_id(incoming: str | None) -> str:
    """The caller's id when it is harmless, else a new one: it is written into the logs."""
    if incoming and _SAFE_ID.match(incoming):
        return incoming
    return uuid.uuid4().hex[:8]


def may_see_debug(app_env: str, admin_key: str, sent_key: str | None) -> bool:
    if app_env != "prod":
        return True
    return bool(admin_key) and hmac.compare_digest((sent_key or "").encode(), admin_key.encode())


def _value(text: str):
    if text in ("True", "False"):
        return text == "True"
    if text == "None":
        return None
    if _NUMBER.match(text):
        return float(text) if "." in text else int(text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        line = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id.get(),
        }
        event, _, rest = message.partition(" ")
        fields = _FIELD.findall(rest)
        if fields and "=" not in event:
            line["event"] = event
            for key, text in fields:
                line.setdefault(key, _value(text))
        else:
            line["message"] = message
        if record.exc_info:
            line["exception"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def __init__(self):
        super().__init__("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        record.request_id = request_id.get()
        return super().format(record)


def setup_logging(log_format: str) -> None:
    """The app's logs (logger "alune") to stderr from INFO up. Safe to call again."""
    logger = logging.getLogger("alune")
    for handler in [h for h in logger.handlers if getattr(h, "_alune", False)]:
        logger.removeHandler(handler)
    handler = logging.StreamHandler()
    handler._alune = True
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
