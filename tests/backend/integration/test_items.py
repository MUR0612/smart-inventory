import pytest

from app.repositories import models as repository

FULL = {
    "generation": "R34",
    "vehicle_variant": "V-Spec II",
    "vehicle_year": 1999,
    "vehicle_category": "race",
    "tuner": "Synthetic Tuning",
    "product_series": "Series 1",
    "product_code": "00-0123",
    "scale_denominator": 64,
    "edition": "First",
    "release_year": 2021,
    "color": "Bayside Blue",
    "livery": "Works",
    "race_number": "#07",
    "is_customized": True,
    "customization_notes": "line 1\nline 2",
}


def remove(client, item, **query):
    return client.send(
        "DELETE", f"/models/{item['id']}", **{"expected_revision": item["revision"], "confirm": "true", **query}
    )


@pytest.mark.tc("TC-CRUD-001", "TC-CRUD-004", "TC-CRUD-011")
def test_minimal_item(client, sql):
    brand, maker = client.brand(name="B"), client.maker(name="M")
    payload = {"car_brand_id": brand, "model_manufacturer_id": maker, "model_name": " Model\u3000X "}
    result = client.send("POST", "/models", payload)
    item = result.json()
    assert (result.status, result.header("location")) == (201, f"/api/v1/models/{item['id']}")
    assert (item["revision"], item["model_name"], item["tags"]) == ("1", "Model X", [])
    assert item["car_brand"] == {"id": brand, "name": "B", "origin_country": None}
    assert item["collection"] == {"owned_quantity": 0, "preorder_quantity": 0, "is_wishlist": False, "notes": None}
    assert item["scale_denominator"] is None and item["vehicle_year"] is None and item["is_customized"] is False
    assert client.get(f"/models/{item['id']}") == item
    assert client.get("/models")["items"] == [item]
    assert sql("SELECT COUNT(*) FROM collections") == ((1,),)


@pytest.mark.tc("TC-CRUD-002", "TC-CRUD-007", "TC-CRUD-008", "TC-CRUD-009", "TC-CRUD-010", "TC-CRUD-014", "TC-CAT-009")
def test_full_item(client):
    tags = [client.tag(name="Zebra"), client.tag(name="Apple")]
    notes = "<script>alert(1)</script>\n=1+1 '; DROP TABLE x; -- 😀"
    state = {"owned_quantity": 4294967295, "preorder_quantity": 2, "is_wishlist": True, "notes": notes}
    item = client.item(**FULL, market_country_id=1, tag_ids=tags, collection=state)
    assert {name: item[name] for name in FULL} == FULL
    assert item["collection"] == state
    assert [tag["name"] for tag in item["tags"]] == ["Apple", "Zebra"]
    assert item["market_country"]["id"] == 1
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-API-004", "TC-API-007", "TC-API-016", "TC-CRUD-003", "TC-CRUD-016", "TC-CAT-009")
def test_edit_changes_only_what_was_sent(client):
    tags = [client.tag(name=name) for name in ("A", "B", "C")]
    item = client.item(**FULL, tag_ids=tags[:2], collection={"owned_quantity": 3, "notes": "old"})
    changes = {"color": "Red", "edition": None, "tag_ids": tags[1:], "collection": {"notes": "new"}}
    edited = client.edit(item, **changes).json()
    assert edited["revision"] == "2"  # many changes, one revision
    assert (edited["color"], edited["edition"], edited["livery"]) == ("Red", None, "Works")
    assert [tag["name"] for tag in edited["tags"]] == ["B", "C"]
    assert edited["collection"] == {**item["collection"], "notes": "new"}
    assert edited["created_at"] == item["created_at"] and edited["updated_at"] > item["updated_at"]
    for single in ({"tag_ids": []}, {"collection": {"notes": None}}, {"release_year": 2022}, {"market_country_id": 1}):
        before = edited
        edited = client.edit(before, **single).json()
        assert int(edited["revision"]) == int(before["revision"]) + 1
    assert client.get(f"/models/{item['id']}") == edited


