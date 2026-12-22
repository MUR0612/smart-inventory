"""Collection items."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from app.services.collection import CollectionService

from . import schemas
from .common import Confirmed, Ready, errors

router = APIRouter(prefix="/models", tags=["models"], dependencies=[Ready])
_NOT_FOUND = "MODEL_NOT_FOUND"
_CONFLICT = "DUPLICATE_MODEL, POTENTIAL_DUPLICATE, CONCURRENT_OPERATION"


def _service(request: Request) -> CollectionService:
    return request.app.state.collection


Service = Annotated[CollectionService, Depends(_service)]


@router.get("", response_model=schemas.ItemList, responses=errors())
def list_items(
    service: Service,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[Literal["25", "50", "100"], Query()] = "50",
) -> dict[str, Any]:
    """All items, newest first."""
    size = int(page_size)
    items, total = service.items(page, size)
    pages = -(-total // size)
    return {"items": items, "pagination": {"page": page, "page_size": size, "total_items": total, "total_pages": pages}}


@router.post(
    "",
    status_code=201,
    response_model=schemas.ItemDetail,
    responses=errors(e404="REFERENCE_NOT_FOUND", e409=_CONFLICT),
)
def create_item(item: schemas.ItemCreate, service: Service, response: Response) -> dict[str, Any]:
    fields = {name: getattr(item, name) for name in schemas.ItemCreate.model_fields if name not in _NOT_COLUMNS}
    created = service.create(fields, item.collection.model_dump(), item.tag_ids, item.confirmed_duplicate_ids)
    response.headers["Location"] = f"/api/v1/models/{created['id']}"
    return created


@router.post("/duplicate-check", response_model=schemas.DuplicateReport, responses=errors(e404="REFERENCE_NOT_FOUND"))
def check_duplicates(candidate: schemas.DuplicateCheck, service: Service) -> dict[str, Any]:
    """Advice only: writes nothing, and the write checks again."""
    fields = {name: getattr(candidate, name) for name in schemas.IdentityInput.model_fields}
    return service.check_duplicates(fields, candidate.exclude_model_id).details()


@router.get("/{model_id}", response_model=schemas.ItemDetail, responses=errors(e404=_NOT_FOUND))
def get_item(model_id: schemas.BigId, service: Service) -> dict[str, Any]:
    return service.item(model_id)


@router.patch(
    "/{model_id}",
    response_model=schemas.ItemDetail,
    responses=errors(e404=f"{_NOT_FOUND}, REFERENCE_NOT_FOUND", e409=f"STALE_DATA_VERSION, {_CONFLICT}"),
)
def edit_item(model_id: schemas.BigId, patch: schemas.ItemPatch, service: Service) -> dict[str, Any]:
    """Details, notes and tags. Quantities and the wishlist have their own operations."""
    return service.edit(
        model_id,
        patch.expected_revision,
        fields=patch.sent(*_NOT_COLUMNS),
        state=patch.collection.sent() if patch.collection else {},
        tag_ids=patch.tag_ids,
        confirmed=patch.confirmed_duplicate_ids,
    )


@router.delete(
    "/{model_id}",
    status_code=204,
    responses=errors(e404=_NOT_FOUND, e409="STALE_DATA_VERSION, CONCURRENT_OPERATION"),
)
def delete_item(
    model_id: schemas.BigId, expected_revision: Annotated[schemas.BigId, Query()], confirm: Confirmed, service: Service
) -> None:
    """Permanently delete the item with its quantities, notes and tag links."""
    service.delete(model_id, expected_revision)


_NOT_COLUMNS = ("expected_revision", "collection", "tag_ids", "confirmed_duplicate_ids")
