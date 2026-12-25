"""Turn the cells of one row into values. Nothing is guessed: what is not clearly a value is an error.

Errors and warnings name the field and a code, never the text of the cell.
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..identity import normalize_text
from ..text import InvalidText, clean_line, clean_notes
from ..transitions import MAX_QUANTITY, MAX_TAGS
from ..vehicle_years import IN_PRODUCTION
from . import columns
from .readers import Cell

CATEGORIES = ("road", "tuned", "race", "police", "emergency", "commercial", "concept", "other")
NAME_LENGTH = 100
NORMALIZED_NAME_LENGTH = 200
NOTES_LENGTH = 10_000
TEXT_LENGTHS = {
    "car_brand": NAME_LENGTH,
    "model_manufacturer": NAME_LENGTH,
    "model_name": 150,
    "generation": 50,
    "vehicle_variant": 150,
    "tuner": 100,
    "product_series": 100,
    "product_code": 100,
    "edition": 150,
    "color": 100,
    "livery": 200,
    "race_number": 20,
}
NOTE_FIELDS = ("customization_notes", "notes")
# A number cell may have lost leading zeros that these fields keep as text.
CODE_FIELDS = ("product_code", "race_number")
# What the user may supply for a row whose own cell is empty.
FILLABLE = ("generation", "vehicle_variant", "vehicle_year")
_BOOLEANS = {"true": True, "yes": True, "1": True, "false": False, "no": False, "0": False}
_WHOLE = re.compile(r"[0-9]{1,10}")
_SCALE = re.compile(r"(?:1\s*:\s*)?([0-9]{1,5})")
# One year (1984), a period (1984-1989), or a car still in production (2025-). Also with a dash or a wave dash.
_PERIOD = re.compile(r"([0-9]{1,10})(?:\s*([-\u2013~\u301c])\s*([0-9]{1,10})?)?")


@dataclass
class Parsed:
    """``values`` holds only the fields that the row really gives.

    A cell with a period gives ``vehicle_year`` and ``vehicle_year_end``; a cell with one year only the first.
    """

    values: dict[str, Any] = field(default_factory=dict)
    errors: list[dict[str, str]] = field(default_factory=list)
    numeric_codes: list[str] = field(default_factory=list)


class _Invalid(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def parse_row(
    cells: Mapping[str, Cell | None],
    exported: bool,
    overrides: Mapping[str, str],
    fill: Mapping[str, str] | None = None,
) -> Parsed:
    """``exported``: the file is a recognized DCMS CSV export, so its apostrophes are removed.

    ``overrides`` are corrections that the user typed for single cells. ``fill`` only supplies missing details.
    """
    parsed = Parsed()
    for name in columns.FIELDS:
        cell = cells.get(name)
        if name in overrides:
            cell = Cell(overrides[name]) if overrides[name].strip() else None
        elif cell is not None and exported and cell.kind == "text":
            text = columns.unescape_cell(cell.value)
            cell = Cell(text) if text.strip() else None
        try:
            value = _value(name, cell) if cell is not None else None
            if value is None and name in FILLABLE and fill and name in fill:
                value = _value(name, Cell(fill[name]))
        except _Invalid as error:
            parsed.errors.append({"field": name, "code": error.code})
            continue
        if value is not None:
            if name == "vehicle_year":
                value, end = value
                if end is not None:
                    parsed.values["vehicle_year_end"] = end
            parsed.values[name] = value
            if name in CODE_FIELDS and cell is not None and cell.kind == "number":
                parsed.numeric_codes.append(name)
    failed = {error["field"] for error in parsed.errors}
    for name in columns.REQUIRED:
        if name not in parsed.values and name not in failed:
            parsed.errors.append({"field": name, "code": "REQUIRED"})
    return parsed


def _value(name: str, cell: Cell) -> Any:
    if cell.kind == "formula":
        raise _Invalid("FORMULA_NOT_ALLOWED")
    if cell.kind in ("error", "date"):
        raise _Invalid("INVALID_VALUE")
    if name in ("is_customized", "is_wishlist"):
        found = _BOOLEANS.get(cell.value.strip().lower())
        if found is None:
            raise _Invalid("INVALID_BOOLEAN")
        return found
    if cell.kind == "bool":
        raise _Invalid("INVALID_VALUE")
    if name in ("owned_quantity", "preorder_quantity"):
        return _whole(cell.value, 0, MAX_QUANTITY, "INVALID_QUANTITY")
    if name == "vehicle_year":
        return _period(cell.value)
    if name == "release_year":
        return _whole(cell.value, 1000, 9999, "INVALID_YEAR")
    if name == "scale_denominator":
        match = _SCALE.fullmatch(unicodedata.normalize("NFKC", cell.value).strip())
        if not match or not 1 <= int(match[1]) <= 65535:
            raise _Invalid("INVALID_SCALE")
        return int(match[1])
    if name == "vehicle_category":
        category = cell.value.strip().lower()
        if category not in CATEGORIES:
            raise _Invalid("INVALID_CATEGORY")
        return category
    if name in ("origin_country_code", "market_country_code"):
        code = cell.value.strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise _Invalid("UNKNOWN_COUNTRY")
        return code
    if name == "tags":
        return _tags(cell.value)
    if name in NOTE_FIELDS:
        return _clean(cell.value, clean_notes, NOTES_LENGTH)
    text = _clean(cell.value, clean_line, TEXT_LENGTHS[name])
    if name in ("car_brand", "model_manufacturer") and text is not None:
        _fits_normalized(text)
    return text


def _whole(value: str, lowest: int, highest: int, code: str) -> int:
    text = value.strip()
    if not _WHOLE.fullmatch(text) or not lowest <= int(text) <= highest:
        raise _Invalid(code)
    return int(text)


def _period(value: str) -> tuple[int, int | None]:
    """(first, last) year. Last is None for one year. NFKC: an input method may write full-width characters."""
    match = _PERIOD.fullmatch(unicodedata.normalize("NFKC", value).strip())
    if not match:
        raise _Invalid("INVALID_YEAR")
    first = _whole(match[1], 1000, 9999, "INVALID_YEAR")
    if match[2] is None:
        return first, None
    if match[3] is None:
        return first, IN_PRODUCTION
    last = _whole(match[3], first, 9999, "INVALID_YEAR")
    return first, None if last == first else last


def is_vehicle_year(value: str) -> bool:
    """Whether the text would be accepted in a cell of the column vehicle_year."""
    try:
        _period(value)
    except _Invalid:
        return False
    return True


def _clean(value: str, clean, limit: int) -> str | None:
    try:
        text = clean(value)
    except InvalidText:
        raise _Invalid("INVALID_CHARACTERS") from None
    if text is not None and len(text) > limit:
        raise _Invalid("TOO_LONG")
    return text


def _fits_normalized(name: str) -> None:
    if len(normalize_text(name) or "") > NORMALIZED_NAME_LENGTH:
        raise _Invalid("TOO_LONG")


def _tags(text: str) -> list[str] | None:
    """One name per meaning: names that differ only in case or width are the same tag."""
    found: dict[str, str] = {}
    for part in columns.decode_tags(text):
        name = _clean(part, clean_line, NAME_LENGTH)
        if name is not None:
            _fits_normalized(name)
            found.setdefault(normalize_text(name), name)
    if len(found) > MAX_TAGS:
        raise _Invalid("TOO_MANY_TAGS")
    return list(found.values()) or None
