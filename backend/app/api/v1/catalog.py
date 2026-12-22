"""Countries (read-only), car brands, model manufacturers and tags."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from app.services.catalog import CatalogService, Kind

from . import schemas
from .common import Confirmed, Ready, errors

router = APIRouter(dependencies=[Ready])
_NOT_FOUND = "REFERENCE_NOT_FOUND"
_NAME_CONFLICT = "DUPLICATE_NAME, CONCURRENT_OPERATION"


def _service(request: Request) -> CatalogService:
    return request.app.state.catalog


Service = Annotated[CatalogService, Depends(_service)]
ExpectedTime = Annotated[schemas.Timestamp, Query(description="updated_at of the entry that the user saw.")]


def _listed(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"items": items, "total": len(items)}


@router.get("/countries", tags=["countries"], response_model=schemas.CountryList, responses=errors())
def list_countries(service: Service) -> dict[str, Any]:
    return _listed(service.countries())


@router.get(
    "/countries/{entry_id}", tags=["countries"], response_model=schemas.Country, responses=errors(e404=_NOT_FOUND)
)
def get_country(entry_id: schemas.PathId, service: Service) -> dict[str, Any]:
    return service.country(entry_id)


def _add_routes(path: str, kind: Kind, create: type, patch: type, entry: type, listing: type) -> None:
    """The same operations for each of the three editable catalogs."""
    routes = APIRouter(prefix=f"/{path}", tags=[path])
    noun = path.replace("-", "_").removesuffix("s")

    @routes.get("", response_model=listing, responses=errors(), name=f"list_{noun}s")
    def list_entries(service: Service) -> dict[str, Any]:
        return _listed(service.entries(kind))

    @routes.post(
        "",
        status_code=201,
        response_model=entry,
        responses=errors(e404=_NOT_FOUND, e409=_NAME_CONFLICT),
        name=f"create_{noun}",
    )
    def create_entry(values: create, service: Service, response: Response) -> dict[str, Any]:
        created = service.create(kind, values.model_dump())
        response.headers["Location"] = f"/api/v1/{path}/{created['id']}"
        return created

    @routes.get("/{entry_id}", response_model=entry, responses=errors(e404=_NOT_FOUND), name=f"get_{noun}")
    def get_entry(entry_id: schemas.PathId, service: Service) -> dict[str, Any]:
        return service.entry(kind, entry_id)

    @routes.patch(
        "/{entry_id}",
        response_model=entry,
        responses=errors(e404=_NOT_FOUND, e409=f"STALE_DATA_VERSION, {_NAME_CONFLICT}"),
        name=f"edit_{noun}",
    )
    def edit_entry(entry_id: schemas.PathId, values: patch, service: Service) -> dict[str, Any]:
        return service.edit(kind, entry_id, values.expected_updated_at, values.sent("expected_updated_at"))

    if kind == "tags":

        @routes.delete(
            "/{entry_id}",
            status_code=204,
            responses=errors(e404=_NOT_FOUND, e409="STALE_DATA_VERSION, CONCURRENT_OPERATION"),
            name=f"delete_{noun}",
        )
        def delete_tag(
            entry_id: schemas.PathId,
            expected_updated_at: ExpectedTime,
            expected_model_count: Annotated[int, Query(ge=0, description="The count shown in the confirmation.")],
            confirm: Confirmed,
            service: Service,
        ) -> None:
            """Remove the tag from every item. Each affected item gets a new revision."""
            service.delete_tag(entry_id, expected_updated_at, expected_model_count)
    else:

        @routes.delete(
            "/{entry_id}",
            status_code=204,
            responses=errors(e404=_NOT_FOUND, e409="REFERENCE_IN_USE, STALE_DATA_VERSION, CONCURRENT_OPERATION"),
            name=f"delete_{noun}",
        )
        def delete_entry(
            entry_id: schemas.PathId, expected_updated_at: ExpectedTime, confirm: Confirmed, service: Service
        ) -> None:
            """Only possible while no item uses the entry."""
            service.delete(kind, entry_id, expected_updated_at)

    router.include_router(routes)


_add_routes("car-brands", "car_brands", schemas.BrandCreate, schemas.BrandPatch, schemas.Brand, schemas.BrandList)
_add_routes(
    "manufacturers", "model_manufacturers", schemas.EntryCreate, schemas.EntryPatch, schemas.Entry, schemas.EntryList
)
_add_routes("tags", "tags", schemas.EntryCreate, schemas.EntryPatch, schemas.Entry, schemas.EntryList)
