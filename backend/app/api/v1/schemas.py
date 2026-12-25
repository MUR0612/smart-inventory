"""Request and response shapes (contract CP-5).

Requests are strict: no unknown fields and no conversion between types. Item IDs
and revisions are 64-bit, which JavaScript numbers cannot hold, so they travel as
decimal strings and are plain integers inside the application.
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    WithJsonSchema,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.services.identity import normalize_text
from app.services.text import InvalidText, clean_line, clean_notes

MAX_INT = 2**32 - 1
MAX_BIGINT = 2**64 - 1
NOTES_LENGTH = 10_000
NORMALIZED_NAME_LENGTH = 200


def _number(limit: int):
    def convert(value: str) -> int:
        number = int(value)
        if number > limit:
            raise PydanticCustomError("less_than_equal", "The number is too large")
        return number

    return AfterValidator(convert)


# Declared as text, delivered to the application as int.
BigId = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,19}$"), _number(MAX_BIGINT)]
PathId = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,9}$"), _number(MAX_INT)]
CatalogId = Annotated[int, Field(ge=1, le=MAX_INT)]
Quantity = Annotated[int, Field(ge=0, le=MAX_INT)]
Year = Annotated[int, Field(ge=1000, le=9999)]


def _last_year(value: int) -> int:
    if value and value < 1000:
        raise PydanticCustomError("greater_than_equal", "Give a year, or 0 for still in production")
    return value


# The last year of the vehicle period: a year, or 0 while the car is still in production.
LastYear = Annotated[
    int, Field(ge=0, le=9999, description="0: still in production; else a year."), AfterValidator(_last_year)
]
Category = Literal["road", "tuned", "race", "police", "emergency", "commercial", "concept", "other"]


def _text(limit: int, clean=clean_line, required: bool = False):
    def check(value: str | None) -> str | None:
        if value is None:
            return None
        try:
            cleaned = clean(value)
        except InvalidText:
            raise PydanticCustomError("invalid_characters", "The text contains control characters") from None
        if cleaned is None and required:
            raise PydanticCustomError("blank", "The text must not be blank")
        if cleaned is not None and len(cleaned) > limit:
            raise PydanticCustomError("string_too_long", "The text is too long", {"max_length": limit})
        return cleaned

    # The limit applies after cleaning, so it is documentation here and enforced above.
    return Annotated[
        str if required else str | None, AfterValidator(check), Field(json_schema_extra={"maxLength": limit})
    ]


def _name_fits(value: str | None) -> str | None:
    """Unicode normalization can make a name longer than the column for it."""
    if value is not None and len(normalize_text(value) or "") > NORMALIZED_NAME_LENGTH:
        raise PydanticCustomError("string_too_long", "The text is too long", {"max_length": NORMALIZED_NAME_LENGTH})
    return value


ModelName = _text(150, required=True)
EntryName = Annotated[_text(100, required=True), AfterValidator(_name_fits)]
Text20, Text50, Text100, Text150, Text200 = (_text(limit) for limit in (20, 50, 100, 150, 200))
Notes = _text(NOTES_LENGTH, clean_notes)
Search = _text(150)
Tuner = _text(100, required=True)


def _unique(values: list[int]) -> list[int]:
    if len(set(values)) != len(values):
        raise PydanticCustomError("not_unique", "The list contains a value twice")
    return values


TagIds = Annotated[list[CatalogId], Field(max_length=50), AfterValidator(_unique)]


def _hide_defaults(schema: dict[str, Any]) -> None:
    """``= None`` on a field that does not accept null only means "may be omitted"."""
    for field in schema.get("properties", {}).values():
        if field.get("default", ...) is None and {"type": "null"} not in field.get("anyOf", []):
            del field["default"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, json_schema_extra=_hide_defaults)

    def sent(self, *without: str) -> dict[str, Any]:
        """Only the fields that the client really sent."""
        return {name: getattr(self, name) for name in self.model_fields_set if name not in without}


# --- requests


class IdentityInput(Request):
    car_brand_id: CatalogId
    model_manufacturer_id: CatalogId
    model_name: ModelName
    generation: Text50 = None
    vehicle_variant: Text150 = None
    vehicle_year: Year | None = None
    tuner: Text100 = None
    product_series: Text100 = None
    product_code: Text100 = None
    scale_denominator: Annotated[int, Field(ge=1, le=65535)] | None = None
    color: Text100 = None
    livery: Text200 = None
    race_number: Text20 = None
    edition: Text150 = None
    is_customized: bool = False


class DuplicateCheck(IdentityInput):
    exclude_model_id: BigId | None = None


class InitialState(Request):
    owned_quantity: Quantity = 0
    preorder_quantity: Quantity = 0
    is_wishlist: bool = False
    notes: Notes = None


class ItemCreate(IdentityInput):
    # The last year of the period; vehicle_year is the first. Not part of the identity.
    vehicle_year_end: LastYear | None = None
    market_country_id: CatalogId | None = None
    vehicle_category: Category | None = None
    release_year: Year | None = None
    customization_notes: Notes = None
    collection: InitialState = Field(default_factory=InitialState)
    tag_ids: TagIds = Field(default_factory=list)
    confirmed_duplicate_ids: list[BigId] = Field(default_factory=list)


class StatePatch(Request):
    """Quantities and the wishlist flag have their own operations."""

    notes: Notes = None


class ItemQuery(BaseModel):
    """Filters of GET /models. Different filters must all hold; repeated values of one are alternatives."""

    # Query strings are text, so no strict mode; an unknown parameter is still refused.
    model_config = ConfigDict(extra="forbid")

    q: Search = None
    status: list[Literal["all", "owned", "preorder", "wishlist"]] = Field(default_factory=list, max_length=4)
    country_id: list[CatalogId] = Field(default_factory=list, max_length=300)
    market_country_id: list[CatalogId] = Field(default_factory=list, max_length=300)
    car_brand_id: list[CatalogId] = Field(default_factory=list, max_length=100)
    model_manufacturer_id: list[CatalogId] = Field(default_factory=list, max_length=100)
    scale_denominator: list[Annotated[int, Field(ge=1, le=65535)]] = Field(default_factory=list, max_length=100)
    scale_unknown: bool = False
    vehicle_category: list[Category] = Field(default_factory=list, max_length=8)
    tuner: list[Tuner] = Field(default_factory=list, max_length=100)
    tag_id: list[CatalogId] = Field(default_factory=list, max_length=20)
    tag_mode: Literal["any", "all"] = "any"
    sort: Literal[
        "created_at",
        "updated_at",
        "model_name",
        "brand",
        "manufacturer",
        "vehicle_year",
        "release_year",
        "scale_denominator",
        "product_code",
        "owned_quantity",
        "preorder_quantity",
    ] = "created_at"
    direction: Literal["asc", "desc"] = "desc"
    page: int = Field(1, ge=1, le=1_000_000)
    page_size: Literal["25", "50", "100"] = "50"


class ItemPatch(ItemCreate):
    """An omitted field stays as it is; null clears an optional one.

    Required fields may be omitted here (their default is never used) but not set to null.
    """

    expected_revision: BigId
    car_brand_id: CatalogId = None
    model_manufacturer_id: CatalogId = None
    model_name: ModelName = None
    is_customized: bool = None
    collection: StatePatch = None
    tag_ids: TagIds = None


Amount = Annotated[int, Field(ge=1, le=MAX_INT, description="How many units the operation moves or adds.")]


def _agreed(value: bool) -> bool:
    if value is not True:
        raise PydanticCustomError("confirmation_required", "The operation needs an explicit confirmation")
    return value


Confirmation = Annotated[bool, AfterValidator(_agreed)]


class Revised(Request):
    expected_revision: BigId


class Movement(Revised):
    quantity: Amount


class Conversion(Movement):
    """Adding units clears the wishlist flag unless the client asks to keep it."""

    keep_wishlist: bool = False


class WishlistPatch(Revised):
    is_wishlist: bool


class QuantityPatch(Revised):
    """Manual correction. A count that is omitted stays; at least one is required."""

    owned_quantity: Quantity = None
    preorder_quantity: Quantity = None

    @model_validator(mode="after")
    def _something(self) -> "QuantityPatch":
        if self.owned_quantity is None and self.preorder_quantity is None:
            raise PydanticCustomError("missing", "Give owned_quantity, preorder_quantity or both")
        return self


Previewed = Annotated[
    str, StringConstraints(pattern=r"^[0-9a-f]{64}$"), Field(description="The confirmation of the preview.")
]


class MergedState(Request):
    """Every value is stated: the client confirms what will be stored."""

    owned_quantity: Quantity
    preorder_quantity: Quantity
    is_wishlist: bool
    notes: Notes


CoverSide = Literal["target", "source"]


class MergePreviewRequest(Request):
    """Without collection and tag_ids, the proposal is what gets confirmed."""

    target_id: BigId
    collection: MergedState = None
    tag_ids: TagIds = None
    cover_from: CoverSide = None


class MergeCommit(Revised):
    target_id: BigId
    target_expected_revision: BigId
    confirm: Confirmation
    collection: MergedState
    tag_ids: TagIds
    cover_from: CoverSide = None
    confirmation: Previewed


class NewTargetItem(IdentityInput):
    """The item a transfer creates. It is always customized."""

    is_customized: bool = True
    vehicle_year_end: LastYear | None = None
    market_country_id: CatalogId | None = None
    vehicle_category: Category | None = None
    release_year: Year | None = None
    customization_notes: Notes = None
    notes: Notes = None
    tag_ids: TagIds = Field(default_factory=list)
    confirmed_duplicate_ids: list[BigId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _customized(self) -> "NewTargetItem":
        if not self.is_customized:
            raise PydanticCustomError("not_customized", "The new item must be customized")
        return self


class CustomizePreview(Request):
    """Name an existing customized item or describe a new one."""

    quantity: Amount
    target_id: BigId = None
    new_target: NewTargetItem = None

    @model_validator(mode="after")
    def _one_target(self) -> "CustomizePreview":
        if (self.target_id is None) == (self.new_target is None):
            raise PydanticCustomError("one_target", "Give either target_id or new_target")
        return self


class CustomizeCommit(CustomizePreview, Revised):
    target_expected_revision: BigId = None
    confirm: Confirmation
    confirmation: Previewed

    @model_validator(mode="after")
    def _target_revision(self) -> "CustomizeCommit":
        if (self.target_id is None) != (self.target_expected_revision is None):
            raise PydanticCustomError("target_revision", "target_expected_revision belongs to target_id")
        return self


class EntryCreate(Request):
    name: EntryName


class BrandCreate(EntryCreate):
    origin_country_id: CatalogId | None = None


UTC_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z$"


def _to_datetime(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value.removesuffix("Z"))
    except ValueError:
        raise PydanticCustomError("datetime_parsing", "The time does not exist") from None


# Declared as text, delivered to the application as naive UTC, which is what MySQL stores.
Timestamp = Annotated[str, StringConstraints(pattern=UTC_PATTERN), AfterValidator(_to_datetime)]


class EntryPatch(Request):
    expected_updated_at: Timestamp
    name: EntryName = None


class BrandPatch(EntryPatch):
    origin_country_id: CatalogId | None = None


# --- responses

BigIdOut = Annotated[
    int, PlainSerializer(str), WithJsonSchema({"type": "string", "pattern": "^[1-9][0-9]{0,19}$", "examples": ["7"]})
]
TimestampOut = Annotated[
    datetime,
    PlainSerializer(lambda value: value.isoformat(timespec="microseconds") + "Z"),
    WithJsonSchema({"type": "string", "format": "date-time", "examples": ["2026-12-22T06:00:00.123456Z"]}),
]


class Country(BaseModel):
    id: int
    code: str
    name: str


class CountryList(BaseModel):
    items: list[Country]
    total: int


class Entry(BaseModel):
    id: int
    name: str
    model_count: int
    created_at: TimestampOut
    updated_at: TimestampOut


class EntryList(BaseModel):
    items: list[Entry]
    total: int


class Brand(Entry):
    origin_country_id: int | None


class BrandList(BaseModel):
    items: list[Brand]
    total: int


class Label(BaseModel):
    id: int
    name: str


class BrandLabel(Label):
    origin_country: Country | None


class State(BaseModel):
    owned_quantity: int
    preorder_quantity: int
    is_wishlist: bool
    notes: str | None


CoverDigest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Cover(BaseModel):
    """The stored JPEG. ``digest`` is its SHA-256 and the value of ``v`` when reading it."""

    digest: str
    width: int
    height: int


class ItemDetail(BaseModel):
    id: BigIdOut
    revision: BigIdOut
    car_brand: BrandLabel
    model_manufacturer: Label
    model_name: str
    generation: str | None
    vehicle_variant: str | None
    vehicle_year: int | None
    vehicle_year_end: int | None
    market_country: Country | None
    vehicle_category: Category | None
    tuner: str | None
    product_series: str | None
    product_code: str | None
    scale_denominator: int | None
    edition: str | None
    release_year: int | None
    color: str | None
    livery: str | None
    race_number: str | None
    is_customized: bool
    customization_notes: str | None
    collection: State
    tags: list[Label]
    cover: Cover | None
    created_at: TimestampOut
    updated_at: TimestampOut


class Pagination(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ItemList(BaseModel):
    items: list[ItemDetail]
    pagination: Pagination


class MergeProposal(BaseModel):
    owned_quantity: int
    preorder_quantity: int
    is_wishlist: bool
    notes: str | None
    tag_ids: list[int]
    cover_from: CoverSide | None


class MergePreview(BaseModel):
    source: ItemDetail
    target: ItemDetail
    proposed: MergeProposal
    quantity_overflow: bool
    tag_limit_exceeded: bool
    notes_conflict: bool
    cover_conflict: bool
    differing_fields: list[str]
    confirmation: str | None


class NamedUnits(BaseModel):
    id: int
    name: str
    owned_quantity: int


class ScaleUnits(BaseModel):
    scale_denominator: int | None
    owned_quantity: int


class CountryUnits(BaseModel):
    country: Country | None
    owned_quantity: int


class OwnedDistribution(BaseModel):
    """Owned units by group: largest first, the unknown group last. Each list adds up to owned_quantity_total."""

    car_brands: list[NamedUnits]
    manufacturers: list[NamedUnits]
    scales: list[ScaleUnits]
    origin_countries: list[CountryUnits]


class TunerName(BaseModel):
    name: str
    model_count: int


class TunerList(BaseModel):
    items: list[TunerName]
    total: int


class Overview(BaseModel):
    """owned_distribution is only present when it was asked for."""

    model_config = ConfigDict(json_schema_extra=_hide_defaults)

    item_count: int
    owned_quantity_total: int
    preorder_quantity_total: int
    owned_item_count: int
    preorder_item_count: int
    wishlist_item_count: int
    owned_distribution: OwnedDistribution = None


class DuplicateMatch(BaseModel):
    id: str
    revision: str
    model_name: str
    reasons: list[Literal["SAME_PRODUCT_CODE", "COMPATIBLE_DETAILS"]]
    differing_fields: list[str]


class DuplicateReport(BaseModel):
    result: Literal["exact", "potential", "new"]
    match_ids: list[str]
    matches: list[DuplicateMatch]


class CustomizePreviewResult(BaseModel):
    source: ItemDetail
    target: ItemDetail | None
    duplicate: DuplicateReport | None
    source_owned_after: int
    target_owned_after: int
    confirmation: str | None


class CustomizeResult(BaseModel):
    source: ItemDetail
    target: ItemDetail


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any]


class ErrorEnvelope(BaseModel):
    error: ErrorBody
