"""Export from real MySQL, and the way back into an emptied database."""

import io
import json
import zipfile

import openpyxl
import pytest

from app import verify_data
from support import mysql
from support.exchange import Import, exported

AWKWARD = "=SUM(A1) \u300c\u8c46\u8150\u5e97\u300d; 'quoted' \\ back,slash"


def empty_database():
    """What a new installation looks like: the country seed and nothing else. IDs differ afterwards."""
    with mysql.raw_connect(mysql.app_settings()) as connection:
        for table in ("diecast_models", "car_brands", "model_manufacturers", "tags"):
            mysql.query(connection, f"DELETE FROM {table}")


def collection(client):
    japan = next(c["id"] for c in client.get("/countries")["items"] if c["code"] == "JP")
    brand = client.brand(name="\u8c4a\u7530", origin_country_id=japan)
    maker = client.maker(name="'Tomica")
    tags = [client.tag(name=name) for name in ("a;b", "c\\d", "=formula", "\u65e5\u672c")]
    client.item(
        model_name=AWKWARD, car_brand_id=brand, model_manufacturer_id=maker, product_code="007", race_number="#07",
        scale_denominator=64, vehicle_year=1998, release_year=2020, vehicle_category="race", color="+red",
        market_country_id=japan, tag_ids=tags, customization_notes="line one\n  line two\t\u4e8c",
        is_customized=True, collection={"owned_quantity": 2, "preorder_quantity": 1, "notes": "@note"},
    )  # fmt: skip
    client.item(model_name="-bare", car_brand_id=client.brand(name="No origin"), model_manufacturer_id=maker)
    client.item(model_name="wished", car_brand_id=brand, model_manufacturer_id=maker, collection={"is_wishlist": True})


@pytest.mark.tc(
    "TC-EXP-006", "TC-EXP-007", "TC-EXP-008", "TC-EXP-009", "TC-EXP-011", "TC-EXP-013", "TC-EXP-014", "TC-EXP-015"
)
@pytest.mark.parametrize("file_format", ["csv", "xlsx"])
def test_an_export_brings_everything_back_into_an_empty_database(client, file_format):
    collection(client)
    before, data = exported(client), client.download("/exports", format=file_format)
    empty_database()
    upload = Import(client, data, f"export.{file_format}")
    found = upload.creating(brands=[{"name": "\u8c4a\u7530", "create": True, "origin_country_code": "JP"}])
    assert [row["status"] for row in found["rows"]] == ["new"] * 3, found["rows"]
    assert found["warnings"] == []
    upload.done()
    assert exported(client) == before

    # Importing the same file again with the skip strategy changes nothing: identity was recomputed here.
    again = Import(client, data, f"export.{file_format}")
    assert [row["status"] for row in again.creating()["rows"]] == ["unchanged"] * 3
    again.done()
    assert exported(client) == before


@pytest.mark.tc("TC-EXP-001", "TC-EXP-003", "TC-EXP-005", "TC-EXP-010", "TC-EXP-016", "TC-SEC-020")
def test_every_format_holds_every_item_and_no_internal_value(client):
    collection(client)
    csv_data = client.download("/exports", format="csv").decode("utf-8-sig")
    assert csv_data.startswith("dcms_format,car_brand,") and csv_data.count("\r\n1,") == 3
    assert "'=SUM(A1)" in csv_data and "''Tomica" in csv_data and "'+red" in csv_data

    document = json.loads(client.download("/exports", format="json"))
    assert (document["format"], document["version"], document["item_count"]) == ("dcms-collection", 1, 3)
    assert not {"id", "revision", "identity_key", "created_at"} & set(document["items"][0])

    book = openpyxl.load_workbook(io.BytesIO(client.download("/exports", format="xlsx")))
    assert book.sheetnames == ["Summary", "Collection", "Preorders", "Wishlist", "Tags"]
    assert [book[name].max_row - 1 for name in ("Collection", "Preorders", "Wishlist", "Tags")] == [3, 1, 1, 4]
    assert all(cell.data_type != "f" for sheet in book for row in sheet.iter_rows() for cell in row)
    summary = dict(book["Summary"].iter_rows(values_only=True))
    assert (summary["version"], summary["items"], summary["owned_quantity"]) == (1, 3, 2)

    with zipfile.ZipFile(io.BytesIO(client.download("/exports", format="xlsx"))) as parts:
        inside = "".join(parts.read(name).decode("utf-8") for name in parts.namelist())
    text = csv_data + json.dumps(document) + inside
    settings = mysql.app_settings()
    assert settings.password not in text and "/srv" not in text and "DCMS_" not in text


@pytest.mark.tc("TC-EXP-002", "TC-EXP-004")
def test_a_filtered_export_holds_every_match_not_one_page(client):
    brand, maker = client.brand(), client.maker()
    for number in range(30):
        client.item(model_name=f"match {number}", car_brand_id=brand, model_manufacturer_id=maker)
    client.item(model_name="other")
    assert len(exported(client, scope="filtered", q="match")) == 30
    book = openpyxl.load_workbook(io.BytesIO(client.download("/exports", format="xlsx", scope="filtered", q="other")))
    assert book["Collection"].max_row == 2
    assert client.download("/exports", format="csv", scope="filtered", car_brand_id=brand).count(b"\r\n1,") == 30
    for wrong in ({"q": "match"}, {"scope": "filtered", "page": 2}, {"scope": "some"}, {"format": "pdf"}):
        assert client.send("GET", "/exports", **{"format": "csv", **wrong}).status == 422


@pytest.mark.tc("TC-EXP-010")
def test_text_that_xlsx_cannot_hold_is_refused_and_csv_still_works(client):
    client.item(model_name="a\uffffb")
    refused = client.send("GET", "/exports", format="xlsx")
    assert (refused.status, refused.code) == (422, "VALIDATION_ERROR")
    assert "a\uffffb".encode() in client.download("/exports", format="csv")


@pytest.mark.tc("TC-BAK-011")
def test_the_check_after_a_restore_finds_a_wrong_identity_key(client, capsys, sql):
    item = client.item()
    assert verify_data.main() == 0
    clean = {"items": 1, "identity_mismatches": 0, "items_without_state": 0, "damaged_covers": 0}
    assert json.loads(capsys.readouterr().out) == clean
    sql("UPDATE diecast_models SET model_name = 'changed behind the application' WHERE id = %s", item["id"])
    assert verify_data.main() == 1
    assert json.loads(capsys.readouterr().out)["identity_mismatches"] == 1
    sql("DELETE FROM collections WHERE model_id = %s", item["id"])
    assert verify_data.main() == 1
    assert json.loads(capsys.readouterr().out)["items_without_state"] == 1


@pytest.mark.tc("AC-01-12", "AC-01-16")
def test_the_check_after_a_restore_may_read_for_longer_than_a_request(client, monkeypatch, capsys):
    """Found with 6,500 covers: their digests take longer than the 10 seconds that a request has."""
    limits, damaged_covers = [], verify_data.system.damaged_covers

    def noted(connection):
        limits.append(connection.exec_driver_sql("SELECT @@max_execution_time").scalar_one())
        return damaged_covers(connection)

    monkeypatch.setattr(verify_data.system, "damaged_covers", noted)
    assert verify_data.main() == 0 and limits == [3_595_000]
