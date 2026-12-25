"""The benchmark of docs/TEST_PLAN.md (TC-PERF) over HTTP, on a disposable stack with 10,000 synthetic items.

    python scripts/benchmark.py            # about five minutes; nothing else should be running

Each container is limited to 2 CPUs and 2 GiB, together the 4 CPUs and 4 GiB of the plan. The data comes from a fixed
seed and enters through the import, so the bulk times and the data set are the same thing. 20 warm-up and 200 measured
requests per operation, one at a time; five sessions afterwards are an observation without a target.
Results: test-evidence/benchmark-<id>/result.json (git-ignored). Exit code 1 if a target or a check is missed.
"""

import base64
import csv
import datetime
import hashlib
import http.client
import io
import json
import os
import platform
import random
import secrets
import statistics
import subprocess
import sys
import time
import zipfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

from run_tests import ROOT, Stack, picture, run
from verify_batch import manifest

SEED, ITEMS, WARM, MEASURED, REPEATS = 20261223, 10_000, 20, 200, 3
CPUS, MEMORY = "2", "2g"
# What the numbers depend on. make_evidence.py refuses a result whose files differ from the verified tree.
MEASURED_FILES = ("backend/app/", "backend/requirements/runtime.lock.txt", "db/", "compose.yaml", "Dockerfile",
                  "scripts/benchmark.py", "scripts/run_tests.py", "compose.test.yaml")  # fmt: skip


def dataset() -> tuple[bytes, dict[str, int]]:
    """The import file, and the overview that it must lead to."""
    chance = random.Random(SEED)
    out = io.StringIO(newline="")
    names = ("car_brand", "model_manufacturer", "model_name", "product_code", "scale_denominator", "vehicle_category",
             "vehicle_year", "owned_quantity", "preorder_quantity", "is_wishlist", "notes", "tags",
             "tuner")  # fmt: skip
    writer = csv.writer(out)
    writer.writerow(names)
    total = dict.fromkeys(("owned_quantity_total", "preorder_quantity_total", "owned_item_count",
                           "preorder_item_count", "wishlist_item_count"), 0)  # fmt: skip
    for number in range(ITEMS):
        owned, preorder = chance.choice([0, 1, 1, 2]), int(chance.random() < 0.1)
        wish = chance.random() < 0.05
        tags = chance.sample(range(20), chance.choice([0, 1, 2]))
        tuner = chance.randrange(80)  # half of the items have one of 40, some written in lower case
        writer.writerow([
            f"品牌 {chance.randrange(60)}", f"Maker {chance.randrange(20)}", f"Model {number}", f"PC-{number:05}",
            chance.choice([64, 64, 64, 43, 18, ""]), chance.choice(["road", "race", "tuned", ""]),
            chance.randrange(1960, 2027), owned, preorder, "true" if wish else "false",
            f"note {number}" if chance.random() < 0.3 else "", ";".join(f"Tag {tag}" for tag in tags),
            "" if tuner >= 40 else f"Tuner {tuner}" if chance.random() < 0.8 else f"tuner {tuner}",
        ])  # fmt: skip
        total["owned_quantity_total"] += owned
        total["preorder_quantity_total"] += preorder
        total["owned_item_count"] += owned > 0
        total["preorder_item_count"] += preorder > 0
        total["wishlist_item_count"] += wish
    return out.getvalue().encode("utf-8"), {"item_count": ITEMS, **total}


class Session:
    """One keep-alive connection, like a browser's."""

    def __init__(self, port: int):
        self.host = f"127.0.0.1:{port}"
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=120)

    def send(self, method: str, path: str, body: object = None, content_type: str = "application/json"):
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        headers = {"Host": self.host, "Origin": f"http://{self.host}"}
        if data is not None:
            headers["Content-Type"] = content_type
        started = time.perf_counter()
        self.connection.request(method, f"/api/v1{path}", body=data, headers=headers)
        response = self.connection.getresponse()
        content = response.read()
        return time.perf_counter() - started, response.status, content

    def ok(self, method: str, path: str, body: object = None) -> dict:
        _, status, content = self.send(method, path, body)
        if not 200 <= status < 300:
            raise AssertionError(f"{method} {path}: {status} {content[:300]!r}")
        return json.loads(content) if content else {}


def summary(seconds: list[float]) -> dict[str, float]:
    ordered = sorted(1000 * value for value in seconds)
    at = lambda share: round(ordered[min(len(ordered) - 1, int(share * len(ordered)))], 1)  # noqa: E731
    return {"p50_ms": round(statistics.median(ordered), 1), "p95_ms": at(0.95), "max_ms": round(ordered[-1], 1)}


