"""Constraints of the real schema, written to directly and without the service rules."""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from unicodedata import category

import pymysql
import pytest

from app.services.identity import normalize_text
from app.services.text import clean_line
from support import mysql

NOT_NULL, DUPLICATE, REFERENCED, NO_PARENT, RANGE, CHECK, TOO_LONG = 1048, 1062, 1451, 1452, 1264, 3819, 1406


def key(value) -> bytes:
    return hashlib.sha256(str(value).encode()).digest()


@pytest.fixture
def db(client):
    """A connection with one brand, one maker, one tag and one linked item."""
    with mysql.raw_connect(mysql.app_settings()) as connection:

        class Rows:
            @staticmethod
            def run(statement, *args):
                return mysql.query(connection, statement, *args)

            def model(self, name, **values):
                values = {
                    "car_brand_id": self.brand,
                    "model_manufacturer_id": self.maker,
                    "model_name": "m",
                    "identity_key": key(name),
                    **values,
                }
                marks = ", ".join(["%s"] * len(values))
                self.run(f"INSERT INTO diecast_models ({', '.join(values)}) VALUES ({marks})", *values.values())
                return self.run("SELECT LAST_INSERT_ID()")[0][0]

        rows = Rows()
        japan = rows.run("SELECT id FROM countries WHERE code = 'JP'")[0][0]
        rows.country = japan
        rows.run("INSERT INTO car_brands (name, normalized_name, origin_country_id) VALUES ('B', 'b', %s)", japan)
        rows.brand = rows.run("SELECT LAST_INSERT_ID()")[0][0]
        rows.run("INSERT INTO model_manufacturers (name, normalized_name) VALUES ('M', 'm')")
        rows.maker = rows.run("SELECT LAST_INSERT_ID()")[0][0]
        rows.run("INSERT INTO tags (name, normalized_name) VALUES ('T', 't')")
        rows.tag = rows.run("SELECT LAST_INSERT_ID()")[0][0]
        rows.item = rows.model("first", market_country_id=japan)
        rows.run("INSERT INTO collections (model_id) VALUES (%s)", rows.item)
        rows.run("INSERT INTO diecast_model_tags VALUES (%s, %s)", rows.item, rows.tag)
        yield rows


def refused(errno, action, *args, **values):
    with pytest.raises(pymysql.err.MySQLError) as caught:
        action(*args, **values)
    assert caught.value.args[0] == errno


@pytest.mark.tc("TC-DB-009", "TC-DB-010", "TC-DB-011")
@pytest.mark.parametrize("column", ["car_brand_id", "model_manufacturer_id", "market_country_id"])
def test_references_must_exist(db, column):
    refused(NO_PARENT, db.model, "x", **{column: 4_000_000_000})


@pytest.mark.tc("TC-DB-009", "TC-DB-010", "TC-DB-011", "TC-CAT-007")
def test_used_references_cannot_be_deleted(db, migrator):
    refused(REFERENCED, db.run, "DELETE FROM car_brands")
    refused(REFERENCED, db.run, "DELETE FROM model_manufacturers")
    refused(REFERENCED, mysql.query, migrator, "DELETE FROM countries WHERE id = %s", db.country)
    refused(NO_PARENT, db.run, "UPDATE car_brands SET origin_country_id = 4000000000")
    db.run("UPDATE car_brands SET origin_country_id = NULL")


@pytest.mark.tc("TC-DB-012", "TC-DB-013", "TC-DB-014", "TC-DB-015")
def test_cascades(db):
    refused(DUPLICATE, db.run, "INSERT INTO collections (model_id) VALUES (%s)", db.item)
    refused(NO_PARENT, db.run, "INSERT INTO collections (model_id) VALUES (999999999)")
    refused(DUPLICATE, db.run, "INSERT INTO diecast_model_tags VALUES (%s, %s)", db.item, db.tag)
    other = db.model("other")
    db.run("INSERT INTO collections (model_id) VALUES (%s)", other)
    db.run("INSERT INTO diecast_model_tags VALUES (%s, %s)", other, db.tag)
    db.run("DELETE FROM diecast_models WHERE id = %s", db.item)
    assert db.run("SELECT model_id FROM collections") == ((other,),)
    assert db.run("SELECT model_id FROM diecast_model_tags") == ((other,),)
    assert db.run("SELECT COUNT(*) FROM tags") == ((1,),)
    db.run("DELETE FROM tags")
    assert db.run("SELECT COUNT(*) FROM diecast_model_tags") == ((0,),)
    assert db.run("SELECT COUNT(*) FROM diecast_models") == ((1,),)


@pytest.mark.tc("TC-DB-017")
@pytest.mark.parametrize("column", ["owned_quantity", "preorder_quantity"])
def test_quantity_range(db, column):
    db.run(f"UPDATE collections SET {column} = 4294967295")
    for value in ("-1", "4294967296", f"{column} + 1"):
        refused(RANGE, db.run, f"UPDATE collections SET {column} = {value}")


