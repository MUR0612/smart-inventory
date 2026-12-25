"""Reading and writing import and export files, without a database."""

import io
import zipfile

import openpyxl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core.errors import AppError
from app.services.exchange import columns, readers, values, writers
from app.services.exchange.readers import Cell
from app.services.text import clean_line, clean_notes
from app.services.vehicle_years import period_text

# The same every run, and no example database: the source is mounted read-only.
PROPERTY = {"database": None, "derandomize": True, "deadline": None}
# Text as it can be stored: the same cleaning as every other write.
_ALPHABET = st.one_of(
    st.sampled_from("=+-@'\";,\\ #_x0041\t\n\uff1d"),
    st.characters(blacklist_categories=("Cs", "Cc", "Cn", "Co")),
)
_RAW = st.text(_ALPHABET, min_size=1, max_size=40)
_LINES = _RAW.map(clean_line).filter(bool)
_NOTES = _RAW.map(lambda text: clean_notes("".join(c for c in text if c != "\t") or "x")).filter(bool)
_OPTIONAL = st.none() | _LINES
_QUANTITY = st.sampled_from([0, 1, 2**32 - 1]) | st.integers(0, 10_000)
_YEAR = st.integers(1000, 9999)
# The portable column: a year, a period, or "2025-" for a car that is still made.
_VEHICLE_YEAR = (
    st.none()
    | _YEAR
    | st.lists(_YEAR, min_size=2, max_size=2, unique=True).map(lambda years: period_text(*sorted(years)))
    | _YEAR.map(lambda year: period_text(year, 0))
)


def _tags(names):
    found = {}
    for name in names:
        found.setdefault(values.normalize_text(name), name)
    return list(found.values())


ITEMS = st.fixed_dictionaries(
    {
        "car_brand": _LINES,
        "origin_country_code": st.none() | st.just("JP"),
        "model_manufacturer": _LINES,
        "model_name": _LINES,
        "generation": _OPTIONAL,
        "vehicle_variant": _OPTIONAL,
        "vehicle_year": _VEHICLE_YEAR,
        "market_country_code": st.none() | st.just("US"),
        "vehicle_category": st.none() | st.sampled_from(values.CATEGORIES),
        "tuner": _OPTIONAL,
        "product_series": _OPTIONAL,
        "product_code": st.none() | st.sampled_from(["001", "1e5", "=A1", "'007", "0"]) | _LINES,
        "scale_denominator": st.none() | st.integers(1, 65535),
        "edition": _OPTIONAL,
        "release_year": st.none() | st.integers(1000, 9999),
        "color": _OPTIONAL,
        "livery": _OPTIONAL,
        "race_number": _OPTIONAL.filter(lambda text: text is None or len(text) <= 20),
        "is_customized": st.booleans(),
        "customization_notes": st.none() | _NOTES,
        "owned_quantity": _QUANTITY,
        "preorder_quantity": _QUANTITY,
        "is_wishlist": st.booleans(),
        "notes": st.none() | _NOTES,
        "tags": st.lists(_LINES, max_size=4).map(_tags),
    }
)


def read_back(kind: str, data: bytes, exported: bool) -> list[dict]:
    """What an import would understand from a file."""
    sheet = "Collection" if kind == "xlsx" else ""
    table = readers.read_table(kind, data, sheet, 1)
    found = []
    for _, cells in table.rows:
        named = {name: cells[table.headers.index(name)] for name in columns.FIELDS}
        parsed = values.parse_row(named, exported, {})
        assert not parsed.errors, parsed.errors
        assert not parsed.numeric_codes
        item = {name: parsed.values.get(name) for name in columns.FIELDS}
        item["tags"] = item["tags"] or []
        item["vehicle_year"] = period_text(item["vehicle_year"], parsed.values.get("vehicle_year_end"))
        found.append(item)
    return found


@pytest.mark.tc("TC-EXP-006", "TC-EXP-007", "TC-EXP-008", "TC-EXP-009", "TC-EXP-011", "TC-SEC-018")
@settings(max_examples=150, **PROPERTY)
@given(st.lists(ITEMS, min_size=1, max_size=4))
def test_every_storable_item_survives_csv(items):
    data = writers.csv_bytes(items)
    assert read_back("csv", data, exported=True) == items