def usage(stack: Stack) -> dict[str, dict[str, float]]:
    """CPU seconds and the highest memory since each container started, from the kernel."""
    found = {}
    for service in ("app", "db"):
        script = "head -1 /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.peak"
        text = stack.compose("exec", "-T", service, "sh", "-c", script).stdout.split()
        found[service] = {"cpu_s": round(int(text[1]) / 1e6, 1), "peak_mib": round(int(text[2]) / 2**20)}
    return found


def root_sql(stack: Stack, sql: str) -> str:
    command = 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot -N dcms'
    done = subprocess.run(["docker", "exec", "-i", stack.container("db"), "sh", "-c", command],
                          input=sql.encode(), capture_output=True, check=True)  # fmt: skip
    return done.stdout.decode("utf-8")


def slowest(stack: Stack) -> list[str]:
    """The statements of the reads that took the most time, with their values."""
    samples = root_sql(
        stack,
        "SELECT REPLACE(TO_BASE64(QUERY_SAMPLE_TEXT), CHAR(10), '') "
        "FROM performance_schema.events_statements_summary_by_digest WHERE SCHEMA_NAME = 'dcms' "
        "AND (QUERY_SAMPLE_TEXT LIKE 'SELECT STRAIGHT_JOIN%' OR QUERY_SAMPLE_TEXT LIKE '%utf8mb4_0900_as_ci%') "
        "AND LENGTH(QUERY_SAMPLE_TEXT) < 1024 ORDER BY SUM_TIMER_WAIT DESC LIMIT 30;",
    ).split()
    return [base64.b64decode(sample).decode("utf-8") for sample in samples]


def plans(stack: Stack, statements: list[str]) -> list[dict]:
    explained = [root_sql(stack, f"EXPLAIN FORMAT=TREE {sql};").strip().split("\\n") for sql in statements]
    return [{"sql": sql, "plan": plan} for sql, plan in zip(statements, explained, strict=True)]


def limited(stack: Stack) -> None:
    for service in ("app", "db"):
        run("docker", "update", "--cpus", CPUS, "--memory", MEMORY, "--memory-swap", MEMORY, stack.container(service))


def bulk(stack: Stack, data: bytes, expected: dict[str, int]) -> dict[str, float]:
    """Preview and commit of all rows into empty tables, then every export."""
    tables = ("diecast_model_tags", "collections", "diecast_models", "car_brands", "model_manufacturers", "tags")
    root_sql(stack, "".join(f"DELETE FROM {name};" for name in tables))  # noqa: S608
    session, times = Session(stack.port), {}
    boundary = secrets.token_hex(16)
    head = f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="benchmark.csv"\r\n\r\n'
    form = head.encode() + data + f"\r\n--{boundary}--\r\n".encode()
    times["upload_s"], status, answer = session.send(
        "POST", "/imports/sessions", form, f"multipart/form-data; boundary={boundary}"
    )
    assert status == 201, answer[:300]
    path = f"/imports/sessions/{json.loads(answer)['session_id']}"
    first = session.ok("POST", f"{path}/preview", {})
    choices = {
        kind: [{"name": entry["name"], "create": True} | ({"origin_country_code": None} if kind == "brands" else {})
               for entry in entries]
        for kind, entries in first["classifications"].items()
    }  # fmt: skip
    times["preview_s"], status, answer = session.send("POST", f"{path}/preview", choices)
    assert status == 200, answer[:300]
    found = json.loads(answer)
    assert found["summary"]["new"] == ITEMS, found["summary"]
    commit = {"token": found["token"], "rows": [row["row"] for row in found["rows"]]}
    times["commit_s"], status, answer = session.send("POST", f"{path}/commit", commit)
    assert status == 200 and json.loads(answer)["created"] == ITEMS, answer[:300]
    assert session.ok("GET", "/overview") == expected, "the overview differs from the file"
    tuned = session.ok("GET", "/models?tuner=tuner%207")["pagination"]["total_items"]
    times["export_tuner_s"], status, answer = session.send("GET", "/exports?format=json&scope=filtered&tuner=Tuner%207")
    assert status == 200 and len(json.loads(answer)["items"]) == tuned > 100, tuned
    for file_format in ("csv", "xlsx", "json"):
        times[f"export_{file_format}_s"], status, answer = session.send("GET", f"/exports?format={file_format}")
        assert status == 200
        if file_format == "csv":
            exported = {tuple(row[name] for name in ("model_name", "product_code", "owned_quantity", "tags"))
                        for row in csv.DictReader(io.StringIO(answer.decode("utf-8-sig")))}  # fmt: skip
            sent = csv.DictReader(io.StringIO(data.decode()))
            parts = lambda row: (*row[:3], ";".join(sorted(row[3].split(";"))))  # noqa: E731
            wanted = {(r["model_name"], r["product_code"], r["owned_quantity"], r["tags"]) for r in sent}
            assert {parts(row) for row in exported} == {parts(row) for row in wanted}, "the export differs"
        elif file_format == "xlsx":  # its content is compared by the tests; here every row must be there
            with zipfile.ZipFile(io.BytesIO(answer)) as book:
                sheets = [book.read(name).count(b"<row ") for name in book.namelist() if "/worksheets/" in name]
            assert max(sheets) == ITEMS + 1, sheets
        else:
            assert len(json.loads(answer)["items"]) == ITEMS
    # The program that also checks a restored database: identity keys and constraints of every item.
    stack.compose("exec", "-T", "app", "python", "-m", "app.verify_data")
    return {name: round(seconds, 2) for name, seconds in times.items()}


