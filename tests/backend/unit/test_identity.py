import hashlib
import unicodedata
from dataclasses import fields, replace

import pytest

from app.services.identity import IdentityFields, canonical_bytes, identity_key, normalize, normalize_text

# Copied from docs/TEST_PLAN.md. A failure means the code changed the identity of
# stored models: fix the code, never the expected values.
GOLDEN = {
    "ordinary": (
        IdentityFields(1, 2, " Supra ", "A80", None, 1998, None, "", "001", 64, "Red", "  ", "#07", None, False),
        '[1,2,"supra","a80",null,1998,null,null,"001",64,"red",null,"07",null,false]',
        "1e90bf762b790c665be492563be94bd2b99113d7f8b97539e2f5f2779a8240b1",
    ),
    "unknown": (
        IdentityFields(1, 2, "架空車"),
        '[1,2,"架空車",null,null,null,null,null,null,null,null,null,null,null,false]',
        "09888953918e6f09179a3f2d2d6220a6243056a747249de69f7f97750ce678c4",
    ),
    "distinct-custom": (
        IdentityFields(1, 2, "Supra", "A80", None, 1998, None, None, "001", 64, "Red", None, "07", "Standard", True),
        '[1,2,"supra","a80",null,1998,null,null,"001",64,"red",null,"07","standard",true]',
        "e6237e94a5cf8bb0e2b45b6555f60c8b231a8f9f471ceeaf62e951499946dc6e",
    ),
}
BASE = GOLDEN["ordinary"][0]


def same(**changes) -> bool:
    return identity_key(replace(BASE, **changes)) == identity_key(BASE)


@pytest.mark.tc("TC-ID-001", "TC-ID-021", "AC-03-15")
@pytest.mark.parametrize("name", GOLDEN)
def test_golden_vectors(name):
    model, text, digest = GOLDEN[name]
    assert canonical_bytes(model) == text.encode("utf-8")
    assert identity_key(model).hex() == digest
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == digest  # independent of the code under test
    assert len(identity_key(model)) == 32


@pytest.mark.tc("TC-ID-001")
def test_field_order_is_the_approved_one():
    assert [field.name for field in fields(IdentityFields)] == [
        "car_brand_id", "model_manufacturer_id", "model_name", "generation", "vehicle_variant", "vehicle_year", "tuner",
        "product_series", "product_code", "scale_denominator", "color", "livery", "race_number", "edition",
        "is_customized",
    ]  # fmt: skip


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"model_name": "SUPRA"}, marks=pytest.mark.tc("TC-ID-002")),
        pytest.param({"model_name": "ＳＵＰＲＡ", "product_code": "００１"}, marks=pytest.mark.tc("TC-ID-003")),
        pytest.param({"race_number": "＃０７"}, marks=pytest.mark.tc("TC-ID-003", "TC-ID-010")),
        pytest.param({"model_name": "\t supra\u3000"}, marks=pytest.mark.tc("TC-ID-004")),
        pytest.param({"livery": None, "edition": " \u3000 ", "tuner": ""}, marks=pytest.mark.tc("TC-ID-006")),
        pytest.param({"race_number": "07"}, marks=pytest.mark.tc("TC-ID-010")),
        pytest.param({"race_number": " # 07 "}, marks=pytest.mark.tc("TC-ID-010")),
    ],
)
def test_equivalent_input(changes):
    assert same(**changes)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"edition": "Standard"}, marks=pytest.mark.tc("TC-ID-007", "TC-ID-017")),
        pytest.param({"product_code": "1"}, marks=pytest.mark.tc("TC-ID-008")),
        pytest.param({"product_code": "00-1"}, marks=pytest.mark.tc("TC-ID-009")),
        pytest.param({"race_number": "7"}, marks=pytest.mark.tc("TC-ID-011")),
        pytest.param({"race_number": "##07"}, marks=pytest.mark.tc("TC-ID-010")),
        pytest.param({"scale_denominator": 43}, marks=pytest.mark.tc("TC-ID-012")),
        pytest.param({"model_manufacturer_id": 3}, marks=pytest.mark.tc("TC-ID-013")),
        pytest.param({"car_brand_id": 3}, marks=pytest.mark.tc("TC-ID-014")),
        pytest.param({"vehicle_variant": "RZ"}, marks=pytest.mark.tc("TC-ID-016")),
        pytest.param({"color": "Blue"}, marks=pytest.mark.tc("TC-ID-018")),
        pytest.param({"livery": "Red"}, marks=pytest.mark.tc("TC-ID-018")),
        pytest.param({"is_customized": True}, marks=pytest.mark.tc("TC-ID-019")),
        {"generation": None},
        {"vehicle_year": None},
        {"tuner": "x"},
        {"product_series": "x"},
        {"model_name": "supra2"},
    ],
)
def test_distinct_input(changes):
    assert not same(**changes)


@pytest.mark.tc("TC-ID-005")
def test_unicode_whitespace_collapses():
    assert normalize_text("a \t\n\u00a0\u2003\u3000b") == "a b"
    assert normalize_text("\u2028") is None


@pytest.mark.tc("TC-ID-021")
def test_unicode_is_neither_escaped_nor_marked():
    data = canonical_bytes(replace(BASE, model_name='Straße "ß" 架\\'))
    assert "strasse" in data.decode() and "架" in data.decode()
    assert b"\\u" not in data and not data.startswith(b"\xef\xbb\xbf") and not data.endswith(b"\n")


@pytest.mark.tc("TC-ID-020")
def test_excluded_attributes_cannot_be_supplied():
    names = {field.name for field in fields(IdentityFields)}
    assert not names & {
        "owned_quantity", "preorder_quantity", "is_wishlist", "notes", "tags", "revision", "market_country_id",
        "vehicle_category", "release_year", "customization_notes",
    }  # fmt: skip


@pytest.mark.parametrize(
    "changes",
    [{"car_brand_id": True}, {"vehicle_year": 1998.0}, {"scale_denominator": "64"}, {"is_customized": 1}, {"color": 5}],
)
def test_wrong_types_are_refused(changes):
    with pytest.raises(TypeError, match=next(iter(changes))):
        identity_key(replace(BASE, **changes))


@pytest.mark.parametrize(
    "changes", [{"model_name": " \u3000"}, {"car_brand_id": None}, {"model_manufacturer_id": None}]
)
def test_required_fields(changes):
    with pytest.raises(ValueError, match="required"):
        normalize(replace(BASE, **changes))


def test_unicode_tables_are_the_reviewed_version():
    """A Python upgrade with newer Unicode data can change keys and needs a review."""
    assert unicodedata.unidata_version == "15.0.0"
