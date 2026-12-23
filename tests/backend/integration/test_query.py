"""M2.07: search, filters, sorting, paging and the overview on the real database."""

import unicodedata

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import event

from app.core.search import SearchQuery
from app.repositories import search
from support.client import Client


def names(client, **query):
    return [item["model_name"] for item in client.get("/models", **query)["items"]]


@pytest.mark.tc("TC-QRY-001", "TC-QRY-002", "TC-QRY-015")
def test_substring_search_over_name_and_product_code(client):
    client.item(model_name="Skyline GT-R", product_code="00-0123")
    client.item(model_name="架空車 レーシング", product_code="KS-9")
    client.item(model_name="Ａlpha")  # stored as typed, with a full-width first letter
    assert names(client, q="0-012") == ["Skyline GT-R"]
    assert names(client, q="skyline gt") == ["Skyline GT-R"]
    assert names(client, q="レーシ") == ["架空車 レーシング"]
    assert names(client, q="架空") == ["架空車 レーシング"]
    assert names(client, q="ks-9") == ["架空車 レーシング"]
    assert names(client, q="alpha") == ["Ａlpha"]
    nothing = client.get("/models", q="not there")
    assert (nothing["items"], nothing["pagination"]["total_items"], nothing["pagination"]["total_pages"]) == ([], 0, 0)
    assert len(names(client, q="   ")) == 3
    # Stored text has single spaces, and the search text is collapsed the same way.
    assert names(client, q="  Skyline \t  GT-R ") == ["Skyline GT-R"]


@pytest.mark.tc("TC-QRY-003", "TC-SEC-015")
def test_wildcards_and_quotes_are_plain_characters(client):
    special = ["100% model", "under_score", "back\\slash", "o'clock \" ; DROP TABLE diecast_models; --"]
    for name in [*special, "1000 model", "underXscore", "backslash"]:
        client.item(model_name=name)
    assert names(client, q="0%") == ["100% model"]
    assert names(client, q="r_s") == ["under_score"]
    assert names(client, q="k\\s") == ["back\\slash"]
    assert names(client, q="\\") == ["back\\slash"]
    assert names(client, q="%") == ["100% model"]
    assert names(client, q="'; DROP") == []
    assert names(client, q='" ; DROP TABLE') == ["o'clock \" ; DROP TABLE diecast_models; --"]
    assert client.count() == 7