# Runs in the container of the application, which has the image library and the database settings.
SEED_COVERS = """
import io, json, os, random, sys, time
from PIL import Image, ImageFilter
from sqlalchemy import text
from app.core.config import load_settings
from app.db.engine import build_engine
from app.services.images import to_cover

chance, covers, uploads, seconds = random.Random(20261223), [], [], []
for number in range(40):
    # Soft shapes, some edges and the grain of a sensor: about as hard to compress as a photo.
    side = (4000, 3000) if number % 4 else (3000, 4000)
    coarse = Image.frombytes("RGB", (12, 9), chance.randbytes(324)).resize((1600, 1200), Image.Resampling.BICUBIC)
    middle = Image.frombytes("RGB", (160, 120), chance.randbytes(57600)).resize((1600, 1200), Image.Resampling.BICUBIC)
    grain = Image.frombytes("RGB", (1600, 1200), chance.randbytes(5760000)).filter(ImageFilter.GaussianBlur(0.8))
    picture = Image.blend(Image.blend(coarse, middle, 0.18 + number / 400), grain, 0.12).resize(side)
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=90)
    started = time.perf_counter()
    covers.append(to_cover(out.getvalue(), "image/jpeg"))
    seconds.append(time.perf_counter() - started)
    uploads.append(len(out.getvalue()))
engine = build_engine(load_settings(os.environ).database, socket_timeout=600)
with engine.connect() as connection:
    ids = connection.execute(text("SELECT id FROM diecast_models ORDER BY id")).scalars().all()[: int(sys.argv[1])]
    add = text("INSERT INTO model_covers (model_id, content, digest, width, height) VALUES (:i, :c, :d, :w, :h)")
    for start in range(0, len(ids), 50):
        for at in range(start, min(start + 50, len(ids))):
            cover = covers[at % len(covers)]
            connection.execute(add, {"i": ids[at], "c": cover.content, "d": cover.digest,
                                     "w": cover.width, "h": cover.height})
        connection.commit()
sizes = [len(cover.content) for cover in covers]
print(json.dumps({"covers": len(ids), "average_upload_bytes": sum(uploads) // 40,
                  "average_jpeg_bytes": sum(sizes) // 40,
                  "largest_jpeg_bytes": max(sizes), "decode_and_encode_ms": round(1000 * sum(seconds) / 40)}))
"""


def seed_covers(stack: Stack, count: int = ITEMS) -> dict[str, int]:
    """One cover for each of the first ``count`` items: 40 generated pictures, processed as usual, each stored often."""
    done = subprocess.run(["docker", "exec", "-i", stack.container("app"),
                           "python", "-", str(count)],
                          input=SEED_COVERS.encode(), capture_output=True)  # fmt: skip
    if done.returncode:
        raise RuntimeError(done.stderr.decode()[-1500:])
    return json.loads(done.stdout)