@pytest.mark.tc("TC-SUP-M203-001")
def test_edit_without_a_difference_is_no_new_revision(client):
    item = client.item(**FULL, tag_ids=[client.tag()])
    unchanged = {name: item[name] for name in FULL}
    for changes in (
        {},
        {"collection": {}},
        {**unchanged, "tag_ids": [item["tags"][0]["id"]], "collection": {"notes": None}},
    ):
        assert client.edit(item, **changes).json() == item


@pytest.mark.tc("TC-ID-020", "TC-CRUD-003")
def test_recasing_a_name_keeps_the_identity(client, sql):
    item = client.item(model_name="supra")
    key = sql("SELECT identity_key FROM diecast_models")
    assert client.edit(item, model_name="SUPRA").json()["model_name"] == "SUPRA"
    assert sql("SELECT identity_key FROM diecast_models") == key
    current = client.get(f"/models/{item['id']}")
    others = {"customization_notes": "x", "tag_ids": [client.tag()], "collection": {"notes": "x"}}
    assert client.edit(current, **others, market_country_id=1, release_year=2020).status == 200
    sql("UPDATE collections SET owned_quantity = 5, preorder_quantity = 5, is_wishlist = 1")
    assert client.edit(client.get(f"/models/{item['id']}"), vehicle_category="road").status == 200
    assert sql("SELECT identity_key FROM diecast_models") == key
    client.edit(client.get(f"/models/{item['id']}"), color="Red")
    assert sql("SELECT identity_key FROM diecast_models") != key


@pytest.mark.tc("TC-API-013", "TC-CRUD-003", "TC-CRUD-006", "TC-DB-009", "TC-DB-010", "TC-DB-011")
def test_unknown_references(client):
    item = client.item()
    for field in ("car_brand_id", "model_manufacturer_id", "market_country_id"):
        payload = {"car_brand_id": item["car_brand"]["id"], "model_manufacturer_id": item["model_manufacturer"]["id"],
                   "model_name": "New", field: 4000000000}  # fmt: skip
        for result in (client.send("POST", "/models", payload), client.edit(item, **{field: 4000000000})):
            assert (result.status, result.code) == (404, "REFERENCE_NOT_FOUND")
            assert result.json()["error"]["details"] == {"field": field}
    tag = client.tag()
    assert client.edit(item, tag_ids=[tag, 4000000000]).json()["error"]["details"] == {"field": "tag_ids"}
    assert client.get("/models") == {
        "items": [item],
        "pagination": {"page": 1, "page_size": 50, "total_items": 1, "total_pages": 1},
    }
    assert client.send("GET", "/models/999999999").code == "MODEL_NOT_FOUND"
    assert client.edit({"id": 999999999, "revision": "1"}, color="x").code == "MODEL_NOT_FOUND"


