"""Exact model identity, version 1 (DATA_MODEL "Identity v1", ADR-117).

The stored key is the SHA-256 of these canonical bytes. Changing anything here
changes every stored key, so golden vectors in the tests lock the byte sequence.
"""

import hashlib
import json
import unicodedata
from dataclasses import astuple, dataclass


@dataclass(frozen=True)
class IdentityFields:
    """The fifteen approved fields. Their order is part of the contract."""

    car_brand_id: int
    model_manufacturer_id: int
    model_name: str
    generation: str | None = None
    vehicle_variant: str | None = None
    vehicle_year: int | None = None
    tuner: str | None = None
    product_series: str | None = None
    product_code: str | None = None
    scale_denominator: int | None = None
    color: str | None = None
    livery: str | None = None
    race_number: str | None = None
    edition: str | None = None
    is_customized: bool = False


_NUMBERS = frozenset({"car_brand_id", "model_manufacturer_id", "vehicle_year", "scale_denominator"})


def normalize_text(value: str | None) -> str | None:
    """NFKC, trim, collapse whitespace to one space, casefold. Blank becomes None."""
    if value is None:
        return None
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold() or None


def normalize_race_number(value: str | None) -> str | None:
    """As text, without one leading "#". Leading zeros stay: 07 is not 7."""
    text = normalize_text(value)
    return text and (text.removeprefix("#").strip() or None)


def normalize(fields: IdentityFields) -> IdentityFields:
    """The normalized fields. Compare these when two different models share a key."""
    result = {}
    for name, value in vars(fields).items():
        if name == "is_customized":
            valid = isinstance(value, bool)
        elif name in _NUMBERS:
            valid = value is None or type(value) is int  # bool and float would serialize differently
        else:
            valid = value is None or isinstance(value, str)
            if valid:
                value = normalize_race_number(value) if name == "race_number" else normalize_text(value)
        if not valid:
            raise TypeError(f"{name} has the wrong type")
        result[name] = value
    for name in ("car_brand_id", "model_manufacturer_id", "model_name"):
        if result[name] is None:
            raise ValueError(f"{name} is required")
    return IdentityFields(**result)


def canonical_bytes(fields: IdentityFields) -> bytes:
    values = list(astuple(normalize(fields)))
    return json.dumps(values, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def identity_key(fields: IdentityFields) -> bytes:
    """The 32 raw bytes stored in diecast_models.identity_key."""
    return hashlib.sha256(canonical_bytes(fields)).digest()
