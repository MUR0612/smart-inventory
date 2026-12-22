"""Map every failure to the error envelope without echoing any input."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.core.errors import AppError, ErrorCode
from app.core.request_context import request_id

from .responses import error_response

_HTTP_ERRORS = {
    404: (ErrorCode.ROUTE_NOT_FOUND, "This address does not exist."),
    405: (ErrorCode.METHOD_NOT_ALLOWED, "This method is not supported here."),
    413: (ErrorCode.PAYLOAD_TOO_LARGE, "The request is too large."),
    415: (ErrorCode.UNSUPPORTED_MEDIA_TYPE, "This content type is not supported."),
}
# Numeric limits are safe to return; other context entries can contain input.
_LIMITS = ("max_length", "min_length", "ge", "gt", "le", "lt")


def http_error(status: int) -> AppError:
    if status in _HTTP_ERRORS:
        return AppError(status, *_HTTP_ERRORS[status])
    if 400 <= status < 500:
        return AppError(status, ErrorCode.BAD_REQUEST, "The request could not be understood.")
    return internal_error()


def internal_error() -> AppError:
    return AppError(500, ErrorCode.INTERNAL_ERROR, "An unexpected error occurred.", {"request_id": request_id.get()})


def _field(error: dict[str, Any]) -> dict[str, Any]:
    location = list(error.get("loc", ()))
    if error.get("type") == "extra_forbidden" and location:
        location[-1] = "<unknown field>"  # the name itself is caller input
    field = {"loc": location, "type": error.get("type")}
    limits = {
        key: value
        for key, value in (error.get("ctx") or {}).items()
        if key in _LIMITS and isinstance(value, int | float)
    }
    return {**field, "limits": limits} if limits else field


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, error: AppError) -> JSONResponse:
        return error_response(error)

    @app.exception_handler(HTTPException)
    async def _http_error(_: Request, error: HTTPException) -> JSONResponse:
        headers = dict(error.headers or {})
        if error.status_code == 413:
            headers["Connection"] = "close"  # the rest of the body was not read
        return error_response(http_error(error.status_code), headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        errors = error.errors()
        if any(item.get("type") == "json_invalid" for item in errors):
            return error_response(AppError(400, ErrorCode.BAD_REQUEST, "The request body is not valid JSON."))
        return error_response(
            AppError(
                422,
                ErrorCode.VALIDATION_ERROR,
                "Some values are not valid.",
                {"fields": [_field(item) for item in errors[:100]]},
            )
        )

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, __: Exception) -> JSONResponse:
        # Starlette re-raises after this response; RequestBoundary logs it safely.
        return error_response(internal_error())
