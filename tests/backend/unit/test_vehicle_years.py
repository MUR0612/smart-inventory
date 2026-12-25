"""The vehicle year as a period: the cell, the stored last year, the API shapes and the import plan."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.v1.exchange import _options
from app.api.v1.exchange_schemas import PreviewRequest, RowChoice
from app.api.v1.schemas import DuplicateCheck, ItemCreate, ItemPatch
from app.core.errors import AppError
from app.services.duplicates import identity_of
from app.services.exchange import importer
from app.services.exchange.importer import ImportService
from app.services.exchange.planner import Snapshot
from app.services.exchange.readers import Cell
from app.services.exchange.values import parse_row
from app.services.identity import IdentityFields, identity_key
from app.services.vehicle_years import period_end, period_text

ITEM = {"car_brand_id": 1, "model_manufacturer_id": 1, "model_name": "x"}


def read(text: str, **kind) -> tuple[dict, list]:
    parsed = parse_row({"vehicle_year": Cell(text, **kind)}, False, {})
    years = {name: value for name, value in parsed.values.items() if name.startswith("vehicle_year")}
    return years, [error for error in parsed.errors if error["field"].startswith("vehicle_year")]


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("1984", 1984, None),
        ("1984-1984", 1984, None),
        ("1984-1989", 1984, 1989),
        (" 1984 - 1989 ", 1984, 1989),
        ("1984\u20131989", 1984, 1989),
        ("1984~1989", 1984, 1989),
        ("1984 \u301c 1989", 1984, 1989),
        ("\uff11\uff19\uff18\uff14\uff5e\uff11\uff19\uff18\uff19", 1984, 1989),
        ("2025-", 2025, 0),
        ("2025\u2013", 2025, 0),
        ("2025~", 2025, 0),
        ("2025\u301c", 2025, 0),
        (" 2025 - ", 2025, 0),
    ],
)
def test_a_cell_gives_the_first_year_and_the_last(text, start, end):
    expected = {"vehicle_year": start} | ({} if end is None else {"vehicle_year_end": end})
    assert read(text) == (expected, [])


@pytest.mark.parametrize(
    "text",
    ["98", "1984-89", "1989-1984", "1984--1989", "-1989", "-", "1984-1989-1990", "1984/1989", "1984-0",
     "999-1989", "1984-10000", "1984 to 1989"],
)  # fmt: skip
def test_a_bad_cell_is_an_invalid_year(text):
    assert read(text) == ({}, [{"field": "vehicle_year", "code": "INVALID_YEAR"}])


def test_the_model_release_year_is_one_year():
    parsed = parse_row({"release_year": Cell("1984-1989")}, False, {})
    assert {"field": "release_year", "code": "INVALID_YEAR"} in parsed.errors


def test_the_stored_last_year_and_the_text_of_a_period():
    assert [period_end(1984, end) for end in (None, 1984, 1989, 0)] == [None, None, 1989, 0]
    assert period_end(None, None) is None
    for start, end, kind in ((None, 1989, "period_without_start"), (None, 0, "period_without_start"),
                             (1989, 1984, "period_reversed")):  # fmt: skip
        with pytest.raises(AppError) as refused:
            period_end(start, end, "new_target")
        assert refused.value.status == 422
        assert refused.value.details == {"fields": [{"loc": ["body", "new_target", "vehicle_year_end"], "type": kind}]}
    assert [period_text(1984, end) for end in (None, 1989, 0)] == [1984, "1984-1989", "1984-"]
    assert period_text(None, None) is None


def test_the_api_takes_a_year_or_zero_as_the_last_year():
    for end in (None, 0, 1000, 9999):
        assert ItemCreate(**ITEM, vehicle_year_end=end).vehicle_year_end == end
    assert ItemPatch(expected_revision="1", vehicle_year_end=0).sent() == {"expected_revision": 1,
                                                                        "vehicle_year_end": 0}  # fmt: skip
    for wrong in (-1, 1, 999, 10000, "1989", 1989.0, False):
        with pytest.raises(ValidationError):
            ItemCreate(**ITEM, vehicle_year_end=wrong)
    with pytest.raises(ValidationError):
        ItemCreate(**ITEM, vehicle_year=0)
    with pytest.raises(ValidationError):  # the duplicate check knows only the first year
        DuplicateCheck(**ITEM, vehicle_year_end=1989)


def test_fill_takes_the_text_of_a_cell():
    for text in ("2001", "1984-1989", "2025-"):
        assert RowChoice.model_validate({"row": 2, "fill": {"vehicle_year": f" {text} "}}).fill.vehicle_year == text
    assert RowChoice.model_validate({"row": 2, "fill": {"vehicle_year": "  "}}).fill.vehicle_year is None
    for wrong in ("01", "1989-1984", 2001, "1" * 41):
        with pytest.raises(ValidationError):
            RowChoice.model_validate({"row": 2, "fill": {"vehicle_year": wrong}})


def stored(item_id: int, name: str, start: int | None, end: int | None) -> dict:
    identity = IdentityFields(car_brand_id=1, model_manufacturer_id=1, model_name=name, vehicle_year=start)
    return {
        **vars(identity),
        "id": item_id,
        "revision": 1,
        "identity_key": identity_key(identity),
        "vehicle_year_end": end,
        "market_country_id": None,
        "vehicle_category": None,
        "release_year": None,
        "customization_notes": None,
        "owned_quantity": 0,
        "preorder_quantity": 0,
        "is_wishlist": False,
        "notes": None,
        "tag_ids": set(),
    }


def plan(monkeypatch, lines: str, items: list[dict], **options) -> list[dict]:
    """The preview of a file with the columns model_name, vehicle_year and product_code, against stored items."""
    header = "car_brand,model_manufacturer,model_name,vehicle_year,product_code\n"
    file = (header + "".join(f"b,m,{row}\n" for row in lines.split("\n"))).encode()
    names = {1: {"name": "b", "normalized_name": "b", "origin_country_id": None}}
    catalogs = {"brands": names, "manufacturers": {1: {"name": "m", "normalized_name": "m"}}, "tags": {}}
    snapshot = Snapshot({}, catalogs, {item["id"]: item for item in items})
    monkeypatch.setattr(importer, "_snapshot", lambda _: snapshot)
    service = ImportService(SimpleNamespace(read=nullcontext))
    session = service.upload("synthetic.csv", file)["session_id"]
    body = PreviewRequest.model_validate(
        {"brands": [{"name": "b", "id": 1}], "manufacturers": [{"name": "m", "id": 1}], **options}
    )
    return service.preview(session, _options(body))["rows"]


def changed(start, end) -> dict:
    return {"vehicle_year_end": {"from": start, "to": end}}


@pytest.mark.parametrize(
    ("cell", "before", "changes"),
    [
        ("1984-1989", None, changed(None, 1989)),
        ("1984-", 1989, changed(1989, 0)),
        ("1984", 1989, changed(1989, None)),
        ("1984-1989", 1989, {}),
        ("", 1989, {}),
    ],
)
def test_an_import_states_both_parts_only_when_the_cell_has_a_year(monkeypatch, cell, before, changes):
    item = stored(5, "x", 1984 if cell else None, before if cell else None)
    (row,) = plan(monkeypatch, f"x,{cell}", [item], strategy="snapshot")
    assert (row["model_id"], row["changes"]) == ("5", changes)


@pytest.mark.parametrize("first", [None, 1990])
def test_a_chosen_match_with_another_first_year_keeps_its_period(monkeypatch, first):
    """Its first year stays, so the last year of the file would not fit (and the database would refuse it)."""
    item = stored(5, "x", first, None if first is None else 1995)
    # The same product code makes it a match although the years differ.
    item["product_code"] = "P1"
    item["identity_key"] = identity_key(identity_of(item))
    rows = [{"row": 2, "match_model_id": "5"}]
    (row,) = plan(monkeypatch, "x,1984-1989,P1", [item], strategy="snapshot", rows=rows)
    assert (row["status"], row["changes"]) == ("unchanged", {})
    assert "IDENTITY_KEPT" in {warning["code"] for warning in row["warnings"]}


def test_fill_supplies_the_period_only_where_the_cell_is_empty(monkeypatch):
    rows = [{"row": number, "fill": {"vehicle_year": "2025-"}} for number in (2, 3)]
    empty, given = plan(monkeypatch, "x,\ny,1984", [], rows=rows)
    assert (empty["values"]["vehicle_year"], empty["values"]["vehicle_year_end"]) == (2025, 0)
    assert given["values"]["vehicle_year"] == 1984 and "vehicle_year_end" not in given["values"]
    # The filled first year takes part in the duplicate check.
    (row,) = plan(monkeypatch, "x,", [stored(5, "x", 2025, 0)], rows=rows[:1])
    assert (row["status"], row["model_id"]) == ("unchanged", "5")