@pytest.mark.tc("TC-EXP-006", "TC-EXP-007", "TC-EXP-008", "TC-EXP-009", "TC-EXP-010")
@settings(max_examples=60, **PROPERTY)
@given(st.lists(ITEMS, min_size=1, max_size=4))
def test_every_storable_item_survives_xlsx(items):
    data = writers.xlsx_bytes(items, "all", "2026-01-01T00:00:00Z")
    assert read_back("xlsx", data, exported=False) == items


@pytest.mark.tc("TC-EXP-011", "TC-SEC-018")
@settings(max_examples=500, **PROPERTY)
@given(st.text(max_size=20))
def test_no_exported_csv_cell_starts_a_formula_and_one_apostrophe_reverses(value):
    escaped = columns.escape_cell(value)
    assert columns.unescape_cell(escaped) == value
    assert escaped.lstrip(" \t\r\n")[:1] not in ("=", "+", "-", "@")


@pytest.mark.tc("TC-EXP-009")
@settings(max_examples=300, **PROPERTY)
@given(st.lists(st.text(alphabet="ab;\\ ", max_size=6), min_size=1, max_size=5))
def test_tag_encoding_is_reversible(names):
    assert columns.decode_tags(columns.encode_tags(names)) == names


@pytest.mark.tc("TC-EXP-012")
def test_apostrophes_of_a_file_from_elsewhere_are_data():
    cell = {"car_brand": Cell("'=b"), "model_manufacturer": Cell("m"), "model_name": Cell("'x")}
    assert values.parse_row(cell, False, {}).values["model_name"] == "'x"
    assert values.parse_row(cell, True, {}).values == {"car_brand": "=b", "model_manufacturer": "m", "model_name": "x"}


def parsed(**cells):
    base = {"car_brand": Cell("b"), "model_manufacturer": Cell("m"), "model_name": Cell("x")}
    return values.parse_row({**base, **{name: Cell(value) for name, value in cells.items()}}, False, {})


@pytest.mark.tc("TC-IMP-008")
@pytest.mark.parametrize("text", ["64", "1:64", "1 : 64", " \uff11\uff1a\uff16\uff14 "])
def test_scales(text):
    assert parsed(scale_denominator=text).values["scale_denominator"] == 64


@pytest.mark.tc("TC-IMP-010")
@pytest.mark.parametrize(
    ("field", "text", "code"),
    [
        ("vehicle_year", "98", "INVALID_YEAR"),
        ("release_year", "1998.0", "INVALID_YEAR"),
        ("scale_denominator", "0", "INVALID_SCALE"),
        ("scale_denominator", "2:64", "INVALID_SCALE"),
        ("is_wishlist", "maybe", "INVALID_BOOLEAN"),
        ("owned_quantity", "-1", "INVALID_QUANTITY"),
        ("owned_quantity", "1.5", "INVALID_QUANTITY"),
        ("owned_quantity", "4294967296", "INVALID_QUANTITY"),
        ("owned_quantity", "1,000", "INVALID_QUANTITY"),
        ("vehicle_category", "boat", "INVALID_CATEGORY"),
        ("market_country_code", "Japan", "UNKNOWN_COUNTRY"),
        ("model_name", "x" * 151, "TOO_LONG"),
        ("car_brand", "\ufdfa" * 20, "TOO_LONG"),
        ("color", "a\x07b", "INVALID_CHARACTERS"),
        ("tags", ";".join(str(number) for number in range(51)), "TOO_MANY_TAGS"),
    ],
)
def test_values_that_are_not_clear_are_errors(field, text, code):
    assert {"field": field, "code": code} in parsed(**{field: text}).errors


@pytest.mark.tc("TC-IMP-009", "TC-IMP-011")
def test_blank_is_absent_and_zero_and_false_are_values():
    cells = {"car_brand": Cell("b"), "model_manufacturer": Cell("m"), "model_name": Cell("x")}
    cells |= {"owned_quantity": Cell("0"), "is_wishlist": Cell("FALSE"), "scale_denominator": None}
    found = values.parse_row(cells, False, {}).values
    assert found["owned_quantity"] == 0 and found["is_wishlist"] is False
    assert "scale_denominator" not in found and "preorder_quantity" not in found


def workbook(*rows, title="Collection") -> bytes:
    book = openpyxl.Workbook()
    book.active.title = title
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


@pytest.mark.tc("TC-IMP-006", "TC-IMP-007", "TC-IMP-032", "TC-SEC-017")
def test_numbers_formulas_and_dates_keep_their_kind():
    import datetime

    data = workbook(["a", "b", "c", "d", "e"], ["007", 7, "=1+1", datetime.date(2020, 1, 1), 7.5])
    ((_, cells),) = readers.read_table("xlsx", data, "Collection", 1).rows
    assert [(cell.value, cell.kind) for cell in cells] == [
        ("007", "text"),
        ("7", "number"),
        ("", "formula"),
        ("", "date"),
        ("7.5", "number"),
    ]