@pytest.mark.tc("TC-API-006", "TC-CRUD-005", "TC-CRUD-015", "TC-API-008")
@pytest.mark.parametrize(
    ("values", "location", "kind"),
    [
        ({"model_name": " \u3000"}, "model_name", "blank"),
        ({"model_name": "x" * 151}, "model_name", "string_too_long"),
        ({"model_name": "a\x07"}, "model_name", "invalid_characters"),
        ({"model_name": "a\ud800"}, "model_name", None),
        ({"color": "x" * 101}, "color", "string_too_long"),
        ({"vehicle_year": 999}, "vehicle_year", "greater_than_equal"),
        ({"vehicle_year": "1998"}, "vehicle_year", "int_type"),
        ({"vehicle_year": 1998.0}, "vehicle_year", "int_type"),
        ({"vehicle_year": True}, "vehicle_year", "int_type"),
        ({"scale_denominator": 0}, "scale_denominator", "greater_than_equal"),
        ({"scale_denominator": 65536}, "scale_denominator", "less_than_equal"),
        ({"vehicle_category": "plane"}, "vehicle_category", "literal_error"),
        ({"is_customized": 1}, "is_customized", "bool_type"),
        ({"is_customized": None}, "is_customized", "bool_type"),
        ({"tag_ids": [1, 1]}, "tag_ids", "not_unique"),
        ({"tag_ids": list(range(1, 52))}, "tag_ids", "too_long"),
        ({"collection": {"owned_quantity": -1}}, "owned_quantity", "greater_than_equal"),
        ({"collection": {"owned_quantity": 4294967296}}, "owned_quantity", "less_than_equal"),
        ({"collection": {"notes": "x" * 10001}}, "notes", "string_too_long"),
        ({"confirmed_duplicate_ids": [1]}, 0, "string_type"),
        ({"confirmed_duplicate_ids": ["18446744073709551616"]}, 0, "less_than_equal"),
        ({"revision": "5"}, "<unknown field>", "extra_forbidden"),
        ({"identity_key": "x"}, "<unknown field>", "extra_forbidden"),
    ],
)
def test_invalid_values(client, values, location, kind):
    payload = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "x", **values}
    result = client.send("POST", "/models", payload)
    assert (result.status, result.code) == (422, "VALIDATION_ERROR")
    fields = result.json()["error"]["details"]["fields"]
    assert location in [field["loc"][-1] for field in fields]
    assert kind is None or kind in [field["type"] for field in fields]
    assert client.count() == 0


@pytest.mark.tc("TC-API-005", "TC-API-006", "TC-API-007", "TC-CRUD-003", "TC-CRUD-015")
@pytest.mark.parametrize(
    "changes",
    [
        {"model_name": None}, {"car_brand_id": None}, {"is_customized": None}, {"tag_ids": None}, {"collection": None},
        {"collection": {"owned_quantity": 5}}, {"collection": {"is_wishlist": True}}, {"owned_quantity": 5},
        {"expected_revision": 1}, {"expected_revision": "0"}, {"expected_revision": "01"}, {"id": "5"},
    ],
)  # fmt: skip
def test_edit_cannot_bypass_the_rules(client, changes):
    item = client.item()
    assert client.edit(item, **changes).code == "VALIDATION_ERROR"
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-API-011", "TC-CRUD-012", "TC-CRUD-013", "TC-DB-012")
def test_delete_needs_confirmation_and_the_current_revision(client, sql):
    tag = client.tag()
    item, other = client.item(tag_ids=[tag]), client.item(tag_ids=[tag])
    path = f"/models/{item['id']}"
    for query in ({}, {"expected_revision": "1"}, {"confirm": "true"}, {"expected_revision": "1", "confirm": "1"}):
        assert client.send("DELETE", path, **query).code == "VALIDATION_ERROR"
    current = client.edit(item, color="Red").json()
    stale = remove(client, item)
    assert (stale.status, stale.code) == (409, "STALE_DATA_VERSION")
    assert stale.json()["error"]["details"] == {"current_revision": "2"}
    assert client.get(path) == current
    done = remove(client, current)
    assert (done.status, done.body) == (204, b"")
    assert client.send("GET", path).status == 404
    assert remove(client, current).code == "MODEL_NOT_FOUND"
    assert client.get("/models")["items"] == [other]
    assert sql("SELECT COUNT(*) FROM collections") == sql("SELECT COUNT(*) FROM diecast_model_tags") == ((1,),)
    assert client.get(f"/tags/{tag}")["model_count"] == 1


@pytest.mark.tc("TC-API-003", "TC-API-004", "TC-DB-022")
def test_large_ids_and_revisions_survive(client, sql):
    item = client.item()
    top = 2**64 - 2
    sql("UPDATE diecast_models SET revision = %s", top)
    current = client.get(f"/models/{item['id']}")
    assert current["revision"] == str(top)
    assert client.edit(current, color="Red").json()["revision"] == str(top + 1)