def covers(stack: Stack, items: list[dict]) -> dict[str, dict]:
    """What a page of the Garage takes with six connections, as a browser uses them, and single requests."""
    addresses = [f"/models/{item['id']}/cover?v={item['cover']['digest']}" for item in items]
    sessions = [Session(stack.port) for _ in range(6)]

    def some(which: int) -> int:
        answers = [sessions[which].send("GET", address)[1] for address in addresses[which:50:6]]
        return sum(status != 200 for status in answers)

    pages, errors = [], 0
    with ThreadPoolExecutor(6) as pool:
        for _ in range(20):
            started = time.perf_counter()
            errors += len(sessions[0].ok("GET", "/models")["items"]) != 50
            errors += sum(pool.map(some, range(6)))
            pages.append(time.perf_counter() - started)
    found = {"garage page with 50 covers": {**summary(pages), "errors": errors}}
    session, seconds, errors = Session(stack.port), [], 0
    for address in addresses[:200]:
        elapsed, status, _ = session.send("GET", address)
        seconds.append(elapsed)
        errors += status != 200
    found["one cover"] = {**summary(seconds), "errors": errors}
    seconds, errors = [], 0
    data = picture(1, side=3464)
    session = Session(stack.port)  # drawing it takes longer than the server keeps an idle connection
    for item in items[:12]:
        path = f"/models/{item['id']}/cover?expected_revision={item['revision']}"
        elapsed, status, _ = session.send("PUT", path, data, "image/png")
        seconds.append(elapsed)
        errors += status != 200
    found["upload of a 12 megapixel PNG"] = {**summary(seconds), "errors": errors}
    for name, entry in found.items():
        print(f"  {name:24} {entry}", flush=True)
    return found


def reads(session: Session) -> dict[str, tuple[int | None, str]]:
    """Target in ms and path. No target: measured only (DECISIONS P3-07)."""
    brand = session.ok("GET", "/car-brands")["items"][0]["id"]
    tag = session.ok("GET", "/tags")["items"][0]["id"]
    item = session.ok("GET", "/models")["items"][0]["id"]
    return {
        "list first page": (300, "/models"),
        "list last page": (300, "/models?page=200"),
        "list by brand name": (300, "/models?sort=brand&direction=asc"),
        "list 100 per page": (300, "/models?page_size=100"),
        "item": (300, f"/models/{item}"),
        "search name": (500, "/models?q=Model%2077"),
        "search product code": (500, "/models?q=PC-0999"),
        "search without a match": (500, "/models?q=no%20such%20thing"),
        "search and filters": (500, f"/models?q=Model&status=owned&vehicle_category=race&car_brand_id={brand}"),
        "filter by tag": (500, f"/models?tag_id={tag}"),
        "list preorders": (300, "/models?status=preorder"),
        "list wishlist": (300, "/models?status=wishlist"),
        "overview": (500, "/overview"),
        "overview with distributions": (500, "/overview?include_distributions=true"),
        "filter by tuning brand": (500, "/models?tuner=Tuner%207"),
        "list by tuning brand, last page": (300, "/models?tuner=Tuner%207&page_size=25&page=5"),
        "search, tuning and car brand": (500, f"/models?q=Model&tuner=Tuner%207&tuner=Tuner%208&car_brand_id={brand}"),
        "tuning brand names": (None, "/tuners"),
    }


def writes(session: Session, items: list[dict]) -> Iterator[tuple[str, Callable[[int], tuple]]]:
    """Each operation as a function from a number to the request, and what its answer must say."""
    brand, maker = (session.ok("GET", path)["items"][0]["id"] for path in ("/car-brands", "/manufacturers"))

    def movement(action: str, body: dict, field: str, change: Callable[[dict], object], method: str = "POST"):
        def make(number: int) -> tuple:
            item = session.ok("GET", f"/models/{items[number]['id']}")
            want = change(item["collection"])
            check = lambda answer: answer["collection"][field] == want and answer["revision"] != item["revision"]  # noqa: E731
            return method, f"/models/{item['id']}{action}", {"expected_revision": item["revision"], **body}, check

        return make

    def create(number: int) -> tuple:
        name = f"created {number}"
        body = {"car_brand_id": brand, "model_manufacturer_id": maker, "model_name": name, "product_code": name}
        return "POST", "/models", body, lambda answer: answer["model_name"] == name

    def edit(number: int) -> tuple:
        item = session.ok("GET", f"/models/{items[number]['id']}")
        body = {"expected_revision": item["revision"], "color": f"colour {number}"}
        return "PATCH", f"/models/{item['id']}", body, lambda answer: answer["color"] == body["color"]

    def new_pair(number: int, kind: str) -> list[dict]:
        return [
            session.ok("POST", "/models", {
                "car_brand_id": brand, "model_manufacturer_id": maker, "model_name": f"{kind} {side} {number}",
                "product_code": f"{kind} {side} {number}", "collection": {"owned_quantity": 2},
            })
            for side in ("a", "b")
        ]  # fmt: skip

    def merge(number: int) -> tuple:
        source, target = new_pair(number, "merge")
        chosen = {"target_id": target["id"]}
        preview = session.ok("POST", f"/models/{source['id']}/merge/preview", chosen)
        collection = {"owned_quantity": 4, "preorder_quantity": 0, "is_wishlist": False, "notes": None}
        chosen |= {"collection": collection, "tag_ids": []}
        preview = session.ok("POST", f"/models/{source['id']}/merge/preview", chosen)
        body = chosen | {"expected_revision": source["revision"], "target_expected_revision": target["revision"],
                         "confirm": True, "confirmation": preview["confirmation"]}  # fmt: skip
        return "POST", f"/models/{source['id']}/merge", body, lambda answer: '"owned_quantity": 4' in json.dumps(answer)

    def delete(number: int) -> tuple:
        item = new_pair(number, "delete")[0]
        return "DELETE", f"/models/{item['id']}?expected_revision={item['revision']}&confirm=true", None, lambda _: True

    yield "create item", create
    yield "edit item", edit
    yield "purchase", movement("/purchase", {"quantity": 1}, "owned_quantity", lambda c: c["owned_quantity"] + 1)
    yield "preorder", movement("/preorder", {"quantity": 1}, "preorder_quantity", lambda c: c["preorder_quantity"] + 1)
    yield "receive", movement("/receive", {"quantity": 1}, "owned_quantity", lambda c: c["owned_quantity"] + 1)
    yield "merge", merge
    yield "delete item", delete


