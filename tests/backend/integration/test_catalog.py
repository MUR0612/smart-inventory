import pytest

from app.repositories import catalog as catalog_repository

FAR = "2020-01-01T00:00:00.000000Z"
PATHS = ("/car-brands", "/manufacturers", "/tags")


def remove(client, path, entry, **query):
    query = {"expected_updated_at": entry["updated_at"], "confirm": "true", **query}
    if path == "/tags":
        query.setdefault("expected_model_count", entry["model_count"])
    return client.send("DELETE", f"{path}/{entry['id']}", **query)


@pytest.mark.tc("TC-CAT-001", "TC-SUP-M204-002")
def test_countries_are_read_only(client):
    listing = client.get("/countries")
    assert listing["total"] == len(listing["items"]) == 249
    japan = next(country for country in listing["items"] if country["code"] == "JP")
    assert client.get(f"/countries/{japan['id']}") == japan
    assert client.send("GET", "/countries/9999").code == "REFERENCE_NOT_FOUND"
    for method, path in (("POST", "/countries"), ("PATCH", "/countries/1"), ("DELETE", "/countries/1")):
        assert client.send(method, path, {}).status == 405


@pytest.mark.tc("TC-CAT-003", "TC-CAT-004", "TC-CAT-005", "TC-CAT-008")
@pytest.mark.parametrize("path", PATHS)
def test_life_of_an_entry(client, path):
    result = client.send("POST", path, {"name": "  Synthetic\u3000 Name "})
    entry = result.json()
    assert (result.status, result.header("location")) == (201, f"/api/v1{path}/{entry['id']}")
    assert (entry["name"], entry["model_count"]) == ("Synthetic Name", 0)
    assert client.get(f"{path}/{entry['id']}") == entry
    renamed = client.send(
        "PATCH", f"{path}/{entry['id']}", {"expected_updated_at": entry["updated_at"], "name": "Another"}
    ).json()
    assert (renamed["id"], renamed["name"], renamed["created_at"]) == (entry["id"], "Another", entry["created_at"])
    assert renamed["updated_at"] > entry["updated_at"]
    same = client.send(
        "PATCH", f"{path}/{entry['id']}", {"expected_updated_at": renamed["updated_at"], "name": "Another"}
    )
    assert same.json() == renamed
    stale = client.send("PATCH", f"{path}/{entry['id']}", {"expected_updated_at": entry["updated_at"], "name": "Third"})
    assert (stale.status, stale.code) == (409, "STALE_DATA_VERSION")
    assert stale.json()["error"]["details"] == {"current_updated_at": renamed["updated_at"]}
    assert remove(client, path, entry).code == "STALE_DATA_VERSION"
    assert client.get(path) == {"items": [renamed], "total": 1}
    assert remove(client, path, renamed).status == 204
    assert client.get(path) == {"items": [], "total": 0}
    assert client.send("GET", f"{path}/{entry['id']}").status == 404
    assert remove(client, path, renamed).code == "REFERENCE_NOT_FOUND"


@pytest.mark.tc("TC-CAT-006", "TC-CAT-005")
@pytest.mark.parametrize("path", PATHS)
def test_equal_names_are_refused(client, path):
    client.add(path, name="Straße")
    for name in ("STRASSE", " straße ", "ＳＴＲＡＳＳＥ"):
        result = client.send("POST", path, {"name": name})
        assert (result.status, result.code) == (409, "DUPLICATE_NAME")
        assert name not in result.body.decode()
    other = client.add(path, name="Strase")
    renamed = client.send(
        "PATCH", f"{path}/{other['id']}", {"expected_updated_at": other["updated_at"], "name": "strasse"}
    )
    assert renamed.code == "DUPLICATE_NAME"
    recased = client.send(
        "PATCH", f"{path}/{other['id']}", {"expected_updated_at": other["updated_at"], "name": "STRASE"}
    )
    assert recased.json()["name"] == "STRASE"


@pytest.mark.tc("TC-CAT-002", "TC-CRUD-009")
def test_brand_origin_is_optional_and_independent_of_the_market(client):
    countries = {country["code"]: country["id"] for country in client.get("/countries")["items"]}
    brand = client.add("/car-brands", name="Synthetic", origin_country_id=countries["JP"])
    item = client.item(car_brand_id=brand["id"], market_country_id=countries["US"])
    assert item["car_brand"]["origin_country"]["code"] == "JP"
    assert item["market_country"]["code"] == "US"
    client.edit(item, market_country_id=None)
    path = f"/car-brands/{brand['id']}"
    assert client.get(path)["origin_country_id"] == countries["JP"]
    missing = client.send("PATCH", path, {"expected_updated_at": brand["updated_at"], "origin_country_id": 9999})
    assert (missing.status, missing.json()["error"]["details"]) == (404, {"field": "origin_country_id"})
    cleared = client.send("PATCH", path, {"expected_updated_at": brand["updated_at"], "origin_country_id": None})
    assert (cleared.json()["origin_country_id"], cleared.json()["name"]) == (None, "Synthetic")


