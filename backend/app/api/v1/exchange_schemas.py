"""Request and response shapes of import (contract Batch 3)."""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.services.exchange.values import is_vehicle_year

from .schemas import BigId, CatalogId, Request, Text50, Text150

_MAX = 10_000  # as many as the file may have rows
RowNumber = Annotated[int, Field(ge=1, le=100_000)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Correction = Annotated[str, StringConstraints(max_length=200)]


class NameChoice(Request):
    """Either an existing entry or an explicit new one, for a name as the file writes it."""

    name: Name
    id: CatalogId | None = None
    create: bool = False

    @model_validator(mode="after")
    def _one_way(self):
        if (self.id is None) != self.create:
            raise PydanticCustomError("choice", "Give either id or create")
        return self


class BrandChoice(NameChoice):
    origin_country_code: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")] | None = None

    @model_validator(mode="after")
    def _origin_is_explicit(self):
        # An unknown origin is allowed, but only when the user says so (null), never by omission.
        if self.create and "origin_country_code" not in self.model_fields_set:
            raise PydanticCustomError("origin_required", "A new brand needs origin_country_code, which may be null")
        return self


def _vehicle_year(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    if not is_vehicle_year(value):
        raise PydanticCustomError("invalid_year", "Give 1984, a period such as 1984-1989, or 2025-")
    return value.strip()


YearCell = Annotated[str, StringConstraints(max_length=40)]


class RowFill(Request):
    generation: Text50 = None
    vehicle_variant: Text150 = None
    vehicle_year: Annotated[YearCell | None, AfterValidator(_vehicle_year)] = None


class RowChoice(Request):
    row: RowNumber
    action: Literal["import", "skip"] = "import"
    apply_changes: bool = False
    match_model_id: BigId | None = None
    create_distinct: bool = False
    accept_numeric: bool = False
    product_code: Correction | None = None
    race_number: Correction | None = None
    fill: RowFill = None


def _no_repeats(values: list, key) -> None:
    keys = [key(value) for value in values]
    if len(set(keys)) != len(keys):
        raise PydanticCustomError("not_unique", "The list contains a value twice")


class PreviewRequest(Request):
    sheet: Annotated[str, StringConstraints(max_length=100)] | None = None
    header_row: Annotated[int, Field(ge=1, le=100)] = 1
    mapping: dict[Annotated[str, StringConstraints(max_length=40)], Annotated[int, Field(ge=0, le=99)]] | None = None
    strategy: Literal["skip", "snapshot", "incremental"] = "skip"
    brands: list[BrandChoice] = Field(default_factory=list, max_length=_MAX)
    manufacturers: list[NameChoice] = Field(default_factory=list, max_length=_MAX)
    tags: list[NameChoice] = Field(default_factory=list, max_length=_MAX)
    rows: list[RowChoice] = Field(default_factory=list, max_length=_MAX)

    @model_validator(mode="after")
    def _unique(self):
        _no_repeats(self.rows, lambda choice: choice.row)
        for found in (self.brands, self.manufacturers, self.tags):
            _no_repeats(found, lambda choice: choice.name)
        return self


class CommitRequest(Request):
    token: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    rows: list[RowNumber] = Field(max_length=_MAX, description="The rows that the user confirmed.")


class Sheet(BaseModel):
    name: str
    first_rows: list[list[str]]


class ImportSession(BaseModel):
    session_id: str
    expires_at: datetime
    file_type: Literal["xlsx", "csv"]
    default_sheet: str
    sheets: list[Sheet]


class Classification(BaseModel):
    name: str
    status: Literal["existing", "new", "suggested", "unresolved"]
    id: int | None
    stored_name: str | None
    matched: Literal["chosen"] | None
    origin_country_code: str | None


class Classifications(BaseModel):
    brands: list[Classification]
    manufacturers: list[Classification]
    tags: list[Classification]


class PreviewSummary(BaseModel):
    new: int
    update: int
    unchanged: int
    skipped: int
    error: int
    needs_resolution: int


class PreviewMatch(BaseModel):
    model_id: str | None
    row: int | None
    model_name: str
    reasons: list[str]
    differing_fields: list[str]


class PreviewRow(BaseModel):
    row: int
    status: Literal["new", "update", "unchanged", "skipped", "error", "needs_resolution"]
    reasons: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    values: dict[str, Any]
    model_id: str | None
    revision: str | None
    changes: dict[str, dict[str, Any]]
    matches: list[PreviewMatch]


class Preview(BaseModel):
    token: str
    headers: list[str]
    mapping: dict[str, int]
    warnings: list[str]
    classifications: Classifications
    summary: PreviewSummary
    rows: list[PreviewRow]


class CommitRow(BaseModel):
    row: int
    result: Literal["new", "update", "unchanged"]
    model_id: str


class CreatedEntries(BaseModel):
    brands: int
    manufacturers: int
    tags: int


class CommitResult(BaseModel):
    created: int
    updated: int
    unchanged: int
    created_entries: CreatedEntries
    rows: list[CommitRow]