def measure(session: Session, name: str, target: int | None, make: Callable[[int], tuple]) -> dict:
    seconds, errors = [], 0
    for number in range(WARM + MEASURED):
        method, path, body, check = make(number)
        elapsed, status, content = session.send(method, path, body)
        good = 200 <= status < 300 and check(json.loads(content) if content else {})
        errors += not good
        if number >= WARM:
            seconds.append(elapsed)
    result = {"target_p95_ms": target, **summary(seconds), "errors": errors}
    result["met"] = (target is None or result["p95_ms"] <= target) and not errors
    print(f"  {name:24} {result}", flush=True)
    return result


def five_sessions(stack: Stack, paths: list[str]) -> dict:
    def work(number: int) -> tuple[list[float], int]:
        session, chance, seconds, errors = Session(stack.port), random.Random(SEED + number), [], 0
        for _ in range(MEASURED):
            elapsed, status, _ = session.send("GET", chance.choice(paths))
            seconds.append(elapsed)
            errors += status != 200
        return seconds, errors

    started = time.perf_counter()
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(work, range(5)))
    elapsed = time.perf_counter() - started
    seconds = [value for values, _ in results for value in values]
    return {**summary(seconds), "errors": sum(errors for _, errors in results),
            "requests_per_s": round(len(seconds) / elapsed, 1)}  # fmt: skip


