"""Structured JSON logs that cannot carry user data.

* DCMS code logs an event name plus fields from an allow-list.
* Exceptions are reduced to type names, the database error number and code
  locations. Their messages are dropped, because drivers and validators put SQL
  parameters, key values and rejected input into them.
* Records from libraries keep only their unformatted template.
"""

import json
import logging
import sys
import threading
import traceback
from datetime import UTC, datetime
from typing import Any

from .request_context import request_id

LOGGER_NAME = "dcms"
_FIELDS = frozenset(
    {
        "applied",
        "component",
        "db_errno",
        "duration_ms",
        "environment",
        "error_code",
        "method",
        "outcome",
        "reason",
        "route",
        "schema_expected",
        "schema_found",
        "status",
        "variables",
        "version",
    }
)
_MAX_TEXT = 200
_MAX_FRAMES = 12


def describe_exception(exc: BaseException) -> dict[str, Any]:
    types: list[str] = []
    errno: int | None = None
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(types) < 8:
        seen.add(id(current))
        types.append(f"{type(current).__module__}.{type(current).__qualname__}")
        if errno is None:
            errno = database_errno(current)
        current = current.__cause__ or current.__context__
    frames = [
        f"{frame.f_code.co_filename.rpartition('/')[2]}:{line}:{frame.f_code.co_name}"
        for frame, line in traceback.walk_tb(exc.__traceback__)
    ][-_MAX_FRAMES:]
    described: dict[str, Any] = {"exc_types": types, "frames": frames}
    if errno is not None:
        described["db_errno"] = errno
    return described


def database_errno(exc: BaseException) -> int | None:
    """MySQL error number of a driver error or of the SQLAlchemy error around it."""
    original = getattr(exc, "orig", exc)
    if type(original).__module__.startswith("pymysql") and original.args and isinstance(original.args[0], int):
        return original.args[0]
    return None


def _clean(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, list | tuple):
        return [_clean(item) for item in value][:50]
    return str(value)[:_MAX_TEXT]


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
        }
        if record.name == LOGGER_NAME:
            payload["event"] = record.getMessage()
            fields = getattr(record, "dcms_fields", {})
            payload.update({key: _clean(value) for key, value in fields.items() if key in _FIELDS})
        else:
            template = str(record.msg)
            safe = len(template) <= _MAX_TEXT and "\n" not in template.rstrip("\n")
            payload["event"] = "library"
            payload["template"] = template.rstrip("\n") if safe else "[redacted]"
        if (current := request_id.get()) is not None:
            payload["request_id"] = current
        if record.exc_info and record.exc_info[1] is not None:
            payload.update(describe_exception(record.exc_info[1]))
        return json.dumps(payload, ensure_ascii=True)


def log_event(level: int, event: str, exc: BaseException | None = None, **fields: Any) -> None:
    logging.getLogger(LOGGER_NAME).log(level, event, exc_info=exc, extra={"dcms_fields": fields})


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    logging.captureWarnings(True)
    # The interpreter's default hooks would print full messages to stderr.
    sys.excepthook = lambda _type, exc, _tb: log_event(logging.CRITICAL, "uncaught_exception", exc=exc)
    threading.excepthook = lambda args: log_event(logging.CRITICAL, "uncaught_exception", exc=args.exc_value)
