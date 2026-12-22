"""The portable format, version 1: column names and the two reversible encodings.

Tags: names joined by ";". A literal ";" or "\\" inside a name is preceded by "\\".

CSV only: spreadsheet programs run a cell that looks like a formula. A DCMS CSV export puts one apostrophe in
front of such a value, and in front of a value that already begins with an apostrophe, so that removing exactly one
apostrophe restores every value. A file counts as a DCMS export only if it has the marker column with the version
in every row; in any other file an apostrophe is data and stays.
"""

import unicodedata
from collections.abc import Iterable

FORMAT_NAME = "dcms-collection"
FORMAT_VERSION = 1
MARKER_COLUMN = "dcms_format"

FIELDS = (
    "car_brand",
    "origin_country_code",
    "model_manufacturer",
    "model_name",
    "generation",
    "vehicle_variant",
    "vehicle_year",
    "market_country_code",
    "vehicle_category",
    "tuner",
    "product_series",
    "product_code",
    "scale_denominator",
    "edition",
    "release_year",
    "color",
    "livery",
    "race_number",
    "is_customized",
    "customization_notes",
    "owned_quantity",
    "preorder_quantity",
    "is_wishlist",
    "notes",
    "tags",
)
REQUIRED = ("car_brand", "model_manufacturer", "model_name")

_APOSTROPHE = "'"
# The full-width forms count too: some spreadsheet programs accept them as the start of a formula.
_TRIGGERS = frozenset("=+-@\uff1d\uff0b\uff0d\uff20")


def _blank_or_control(char: str) -> bool:
    return char.isspace() or unicodedata.category(char) in ("Cc", "Cf")


def needs_escape(value: str) -> bool:
    if not value:
        return False
    if value[0] == _APOSTROPHE or unicodedata.category(value[0]) == "Cc":
        return True
    start = 0
    while start < len(value) and _blank_or_control(value[start]):
        start += 1
    return value[start : start + 1] in _TRIGGERS


def escape_cell(value: str) -> str:
    return _APOSTROPHE + value if needs_escape(value) else value


def unescape_cell(value: str) -> str:
    """Only for cells of a recognized DCMS export."""
    return value.removeprefix(_APOSTROPHE)


def encode_tags(names: Iterable[str]) -> str:
    return ";".join(name.replace("\\", "\\\\").replace(";", "\\;") for name in names)


def decode_tags(text: str) -> list[str]:
    """Names as written, including empty ones; the caller cleans them."""
    names, current, position = [], [], 0
    while position < len(text):
        char = text[position]
        if char == "\\" and text[position + 1 : position + 2] in ("\\", ";"):
            current.append(text[position + 1])
            position += 2
            continue
        if char == ";":
            names.append("".join(current))
            current = []
        else:
            current.append(char)
        position += 1
    names.append("".join(current))
    return names