@pytest.mark.tc("TC-ID-015", "TC-CAT-003", "TC-CAT-004")
def test_renaming_does_not_touch_items(client, sql):
    item = client.item()
    before = sql("SELECT identity_key, revision FROM diecast_models")
    for path, label in (("/car-brands", "car_brand"), ("/manufacturers", "model_manufacturer")):
        entry = client.get(f"{path}/{item[label]['id']}")
        client.send(
            "PATCH", f"{path}/{entry['id']}", {"expected_updated_at": entry["updated_at"], "name": f"New {label}"}
        )
    assert sql("SELECT identity_key, revision FROM diecast_models") == before
    assert client.get(f"/models/{item['id']}")["car_brand"]["name"] == "New car_brand"


@pytest.mark.tc("TC-CAT-007", "TC-API-012")
def test_used_entries_cannot_be_deleted(client):
    item = client.item()
    for path, label in (("/car-brands", "car_brand"), ("/manufacturers", "model_manufacturer")):
        entry = client.get(f"{path}/{item[label]['id']}")
        result = remove(client, path, entry)
        assert (result.status, result.code) == (409, "REFERENCE_IN_USE")
        assert result.json()["error"]["details"] == {"model_count": 1}
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-CAT-010", "TC-DB-015", "TC-CRUD-016")
def test_deleting_a_tag_updates_the_affected_items(client):
    tag, kept = client.tag(name="Going"), client.tag(name="Kept")
    tagged = [client.item(tag_ids=[tag, kept]) for _ in range(2)]
    other = client.item(tag_ids=[kept])
    entry = client.get(f"/tags/{tag}")
    assert entry["model_count"] == 2
    outdated = remove(client, "/tags", entry, expected_model_count=1)
    assert (outdated.code, outdated.json()["error"]["details"]) == (
        "STALE_DATA_VERSION",
        {"current_updated_at": entry["updated_at"], "current_model_count": 2},
    )
    assert client.get(f"/models/{tagged[0]['id']}") == tagged[0]
    assert remove(client, "/tags", entry).status == 204
    for item in tagged:
        after = client.get(f"/models/{item['id']}")
        assert (after["revision"], [label["name"] for label in after["tags"]]) == ("2", ["Kept"])
        assert client.edit(item, color="Blue").code == "STALE_DATA_VERSION"
    assert client.get(f"/models/{other['id']}") == other


@pytest.mark.tc("TC-API-008")
@pytest.mark.parametrize("path", PATHS)
def test_invalid_requests(client, path):
    entry = client.add(path, name="Entry")
    for payload in (
        {},
        {"name": None},
        {"name": " "},
        {"name": 5},
        {"name": "x" * 101},
        {"name": "a\x00"},
        {"name": "ﷺ" * 12},
        {"name": "x", "id": 5},
        {"name": "x", "normalized_name": "y"},
        [],
    ):
        assert client.send("POST", path, payload).code == "VALIDATION_ERROR", payload
    url = f"{path}/{entry['id']}"
    for payload in (
        {"name": "x"},
        {"expected_updated_at": "2026-13-01T00:00:00.000000Z", "name": "x"},
        {"expected_updated_at": "today"},
        {"expected_updated_at": entry["updated_at"], "name": None},
    ):
        assert client.send("PATCH", url, payload).code == "VALIDATION_ERROR", payload
    for query in (
        {},
        {"confirm": "true"},
        {"expected_updated_at": entry["updated_at"]},
        {"expected_updated_at": entry["updated_at"], "expected_model_count": 0, "confirm": "false"},
    ):
        assert client.send("DELETE", url, **query).code == "VALIDATION_ERROR", query
    for bad in ("0", "abc", "1.0", "-1", "4294967296", "1%20"):
        assert client.send("GET", f"{path}/{bad}").code == "VALIDATION_ERROR", bad
    assert client.get(url) == entry


@pytest.mark.tc("TC-SEC-015")
def test_sql_in_names_is_only_text(client):
    names = ["'; DROP TABLE tags; --", '" OR 1=1 --', "%s %(name)s", "\\' OR ''='", ":name"]
    for name in names:
        assert client.add("/tags", name=name)["name"] == name
    assert client.get("/tags")["total"] == len(names)


@pytest.mark.tc("TC-CAT-007", "TC-SUP-M207-001")
@pytest.mark.parametrize("path", ["/car-brands", "/manufacturers"])
def test_the_foreign_key_protects_an_entry_that_the_count_did_not_see(client, monkeypatch, path):
    item = client.item()
    label = "car_brand" if path == "/car-brands" else "model_manufacturer"
    entry = client.get(f"{path}/{item[label]['id']}")
    monkeypatch.setattr(catalog_repository, "usage", lambda *_: 0)
    result = remove(client, path, entry)
    assert (result.status, result.code) == (409, "REFERENCE_IN_USE")
    monkeypatch.undo()
    assert client.get(f"{path}/{entry['id']}") == entry