def rezipped(data: bytes, changes: dict[str, bytes | None]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name in source.namelist():
            if name not in changes:
                target.writestr(name, source.read(name))
        for name, content in changes.items():
            if content is not None:
                target.writestr(name, content)
    return out.getvalue()


def refused(filename: str, data: bytes) -> str:
    with pytest.raises(AppError) as caught:
        kind = readers.file_type(filename, data)
        for sheet in readers.sheet_names(kind, data):
            readers.read_table(kind, data, sheet, 1)
    return caught.value.code.value


BOMB = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaa">]><x>&a;</x>'


@pytest.mark.tc("TC-IMP-032", "TC-SEC-016", "TC-SEC-017")
def test_unsupported_and_malformed_files_are_refused():
    good = workbook(["model_name"], ["x"])
    assert readers.file_type("a.XLSX", good) == "xlsx"
    unsupported, invalid = "UNSUPPORTED_FILE_TYPE", "INVALID_FORMAT"
    assert refused("a.xls", good) == unsupported
    assert refused("a.xlsm", good) == unsupported
    assert refused("a.json", b"{}") == unsupported
    assert refused("a.csv", good) == unsupported
    assert refused("a.xlsx", b"a,b\n") == unsupported
    assert refused("a.xlsx", b"\xd0\xcf\x11\xe0 legacy or encrypted") == unsupported
    assert refused("a.xlsx", b"PK not an archive") == invalid
    assert refused("a.xlsx", good[: len(good) // 2]) == invalid
    assert refused("a.xlsx", rezipped(good, {"xl/vbaProject.bin": b"macro"})) == unsupported
    assert refused("a.xlsx", rezipped(good, {"xl/externalLinks/externalLink1.xml": b"<x/>"})) == unsupported
    assert refused("a.xlsx", rezipped(good, {"../evil.xml": b"<x/>"})) == invalid
    assert refused("a.xlsx", rezipped(good, {"/abs.xml": b"<x/>"})) == invalid
    assert refused("a.xlsx", rezipped(good, {"xl/worksheets/sheet1.xml": BOMB})) == invalid
    assert refused("a.xlsx", rezipped(good, {"xl/worksheets/sheet1.xml": BOMB.decode().encode("utf-16")})) == invalid
    assert refused("a.xlsx", rezipped(good, {"xl/worksheets/sheet1.xml": b"<broken"})) == invalid
    assert refused("a.xlsx", rezipped(good, {"xl/workbook.xml": None})) == unsupported
    assert refused("a.xlsx", rezipped(good, {f"x{n}.bin": b"" for n in range(readers.MAX_ENTRIES)})) == invalid
    huge = b"0" * (readers.MAX_UNPACKED_BYTES + 1)
    assert refused("a.xlsx", rezipped(good, {"xl/media/big.bin": huge})) == invalid
    assert refused("a.csv", b"\xff\xfea\x00") == invalid
    assert refused("a.csv", "a\nb\n".encode("utf-16")) == invalid
    assert refused("a.csv", b'a,b\n"never closed,1\n') == invalid
    assert refused("a.csv", b"a\x00b\n") == invalid
    assert refused("a.csv", b"a\n1,2\n") == invalid  # a value without a column
    assert refused("a.csv", b"") == invalid


@pytest.mark.tc("TC-IMP-004", "TC-IMP-005")
@pytest.mark.parametrize("prefix", [b"", b"\xef\xbb\xbf"])
def test_csv_in_utf8_with_quotes_and_line_breaks(prefix):
    data = prefix + 'model_name,notes\r\n"GT, R","第一行\n""二"""\r\n\r\n'.encode()
    table = readers.read_table("csv", data, "", 1)
    assert table.headers == ["model_name", "notes"]
    assert [[cell.value for cell in cells] for _, cells in table.rows] == [["GT, R", '第一行\n"二"']]


@pytest.mark.tc("TC-IMP-031", "TC-SEC-016")
def test_row_and_column_limits():
    def rows(count):
        return ("a\n" + "1\n" * count + "\n" * 5).encode()

    assert len(readers.read_table("csv", rows(readers.MAX_DATA_ROWS), "", 1).rows) == readers.MAX_DATA_ROWS
    for data in (
        rows(readers.MAX_DATA_ROWS + 1),
        ("a\n" + "\n" * readers.MAX_SCANNED_ROWS).encode(),
        ("a\n" + "," * readers.MAX_COLUMNS + "1\n").encode(),
    ):
        with pytest.raises(AppError) as caught:
            readers.read_table("csv", data, "", 1)
        assert caught.value.code == "ROW_LIMIT_EXCEEDED"


@pytest.mark.tc("TC-IMP-030", "TC-SEC-016")
def test_byte_limit_of_a_file():
    line = b"a\n"
    assert readers.file_type("a.csv", b"x" * readers.MAX_FILE_BYTES) == "csv"
    with pytest.raises(AppError) as caught:
        readers.file_type("a.csv", line * (readers.MAX_FILE_BYTES // 2) + b"a")
    assert caught.value.code == "FILE_TOO_LARGE"


@pytest.mark.tc("TC-EXP-010")
def test_xlsx_text_is_never_a_formula_and_impossible_text_is_refused():
    item = dict.fromkeys(columns.FIELDS)
    item |= {"model_name": "=HYPERLINK(1)", "owned_quantity": 0, "preorder_quantity": 0, "tags": []}
    book = openpyxl.load_workbook(io.BytesIO(writers.xlsx_bytes([item], "all", "now")))
    cell = book["Collection"].cell(2, columns.FIELDS.index("model_name") + 1)
    assert (cell.value, cell.data_type) == ("=HYPERLINK(1)", "s")
    with pytest.raises(AppError) as caught:
        writers.xlsx_bytes([item | {"model_name": "a\uffff"}], "all", "now")
    assert caught.value.status == 422


@pytest.mark.tc("TC-IMP-032", "TC-SEC-016")
def test_too_wide_rows_are_refused_before_they_are_built():
    for data in (b"a" + b"," * 100 + b"\n", b"a\n" + b"," * 100_000 + b"\n", b'a\n5" wheel' + b"," * 100 + b'"\n'):
        with pytest.raises(AppError) as refused:
            readers.sample("csv", data, "")
        assert refused.value.code == "ROW_LIMIT_EXCEEDED"
    # Commas and line breaks inside a quoted field are text, not columns.
    quoted = b'a,b\n"' + b"," * 500 + b"\n" + b"," * 500 + b'","say ""x,"""\n'
    assert len(readers.read_table("csv", quoted, "", 1).rows) == 1
    book = openpyxl.Workbook()
    book.active.append(["x"] * (readers.MAX_ROW_CELLS + 1))
    out = io.BytesIO()
    book.save(out)
    with pytest.raises(AppError) as refused:
        readers.file_type("wide.xlsx", out.getvalue())
    assert refused.value.code == "ROW_LIMIT_EXCEEDED"


@pytest.mark.tc("TC-EXP-001")
def test_an_export_knows_whether_it_can_be_imported_again(monkeypatch):
    data = writers.xlsx_bytes([], "all", "2026-01-01T00:00:00Z")
    assert readers.reimportable("xlsx", data, 0) and readers.reimportable("csv", b"a", readers.MAX_DATA_ROWS)
    assert not readers.reimportable("csv", b"a", readers.MAX_DATA_ROWS + 1)
    assert not readers.reimportable("csv", b"a" * (readers.MAX_FILE_BYTES + 1), 1)
    assert not readers.reimportable("json", b"{}", 0)
    monkeypatch.setattr(readers, "MAX_UNPACKED_BYTES", 100)
    assert not readers.reimportable("xlsx", data, 0)


@pytest.mark.tc("TC-IMP-032", "TC-SEC-016")
@pytest.mark.parametrize("sheet", [
    b'<worksheet><sheetData><row r="1"><c r="XFD1"/></row></sheetData></worksheet>',
    b'<x:worksheet xmlns:x="urn:x"><x:row>' + b"<x:c/>" * 1001 + b"</x:row></x:worksheet>",
])  # fmt: skip
def test_a_far_column_or_a_crowded_row_is_refused_from_the_xml(sheet):
    with pytest.raises(AppError) as refused:
        readers._check_xml(sheet, "xl/worksheets/any.name")
    assert refused.value.code == "ROW_LIMIT_EXCEEDED"


def test_the_first_rows_are_offered_to_choose_the_header():
    data = b"".join(b"%d,x\n" % number for number in range(20))
    assert readers.sample("csv", data, "") == [[str(number), "x"] for number in range(readers.SAMPLE_ROWS)]
