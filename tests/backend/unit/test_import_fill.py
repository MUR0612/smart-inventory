"""Assisted details are choices for the ordinary CSV import planner."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.v1.exchange import _options
from app.api.v1.exchange_schemas import PreviewRequest, RowChoice
from app.services.exchange import importer
from app.services.exchange.importer import ImportService
from app.services.exchange.planner import Snapshot
from app.services.exchange.readers import Cell
from app.services.exchange.values import parse_row


@pytest.mark.parametrize(
    "fill",
    [
        {"generation": "a" * 51},
        {"vehicle_variant": "a\x00b"},
        {"vehicle_year": "01"},
        {"release_year": "2002"},
    ],
)
def test_fill_validates_like_item_text_and_never_takes_the_release_year(fill):
    with pytest.raises(ValidationError):
        RowChoice.model_validate({"row": 2, "fill": fill})


def test_fill_does_not_hide_an_invalid_file_cell():
    parsed = parse_row({"generation": Cell("", "formula")}, False, {}, {"generation": "G1"})
    assert "generation" not in parsed.values
    assert {"field": "generation", "code": "FORMULA_NOT_ALLOWED"} in parsed.errors


def test_fill_binds_the_token_and_participates_in_duplicate_checks(monkeypatch):
    file = (
        b"car_brand,model_manufacturer,model_name,generation,vehicle_variant,vehicle_year,release_year\n"
        b"Fiction,Mini,Example,,Sport,2001,2020\n"
        b"Fiction,Mini,Example,G1,Sport,2001,2020\n"
    )
    service = ImportService(SimpleNamespace(read=nullcontext))
    monkeypatch.setattr(
        importer, "_snapshot", lambda _: Snapshot({}, {"brands": {}, "manufacturers": {}, "tags": {}}, {})
    )
    session = service.upload("synthetic.csv", file)["session_id"]
    payload = {
        "brands": [{"name": "Fiction", "create": True, "origin_country_code": None}],
        "manufacturers": [{"name": "Mini", "create": True}],
    }

    def preview(**fill):
        body = PreviewRequest.model_validate({**payload, "rows": [{"row": 2, "fill": fill}]})
        options = _options(body)
        return service.preview(session, options), options.canonical()["rows"]["2"]["fill"]

    before, _ = preview()
    ignored_fill, canonical = preview(vehicle_variant="Luxury")
    assert ignored_fill["rows"] == before["rows"]
    assert ignored_fill["token"] != before["token"]
    assert canonical == {"vehicle_variant": "Luxury"}
    after, canonical = preview(generation=" G1  ", vehicle_variant="Luxury")
    row = after["rows"][0]
    assert row["values"]["generation"] == "G1"
    assert row["values"]["vehicle_variant"] == "Sport"
    assert (row["values"]["vehicle_year"], row["values"]["release_year"]) == (2001, 2020)
    assert row["status"] == "needs_resolution"
    assert "DUPLICATE_IN_FILE" in {reason["code"] for reason in row["reasons"]}
    assert canonical["generation"] == "G1"
