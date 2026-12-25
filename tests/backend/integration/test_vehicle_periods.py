"""The vehicle year as a period through the API, the export and the import, on real MySQL."""

import io

import openpyxl
import pytest

from support import mysql
from support.exchange import Import, csv_file, exported, item_row


def years(item):
    return item["vehicle_year"], item["vehicle_year_end"]


def refused(result, kind, *place):
    assert (result.status, result.code) == (422, "VALIDATION_ERROR"), result.body
    (field,) = result.json()["error"]["details"]["fields"]
    assert (field["loc"], field["type"]) == (["body", *place, "vehicle_year_end"], kind)


def test_create_and_read_a_period(client):
    brand, maker = client.brand(name="B"), client.maker(name="M")
    base = {"car_brand_id": brand, "model_manufacturer_id": maker}
    for name, sent, kept in (
        ("period", {"vehicle_year": 1984, "vehicle_year_end": 1989}, (1984, 1989)),
        ("made", {"vehicle_year": 2025, "vehicle_year_end": 0}, (2025, 0)),
        ("same", {"vehicle_year": 1984, "vehicle_year_end": 1984}, (1984, None)),
        ("one", {"vehicle_year": 1984}, (1984, None)),
    ):
        item = client.item(model_name=name, **base, **sent)
        assert years(item) == kept and years(client.get(f"/models/{item['id']}")) == kept
    assert {years(item) for item in client.get("/models")["items"]} == {(1984, 1989), (2025, 0), (1984, None)}
    payload = {**base, "model_name": "bad"}
    refused(client.send("POST", "/models", {**payload, "vehicle_year_end": 1989}), "period_without_start")
    refused(client.send("POST", "/models", {**payload, "vehicle_year_end": 0}), "period_without_start")
    wrong = {**payload, "vehicle_year": 1989, "vehicle_year_end": 1984}
    refused(client.send("POST", "/models", wrong), "period_reversed")
    # The last year is not part of the identity, and the duplicate check does not take it.
    again = client.send("POST", "/models", {**base, "model_name": "period", "vehicle_year": 1984})
    assert (again.status, again.code) == (409, "DUPLICATE_MODEL")
    check = {**base, "model_name": "period", "vehicle_year": 1984, "vehicle_year_end": 1989}
    assert client.send("POST", "/models/duplicate-check", check).status == 422


def test_patch_a_period(client):
    item = client.item(vehicle_year=1984, vehicle_year_end=1989)

    def patch(**changes):
        return client.send("PATCH", f"/models/{item['id']}", {"expected_revision": item["revision"], **changes})

    def apply(**changes):
        result = patch(**changes)
        assert result.status == 200, result.body
        return result.json()

    item = apply(color="red")
    assert years(item) == (1984, 1989)
    assert apply(vehicle_year_end=1989)["revision"] == item["revision"]  # nothing differs
    refused(patch(vehicle_year_end=1983), "period_reversed")
    item = apply(vehicle_year_end=0)  # checked against the stored first year
    assert years(item) == (1984, 0)
    item = apply(vehicle_year=1984)  # a first year alone ends the period
    assert years(item) == (1984, None)
    item = apply(vehicle_year_end=1990)
    item = apply(vehicle_year=2000, vehicle_year_end=2005)
    assert years(item) == (2000, 2005)
    item = apply(vehicle_year_end=None)
    assert years(item) == (2000, None)
    refused(patch(vehicle_year=None, vehicle_year_end=2005), "period_without_start")
    item = apply(vehicle_year=None)
    assert years(item) == (None, None)
    refused(patch(vehicle_year_end=2005), "period_without_start")


def test_customize_and_merge_with_periods(client):
    source = client.item(vehicle_year=1984, vehicle_year_end=1989, collection={"owned_quantity": 2})
    new = {name: source[name] for name in ("model_name", "vehicle_year")} | {
        "car_brand_id": source["car_brand"]["id"],
        "model_manufacturer_id": source["model_manufacturer"]["id"],
    }
    path = f"/models/{source['id']}/customize"
    wrong = {"quantity": 1, "new_target": {**new, "vehicle_year_end": 1980}}
    refused(client.send("POST", f"{path}/preview", wrong), "period_reversed", "new_target")
    body = {"quantity": 1, "new_target": {**new, "vehicle_year_end": 1984}}  # the same year: one year
    seen = client.send("POST", f"{path}/preview", body).json()
    confirmed = {"confirm": True, "confirmation": seen["confirmation"], "expected_revision": source["revision"]}
    done = client.send("POST", path, {**body, **confirmed})
    assert done.status == 201, done.body
    target = done.json()["target"]
    assert years(target) == (1984, None)
    merge = client.send("POST", f"/models/{target['id']}/merge/preview", {"target_id": source["id"]}).json()
    assert "vehicle_year_end" in merge["differing_fields"]


