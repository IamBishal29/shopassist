"""Structured JSON logging with a per-request id, built on the standard library.

Every record becomes one JSON line, so log tools can filter by field
(`request_id`, `status`, `latency_ms`) instead of parsing free text.
"""

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

# Like AsyncLocal<T> in .NET: each request (async task) sees its own value.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Attributes every LogRecord has; anything else came from `extra={...}`.
_STANDARD_ATTRS = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
    "color_message",  # uvicorn adds an ANSI-coloured copy of the message
}


_base_factory = logging.getLogRecordFactory()


def _record_factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
    # Stamp the id when the record is created (in the request's context), not when it is
    # formatted, which may happen later or on another thread (queue handlers, test capture).
    record = _base_factory(*args, **kwargs)
    record.request_id = request_id_var.get()
    return record


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and key not in payload:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        # default=str: an unusual value (UUID, datetime) must never crash a log call.
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Route all loggers (ours, uvicorn, sqlalchemy) through one JSON handler on stdout."""
    logging.setLogRecordFactory(_record_factory)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    # Replace only our own handler (idempotent); keep others, e.g. pytest's capture.
    root.handlers = [h for h in root.handlers if not isinstance(h.formatter, JsonFormatter)]
    root.addHandler(handler)
    root.setLevel(level.upper())
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    # Our middleware logs each request; uvicorn's access log would duplicate it.
    logging.getLogger("uvicorn.access").disabled = True


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{6,}\d")  # 8+ digits with separators; keeps "#1042"


def redact(text: str, max_chars: int = 40) -> str:
    """Safe preview of user text for logs: mask emails and phone-like numbers, truncate.

    Log `len(text)` separately if size matters; never log the full message.
    """
    masked = _PHONE.sub("[phone]", _EMAIL.sub("[email]", text))
    masked = " ".join(masked.split())  # collapse newlines: one log line stays one line
    return masked if len(masked) <= max_chars else masked[:max_chars] + "…"
