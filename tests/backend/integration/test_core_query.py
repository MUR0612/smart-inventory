"""Phase 3, CA-01: owned units by group (AMD-07) and the tuning brand filter (AMD-08) on the real database."""

import csv
import io
import json
import random
import threading
from collections import Counter
from urllib.parse import urlencode

import openpyxl
import pytest
from sqlalchemy import event

from app.repositories import search
from support.exchange import Import

COUNTS = {
    "item_count",
    "owned_quantity_total",
    "preorder_quantity_total",
    "owned_item_count",
    "preorder_item_count",
    "wishlist_item_count",
}
GROUPS = {"car_brands", "manufacturers", "scales", "origin_countries"}


def full(client):
    """The overview with its distributions, after checking what must hold for any data."""
    found = client.get("/overview", include_distributions="true")
    groups = found["owned_distribution"]
    assert set(found) == COUNTS | {"owned_distribution"} and set(groups) == GROUPS
    for rows in groups.values():
        assert sum(row["owned_quantity"] for row in rows) == found["owned_quantity_total"]
        assert all(row["owned_quantity"] > 0 for row in rows)
    return found


def names(client, **query):
    return [item["model_name"] for item in client.get("/models", **query)["items"]]


def pages(client, pairs, size=25):
    """Every item of the list, page by page."""
    items, page = [], 1
    while True:
        found = client.get_pairs("/models", [*pairs, ("page", page), ("page_size", size)])
        items += found["items"]
        if page >= found["pagination"]["total_pages"]:
            assert len(items) == found["pagination"]["total_items"]
            assert page == -(-len(items) // size)
            return items
        page += 1


# --- distributions


@pytest.mark.tc("AC-02-1", "AC-02-2", "AC-02-4", "AC-02-5", "AC-02-11", "AC-02-12")
def test_owned_units_are_counted_once_in_each_distribution(client):
    japan, italy = (
        next(country for country in client.get("/countries")["items"] if country["code"] == code)
        for code in ("JP", "IT")
    )
    honda = client.brand(name="Honda", origin_country_id=japan["id"])
    ferrari = client.brand(name="Ferrari", origin_country_id=italy["id"])
    unknown = client.brand(name="No origin")
    one, two = client.maker(name="One"), client.maker(name="Two")
    tags = [client.tag() for _ in range(3)]

    def item(brand, maker, scale, tag_ids=(), market=None, **collection):
        client.item(
            car_brand_id=brand,
            model_manufacturer_id=maker,
            scale_denominator=scale,
            tag_ids=list(tag_ids),
            market_country_id=market,
            collection=collection,
        )

    # Two different items with the same quantity, one with several tags, preordered and wished for as well.
    item(honda, one, 64, tags, italy["id"], owned_quantity=3, preorder_quantity=5, is_wishlist=True)
    item(honda, two, 64, owned_quantity=3)
    item(ferrari, two, None, owned_quantity=2)
    item(unknown, one, 18, owned_quantity=2)
    # These own nothing and must not appear at all.
    item(client.brand(name="Only ordered"), client.maker(), 43, preorder_quantity=9)
    item(client.brand(name="Only wished"), client.maker(), 43, is_wishlist=True)
    item(client.brand(name="Zero"), client.maker(), 43)

    found = full(client)
    assert found["owned_quantity_total"] == 10
    assert found["owned_distribution"] == {
        "car_brands": [
            {"id": honda, "name": "Honda", "owned_quantity": 6},
            {"id": ferrari, "name": "Ferrari", "owned_quantity": 2},
            {"id": unknown, "name": "No origin", "owned_quantity": 2},
        ],
        "manufacturers": [
            {"id": one, "name": "One", "owned_quantity": 5},
            {"id": two, "name": "Two", "owned_quantity": 5},
        ],
        "scales": [
            {"scale_denominator": 64, "owned_quantity": 6},
            {"scale_denominator": 18, "owned_quantity": 2},
            {"scale_denominator": None, "owned_quantity": 2},
        ],
        "origin_countries": [
            {"country": japan, "owned_quantity": 6},
            {"country": italy, "owned_quantity": 2},
            {"country": None, "owned_quantity": 2},
        ],
    }


@pytest.mark.tc("AC-02-1")
def test_distributions_of_many_items_match_a_second_calculation(client):
    chance = random.Random(20261223)
    countries = client.get("/countries")["items"][:3]
    brands = [client.brand(origin_country_id=c["id"] if c else None) for c in (*countries, None, countries[0])]
    makers = [client.maker() for _ in range(4)]
    expected = {name: Counter() for name in GROUPS}
    for _ in range(80):
        units = chance.choice([0, 0, 1, 2, 4294967295])
        item = client.item(
            car_brand_id=chance.choice(brands),
            model_manufacturer_id=chance.choice(makers),
            scale_denominator=chance.choice([64, 43, None]),
            collection={"owned_quantity": units, "preorder_quantity": chance.choice([0, 7])},
        )
        if units:
            expected["car_brands"][item["car_brand"]["id"]] += units
            expected["manufacturers"][item["model_manufacturer"]["id"]] += units
            expected["scales"][item["scale_denominator"]] += units
            expected["origin_countries"][(item["car_brand"]["origin_country"] or {}).get("id")] += units
    groups = full(client)["owned_distribution"]
    keys = {
        "car_brands": lambda row: row["id"],
        "manufacturers": lambda row: row["id"],
        "scales": lambda row: row["scale_denominator"],
        "origin_countries": lambda row: (row["country"] or {}).get("id"),
    }
    for name, key in keys.items():
        found = [(key(row), row["owned_quantity"]) for row in groups[name]]
        assert dict(found) == expected[name] and len(found) == len(expected[name])
        # Largest first, equal ones by key, the unknown group last.
        assert found == sorted(found, key=lambda pair: (pair[0] is None, -pair[1], pair[0]))


@pytest.mark.tc("AC-02-6")
def test_an_empty_collection_has_four_empty_distributions(client):
    nothing = {**dict.fromkeys(COUNTS, 0), "owned_distribution": {name: [] for name in GROUPS}}
    assert full(client) == nothing
    client.item(collection={"preorder_quantity": 1})
    assert full(client)["owned_distribution"] == nothing["owned_distribution"]


@pytest.mark.tc("AC-02-3")
def test_arrivals_change_the_distributions_and_cancellations_do_not(client):
    japan = next(country for country in client.get("/countries")["items"] if country["code"] == "JP")
    item = client.item(
        car_brand_id=client.brand(origin_country_id=japan["id"]),
        scale_denominator=64,
        collection={"owned_quantity": 1, "preorder_quantity": 5},
    )
    client.item(scale_denominator=43, collection={"owned_quantity": 1})
    before = full(client)["owned_distribution"]
    body = {"expected_revision": item["revision"], "quantity": 2}
    cancelled = client.send("POST", f"/models/{item['id']}/cancel-preorder", body)
    assert cancelled.status == 200 and full(client)["owned_distribution"] == before
    body["expected_revision"] = cancelled.json()["revision"]
    assert client.send("POST", f"/models/{item['id']}/receive", body).status == 200
    after = full(client)["owned_distribution"]
    assert after["scales"] == [
        {"scale_denominator": 64, "owned_quantity": 3},
        {"scale_denominator": 43, "owned_quantity": 1},
    ]
    assert after["origin_countries"] == [
        {"country": japan, "owned_quantity": 3},
        {"country": None, "owned_quantity": 1},
    ]
    for name, mine in (("car_brands", item["car_brand"]["id"]), ("manufacturers", item["model_manufacturer"]["id"])):
        assert {row["id"]: row["owned_quantity"] for row in after[name]} == {
            row["id"]: row["owned_quantity"] + 2 * (row["id"] == mine) for row in before[name]
        }


@pytest.mark.tc("AC-02-10")
def test_without_the_parameter_the_overview_is_as_before(client, state):
    client.item(collection={"owned_quantity": 2})
    sent = []
    engine = state.database._engine
    event.listen(engine, "before_cursor_execute", lambda *args: sent.append(args[2]))
    for query in ({}, {"include_distributions": "false"}):
        sent.clear()
        assert set(client.get("/overview", **query)) == COUNTS
        assert not [statement for statement in sent if "GROUP BY" in statement]
    sent.clear()
    full(client)
    assert [statement for statement in sent if "GROUP BY" in statement]
    assert client.send("GET", "/overview", include_distributions="maybe").status == 422


@pytest.mark.tc("AC-02-13")
def test_totals_and_distributions_come_from_one_moment(client, monkeypatch):
    """Another client changes the quantities after the totals were read and before the distribution is."""
    item = client.item(collection={"owned_quantity": 1})
    totals, answers = search.totals, []

    def interrupted(connection):
        found = totals(connection)
        body = {"expected_revision": item["revision"], "owned_quantity": 50}
        # Its own thread: units of work cannot be nested in one.
        writer = threading.Thread(
            target=lambda: answers.append(client.send("PATCH", f"/models/{item['id']}/quantities", body).status)
        )
        writer.start()
        writer.join(20)
        return found

    monkeypatch.setattr(search, "totals", interrupted)
    assert full(client)["owned_quantity_total"] == 1 and answers == [200]
    monkeypatch.undo()
    assert full(client)["owned_quantity_total"] == 50


# --- tuning brands

SAME = [
    ("HKS", "hks", "ＨＫＳ", "ｈｋｓ"),
    ("ガレージ", "ｶﾞﾚｰｼﾞ", "がれーじ"),
    ("パワー", "ﾊﾟﾜｰ", "ぱわー"),
    ("Spoon 100", "SPOON １００"),
    ("Citroën Sport", "citroe\u0308n sport"),
]
# Every one is a brand of its own, next to the groups above too.
DIFFERENT = [
    "Citroen Sport",
    "カレージ",
    "バワー",
    "ハワー",
    "H.K.S",
    "LBWK",
    "Liberty Walk",
    "RE Amemiya",
    "REAmemiya",
]


@pytest.mark.tc("AC-03-2", "AC-03-3", "AC-03-9", "AC-03-12")
def test_names_group_and_filter_by_the_approved_rule(client):
    brand, maker = client.brand(), client.maker()
    groups = [*SAME, *((name,) for name in DIFFERENT)]
    stored = {}
    for number, spelling in enumerate(name for group in groups for name in group):
        # Different model names: some of these spellings are also equal for the identity key.
        item = client.item(car_brand_id=brand, model_manufacturer_id=maker, model_name=f"n{number}", tuner=spelling)
        stored[spelling] = item["tuner"]
    assert stored == {name: name for name in stored}  # typed text is stored as typed

    found = client.get("/tuners")
    assert found["total"] == len(found["items"]) == len(groups)
    assert {entry["name"]: entry["model_count"] for entry in found["items"]} == {
        min(group, key=lambda name: name.encode()): len(group) for group in groups
    }
    assert client.get("/tuners") == found
    for group in groups:
        for spelling in group:  # any spelling finds the whole group and nothing else
            assert sorted(item["tuner"] for item in client.get("/models", tuner=spelling)["items"]) == sorted(group)
            data = json.loads(client.download("/exports", format="json", scope="filtered", tuner=spelling))
            assert sorted(item["tuner"] for item in data["items"]) == sorted(group)
    for entry in found["items"]:
        listed = client.get("/models", tuner=entry["name"])
        assert listed["pagination"]["total_items"] == entry["model_count"]


@pytest.mark.tc("AC-03-9")
def test_unicode_edges_that_the_rule_does_not_name(sql):
    """Recorded in API_SPEC, not approved wishes: a new MySQL version that changes one should be noticed."""
    equal = [("ぁ", "あ"), ("ッ", "ツ"), ("™", "TM"), ("①", "1"), ("㈱", "(株)"), ("Ⅳ", "IV"), ("HKS", "HKS\u200b")]
    different = [("ß", "ss"), ("Ø", "O"), ("ł", "l"), ("æ", "ae"), ("カー", "カア"), ("国", "國"), ("A B", "AB")]
    for expected, pairs in ((1, equal), (0, different)):
        for pair in pairs:
            ((found,),) = sql("SELECT %s COLLATE utf8mb4_0900_as_ci = %s", *pair)
            assert found == expected, pair


@pytest.mark.tc("AC-03-12")
def test_the_order_of_the_names_does_not_depend_on_the_order_of_entry(client, sql):
    brand, maker = client.brand(), client.maker()
    spellings = ["Zeta", "alpha", "Beta", "ALPHA", "ベータ", "アルファ", "1st", "beta"]
    orders = []
    for order in (spellings, spellings[::-1]):
        sql("DELETE FROM diecast_models")
        for number, name in enumerate(order):
            client.item(car_brand_id=brand, model_manufacturer_id=maker, model_name=f"{number}", tuner=name)
        orders.append([entry["name"] for entry in client.get("/tuners")["items"]])
    assert orders[0] == orders[1] == ["1st", "ALPHA", "Beta", "Zeta", "アルファ", "ベータ"]


@pytest.mark.tc("AC-03-17")
def test_candidates_come_from_every_item_that_names_a_brand(client, sql):
    assert client.get("/tuners") == {"items": [], "total": 0}
    client.item(tuner="Zero units")
    client.item(tuner="Zero units", collection={"owned_quantity": 5})
    client.item(tuner=None)
    client.item(tuner="   ")
    odd = client.item()
    sql("UPDATE diecast_models SET tuner = '  ' WHERE id = %s", odd["id"])  # not possible through the API
    expected = {"items": [{"name": "Zero units", "model_count": 2}], "total": 1}
    assert client.get("/tuners") == expected
    assert client.get("/tuners", page=9, status="owned") == expected


@pytest.mark.tc("AC-03-1", "AC-03-6", "AC-03-10", "AC-03-14")
def test_the_filter_combines_with_the_others(client):
    a, b, maker = client.brand(), client.brand(), client.maker()
    for name, brand, tuner, customized in (
        ("a hks", a, "HKS", False),
        ("b hks", b, "hks", True),
        ("a rwb", a, "RWB", False),
        ("a none", a, None, True),
    ):
        client.item(
            model_name=name, car_brand_id=brand, model_manufacturer_id=maker, tuner=tuner, is_customized=customized
        )

    def found(*pairs):
        return sorted(item["model_name"] for item in client.get_pairs("/models", list(pairs))["items"])

    assert found(("tuner", "HKS")) == ["a hks", "b hks"]
    assert found(("tuner", "HKS"), ("car_brand_id", a)) == ["a hks"]
    assert found(("tuner", "HKS"), ("tuner", "rwb"), ("car_brand_id", a)) == ["a hks", "a rwb"]
    assert found(("tuner", "HKS"), ("tuner", "hks"), ("tuner", "HKS")) == ["a hks", "b hks"]
    assert found(("tuner", "HKS"), ("q", "b ")) == ["b hks"]
    assert found(("tuner", "HKS"), ("status", "owned")) == []
    assert found(("tuner", "not in use")) == []
    empty = json.loads(client.download("/exports", format="json", scope="filtered", tuner="not in use"))
    assert empty["items"] == []


@pytest.mark.tc("AC-03-8", "AC-03-11", "AC-03-13")
def test_limits_and_invalid_values(client):
    client.item(tuner="x" * 100)
    assert len(names(client, tuner=f"  {'X' * 100} ")) == 1  # cleaned like stored text, then compared
    many = [("tuner", f"name {number}") for number in range(100)]
    assert client.get_pairs("/models", many)["items"] == []
    refused = [
        [("tuner", "")],
        [("tuner", " \u3000 ")],
        [("tuner", "\u200b")],
        [("tuner", "HKS"), ("tuner", " ")],
        [("tuner", "a\x00b")],
        [("tuner", "x" * 101)],
        [*many, ("tuner", "one more")],
    ]
    for pairs in refused:
        for path, extra in (("/models", []), ("/exports", [("format", "csv"), ("scope", "filtered")])):
            result = client.send("GET", f"{path}?{urlencode([*pairs, *extra])}")
            assert (result.status, result.json()["error"]["code"]) == (422, "VALIDATION_ERROR"), pairs
    for wrong in (
        {"tuner": "HKS"},
        {"status": "owned"},
        {"scope": "filtered", "page": 1},
        {"scope": "all", "tuner": "a"},
    ):
        assert client.send("GET", "/exports", format="csv", **wrong).status == 422, wrong


@pytest.mark.tc("AC-03-7")
def test_special_characters_are_plain_text(client):
    special = ["R&D", "100%", "a_b", "C+ C", "改装 工房", "o'clock \\ \"; --"]
    for name in [*special, "RD", "1000", "aXb", "C C"]:
        client.item(model_name=name, tuner=name)
    for name in special:
        assert names(client, tuner=name) == [name]
        text = client.download("/exports", format="csv", scope="filtered", tuner=name).decode("utf-8-sig")
        assert [row["tuner"] for row in csv.DictReader(io.StringIO(text))] == [name]


@pytest.mark.tc("AC-03-4", "AC-03-5")
@pytest.mark.parametrize("order", [{}, {"sort": "owned_quantity", "direction": "asc"}])
def test_pages_and_every_export_hold_the_same_items_in_the_same_order(client, order):
    brand, maker = client.brand(), client.maker()
    for number in range(60):
        client.item(
            car_brand_id=brand,
            model_manufacturer_id=maker,
            model_name=f"Car {number:02}",
            tuner=["HKS", "hks", "RWB", None][number % 4],
            collection={"owned_quantity": number % 3, "is_wishlist": number % 2 == 0},
        )
    listed = pages(client, [("tuner", "HKS"), *order.items()])
    shown = [item["model_name"] for item in listed]
    assert len(shown) == len(set(shown)) == 30
    query = {"scope": "filtered", "tuner": "HKS", **order}
    text = client.download("/exports", format="csv", **query).decode("utf-8-sig")
    assert [row["model_name"] for row in csv.DictReader(io.StringIO(text))] == shown
    document = json.loads(client.download("/exports", format="json", **query))
    assert [item["model_name"] for item in document["items"]] == shown
    book = openpyxl.load_workbook(io.BytesIO(client.download("/exports", format="xlsx", **query)))
    header, *rows = book["Collection"].iter_rows(values_only=True)
    assert [row[header.index("model_name")] for row in rows] == shown


@pytest.mark.tc("AC-03-15")
def test_equality_for_the_filter_is_not_identity(client):
    """Hiragana and katakana are one brand for the filter, and still two different items."""
    same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "One"}
    client.item(**same, tuner="ガレージ")
    wide = client.send("POST", "/models", {**same, "tuner": "ｶﾞﾚｰｼﾞ"})
    assert wide.json()["error"]["code"] == "DUPLICATE_MODEL"  # width was already part of the identity rules
    kana = client.send("POST", "/models/duplicate-check", {**same, "tuner": "がれーじ"})
    assert kana.json()["result"] != "exact"


@pytest.mark.tc("AC-03-2", "AC-03-15")
def test_imported_names_can_be_filtered(client):
    data = b"car_brand,model_manufacturer,model_name,tuner\nB,M,one,  HKS   Racing \nB,M,two,hks racing\n"
    upload = Import(client, data)
    found = upload.creating(brands=[{"name": "B", "create": True, "origin_country_code": None}])
    assert upload.commit([row["row"] for row in found["rows"]]).status == 200
    assert client.get("/tuners")["items"] == [{"name": "HKS Racing", "model_count": 2}]
    assert sorted(names(client, tuner="HKS Racing")) == ["one", "two"]