@pytest.mark.tc("TC-SUP-M204-001")
def test_list_pages(client):
    brand, maker = client.brand(), client.maker()
    ids = [client.item(car_brand_id=brand, model_manufacturer_id=maker)["id"] for _ in range(27)]
    pages = [client.get("/models", page=page, page_size=25) for page in (1, 2, 3)]
    assert [item["id"] for page in pages for item in page["items"]] == ids[::-1]
    assert [len(page["items"]) for page in pages] == [25, 2, 0]
    assert pages[1]["pagination"] == {"page": 2, "page_size": 25, "total_items": 27, "total_pages": 2}
    for query in ({"page": 0}, {"page": "x"}, {"page_size": 26}, {"page_size": 1000}):
        assert client.send("GET", "/models", **query).code == "VALIDATION_ERROR"


# --- duplicates


@pytest.mark.tc("TC-API-009", "TC-ID-023", "TC-ID-006", "TC-ID-010")
def test_exact_duplicates_are_blocked_even_when_confirmed(client):
    same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker()}
    item = client.item(**same, model_name="Supra", race_number="07", collection={"owned_quantity": 1})
    again = {**same, "model_name": " ＳＵＰＲＡ", "race_number": "#07", "color": "  "}
    for confirmed in ([], [item["id"]]):
        result = client.send("POST", "/models", {**again, "confirmed_duplicate_ids": confirmed})
        assert (result.status, result.code) == (409, "DUPLICATE_MODEL")
        assert result.json()["error"]["details"]["match_ids"] == [item["id"]]
    assert client.send("POST", "/models/duplicate-check", again).json()["result"] == "exact"
    other = client.item(**same, model_name="Celica")
    assert client.edit(other, model_name="Supra", race_number="07").code == "DUPLICATE_MODEL"
    assert client.get(f"/models/{other['id']}") == other
    assert client.count() == 2


@pytest.mark.tc("TC-API-010", "TC-ID-023")
def test_potential_duplicates_need_confirmation_of_every_match(client):
    same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "GT-R"}
    red = client.item(**same, color="Red")
    candidate = {**same, "model_name": "gtr", "color": None}
    check = client.send("POST", "/models/duplicate-check", candidate).json()
    assert check == {
        "result": "potential",
        "match_ids": [red["id"]],
        "matches": [
            {"id": red["id"], "revision": "1", "model_name": "GT-R", "reasons": ["COMPATIBLE_DETAILS"],
             "differing_fields": ["model_name", "color"]}
        ],
    }  # fmt: skip
    refused = client.send("POST", "/models", candidate)
    assert (refused.status, refused.code, refused.json()["error"]["details"]) == (409, "POTENTIAL_DUPLICATE", check)
    blue = client.item(**same, color="Blue")  # a known different colour is simply another item
    # The user confirmed one match, but there are two by now.
    refused = client.send("POST", "/models", {**candidate, "confirmed_duplicate_ids": [red["id"]]})
    assert refused.json()["error"]["details"]["match_ids"] == [red["id"], blue["id"]]
    created = client.item(**candidate, confirmed_duplicate_ids=[red["id"], blue["id"], "999"])
    assert client.count() == 3
    # Editing something else never asks again; changing the identity does.
    assert client.edit(created, collection={"notes": "x"}).status == 200
    created = client.get(f"/models/{created['id']}")
    assert client.edit(created, edition="First").code == "POTENTIAL_DUPLICATE"
    assert client.edit(created, edition="First", confirmed_duplicate_ids=[red["id"], blue["id"]]).status == 200


@pytest.mark.tc("TC-ID-023")
def test_new_items_and_the_excluded_item(client):
    item = client.item(product_code="A-1")
    base = {"car_brand_id": item["car_brand"]["id"], "model_manufacturer_id": item["model_manufacturer"]["id"]}
    check = {**base, "model_name": "Another", "product_code": "a1"}
    path = "/models/duplicate-check"
    assert client.send("POST", path, check).json()["matches"][0]["reasons"] == ["SAME_PRODUCT_CODE"]
    assert client.send("POST", path, {**check, "exclude_model_id": item["id"]}).json()["result"] == "new"
    assert client.send("POST", path, {**check, "model_manufacturer_id": client.maker()}).json()["result"] == "new"
    assert client.send("POST", path, {**check, "is_customized": True}).json()["result"] == "new"
    assert client.send("POST", path, {**check, "car_brand_id": 4000000000}).code == "REFERENCE_NOT_FOUND"
    assert client.count() == 1


