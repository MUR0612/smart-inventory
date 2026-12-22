"""Send the error envelope, inside and outside the FastAPI application."""

from starlette.responses import JSONResponse

from app.core.errors import AppError


def error_response(error: AppError, headers: dict[str, str] | None = None) -> JSONResponse:
    response = JSONResponse(error.envelope(), status_code=error.status, headers=headers)
    if error.status == 503:
        response.headers["Retry-After"] = "5"
    return response
