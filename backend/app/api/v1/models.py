"""Collection items."""

from functools import partial
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from app.core.search import SearchQuery
from app.services import transitions
from app.services.collection import CollectionService
from app.services.mutations import MutationService, NewTarget

from . import schemas
from .common import Confirmed, Ready, errors

router = APIRouter(prefix="/models", tags=["models"], dependencies=[Ready])
_NOT_FOUND = "MODEL_NOT_FOUND"
_CONFLICT = "DUPLICATE_MODEL, POTENTIAL_DUPLICATE, CONCURRENT_OPERATION"


def _service(request: Request) -> CollectionService:
    return request.app.state.collection


Service = Annotated[CollectionService, Depends(_service)]


def _mutations(request: Request) -> MutationService:
    return request.app.state.mutations


Mutations = Annotated[MutationService, Depends(_mutations)]
_CHANGE = "STALE_DATA_VERSION, CONCURRENT_OPERATION"
tuners = APIRouter(prefix="/tuners", tags=["tuners"], dependencies=[Ready])


def search_query(params: schemas.ItemQuery) -> SearchQuery:
    return SearchQuery(
        text=params.q,
        statuses=() if "all" in params.status else tuple(params.status),
        origin_country_ids=tuple(params.country_id),
        market_country_ids=tuple(params.market_country_id),
        car_brand_ids=tuple(params.car_brand_id),
        manufacturer_ids=tuple(params.model_manufacturer_id),
        scales=tuple(params.scale_denominator),
        scale_unknown=params.scale_unknown,
        categories=tuple(params.vehicle_category),
        tuners=tuple(params.tuner),
        tag_ids=tuple(dict.fromkeys(params.tag_id)),
        all_tags=params.tag_mode == "all",
        sort=params.sort,
        descending=params.direction == "desc",
    )


