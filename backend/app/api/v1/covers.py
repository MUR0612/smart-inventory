"""The cover image of a collection item."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.api.error_handlers import http_error
from app.services.covers import CoverService
from app.services.images import CONTENT_TYPES

from . import schemas
from .common import Confirmed, Ready, errors

router = APIRouter(prefix="/models/{model_id}/cover", tags=["covers"], dependencies=[Ready])
Revision = Annotated[schemas.BigId, Query()]


def _service(request: Request) -> CoverService:
    return request.app.state.covers


Service = Annotated[CoverService, Depends(_service)]
_BYTES = {"schema": {"type": "string", "format": "binary"}}


@router.put(
    "",
    response_model=schemas.ItemDetail,
    responses=errors(
        e404="MODEL_NOT_FOUND",
        e409="STALE_DATA_VERSION, CONCURRENT_OPERATION",
        e413="FILE_TOO_LARGE",
        e415="UNSUPPORTED_FILE_TYPE",
        e422="VALIDATION_ERROR, INVALID_IMAGE",
    ),
    openapi_extra={"requestBody": {"required": True, "content": dict.fromkeys(CONTENT_TYPES, _BYTES)}},
)
async def put_cover(
    model_id: schemas.BigId, expected_revision: Revision, request: Request, service: Service
) -> dict[str, Any]:
    """Add or replace the cover. The body is the picture itself; a small JPEG made from it is stored."""
    with service.place():
        try:
            data = b"".join([chunk async for chunk in request.stream()])  # BodyPolicy limits type and size
        except ClientDisconnect:
            raise http_error(400) from None
        content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        return await run_in_threadpool(service.replace, model_id, expected_revision, data, content_type)


@router.get(
    "",
    response_class=Response,
    responses={
        200: {"description": "The stored picture.", "content": {"image/jpeg": _BYTES}},
        304: {"description": "The picture that the client has is still the cover."},
        **errors(e404="MODEL_NOT_FOUND, COVER_NOT_FOUND"),
    },
)
def get_cover(
    model_id: schemas.BigId,
    v: Annotated[schemas.CoverDigest, Query(description="The digest of the cover.")],
    service: Service,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    """The picture with this digest, and never another one."""
    etag = f'"{v}"'
    given = {value.strip().removeprefix("W/") for value in (if_none_match or "").split(",")}
    content = service.content(model_id, bytes.fromhex(v), known=bool(given & {etag, "*"}))
    # Kept by the browser, but used only after asking again: a removed or replaced cover must not reappear.
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if content is None:
        return Response(status_code=304, headers=headers)
    return Response(content, media_type="image/jpeg", headers=headers)


@router.delete(
    "",
    response_model=schemas.ItemDetail,
    responses=errors(e404="MODEL_NOT_FOUND, COVER_NOT_FOUND", e409="STALE_DATA_VERSION, CONCURRENT_OPERATION"),
)
def delete_cover(
    model_id: schemas.BigId, expected_revision: Revision, confirm: Confirmed, service: Service
) -> dict[str, Any]:
    """Permanently remove the cover. The item stays."""
    return service.remove(model_id, expected_revision)