@pytest.mark.tc("TC-DB-018", "TC-DB-019", "TC-DB-020")
@pytest.mark.parametrize(
    ("errno", "values"),
    [
        (CHECK, {"scale_denominator": 0}),
        (RANGE, {"scale_denominator": -1}),
        (RANGE, {"scale_denominator": 65536}),
        (CHECK, {"vehicle_year": 999}),
        (CHECK, {"vehicle_year": 10000}),
        (CHECK, {"vehicle_year": None, "vehicle_year_end": 1990}),
        (CHECK, {"vehicle_year": None, "vehicle_year_end": 0}),
        (CHECK, {"vehicle_year": 1990, "vehicle_year_end": 1990}),
        (CHECK, {"vehicle_year": 1990, "vehicle_year_end": 1989}),
        (CHECK, {"vehicle_year": 1990, "vehicle_year_end": 10000}),
        (CHECK, {"release_year": 999}),
        (CHECK, {"release_year": 10000}),
        (CHECK, {"is_customized": 2}),
        (RANGE, {"is_customized": 500}),
        (CHECK, {"vehicle_category": "plane"}),
        (CHECK, {"vehicle_category": "Road"}),
        (CHECK, {"model_name": "   "}),
        (NOT_NULL, {"model_name": None}),
        (TOO_LONG, {"model_name": "x" * 151}),
        (CHECK, {"revision": 0}),
    ],
)
def test_invalid_values(db, errno, values):
    refused(errno, db.model, "x", **values)


@pytest.mark.tc("TC-DB-018", "TC-DB-020", "TC-DB-022")
def test_boundary_values(db):
    limits = {"vehicle_year": 1000, "release_year": 9999, "scale_denominator": 65535, "revision": 2**64 - 1}
    item = db.model("limits", **limits, model_name="架" * 150)
    query = "SELECT vehicle_year, release_year, scale_denominator, revision FROM diecast_models WHERE id = %s"
    assert db.run(query, item) == (tuple(limits.values()),)
    unknown = db.model("unknown", scale_denominator=None, vehicle_year=None)
    assert db.run("SELECT scale_denominator, vehicle_year FROM diecast_models WHERE id = %s", unknown) == (
        (None, None),
    )
    moment = datetime(2026, 12, 31, 23, 59, 59, 999999)
    db.run("UPDATE diecast_models SET created_at = %s WHERE id = %s", moment, item)
    assert db.run("SELECT created_at FROM diecast_models WHERE id = %s", item) == ((moment,),)
    assert db.run("SELECT ABS(TIMESTAMPDIFF(SECOND, updated_at, UTC_TIMESTAMP(6))) < 60 FROM diecast_models") == (
        ((1,),) * 3
    )


@pytest.mark.tc("TC-DB-016")
def test_identity_key_is_unique(db):
    refused(DUPLICATE, db.model, "first")


@pytest.mark.tc("TC-DB-021", "TC-CAT-006")
def test_mysql_and_python_agree_on_equal_names(db):
    names = [
        "Café", "CAFE\u0301", "cafe", "Straße", "STRASSE", "ＡＢＣ", "abc", "İ", "i", "ı", "ﬁat", "FIAT", "架空", "カ",
        "ｶ", "か", "Å", "\u212b", "a b", "a  b", "ab", "é", "e", "ß", "ss", "x\u200by", "xy", "😀", "😁", "pad", "pad ",
    ]  # fmt: skip
    stored = 0
    for name in names:
        try:
            db.run("INSERT INTO tags (name, normalized_name) VALUES (%s, %s)", name, normalize_text(name))
            stored += 1
        except pymysql.err.IntegrityError as error:
            assert error.args[0] == DUPLICATE
    assert stored == len({normalize_text(name) for name in names})


@pytest.mark.tc("TC-SUP-M202-001")
def test_every_name_the_service_accepts_passes_the_blank_check(db):
    """MySQL gives some characters no weight, so its CHECK can call visible text blank."""
    characters = [chr(code) for code in range(0x110000)]
    accepted = [c for c in characters if category(c) not in ("Cc", "Cs") and clean_line(c) is not None]
    assert len(accepted) > 100_000
    blank = []
    for start in range(0, len(accepted), 50_000):
        chunk = json.dumps(accepted[start : start + 50_000], ensure_ascii=False)
        blank += db.run(
            "SELECT HEX(c) FROM JSON_TABLE(%s, '$[*]' COLUMNS "
            "(c VARCHAR(4) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) t WHERE NOT TRIM(c) <> ''",
            chunk,
        )
    assert blank == []


@pytest.mark.tc("TC-DB-024")
def test_indexes_and_query_plans(db):
    rows = [(db.brand, db.maker, f"m{n}", key(n), n % 65535 + 1) for n in range(3000)]
    with mysql.raw_connect(mysql.app_settings()) as connection, connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO diecast_models (car_brand_id, model_manufacturer_id, model_name, identity_key, "
            "scale_denominator) VALUES (%s, %s, %s, %s, %s)",
            rows,
        )
        cursor.execute("SELECT id FROM diecast_models WHERE identity_key = %s", (key(1),))
    plans = {
        "newest": ("SELECT id FROM diecast_models ORDER BY created_at DESC, id DESC LIMIT 50", (), "created_at"),
        "exact": ("SELECT id FROM diecast_models WHERE identity_key = %s", (key(1),), "identity_key"),
        "tag": ("SELECT model_id FROM diecast_model_tags WHERE tag_id = %s", (db.tag,), "tag_model"),
        "scale": ("SELECT id FROM diecast_models WHERE scale_denominator = %s", (64,), "scale"),
        "primary": ("SELECT id FROM diecast_models WHERE id IN (%s, %s) FOR UPDATE", (db.item, db.item + 1), "PRIMARY"),
    }
    seen = {}
    for name, (statement, args, expected) in plans.items():
        (_, _, _, _, access, _, key_name, _, _, rows_read, *_), *more = db.run(f"EXPLAIN {statement}", *args)
        seen[name] = {"query": statement, "access": access, "index": key_name, "rows": rows_read}
        assert not more and access != "ALL" and expected in key_name, seen
    Path(os.environ["DCMS_EVIDENCE_DIR"], "query-plans.json").write_text(json.dumps(seen, indent=1))
