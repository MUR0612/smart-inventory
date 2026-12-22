"""Potential duplicates (contract CP-4). Only a hint: nothing is ever merged.

Both rules look at items of the same maker with the same customized flag. The
caller holds the exclusive lock on the maker row, so two items that could be
duplicates are never created at the same time.
"""

from collections.abc import Iterable
from dataclasses import dataclass, fields
from typing import Any

from .identity import IdentityFields, normalize, normalize_text

SAME_PRODUCT_CODE = "SAME_PRODUCT_CODE"
COMPATIBLE_DETAILS = "COMPATIBLE_DETAILS"
_NAMES = tuple(field.name for field in fields(IdentityFields))


@dataclass(frozen=True)
class Match:
    id: int
    revision: int
    model_name: str
    reasons: list[str]
    differing_fields: list[str]


def identity_of(row: dict[str, Any]) -> IdentityFields:
    return IdentityFields(**{name: row[name] for name in _NAMES})


def loose(value: Any) -> Any:
    """Normalized text without anything but letters and digits: GT-R equals gtr."""
    if not isinstance(value, str):
        return value
    text = normalize_text(value)
    return text and ("".join(char for char in text if char.isalnum()) or text)


def shortlist(wanted: IdentityFields, rows: Iterable[tuple[int, int, str, str | None]]) -> list[int]:
    """IDs worth comparing in full, from (id, brand, model name, product code)."""
    name, code = loose(wanted.model_name), loose(wanted.product_code)
    return [
        item_id
        for item_id, brand_id, model_name, product_code in rows
        if (code is not None and loose(product_code) == code)
        or (brand_id == wanted.car_brand_id and loose(model_name) == name)
    ]


def compare(wanted: IdentityFields, row: dict[str, Any]) -> Match | None:
    """The full comparison with one stored item of the same maker."""
    ours, theirs = normalize(wanted), normalize(identity_of(row))
    pairs = {name: (loose(getattr(ours, name)), loose(getattr(theirs, name))) for name in _NAMES}
    required = ("car_brand_id", "model_manufacturer_id", "model_name", "is_customized")
    reasons = []
    if pairs["product_code"][0] is not None and pairs["product_code"][0] == pairs["product_code"][1]:
        reasons.append(SAME_PRODUCT_CODE)
    if all(a == b or (name not in required and None in (a, b)) for name, (a, b) in pairs.items()):
        reasons.append(COMPATIBLE_DETAILS)
    if not reasons:
        return None
    differing = [name for name in _NAMES if getattr(ours, name) != getattr(theirs, name)]
    return Match(row["id"], row["revision"], row["model_name"], reasons, differing)
