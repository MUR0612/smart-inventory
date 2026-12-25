"""Import and export."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import model_validator
from pydantic_core import PydanticCustomError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.core.errors import AppError, ErrorCode
from app.core.search import SearchQuery
from app.services.exchange import readers
from app.services.exchange.exporter import MEDIA_TYPES, ExportService
from app.services.exchange.importer import ImportService
from app.services.exchange.options import Options
from app.services.exchange.planner import Choice, Decision

from . import exchange_schemas as shapes
from .common import Ready, errors
from .models import search_query
from .schemas import ItemQuery

router = APIRouter(dependencies=[Ready])
_SESSION = "IMPORT_SESSION_NOT_FOUND"
_SESSION_ERRORS = {
    "e404": _SESSION,
    "e409": "IMPORT_PREVIEW_STALE, IMPORT_SESSION_CONSUMED, CONCURRENT_OPERATION",
    "e410": "IMPORT_SESSION_EXPIRED",
}
_FILE_ERRORS = {"e413": "FILE_TOO_LARGE, ROW_LIMIT_EXCEEDED", "e415": "UNSUPPORTED_FILE_TYPE"}
_UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


def _imports(request: Request) -> ImportService:
    return request.app.state.imports


def _exports(request: Request) -> ExportService:
    return request.app.state.exports


Imports = Annotated[ImportService, Depends(_imports)]
Exports = Annotated[ExportService, Depends(_exports)]
SessionId = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{32}$")]


def _download(content: bytes, file_format: str, filename: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content, media_type=MEDIA_TYPES[file_format], headers=headers)


@router.get("/imports/template", tags=["imports"], response_class=Response, responses=errors())
def import_template(service: Exports) -> Response:
    """An empty XLSX file with the column names, instructions and the allowed codes."""
    return _download(service.template(), "xlsx", "dcms-import-template.xlsx")


@router.post(
    "/imports/sessions",
    tags=["imports"],
    status_code=201,
    response_model=shapes.ImportSession,
    responses=errors(e409="CONCURRENT_OPERATION", **_FILE_ERRORS),
    openapi_extra=_UPLOAD_BODY,
)
async def upload_import(request: Request, service: Imports) -> dict[str, Any]:
    """Read the file into a session that lasts 30 minutes. Nothing is written to the database."""
    if not request.headers.get("content-type", "").startswith("multipart/form-data"):
        raise AppError(415, ErrorCode.UNSUPPORTED_MEDIA_TYPE, "Send the file as multipart/form-data.")
    async with request.form(max_files=1, max_fields=0) as form:
        part = form.get("file")
        if not isinstance(part, UploadFile):
            raise AppError(422, ErrorCode.VALIDATION_ERROR, 'Send one file in the field "file".')
        data = await part.read(readers.MAX_FILE_BYTES + 1)
        filename = part.filename or ""
    return await run_in_threadpool(service.upload, filename, data)


@router.get(
    "/imports/sessions/{session_id}",
    tags=["imports"],
    response_model=shapes.ImportSession,
    responses=errors(**_SESSION_ERRORS),
)
def get_import(session_id: SessionId, service: Imports) -> dict[str, Any]:
    return service.status(session_id)


@router.delete("/imports/sessions/{session_id}", tags=["imports"], status_code=204, responses=errors(**_SESSION_ERRORS))
def cancel_import(session_id: SessionId, service: Imports) -> None:
    service.cancel(session_id)


def _options(body: shapes.PreviewRequest) -> Options:
    choices = {
        kind: {
            item.name: Choice(item.id, item.create, getattr(item, "origin_country_code", None))
            for item in getattr(body, kind)
        }
        for kind in ("brands", "manufacturers", "tags")
    }
    rows = {
        item.row: Decision(
            skip=item.action == "skip",
            apply_changes=item.apply_changes,
            match_model_id=item.match_model_id,
            create_distinct=item.create_distinct,
            accept_numeric=item.accept_numeric,
            values={
                name: value
                for name, value in (("product_code", item.product_code), ("race_number", item.race_number))
                if value is not None
            },
            fill=item.fill.model_dump(exclude_none=True) if item.fill is not None else {},
        )
        for item in body.rows
    }
    return Options(body.sheet, body.header_row, body.mapping, body.strategy, choices, rows)


@router.post(
    "/imports/sessions/{session_id}/preview",
    tags=["imports"],
    response_model=shapes.Preview,
    responses=errors(e400="BAD_REQUEST, INVALID_FORMAT, INVALID_MAPPING", **_SESSION_ERRORS, **_FILE_ERRORS),
)
def preview_import(session_id: SessionId, body: shapes.PreviewRequest, service: Imports) -> dict[str, Any]:
    """Show what each row would do. Writes nothing."""
    return service.preview(session_id, _options(body))


@router.post(
    "/imports/sessions/{session_id}/commit",
    tags=["imports"],
    response_model=shapes.CommitResult,
    responses=errors(**_SESSION_ERRORS),
)
def commit_import(session_id: SessionId, body: shapes.CommitRequest, service: Imports) -> dict[str, Any]:
    """Write the confirmed rows of the latest preview, all or nothing."""
    return service.commit(session_id, body.token, body.rows)


class ExportQuery(ItemQuery):
    """The filters of GET /models. An export is never paged."""

    format: Literal["xlsx", "csv", "json"]
    scope: Literal["all", "filtered"] = "all"

    @model_validator(mode="after")
    def _whole_set(self):
        sent = self.model_fields_set
        if sent & {"page", "page_size"}:
            raise PydanticCustomError("not_paged", "An export has no pages")
        if self.scope == "all" and sent - {"format", "scope", "sort", "direction"}:
            raise PydanticCustomError("filters_without_scope", "Filters need scope=filtered")
        return self


@router.get("/exports", tags=["exports"], response_class=Response, responses=errors())
def export_items(service: Exports, params: Annotated[ExportQuery, Query()]) -> Response:
    """Download every item, or every item that matches the filters."""
    query: SearchQuery = search_query(params)
    content, filename, importable = service.export(params.format, params.scope, query)
    response = _download(content, params.format, filename)
    if params.format != "json":  # JSON is never imported
        response.headers["X-DCMS-Reimportable"] = "true" if importable else "false"
    return response