def test_only_the_first_twenty_matches_are_described(client):
    same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "product_code": "X1"}
    ids = []
    for number in range(22):
        ids.append(client.item(**same, model_name=f"M{number}", color="Red", confirmed_duplicate_ids=ids)["id"])
    details = client.send("POST", "/models", {**same, "model_name": "New"}).json()["error"]["details"]
    assert details["match_ids"] == ids
    assert [match["id"] for match in details["matches"]] == ids[:20]


@pytest.mark.tc("TC-ID-024")
def test_a_key_collision_fails_instead_of_mixing_items(client, sql, logs):
    item = client.item(model_name="One")
    payload = {"car_brand_id": item["car_brand"]["id"], "model_manufacturer_id": item["model_manufacturer"]["id"]}
    sql("UPDATE diecast_models SET model_name = 'Not one'")  # now the key belongs to other fields
    result = client.send("POST", "/models", {**payload, "model_name": "One"})
    assert (result.status, result.code) == (500, "INTERNAL_ERROR")
    assert any("unhandled_exception" in line for line in logs)
    assert client.count() == 1


@pytest.mark.tc("TC-CON-014")
def test_an_item_that_appears_after_the_check_blocks_the_write(client):
    payload = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "Late"}
    assert client.send("POST", "/models/duplicate-check", payload).json()["result"] == "new"
    client.item(**payload)
    assert client.send("POST", "/models", payload).code == "DUPLICATE_MODEL"
    assert client.count() == 1


@pytest.mark.tc("TC-API-005")
@pytest.mark.parametrize("bad", ["0", "01", "-1", "1.0", "1e3", "abc", "18446744073709551616", "%EF%BC%91"])
def test_invalid_ids(client, bad):
    query = {"expected_revision": "1", "confirm": "true"}
    assert client.send("GET", f"/models/{bad}").code == "VALIDATION_ERROR"
    assert client.send("DELETE", f"/models/{bad}", **query).code == "VALIDATION_ERROR"


# --- failures in the middle


@pytest.mark.tc("TC-CON-008", "TC-CON-012")
@pytest.mark.parametrize("step", ["add_state", "link_tags", "details"])
def test_failed_create_leaves_nothing(client, sql, monkeypatch, step):
    tag, brand, maker = client.tag(), client.brand(), client.maker()

    def fail(*_):
        raise ZeroDivisionError

    monkeypatch.setattr(repository, step, fail)
    payload = {"car_brand_id": brand, "model_manufacturer_id": maker, "model_name": "x", "tag_ids": [tag]}
    assert client.send("POST", "/models", payload).code == "INTERNAL_ERROR"
    for table in ("diecast_models", "collections", "diecast_model_tags"):
        assert sql(f"SELECT COUNT(*) FROM {table}") == ((0,),)


@pytest.mark.tc("TC-CON-012")
def test_failed_edit_and_tag_deletion_leave_everything(client, monkeypatch):
    tag = client.tag()
    item = client.item(tag_ids=[tag])
    entry = client.get(f"/tags/{tag}")

    def fail(*_):
        raise ZeroDivisionError

    monkeypatch.setattr(repository, "link_tags", fail)  # runs after the old links were removed
    assert client.edit(item, color="Red", tag_ids=[]).code == "INTERNAL_ERROR"
    monkeypatch.undo()
    monkeypatch.setattr("app.repositories.catalog.remove", fail)  # runs after the revisions were raised
    query = {"expected_updated_at": entry["updated_at"], "expected_model_count": 1, "confirm": "true"}
    assert client.send("DELETE", f"/tags/{tag}", **query).code == "INTERNAL_ERROR"
    assert client.get(f"/models/{item['id']}") == item
