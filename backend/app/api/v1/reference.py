"""Smart Catalog and assisted entry. These routes do not need the database."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.services.identity import normalize_text
from app.services.reference.photos import ConfirmedPhotos, PhotoId, PhotoPreview, PhotoReference
from app.services.reference.vehicles import Candidate, Catalog, Online, SearchResult, VehicleReference, WikidataId

from . import schemas
from .common import errors
from .exchange_schemas import RowNumber

router = APIRouter(prefix="/reference", tags=["reference"])
_ERRORS = errors(database=False)
_PHOTO_ERRORS = errors(database=False, e404="REFERENCE_NOT_FOUND", e503="REFERENCE_CACHE_UNAVAILABLE")


def _vehicles(request: Request) -> VehicleReference:
    return request.app.state.reference_vehicles


def _photos(request: Request) -> PhotoReference:
    return request.app.state.reference_photos


Vehicles = Annotated[VehicleReference, Depends(_vehicles)]
Photos = Annotated[PhotoReference, Depends(_photos)]


class VehicleSearch(schemas.Request):
    brand: schemas.EntryName
    query: schemas.ModelName
    online: bool = False


class PhotoLookup(schemas.Request):
    wikidata_id: WikidataId
    online: bool = False


class PhotoVehicle(schemas.Request):
    brand: schemas.EntryName
    model_name: schemas.ModelName
    generation: schemas.Text50 = None


class ConfirmPhoto(PhotoVehicle):
    photo_id: PhotoId


class CompletionRow(PhotoVehicle):
    row: RowNumber


class CompletionRequest(schemas.Request):
    rows: Annotated[list[CompletionRow], Field(max_length=200)]
    online: bool = False


class CompletedRow(BaseModel):
    row: int
    candidates: list[Candidate]


class CompletionResult(BaseModel):
    rows: list[CompletedRow]
    online: Online


@router.get("/catalog", responses=_ERRORS)
def reference_catalog(service: Vehicles) -> Catalog:
    return service.catalog


@router.post("/vehicles/search", responses=_ERRORS)
def search_reference_vehicles(body: VehicleSearch, service: Vehicles) -> SearchResult:
    return service.search(body.brand, body.query, body.online)


@router.post("/photos/preview", responses=_ERRORS)
def preview_reference_photo(body: PhotoLookup, service: Photos) -> PhotoPreview:
    return service.preview(body.wikidata_id, body.online)


@router.get("/photos", responses=_ERRORS)
def list_reference_photos(service: Photos) -> ConfirmedPhotos:
    return service.confirmed()


@router.put("/photos/confirm", status_code=204, responses=_PHOTO_ERRORS)
def confirm_reference_photo(body: ConfirmPhoto, service: Photos) -> None:
    service.confirm(body.brand, body.model_name, body.generation, body.photo_id)


@router.post("/photos/unconfirm", status_code=204, responses=errors(database=False, e503="REFERENCE_CACHE_UNAVAILABLE"))
def unconfirm_reference_photo(body: PhotoVehicle, service: Photos) -> None:
    service.unconfirm(body.brand, body.model_name, body.generation)


@router.get(
    "/photos/{photo_id}",
    response_class=Response,
    responses={
        **errors(database=False, e404="REFERENCE_NOT_FOUND"),
        200: {"content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
    },
)
def get_reference_photo(photo_id: str, service: Photos) -> Response:
    return Response(service.content(photo_id), media_type="image/jpeg")


@router.post("/complete", responses=_ERRORS)
def complete_reference_rows(body: CompletionRequest, service: Vehicles) -> CompletionResult:
    # Repeat rows share a lookup, including a miss or a failed online request.
    lookups = {}
    rows = []
    states = set()
    for row in body.rows:
        key = service.search_key(row.brand, row.model_name)
        if key not in lookups:
            lookups[key] = service.search(row.brand, row.model_name, body.online)
        found = lookups[key]
        states.add(found.online)
        generation = normalize_text(row.generation)
        candidates = [
            candidate
            for candidate in found.candidates
            if generation is None or normalize_text(candidate.generation) in (None, generation)
        ]
        rows.append(CompletedRow(row=row.row, candidates=candidates))
    online: Online = "not_needed" if body.online else "off"
    if "failed" in states:
        online = "failed"
    elif "used" in states:
        online = "used"
    return CompletionResult(rows=rows, online=online)