def main() -> int:
    data, expected = dataset()
    stack = Stack(ROOT / "test-evidence")
    out = ROOT / "test-evidence" / f"benchmark-{stack.run_id}"
    host = {"os": platform.platform(), "processor": platform.processor(), "logical_cpus": os.cpu_count()}
    docker = run(
        "docker", "info", "--format", "{{.ServerVersion}}; {{.NCPU}} CPUs; {{.MemTotal}} bytes; {{.OperatingSystem}}"
    )
    result: dict = {
        "started": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "commit": run("git", "rev-parse", "HEAD").stdout.strip(), "host": host, "docker": docker.stdout.strip(),
        "limits": {"app": f"{CPUS} CPUs, {MEMORY}", "db": f"{CPUS} CPUs, {MEMORY}"},
        "data": {"items": ITEMS, "seed": SEED, "sha256": hashlib.sha256(data).hexdigest(), **expected},
    }  # fmt: skip
    result["files"] = {name: digest for name, digest in manifest().items() if name.startswith(MEASURED_FILES)}
    print(f"run {stack.run_id}: project {stack.project}", flush=True)
    try:
        stack.compose("build", "app")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "180", "db")
        stack.compose("run", "--rm", "migrate")
        stack.compose("up", "-d", "--wait", "--wait-timeout", "120", "app")
        limited(stack)
        result["versions"] = {
            "mysql": root_sql(stack, "SELECT VERSION();").strip(),
            "python": stack.compose("exec", "-T", "app", "python", "--version").stdout.strip(),
        }
        result["bulk"] = []
        for _ in range(REPEATS):
            result["bulk"].append(bulk(stack, data, expected))
            print(f"  bulk {result['bulk'][-1]}", flush=True)
        result["usage_after_bulk"] = usage(stack)
        # Everything from here on is measured with a cover on every item.
        result["cover_data"] = seed_covers(stack)
        print(f"  covers {result['cover_data']}", flush=True)

        stack.compose("restart", "db", "app")  # the first requests afterwards are the cold ones
        stack.wait_for("/api/v1/system/health", 200, 120)
        session = Session(stack.port)
        result["cold_ms"] = {}
        for path in ("/models", "/models?q=Model%2077", "/overview"):
            seconds, status, _ = session.send("GET", path)
            assert status == 200, (path, status)
            result["cold_ms"][path] = round(1000 * seconds, 1)
        root_sql(
            stack,
            "ANALYZE TABLE diecast_models, collections, diecast_model_tags, car_brands, model_manufacturers, tags, "
            "model_covers;",
        )
        root_sql(stack, "TRUNCATE performance_schema.events_statements_summary_by_digest;")
        named = reads(session)
        result["reads"] = {
            name: measure(session, name, target, lambda _, path=path: ("GET", path, None, lambda _: True))
            for name, (target, path) in named.items()
        }
        statements = slowest(stack)
        result["plans"] = plans(stack, statements)
        # A restart soon after a large import or a restore can leave the table statistics at "no rows".
        root_sql(stack, "UPDATE mysql.innodb_table_stats SET n_rows = 0 WHERE database_name = 'dcms'; FLUSH TABLES;")
        session = Session(stack.port)  # the server closes an idle connection, and the plans take a while
        for name in ("list first page", "list by brand name", "search and filters", "overview with distributions",
                     "filter by tuning brand", "tuning brand names"):  # fmt: skip
            target, path = named[name]
            entry = f"{name}, statistics lost"
            result["reads"][entry] = measure(
                session, entry, target, lambda _, path=path: ("GET", path, None, lambda _: True)
            )
        result["plans_statistics_lost"] = plans(stack, statements)
        result["five_sessions"] = five_sessions(stack, [path for _, path in named.values()])
        print(f"  five sessions {result['five_sessions']}", flush=True)
        session = Session(stack.port)  # the server has closed the idle one meanwhile
        items = [
            item for page in (1, 2, 3) for item in session.ok("GET", f"/models?page_size=100&page={page}")["items"]
        ]
        result["covers"] = covers(stack, items[-200:])
        session = Session(stack.port)  # idle for all of that
        result["writes"] = {name: measure(session, name, 500, make) for name, make in writes(session, items)}
        result["usage_at_the_end"] = usage(stack)
        result["statements"] = [
            dict(zip(("calls", "average_ms", "rows_per_call", "full_scans", "sql"), line.split("\t"), strict=True))
            for line in root_sql(stack,
                "SELECT COUNT_STAR, ROUND(AVG_TIMER_WAIT/1e9,1), ROUND(SUM_ROWS_EXAMINED/COUNT_STAR), SUM_SELECT_SCAN, "
                "LEFT(DIGEST_TEXT, 400) FROM performance_schema.events_statements_summary_by_digest "
                "WHERE SCHEMA_NAME = 'dcms' ORDER BY AVG_TIMER_WAIT DESC LIMIT 12;").splitlines()
        ]  # fmt: skip
        stack.compose("exec", "-T", "app", "python", "-m", "app.verify_data")
        state = [stack.inspect(name)["State"] for name in ("app", "db")]
        result["killed_for_memory"] = any(entry["OOMKilled"] for entry in state)
    finally:
        stack.remove()
        stack.evidence.rmdir()
    limits = {"preview_s": 60, "commit_s": 60, "export_csv_s": 30, "export_xlsx_s": 30, "export_json_s": 30,
              "export_tuner_s": 30}  # fmt: skip
    missed = [f"{name} {row[name]}" for row in result["bulk"] for name, limit in limits.items() if row[name] > limit]
    missed += [name for kind in ("reads", "writes") for name, entry in result[kind].items() if not entry["met"]]
    missed += [name for name, entry in result["covers"].items() if entry["errors"]]
    missed += ["errors with five sessions"] * bool(result["five_sessions"]["errors"])
    missed += ["out of memory"] * result["killed_for_memory"]
    result |= {"bulk_targets_s": limits, "missed": missed}
    result["finished"] = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    out.mkdir()
    (out / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{'PASSED' if not missed else f'FAILED {missed}'} - evidence in {out}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