def periods(client):
    brand, maker = client.brand(name="B"), client.maker(name="M")
    for name, more in (
        ("period", {"vehicle_year": 1984, "vehicle_year_end": 1989}),
        ("made", {"vehicle_year": 2025, "vehicle_year_end": 0}),
        ("one", {"vehicle_year": 1999}),
        ("none", {}),
    ):
        client.item(model_name=name, car_brand_id=brand, model_manufacturer_id=maker, **more)


@pytest.mark.parametrize("file_format", ["csv", "xlsx"])
def test_periods_survive_an_export_and_an_import(client, file_format):
    periods(client)
    before, data = exported(client), client.download("/exports", format=file_format)
    cells = {item["model_name"]: item["vehicle_year"] for item in before}
    assert cells == {"period": "1984-1989", "made": "2025-", "one": 1999, "none": None}
    if file_format == "xlsx":
        sheet = openpyxl.load_workbook(io.BytesIO(data))["Collection"]
        header = [cell.value for cell in sheet[1]]
        column = header.index("vehicle_year")
        written = [row[column] for row in sheet.iter_rows(min_row=2, values_only=True)]
        assert sorted(written, key=str) == sorted(cells.values(), key=str)
    with mysql.raw_connect(mysql.app_settings()) as connection:
        for table in ("diecast_models", "car_brands", "model_manufacturers", "tags"):
            mysql.query(connection, f"DELETE FROM {table}")
    upload = Import(client, data, f"export.{file_format}")
    assert [row["status"] for row in upload.creating()["rows"]] == ["new"] * 4
    upload.done()
    assert exported(client) == before


def test_an_import_changes_fills_and_refuses_periods(client):
    periods(client)

    def row(name, cell):
        return item_row(name, car_brand="B", model_manufacturer="M", vehicle_year=cell)

    data = csv_file(
        row("period", "1984-"), row("one", "1999 \u301c 2002"), row("made", ""), row("new", ""), row("bad", "2000-1999")
    )
    upload = Import(client, data)
    (made,) = client.get("/models", q="made")["items"]
    # A blank cell is no first year, so the user names the item; its period then stays.
    chosen = [{"row": 4, "match_model_id": made["id"]}, {"row": 5, "fill": {"vehicle_year": "1970-1975"}}]
    found = upload.creating(strategy="snapshot", rows=chosen)
    assert [entry["status"] for entry in found["rows"]] == ["update", "update", "unchanged", "new", "error"]
    assert found["rows"][0]["changes"] == {"vehicle_year_end": {"from": 1989, "to": 0}}
    assert found["rows"][1]["changes"] == {"vehicle_year_end": {"from": None, "to": 2002}}
    assert found["rows"][2]["changes"] == {}
    assert found["rows"][4]["reasons"] == [{"field": "vehicle_year", "code": "INVALID_YEAR"}]
    upload.done()
    stored = {item["model_name"]: years(item) for item in client.get("/models")["items"]}
    assert stored == {"period": (1984, 0), "made": (2025, 0), "one": (1999, 2002), "new": (1970, 1975),
                      "none": (None, None)}  # fmt: skip

    # A match that the user chose keeps its first year, and with it its period: no error from the database.
    item = client.item(model_name="coded", product_code="P-1", vehicle_year=1999, vehicle_year_end=2002)
    coded = item_row(
        "coded", car_brand=item["car_brand"]["name"], model_manufacturer=item["model_manufacturer"]["name"],
        product_code="P-1", vehicle_year="1990-1995",
    )  # fmt: skip
    upload = Import(client, csv_file(coded))
    (match,) = upload.creating(strategy="snapshot")["rows"][0]["matches"]
    found = upload.creating(strategy="snapshot", rows=[{"row": 2, "match_model_id": match["model_id"]}])
    assert (found["rows"][0]["status"], found["rows"][0]["changes"]) == ("unchanged", {})
    upload.done()
    assert years(client.get(f"/models/{item['id']}")) == (1999, 2002)