@router.get("", response_model=schemas.ItemList, responses=errors())
def list_items(service: Service, params: Annotated[schemas.ItemQuery, Query()]) -> dict[str, Any]:
    """Search, filter, sort and page. Without parameters: all items, newest first."""
    query = search_query(params)
    size = int(params.page_size)
    items, total = service.items(query, params.page, size)
    pages = -(-total // size)
    return {
        "items": items,
        "pagination": {"page": params.page, "page_size": size, "total_items": total, "total_pages": pages},
    }


@tuners.get("", response_model=schemas.TunerList, responses=errors())
def list_tuners(service: Service) -> dict[str, Any]:
    """Every tuning brand name in use, with its number of items. The names fit the tuner filter of GET /models."""
    found = service.tuners()
    return {"items": found, "total": len(found)}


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


# --- quantities and wishlist: each request is one atomic change of one item


def _state_route(path: str, method: str, e409: str = _CHANGE, e422: str = "VALIDATION_ERROR"):
    return router.api_route(
        f"/{{model_id}}/{path}",
        methods=[method],
        response_model=schemas.ItemDetail,
        responses=errors(e404=_NOT_FOUND, e409=e409, e422=e422),
    )


_ADDS = "VALIDATION_ERROR, QUANTITY_OVERFLOW"
_TAKES = f"{_CHANGE}, INSUFFICIENT_PREORDER_QUANTITY"


@_state_route("preorder", "POST", e422=_ADDS)
def add_preorder(model_id: schemas.BigId, body: schemas.Conversion, service: Service) -> dict[str, Any]:
    """Preorder more units. Clears the wishlist flag unless keep_wishlist is true."""
    change = partial(transitions.preorder, quantity=body.quantity, keep_wishlist=body.keep_wishlist)
    return service.change_state(model_id, body.expected_revision, change)


@_state_route("receive", "POST", e409=_TAKES, e422=_ADDS)
def receive(model_id: schemas.BigId, body: schemas.Movement, service: Service) -> dict[str, Any]:
    """Preordered units arrive: they become owned."""
    change = partial(transitions.receive, quantity=body.quantity)
    return service.change_state(model_id, body.expected_revision, change)


@_state_route("cancel-preorder", "POST", e409=_TAKES)
def cancel_preorder(model_id: schemas.BigId, body: schemas.Movement, service: Service) -> dict[str, Any]:
    """Cancel preordered units. Owned units stay."""
    change = partial(transitions.cancel_preorder, quantity=body.quantity)
    return service.change_state(model_id, body.expected_revision, change)


@_state_route("purchase", "POST", e422=_ADDS)
def purchase(model_id: schemas.BigId, body: schemas.Conversion, service: Service) -> dict[str, Any]:
    """Add owned units to any item. Clears the wishlist flag unless keep_wishlist is true."""
    change = partial(transitions.purchase, quantity=body.quantity, keep_wishlist=body.keep_wishlist)
    return service.change_state(model_id, body.expected_revision, change)


@_state_route("wishlist", "PATCH")
def set_wishlist(model_id: schemas.BigId, body: schemas.WishlistPatch, service: Service) -> dict[str, Any]:
    change = partial(transitions.set_wishlist, value=body.is_wishlist)
    return service.change_state(model_id, body.expected_revision, change)


@_state_route("quantities", "PATCH")
def correct_quantities(model_id: schemas.BigId, body: schemas.QuantityPatch, service: Service) -> dict[str, Any]:
    """Manual correction of the stored counts."""
    change = partial(transitions.correct, owned=body.owned_quantity, preorder_count=body.preorder_quantity)
    return service.change_state(model_id, body.expected_revision, change)


# --- merge and customize: preview first, then commit with both revisions


@router.post(
    "/{model_id}/merge/preview",
    response_model=schemas.MergePreview,
    responses=errors(e404=f"{_NOT_FOUND}, REFERENCE_NOT_FOUND", e422="VALIDATION_ERROR, INVALID_MERGE_TARGET"),
)
def preview_merge(model_id: schemas.BigId, body: schemas.MergePreviewRequest, service: Mutations) -> dict[str, Any]:
    """What merging this item into the target would produce. Writes nothing."""
    state = None if body.collection is None else body.collection.model_dump()
    return service.preview_merge(model_id, body.target_id, state, body.tag_ids, body.cover_from)


@router.post(
    "/{model_id}/merge",
    response_model=schemas.ItemDetail,
    responses=errors(
        e404=f"{_NOT_FOUND}, REFERENCE_NOT_FOUND",
        e409=f"{_CHANGE}, CONFIRMATION_MISMATCH",
        e422="VALIDATION_ERROR, INVALID_MERGE_TARGET",
    ),
)
def merge(model_id: schemas.BigId, body: schemas.MergeCommit, service: Mutations) -> dict[str, Any]:
    """Keep the target with the confirmed values and delete this item. Returns the target."""
    return service.merge(
        model_id,
        body.expected_revision,
        body.target_id,
        body.target_expected_revision,
        body.collection.model_dump(),
        body.tag_ids,
        body.confirmation,
        body.cover_from,
    )


def _new_target(item: schemas.NewTargetItem | None) -> NewTarget | None:
    if item is None:
        return None
    extra = ("notes", "tag_ids", "confirmed_duplicate_ids")
    fields = {name: getattr(item, name) for name in type(item).model_fields if name not in extra}
    return NewTarget(fields, item.notes, item.tag_ids, item.confirmed_duplicate_ids)


_MOVE_409 = "INSUFFICIENT_OWNED_QUANTITY"
_MOVE_422 = "VALIDATION_ERROR, INVALID_MERGE_TARGET, QUANTITY_OVERFLOW"


@router.post(
    "/{model_id}/customize/preview",
    response_model=schemas.CustomizePreviewResult,
    responses=errors(e404=f"{_NOT_FOUND}, REFERENCE_NOT_FOUND", e409=_MOVE_409, e422=_MOVE_422),
)
def preview_customize(model_id: schemas.BigId, body: schemas.CustomizePreview, service: Mutations) -> dict[str, Any]:
    """What moving units to a customized item would produce. Writes nothing."""
    return service.preview_customize(model_id, body.quantity, body.target_id, _new_target(body.new_target))


@router.post(
    "/{model_id}/customize",
    response_model=schemas.CustomizeResult,
    responses={
        201: {
            "model": schemas.CustomizeResult,
            "description": "The customized target was created.",
            "headers": {"Location": {"schema": {"type": "string"}, "description": "The new item."}},
        },
        **errors(
            e404=f"{_NOT_FOUND}, REFERENCE_NOT_FOUND",
            e409=f"{_MOVE_409}, {_CHANGE}, DUPLICATE_MODEL, POTENTIAL_DUPLICATE, CONFIRMATION_MISMATCH",
            e422=_MOVE_422,
        ),
    },
)
def customize(
    model_id: schemas.BigId, body: schemas.CustomizeCommit, service: Mutations, response: Response
) -> dict[str, Any]:
    """Move owned units to a customized item. 201 when that item is created."""
    new = _new_target(body.new_target)
    if new is None:
        return service.customize_existing(
            model_id,
            body.expected_revision,
            body.quantity,
            body.target_id,
            body.target_expected_revision,
            body.confirmation,
        )
    result = service.customize_new(model_id, body.expected_revision, body.quantity, new, body.confirmation)
    response.status_code = 201
    response.headers["Location"] = f"/api/v1/models/{result['target']['id']}"
    return result


_NOT_COLUMNS = ("expected_revision", "collection", "tag_ids", "confirmed_duplicate_ids")
