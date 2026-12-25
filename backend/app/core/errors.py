"""Application errors and the one response envelope (API_SPEC)."""

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    BAD_REQUEST = "BAD_REQUEST"
    REQUEST_ORIGIN_NOT_ALLOWED = "REQUEST_ORIGIN_NOT_ALLOWED"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    REFERENCE_NOT_FOUND = "REFERENCE_NOT_FOUND"
    REFERENCE_CACHE_UNAVAILABLE = "REFERENCE_CACHE_UNAVAILABLE"
    DUPLICATE_MODEL = "DUPLICATE_MODEL"
    POTENTIAL_DUPLICATE = "POTENTIAL_DUPLICATE"
    DUPLICATE_NAME = "DUPLICATE_NAME"
    STALE_DATA_VERSION = "STALE_DATA_VERSION"
    REFERENCE_IN_USE = "REFERENCE_IN_USE"
    CONCURRENT_OPERATION = "CONCURRENT_OPERATION"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INSUFFICIENT_PREORDER_QUANTITY = "INSUFFICIENT_PREORDER_QUANTITY"
    INSUFFICIENT_OWNED_QUANTITY = "INSUFFICIENT_OWNED_QUANTITY"
    QUANTITY_OVERFLOW = "QUANTITY_OVERFLOW"
    INVALID_MERGE_TARGET = "INVALID_MERGE_TARGET"
    CONFIRMATION_MISMATCH = "CONFIRMATION_MISMATCH"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    ROW_LIMIT_EXCEEDED = "ROW_LIMIT_EXCEEDED"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    INVALID_FORMAT = "INVALID_FORMAT"
    INVALID_IMAGE = "INVALID_IMAGE"
    COVER_NOT_FOUND = "COVER_NOT_FOUND"
    INVALID_MAPPING = "INVALID_MAPPING"
    IMPORT_SESSION_NOT_FOUND = "IMPORT_SESSION_NOT_FOUND"
    IMPORT_SESSION_EXPIRED = "IMPORT_SESSION_EXPIRED"
    IMPORT_SESSION_CONSUMED = "IMPORT_SESSION_CONSUMED"
    IMPORT_PREVIEW_STALE = "IMPORT_PREVIEW_STALE"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    ROUTE_NOT_FOUND = "ROUTE_NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"


class AppError(Exception):
    """An expected failure. ``message`` and ``details`` are sent to the client."""

    def __init__(self, status: int, code: ErrorCode, message: str, details: dict[str, Any] | None = None):
        super().__init__(code.value)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}

    def envelope(self) -> dict[str, Any]:
        return {"error": {"code": self.code.value, "message": self.message, "details": self.details}}


class DatabaseUnavailable(AppError):
    """``outcome`` tells the client whether a write may have been applied.

    ``unknown`` means the connection was lost while COMMIT was in flight: read
    the current state again, never repeat the write blindly.
    """

    def __init__(self, outcome: str = "not_committed", details: dict[str, Any] | None = None):
        message = (
            "The result of the change could not be confirmed."
            if outcome == "unknown"
            else "The database is not available."
        )
        super().__init__(503, ErrorCode.DATABASE_UNAVAILABLE, message, {"outcome": outcome, **(details or {})})
        self.outcome = outcome


class SchemaNotReady(DatabaseUnavailable):
    """The server answers, but the tables or the rights to use them are missing."""


class ConcurrentOperation(AppError):
    def __init__(self) -> None:
        super().__init__(
            409,
            ErrorCode.CONCURRENT_OPERATION,
            "Another operation is using this data. Nothing was changed.",
            {"outcome": "not_committed"},
        )
