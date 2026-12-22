"""Text cleaning, potential duplicates and the lock order, without a database."""

import json
import os
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from app.main import create_api
from app.services import locks
from app.services.duplicates import COMPATIBLE_DETAILS, SAME_PRODUCT_CODE, compare, loose, loose_values, shortlist
from app.services.exchange.planner import _Index
from app.services.identity import IdentityFields, identity_key, normalize
from app.services.text import InvalidText, clean_line, clean_notes

BASE = IdentityFields(
    1, 2, "Skyline GT-R", generation="R34", product_code="MGT-00123", scale_denominator=64, color="Blue"
)
SNAPSHOT = Path(__file__).resolve().parents[1] / "openapi.json"


def reasons(**changes):
    """Compare BASE with a stored item that differs in the given fields."""
    row = {"id": 5, "revision": 1, **asdict(replace(BASE, **changes))}
    match = compare(BASE, row)
    listed = shortlist(BASE, [(5, row["car_brand_id"], row["model_name"], row["product_code"])]) == [5]
    assert listed or match is None, "the shortlist must never drop a real match"
    return match.reasons if match else []


@pytest.mark.tc("TC-ID-023")
@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"color": None}, [SAME_PRODUCT_CODE, COMPATIBLE_DETAILS]),
        ({"color": None, "product_code": None}, [COMPATIBLE_DETAILS]),
        ({"model_name": "skyline gtr", "product_code": None}, [COMPATIBLE_DETAILS]),
        ({"edition": "First", "livery": "Works"}, [SAME_PRODUCT_CODE, COMPATIBLE_DETAILS]),
        ({"scale_denominator": None, "product_code": None}, [COMPATIBLE_DETAILS]),
        ({"product_code": "mgt 00123", "color": "Red"}, [SAME_PRODUCT_CODE]),
        ({"product_code": "MGT00123", "model_name": "Other", "car_brand_id": 9}, [SAME_PRODUCT_CODE]),
        # Known differences are different products, not possible duplicates.
        ({"color": "Red", "product_code": None}, []),
        ({"scale_denominator": 43, "product_code": None}, []),
        ({"product_code": "MGT-123"}, []),
        ({"model_name": "Skyline", "product_code": None}, []),
        ({"car_brand_id": 9, "product_code": None}, []),
    ],
)
def test_potential_duplicate_rules(changes, expected):
    assert reasons(**changes) == expected


def test_differing_fields_are_named_without_values():
    match = compare(BASE, {"id": 5, "revision": 3, **asdict(replace(BASE, color=None, model_name="SKYLINE GTR"))})
    assert (match.id, match.revision, match.differing_fields) == (5, 3, ["model_name", "color"])


@pytest.mark.parametrize(
    ("value", "expected"),
    [("GT-R", "gtr"), ("001", "001"), ("★", "★"), ("ＧＴ－Ｒ", "gtr"), ("架空 車", "架空車"), (None, None), (64, 64)],
)
def test_loose_text(value, expected):
    assert loose(value) == expected


@pytest.mark.tc("TC-CRUD-005")
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  a \t b\u3000", "a b"), ("a\r\nb", "a b"), ("", None), (" \u3000", None), ("\u200b", None), ("\u0301", None),
        ("a\u200bb", "a\u200bb"), ("★", "★"), ("👩‍🚀", "👩‍🚀"), ("\u0640\u200b", None), ("ﾞ", None), ("ｶﾞ", "ｶﾞ"),
    ],
)  # fmt: skip
def test_clean_line(value, expected):
    assert clean_line(value) == expected


def test_clean_notes():
    assert clean_notes("  a\r\n\r\n  b\tc\r ") == "a\n\n  b\tc"
    assert clean_notes("\n ") is None


@pytest.mark.parametrize("value", ["a\x00b", "a\x1bb", "a\x7f", "a\ud800b"])
def test_unsafe_characters_are_refused(value):
    for clean in (clean_line, clean_notes):
        with pytest.raises(InvalidText):
            clean(value)


@pytest.mark.tc("TC-CON-006", "TC-CON-007")
def test_locks_cannot_be_taken_backwards(monkeypatch):
    monkeypatch.setattr(locks, "lock_rows", lambda connection, table, ids, exclusive: {item: {} for item in ids})
    ordered = locks.OrderedLocks(None)
    ordered.share("countries", [3])
    ordered.exclusive("model_manufacturers", [1])
    ordered.share("tags", [])
    ordered.exclusive("diecast_models", [4, 9])
    ordered.exclusive("diecast_models", [10])
    for table, ids in (("diecast_models", [10]), ("diecast_models", [2, 11]), ("tags", [1]), ("car_brands", [1])):
        with pytest.raises(RuntimeError, match="out of order"):
            ordered.share(table, ids)


@pytest.mark.tc("TC-API-001")
def test_openapi_contract_is_unchanged(settings):
    """A difference is a contract change: review it, then replace the snapshot.

    The current document is written next to the other evidence of a test run.
    """
    current = json.dumps(create_api(settings).openapi(), indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    if evidence := os.environ.get("DCMS_EVIDENCE_DIR"):
        Path(evidence, "openapi.json").write_text(current, encoding="utf-8", newline="\n")
    assert current == SNAPSHOT.read_text(encoding="utf-8")


@pytest.mark.tc("TC-IMP-015")
def test_a_stored_match_comes_before_matches_in_the_same_file():
    """Only the first matches are shown, and only a stored one can be chosen."""
    item = {**asdict(BASE), "revision": 1, "id": 7, "identity_key": identity_key(BASE)}
    index = _Index({7: item})
    for number in range(1, 7):
        index.add(loose_values(normalize(BASE)), {**item, "id": -number})
    assert [match.id for match in index.matches(BASE)] == [7, -1, -2, -3, -4, -5, -6]
