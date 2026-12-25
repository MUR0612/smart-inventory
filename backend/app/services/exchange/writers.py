"""Write items as CSV, XLSX or JSON, and the empty import template.

An item here is a flat mapping with the keys of ``columns.FIELDS``, native types and ``tags`` as a list. No
identifier, identity key or revision leaves: they mean nothing in another database.
"""

import csv
import io
import json
import re
from collections.abc import Sequence
from typing import Any

import openpyxl
from openpyxl.cell import WriteOnlyCell

from app.core.errors import AppError, ErrorCode

from . import columns

# Characters that the XML inside an XLSX file cannot carry.
_NOT_IN_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
Item = dict[str, Any]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return columns.encode_tags(value)
    return str(value)


def csv_bytes(items: Sequence[Item]) -> bytes:
    """With a byte order mark, so that spreadsheet programs read CJK text correctly."""
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow([columns.MARKER_COLUMN, *columns.FIELDS])
    for item in items:
        cells = (columns.escape_cell(_text(item[name])) for name in columns.FIELDS)
        writer.writerow([columns.FORMAT_VERSION, *cells])
    return out.getvalue().encode("utf-8-sig")


def json_bytes(items: Sequence[Item], scope: str, exported_at: str) -> bytes:
    document = {
        "format": columns.FORMAT_NAME,
        "version": columns.FORMAT_VERSION,
        "exported_at": exported_at,
        "scope": scope,
        "item_count": len(items),
        "items": [{name: item[name] for name in columns.FIELDS} for item in items],
    }
    return json.dumps(document, ensure_ascii=False, indent=1).encode("utf-8")


def _append(sheet: Any, values: Sequence[Any]) -> None:
    """Text is stored as text, whatever it begins with: no cell from user data is ever a formula."""
    row = []
    for value in values:
        if isinstance(value, list):
            value = columns.encode_tags(value) or None
        if isinstance(value, str):
            cell = WriteOnlyCell(sheet, value=value)
            cell.data_type = "s"
            row.append(cell)
        else:
            row.append(value)
    sheet.append(row)


def _require_xml_text(items: Sequence[Item]) -> None:
    """Before the workbook exists: a failure halfway would leave its temporary files behind."""
    for item in items:
        for value in item.values():
            text = columns.encode_tags(value) if isinstance(value, list) else value
            if isinstance(text, str) and _NOT_IN_XML.search(text):
                raise AppError(
                    422, ErrorCode.VALIDATION_ERROR,
                    "A text contains a character that XLSX cannot hold. Export as CSV or JSON instead.",
                )  # fmt: skip


def _saved(book: Any) -> bytes:
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _sheet(book: Any, title: str, header: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
    sheet = book.create_sheet(title)
    _append(sheet, header)
    for row in rows:
        _append(sheet, row)


def xlsx_bytes(items: Sequence[Item], scope: str, exported_at: str) -> bytes:
    """Only the Collection sheet is imported again; the others are views of it."""
    _require_xml_text(items)
    book = openpyxl.Workbook(write_only=True)
    totals = [
        ("format", columns.FORMAT_NAME),
        ("version", columns.FORMAT_VERSION),
        ("exported_at", exported_at),
        ("scope", scope),
        ("items", len(items)),
        ("owned_quantity", sum(item["owned_quantity"] for item in items)),
        ("preorder_quantity", sum(item["preorder_quantity"] for item in items)),
        ("wishlist_items", sum(bool(item["is_wishlist"]) for item in items)),
    ]
    _sheet(book, "Summary", ("key", "value"), totals)
    _sheet(book, "Collection", columns.FIELDS, [[item[name] for name in columns.FIELDS] for item in items])
    named = ("car_brand", "model_manufacturer", "model_name", "product_code")
    for title, keep, extra in (
        ("Preorders", "preorder_quantity", "preorder_quantity"),
        ("Wishlist", "is_wishlist", "owned_quantity"),
    ):
        rows = [[item[name] for name in (*named, extra)] for item in items if item[keep]]
        _sheet(book, title, (*named, extra), rows)
    uses: dict[str, int] = {}
    for item in items:
        for tag in item["tags"]:
            uses[tag] = uses.get(tag, 0) + 1
    _sheet(book, "Tags", ("tag", "items"), sorted(uses.items()))
    return _saved(book)


def template_bytes(countries: Sequence[tuple[str, str]], categories: Sequence[str]) -> bytes:
    book = openpyxl.Workbook(write_only=True)
    instructions = [
        ["Fill the Collection sheet. One row is one item. Keep the column names in row 1."],
        [f"Required columns: {', '.join(columns.REQUIRED)}. An empty cell keeps the current value."],
        ["Format product_code and race_number as text, or leading zeros are lost."],
        ["scale_denominator: 64 or 1:64. is_customized and is_wishlist: true or false. Years: four digits."],
        ["vehicle_year: one year, or the production period: 1984-1989, or 2025- while still made."],
        ["release_year is the release year of the model, not of the car."],
        ['tags: separate with ";". Write "\\;" for a semicolon inside a tag.'],
        ["Formulas are not accepted."],
    ]
    _sheet(book, "Instructions", ["DCMS import template, version 1"], instructions)
    _sheet(book, "Collection", columns.FIELDS, [])
    rows = [["vehicle_category", value, ""] for value in categories]
    rows += [["country_code", code, name] for code, name in countries]
    _sheet(book, "Reference", ("list", "value", "name"), rows)
    return _saved(book)
