"""Query times and plans with 10,000 synthetic items. Not part of the normal run.

    python scripts/run_tests.py tests/backend/integration/perf_query.py

Times are taken in this process, under coverage tracing and without a network,
so they are not the benchmark of TEST_PLAN (no fixed host limits, no HTTP
server). The query plans are what the index decision rests on.
"""

import hashlib
import json
import os
import random
import statistics
import time
from pathlib import Path

from sqlalchemy.dialects import mysql as dialect

from app.core.search import SearchQuery
from app.repositories import search
from support import mysql

ITEMS = 10_000
QUERIES = {
    "list_default": ("/models", {}),
    "list_last_page": ("/models", {"page": 200}),
    "search_name": ("/models", {"q": "Model 77"}),
    "search_nothing": ("/models", {"q": "no such thing"}),
    "owned_race_64": ("/models", {"status": "owned", "vehicle_category": "race", "scale_denominator": 64}),
    "wishlist": ("/models", {"status": "wishlist"}),
    "by_tag": ("/models", {"tag_id": "TAG"}),
    "sort_brand": ("/models", {"sort": "brand", "direction": "asc"}),
    "overview": ("/overview", {}),
}


def seed(connection) -> int:
    chance = random.Random(20261222)
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO car_brands (name, normalized_name, origin_country_id) VALUES (%s, %s, %s)",
            [(f"Brand {n}", f"brand {n}", 1 + n % 30) for n in range(60)],
        )
        cursor.executemany(
            "INSERT INTO model_manufacturers (name, normalized_name) VALUES (%s, %s)",
            [(f"Maker {n}", f"maker {n}") for n in range(20)],
        )
        cursor.executemany(
            "INSERT INTO tags (name, normalized_name) VALUES (%s, %s)", [(f"Tag {n}", f"tag {n}") for n in range(20)]
        )
    ids = {
        table: [row[0] for row in mysql.query(connection, f"SELECT id FROM {table} ORDER BY id")]
        for table in ("car_brands", "model_manufacturers", "tags")
    }
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO diecast_models (car_brand_id, model_manufacturer_id, model_name, product_code, "
            "scale_denominator, vehicle_category, vehicle_year, identity_key) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            [
                (
                    chance.choice(ids["car_brands"]),
                    chance.choice(ids["model_manufacturers"]),
                    f"Model {n}",
                    f"PC-{n:05}",
                    chance.choice([64, 64, 64, 43, 18, None]),
                    chance.choice(["road", "race", "tuned", None]),
                    chance.randrange(1960, 2027),
                    hashlib.sha256(str(n).encode()).digest(),
                )
                for n in range(ITEMS)
            ],
        )
    models = [row[0] for row in mysql.query(connection, "SELECT id FROM diecast_models")]
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO collections (model_id, owned_quantity, preorder_quantity, is_wishlist) VALUES (%s,%s,%s,%s)",
            [(m, chance.choice([0, 1, 1, 2]), int(chance.random() < 0.1), chance.random() < 0.05) for m in models],
        )
        cursor.executemany(
            "INSERT INTO diecast_model_tags (model_id, tag_id) VALUES (%s, %s)",
            [(m, tag) for m in models for tag in chance.sample(ids["tags"], chance.choice([0, 1, 2]))],
        )
    for table in ("diecast_models", "collections", "diecast_model_tags", "car_brands"):
        mysql.query(connection, f"SELECT COUNT(*) FROM {table}")
    return ids["tags"][0]


def plan(connection, query: SearchQuery) -> list[str]:
    """EXPLAIN of the ID query exactly as the repository builds it."""
    captured = []

    class Recorder:
        def execute(self, statement):
            captured.append(statement)

            class Nothing:
                def scalar_one(self):
                    return 0

                def scalars(self):
                    return []

            return Nothing()

    search.find(Recorder(), query, 0, 50)
    sql = str(captured[-1].compile(dialect=dialect.dialect(), compile_kwargs={"literal_binds": True}))
    with connection.cursor() as cursor:
        cursor.execute("EXPLAIN FORMAT=TREE " + sql)
        return cursor.fetchone()[0].splitlines()


def test_query_volume(client):
    with mysql.raw_connect(mysql.app_settings()) as connection:
        tag = seed(connection)
        plans = {
            "default": plan(connection, SearchQuery()),
            "status_owned": plan(connection, SearchQuery(statuses=("owned",))),
            "wishlist": plan(connection, SearchQuery(statuses=("wishlist",))),
            "category": plan(connection, SearchQuery(categories=("race",))),
            "text": plan(connection, SearchQuery(text="Model 77")),
        }
    times = {}
    for name, (path, query) in QUERIES.items():
        query = {key: tag if value == "TAG" else value for key, value in query.items()}
        for _ in range(20):
            client.get(path, **query)
        taken = []
        for _ in range(200):
            started = time.perf_counter()
            client.get(path, **query)
            taken.append((time.perf_counter() - started) * 1000)
        times[name] = {
            "p50_ms": round(statistics.median(taken), 1),
            "p95_ms": round(statistics.quantiles(taken, n=20)[-1], 1),
            "max_ms": round(max(taken), 1),
        }
    assert client.count() == ITEMS
    report = {"items": ITEMS, "times": times, "plans": plans}
    Path(os.environ["DCMS_EVIDENCE_DIR"], "query-volume.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    # The approved targets (E-02): list 300 ms, search and overview 500 ms.
    for name, taken in times.items():
        limit = 300 if name.startswith(("list", "sort")) else 500
        assert taken["p95_ms"] < limit, (name, taken)