@pytest.fixture(scope="module")
def catalogue(_real_app):
    """A fixed set of synthetic items that differ in every filter dimension."""
    from support import mysql

    with mysql.raw_connect(mysql.app_settings()) as connection:
        for table in ("diecast_models", "car_brands", "model_manufacturers", "tags"):
            mysql.query(connection, f"DELETE FROM {table}")
    client = Client(_real_app[1])
    countries = [country["id"] for country in client.get("/countries")["items"][:3]]
    brands = [client.brand(name=f"Brand {n}", origin_country_id=origin) for n, origin in enumerate([*countries, None])]
    makers = [client.maker(name=f"Maker {n}") for n in range(3)]
    tags = [client.tag(name=f"Label {n}") for n in range(3)]
    items = []
    for n in range(36):
        items.append(
            client.item(
                model_name=f"Car {n:02}",
                car_brand_id=brands[n % 4],
                model_manufacturer_id=makers[n % 3],
                market_country_id=[*countries, None][(n // 2) % 4],
                vehicle_category=["road", "race", None][n % 3],
                tuner=["HKS", "ｈｋｓ", "RWB", None, None][n % 5],
                scale_denominator=[64, 43, 18, None][(n // 3) % 4],
                vehicle_year=None if n % 5 == 0 else 1990 + n % 7,
                tag_ids=[tag for bit, tag in enumerate(tags) if n >> bit & 1],
                collection={
                    "owned_quantity": n % 3,
                    "preorder_quantity": 1 if n % 4 == 0 else 0,
                    "is_wishlist": n % 5 == 1,
                },
            )
        )
    yield {"client": client, "items": items, "countries": countries, "brands": brands, "makers": makers, "tags": tags}
    _real_app[0].state.database.dispose()


def loose(name):
    """Enough for the Latin names used here; test_core_query.py covers the whole rule."""
    return name and unicodedata.normalize("NFKC", name).casefold()


def matches(item, query) -> bool:
    """The filter rules, written a second time and without SQL."""
    state = item["collection"]
    status = {
        "owned": state["owned_quantity"] > 0,
        "preorder": state["preorder_quantity"] > 0,
        "wishlist": state["is_wishlist"],
    }
    wanted = query.get("status", [])
    if wanted and "all" not in wanted and not any(status[name] for name in wanted):
        return False
    origin = item["car_brand"]["origin_country"]
    market = item["market_country"]
    for name, value in (
        ("country_id", origin and origin["id"]),
        ("market_country_id", market and market["id"]),
        ("car_brand_id", item["car_brand"]["id"]),
        ("model_manufacturer_id", item["model_manufacturer"]["id"]),
        ("vehicle_category", item["vehicle_category"]),
    ):
        if query.get(name) and value not in query[name]:
            return False
    scales, unknown = query.get("scale_denominator", []), query.get("scale_unknown", False)
    if (scales or unknown) and not (
        item["scale_denominator"] in scales or (unknown and item["scale_denominator"] is None)
    ):
        return False
    if (tuners := query.get("tuner")) and loose(item["tuner"]) not in map(loose, tuners):
        return False
    if tags := query.get("tag_id"):
        linked = {tag["id"] for tag in item["tags"]}
        if not (set(tags) <= linked if query.get("tag_mode") == "all" else set(tags) & linked):
            return False
    return True


def fetch(client, **query):
    """All matching IDs, page by page, and the total the server announced."""
    pairs = [
        (name, value) for name, values in query.items() for value in (values if isinstance(values, list) else [values])
    ]
    found, page = [], 1
    while True:
        result = client.get_pairs("/models", [*pairs, ("page", page), ("page_size", 25)])
        found += [item["id"] for item in result["items"]]
        if page >= result["pagination"]["total_pages"]:
            return found, result["pagination"]["total_items"]
        page += 1


def subsets(values, size=2):
    return st.lists(st.sampled_from(values), unique=True, max_size=size)


@pytest.mark.tc(
    "TC-QRY-004", "TC-QRY-005", "TC-QRY-006", "TC-QRY-007", "TC-QRY-008", "TC-QRY-010", "TC-QRY-014", "TC-CAT-009"
)
@settings(
    derandomize=True, database=None, max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
@given(data=st.data())
def test_any_combination_of_filters_matches_a_second_implementation(catalogue, data):
    client, items = catalogue["client"], catalogue["items"]
    query = {
        "status": data.draw(subsets(["all", "owned", "preorder", "wishlist"])),
        "country_id": data.draw(subsets(catalogue["countries"])),
        "market_country_id": data.draw(subsets(catalogue["countries"])),
        "car_brand_id": data.draw(subsets(catalogue["brands"])),
        "model_manufacturer_id": data.draw(subsets(catalogue["makers"])),
        "scale_denominator": data.draw(subsets([64, 43, 18])),
        "scale_unknown": data.draw(st.booleans()),
        "vehicle_category": data.draw(subsets(["road", "race"])),
        "tuner": data.draw(subsets(["hks", "RWB", "unused"])),
        "tag_id": data.draw(subsets(catalogue["tags"])),
        "tag_mode": data.draw(st.sampled_from(["any", "all"])),
    }
    sent = {name: value for name, value in query.items() if value not in ([], False)}
    found, total = fetch(client, **{name: str(v).lower() if v is True else v for name, v in sent.items()})
    expected = {item["id"] for item in items if matches(item, query)}
    assert len(found) == len(set(found)) == total
    assert set(found) == expected


def sort_value(item, sort):
    return {
        "created_at": item["created_at"],
        "model_name": item["model_name"],
        "brand": item["car_brand"]["name"],
        "manufacturer": item["model_manufacturer"]["name"],
        "vehicle_year": item["vehicle_year"],
        "scale_denominator": item["scale_denominator"],
        "owned_quantity": item["collection"]["owned_quantity"],
        "preorder_quantity": item["collection"]["preorder_quantity"],
    }[sort]


@pytest.mark.tc("TC-QRY-009", "TC-QRY-010", "TC-QRY-011")
@pytest.mark.parametrize(
    "sort",
    ["created_at", "model_name", "brand", "manufacturer", "vehicle_year", "scale_denominator", "owned_quantity"],
)
@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_sorting_is_complete_and_puts_unknown_values_last(catalogue, sort, direction):
    client, items = catalogue["client"], catalogue["items"]
    found, total = fetch(client, sort=sort, direction=direction)
    assert total == len(items) == len(set(found))  # every item once, zero rows included
    backwards = direction == "desc"
    known = [item for item in items if sort_value(item, sort) is not None]
    unknown = [item for item in items if sort_value(item, sort) is None]
    ordered = [
        item["id"]
        for group in (known, unknown)
        for item in sorted(
            group,
            key=lambda item: (sort_value(item, sort) if group is known else 0, int(item["id"])),
            reverse=backwards,
        )
    ]
    assert found == ordered


@pytest.mark.tc("TC-QRY-011", "TC-QRY-012", "TC-QRY-013", "TC-API-008")
def test_invalid_queries_are_refused_without_echoing_them(client):
    for query in (
        {"sort": "identity_key"},
        {"sort": "id; DROP TABLE x"},
        {"direction": "up"},
        {"page": 0},
        {"page": "x"},
        {"page_size": 26},
        {"page_size": 101},
        {"status": "sold"},
        {"tag_mode": "none"},
        {"scale_denominator": 0},
        {"car_brand_id": "x"},
        {"vehicle_category": "boat"},
        {"q": "x" * 151},
        {"q": "a\x00b"},
        {"CANARY_unknown": 1},
    ):
        result = client.send("GET", "/models", **query)
        assert (result.status, result.code) == (422, "VALIDATION_ERROR"), query
        assert b"CANARY" not in result.body and b"DROP" not in result.body
    listed = client.get("/models")
    assert (listed["pagination"]["page"], listed["pagination"]["page_size"]) == (1, 50)
    assert client.get("/models", page=9)["items"] == []


@pytest.mark.tc("TC-QRY-016")
def test_overview_counts_items_and_units(client):
    empty = {
        "item_count": 0,
        "owned_quantity_total": 0,
        "preorder_quantity_total": 0,
        "owned_item_count": 0,
        "preorder_item_count": 0,
        "wishlist_item_count": 0,
    }
    assert client.get("/overview") == empty
    client.item(collection={"owned_quantity": 4294967295, "is_wishlist": True})
    client.item(collection={"owned_quantity": 4294967295, "preorder_quantity": 2})
    client.item(collection={"preorder_quantity": 3, "is_wishlist": True})
    client.item()
    assert client.get("/overview") == {
        "item_count": 4,
        "owned_quantity_total": 8589934590,
        "preorder_quantity_total": 5,
        "owned_item_count": 2,
        "preorder_item_count": 2,
        "wishlist_item_count": 2,
    }


@pytest.mark.tc("TC-SUP-M209-002")
def test_the_order_of_the_joins_does_not_depend_on_table_statistics(client, engine):
    """Lost statistics made MySQL pair every item with every brand. scripts/benchmark.py measures the effect."""
    client.item()
    sent = []
    event.listen(engine, "before_cursor_execute", lambda *args: sent.append(args[2]))
    with engine.connect() as connection:
        assert search.find(connection, SearchQuery(), 0, 50)[1] == 1
    assert len(sent) == 2 and all(statement.startswith("SELECT STRAIGHT_JOIN ") for statement in sent), sent
