"""Simultaneous requests. Every request uses its own database connection."""

import json
import os
import random
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from app.db.engine import build_engine
from app.db.uow import Database
from app.repositories import models as repository
from app.services.collection import CollectionService
from support import mysql


def together(*actions):
    """Start all actions at the same moment and return their results in order."""
    barrier = threading.Barrier(len(actions), timeout=10)

    def run(action):
        barrier.wait()
        return action()

    with ThreadPoolExecutor(len(actions)) as pool:
        return [future.result(30) for future in [pool.submit(run, action) for action in actions]]


def outcome(result):
    return result.code if result.status >= 400 else result.status


@pytest.mark.tc("TC-CON-001")
def test_one_revision_can_be_used_once(client):
    item = client.item()
    results = together(*(lambda n=n: client.edit(item, color=f"Color {n}") for n in range(5)))
    assert Counter(map(outcome, results)) == {200: 1, "STALE_DATA_VERSION": 4}
    winner = next(result.json() for result in results if result.status == 200)
    assert client.get(f"/models/{item['id']}") == winner
    assert winner["revision"] == "2"


@pytest.mark.tc("TC-CON-004", "TC-DB-016", "TC-ID-024")
def test_identical_creates_insert_once(client, sql):
    payload = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "Same"}
    results = together(*[lambda: client.send("POST", "/models", payload)] * 5)
    assert Counter(map(outcome, results)) == {201: 1, "DUPLICATE_MODEL": 4}
    assert sql("SELECT COUNT(*) FROM diecast_models") == sql("SELECT COUNT(*) FROM collections") == ((1,),)


@pytest.mark.tc("TC-CON-004", "TC-DB-016", "TC-ID-024")
def test_the_unique_key_decides_when_the_check_sees_nothing(client, monkeypatch):
    """The last line of defence, with the check before the insert switched off."""
    item = client.item(model_name="Same")
    payload = {"car_brand_id": item["car_brand"]["id"], "model_manufacturer_id": item["model_manufacturer"]["id"]}
    monkeypatch.setattr(CollectionService, "_refuse_duplicates", lambda *_: None)
    result = client.send("POST", "/models", {**payload, "model_name": "Same"})
    assert (result.code, result.json()["error"]["details"]["match_ids"]) == ("DUPLICATE_MODEL", [item["id"]])
    other = client.item(**payload, model_name="Other")
    assert client.edit(other, model_name="Same").code == "DUPLICATE_MODEL"
    assert client.get(f"/models/{other['id']}") == other


@pytest.mark.tc("TC-ID-023", "TC-CON-014")
def test_similar_creates_cannot_slip_past_each_other(client):
    for number in range(10):
        same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": f"GT-R {number}"}
        results = together(
            lambda same=same: client.send("POST", "/models", {**same, "color": "Red"}),
            lambda same=same: client.send("POST", "/models", {**same, "edition": "First"}),
        )
        assert Counter(map(outcome, results)) == {201: 1, "POTENTIAL_DUPLICATE": 1}


def blocked_on_maker_lock() -> bool:
    """Whether another session of the application account is inside the locking read of a maker."""
    with mysql.raw_connect(mysql.app_settings()) as connection:
        query = "SELECT info FROM information_schema.processlist WHERE id <> CONNECTION_ID() AND info IS NOT NULL"
        running = mysql.query(connection, query)
    return any("model_manufacturers" in info and "FOR UPDATE" in info for (info,) in running)


@pytest.mark.tc("TC-ID-023", "TC-CON-014")
def test_a_second_similar_create_waits_before_it_checks(client, monkeypatch):
    """The interleaving is forced: the first request stops right after its duplicate check."""
    same = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker(), "model_name": "GT-R"}
    original = CollectionService._refuse_duplicates
    first_checked, second_checked, release = threading.Event(), threading.Event(), threading.Event()

    def check(self, *args):
        original(self, *args)
        if first_checked.is_set():
            second_checked.set()
        else:
            first_checked.set()
            assert release.wait(10)

    monkeypatch.setattr(CollectionService, "_refuse_duplicates", check)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(client.send, "POST", "/models", {**same, "color": "Red"})
        assert first_checked.wait(10)
        second = pool.submit(client.send, "POST", "/models", {**same, "edition": "First"})
        try:
            deadline = time.monotonic() + 4  # below the lock wait timeout
            blocked = False
            while not (blocked or second.done() or second_checked.is_set()) and time.monotonic() < deadline:
                blocked = blocked_on_maker_lock()
                time.sleep(0.02)
            passed_the_check = second_checked.is_set()
        finally:
            release.set()
        results = [first.result(30), second.result(30)]
    assert blocked and not passed_the_check, "the second create was not held back by the maker lock"
    assert list(map(outcome, results)) == [201, "POTENTIAL_DUPLICATE"]


@pytest.mark.tc("TC-CAT-010", "TC-CON-005")
def test_tag_deletion_reads_the_links_again_after_locking_the_items(client, monkeypatch):
    """An item loses the tag between the first read and the locks: it must not get a new revision."""
    tag = client.tag()
    leaving, staying = client.item(tag_ids=[tag]), client.item(tag_ids=[tag])
    entry = client.get(f"/tags/{tag}")
    original = repository.linked_to_tag
    edits = []

    def read_then_let_an_edit_finish(connection, tag_id):
        found = original(connection, tag_id)
        if not edits:
            edits.append(None)
            with ThreadPoolExecutor(1) as pool:
                edits[0] = pool.submit(client.edit, leaving, tag_ids=[]).result(30)
        return found

    monkeypatch.setattr(repository, "linked_to_tag", read_then_let_an_edit_finish)
    query = {"expected_updated_at": entry["updated_at"], "expected_model_count": 2, "confirm": "true"}
    refused = client.send("DELETE", f"/tags/{tag}", **query)
    monkeypatch.undo()
    assert edits[0].status == 200
    assert (refused.status, refused.code) == (409, "STALE_DATA_VERSION")
    assert refused.json()["error"]["details"] == {
        "current_updated_at": entry["updated_at"],
        "current_model_count": 1,
    }
    assert client.get(f"/tags/{tag}")["model_count"] == 1
    assert client.get(f"/models/{staying['id']}") == staying
    assert client.get(f"/models/{leaving['id']}") == edits[0].json()


@pytest.mark.tc("TC-CON-005")
def test_edit_against_tag_deletion(client):
    for _ in range(5):
        tag = client.tag()
        item = client.item(tag_ids=[tag])
        entry = client.get(f"/tags/{tag}")
        query = {"expected_updated_at": entry["updated_at"], "expected_model_count": 1, "confirm": "true"}
        edited, deleted = together(
            lambda item=item: client.edit(item, color="Red"),
            lambda tag=tag, query=query: client.send("DELETE", f"/tags/{tag}", **query),
        )
        assert deleted.status == 204
        after = client.get(f"/models/{item['id']}")
        assert after["tags"] == []
        assert (outcome(edited), after["revision"]) in ((200, "3"), ("STALE_DATA_VERSION", "2"))


@pytest.mark.tc("TC-CAT-006")
def test_identical_names_are_created_once(client):
    results = together(*[lambda: client.send("POST", "/tags", {"name": "Same"})] * 5)
    assert Counter(map(outcome, results)) == {201: 1, "DUPLICATE_NAME": 4}


@pytest.mark.tc("TC-CAT-007", "TC-DB-009")
def test_brand_deletion_against_create(client):
    for _ in range(5):
        entry = client.add("/car-brands", name="Contested")
        payload = {"car_brand_id": entry["id"], "model_manufacturer_id": client.maker(), "model_name": "x"}
        query = {"expected_updated_at": entry["updated_at"], "confirm": "true"}
        created, deleted = together(
            lambda payload=payload: client.send("POST", "/models", payload),
            lambda entry=entry, query=query: client.send("DELETE", f"/car-brands/{entry['id']}", **query),
        )
        assert (outcome(created), outcome(deleted)) in ((201, "REFERENCE_IN_USE"), ("REFERENCE_NOT_FOUND", 204))
        if created.status == 201:
            item = created.json()
            client.send("DELETE", f"/models/{item['id']}", expected_revision=item["revision"], confirm="true")
            client.send("DELETE", f"/car-brands/{entry['id']}", **query)


@pytest.mark.tc("TC-CON-017")
def test_lock_timeout_changes_nothing(client, monkeypatch):
    item = client.item()
    with mysql.raw_connect(mysql.app_settings(), autocommit=False) as holder:
        mysql.query(holder, "SELECT id FROM diecast_models WHERE id = %s FOR UPDATE", int(item["id"]))
        started = time.monotonic()
        result = client.edit(item, color="Red")
        waited = time.monotonic() - started
        holder.rollback()
    assert (result.status, result.code) == (409, "CONCURRENT_OPERATION")
    assert result.json()["error"]["details"] == {"outcome": "not_committed"}
    assert 4 < waited < 9
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-CON-018")
def test_deadlock_with_a_foreign_transaction_is_not_retried(client, monkeypatch):
    """Our own lock order prevents deadlocks, so a second program has to provoke one."""
    item = client.item()
    calls = []
    original = repository.change_model

    with mysql.raw_connect(mysql.app_settings(), autocommit=False) as other:
        # Many changes make the other transaction the more expensive one to roll back.
        for number in range(200):
            mysql.query(other, "INSERT INTO tags (name, normalized_name) VALUES ('x', %s)", f"x{number}")
        mysql.query(other, "SELECT * FROM collections WHERE model_id = %s FOR UPDATE", int(item["id"]))
        blocked = threading.Thread(
            target=lambda: mysql.query(other, "SELECT * FROM diecast_models WHERE id = %s FOR UPDATE", int(item["id"]))
        )

        def change(*args):
            calls.append(args)
            original(*args)
            blocked.start()
            time.sleep(0.5)  # the other side now waits for our model row

        monkeypatch.setattr(repository, "change_model", change)
        result = client.edit(item, collection={"notes": "new"})
        blocked.join(20)
        other.rollback()
    assert (result.status, result.code, len(calls)) == (409, "CONCURRENT_OPERATION", 1)
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-CON-019")
def test_lost_commit_answer_is_resolved_by_reading_again(client, state):
    item = client.item()
    settings = mysql.app_settings()
    proxy = mysql.CuttableProxy(settings.host, settings.port)
    engine = build_engine(replace(settings, host="127.0.0.1", port=proxy.port))
    try:
        state.collection = CollectionService(CutAtCommit(engine, proxy))
        result = client.edit(item, color="Red")
    finally:
        state.collection = CollectionService(state.database)
        proxy.close()
        engine.dispose()
    assert (result.status, result.json()["error"]["details"]) == (503, {"outcome": "unknown"})
    after = client.get(f"/models/{item['id']}")
    assert (after["color"], after["revision"]) == ("Red", "2")
    # Repeating the request blindly is harmless: the revision has moved on.
    assert client.edit(item, color="Red").code == "STALE_DATA_VERSION"


class CutAtCommit(Database):
    def __init__(self, engine, proxy):
        super().__init__(engine)
        self._proxy = proxy

    def write(self):
        manager = super().write()
        proxy = self._proxy

        class Wrapper:
            def __enter__(self):
                self.tx = manager.__enter__()
                commit = self.tx.commit

                def cut_then_commit():
                    proxy.cut_replies()
                    commit()

                self.tx.commit = cut_then_commit
                return self.tx

            def __exit__(self, *error):
                return manager.__exit__(*error)

        return Wrapper()


@pytest.mark.tc("TC-CON-020")
def test_connection_lost_in_the_middle(client, monkeypatch, sql):
    brand, maker = client.brand(), client.maker()

    def lose_connection(connection, *_):
        thread_id = connection.connection.thread_id()
        with mysql.raw_connect(mysql.app_settings()) as other:
            mysql.query(other, "KILL %s", thread_id)
        connection.exec_driver_sql("SELECT 1")

    monkeypatch.setattr(repository, "add_state", lose_connection)
    payload = {"car_brand_id": brand, "model_manufacturer_id": maker, "model_name": "x"}
    result = client.send("POST", "/models", payload)
    assert (result.status, result.json()["error"]["details"]) == (503, {"outcome": "not_committed"})
    monkeypatch.undo()
    assert sql("SELECT COUNT(*) FROM diecast_models") == ((0,),)
    assert client.send("POST", "/models", payload).status == 201


@pytest.mark.tc("TC-CON-002")
def test_simultaneous_arrivals_never_overdraw(client):
    for _ in range(5):
        item = client.item(collection={"preorder_quantity": 1})
        body = {"expected_revision": item["revision"], "quantity": 1}
        path = f"/models/{item['id']}/receive"
        results = together(*[lambda path=path, body=body: client.send("POST", path, body)] * 4)
        assert Counter(map(outcome, results)) == {200: 1, "STALE_DATA_VERSION": 3}
        after = client.get(f"/models/{item['id']}")["collection"]
        assert (after["owned_quantity"], after["preorder_quantity"]) == (1, 0)


@pytest.mark.tc("TC-CON-003")
def test_arrival_and_cancellation_of_the_same_units_are_serialized(client):
    for _ in range(5):
        item = client.item(collection={"preorder_quantity": 2})
        body = {"expected_revision": item["revision"], "quantity": 2}
        base = f"/models/{item['id']}"
        results = together(
            lambda base=base, body=body: client.send("POST", f"{base}/receive", body),
            lambda base=base, body=body: client.send("POST", f"{base}/cancel-preorder", body),
        )
        assert sorted(map(outcome, results), key=str) == [200, "STALE_DATA_VERSION"]
        after = client.get(base)["collection"]
        assert after["preorder_quantity"] == 0 and after["owned_quantity"] in (0, 2)


def merge_previewed(client, source, target):
    """Preview now; the returned action commits later, so that two commits can be started together."""
    chosen = {"target_id": target["id"], "tag_ids": []}
    chosen["collection"] = {"owned_quantity": 1, "preorder_quantity": 0, "is_wishlist": False, "notes": None}
    preview = client.send("POST", f"/models/{source['id']}/merge/preview", chosen)
    if preview.status != 200:
        return lambda: preview
    body = {**chosen, "expected_revision": source["revision"], "target_expected_revision": target["revision"]}
    body |= {"confirm": True, "confirmation": preview.json()["confirmation"]}
    return lambda: client.send("POST", f"/models/{source['id']}/merge", body)


def transfer_previewed(client, source, target):
    chosen = {"quantity": 1, "target_id": target["id"]}
    preview = client.send("POST", f"/models/{source['id']}/customize/preview", chosen)
    if preview.status != 200:
        return lambda: preview
    body = {**chosen, "expected_revision": source["revision"], "target_expected_revision": target["revision"]}
    body |= {"confirm": True, "confirmation": preview.json()["confirmation"]}
    return lambda: client.send("POST", f"/models/{source['id']}/customize", body)


@pytest.mark.tc("TC-CON-006")
def test_merges_in_opposite_directions(client):
    for _ in range(10):
        first, second = client.item(), client.item()
        results = together(merge_previewed(client, first, second), merge_previewed(client, second, first))
        codes = sorted(map(outcome, results), key=str)
        # The loser finds its partner gone, or changed, depending on when it first read.
        assert codes[0] == 200 and codes[1] in ("MODEL_NOT_FOUND", "STALE_DATA_VERSION")
        remaining = [client.send("GET", f"/models/{item['id']}").status for item in (first, second)]
        assert sorted(remaining) == [200, 404]


@pytest.mark.tc("TC-CON-007")
def test_transfers_in_opposite_directions(client, sql):
    for _ in range(10):
        items = [client.item(is_customized=True, collection={"owned_quantity": 3}) for _ in range(2)]

        actions = [transfer_previewed(client, *pair) for pair in (items, items[::-1])]
        results = together(*actions)
        assert sorted(map(outcome, results), key=str) == [200, "STALE_DATA_VERSION"]
        total = sum(client.get(f"/models/{item['id']}")["collection"]["owned_quantity"] for item in items)
        assert total == 6


@pytest.mark.tc("TC-CON-005", "TC-CON-018")
def test_random_load_has_no_deadlock_and_keeps_the_data_consistent(client, sql):
    makers = [client.maker() for _ in range(2)]
    for _ in range(3):
        client.brand()
    seen, lock, stop = Counter(), threading.Lock(), time.monotonic() + 12
    wanted = [("create", 201), ("edit", 200), ("tags", 200), ("delete", 204), ("untag", 204)]
    wanted += [("state", 200), ("merge", 200), ("custom", 201)]

    def unfinished():
        """At least 12 seconds, and longer only while a kind of write has not succeeded yet."""
        now = time.monotonic()
        with lock:
            return now < stop or (now < stop + 30 and any(not seen[kind] for kind in wanted))

    def pick(chance, path, **query):
        items = client.get(path, **query)["items"]
        return chance.choice(items) if items else None

    def two(chance):
        items = client.get("/models")["items"]
        return chance.sample(items, 2) if len(items) > 1 else None

    def step(chance):
        common = ["create", "create", "create", "edit", "edit", "tags", "delete", "tag", "untag", "brand"]
        action = chance.choice([*common, "state", "state", "merge", "transfer", "custom"])
        if action == "state" and (item := pick(chance, "/models")):
            operation = chance.choice(["purchase", "preorder", "receive", "cancel-preorder"])
            body = {"expected_revision": item["revision"], "quantity": 1}
            return action, client.send("POST", f"/models/{item['id']}/{operation}", body)
        if action in ("merge", "transfer") and (found := two(chance)):
            source, target = found
            prepare = merge_previewed if action == "merge" else transfer_previewed
            return action, prepare(client, source, target)()
        owned = pick(chance, "/models", status="owned") if action == "custom" else None
        if (item := owned) and (brand := pick(chance, "/car-brands")):
            new = {"car_brand_id": brand["id"], "model_manufacturer_id": chance.choice(makers)}
            body = {"expected_revision": item["revision"], "quantity": 1, "confirm": True}
            body["new_target"] = {**new, "model_name": f"C{chance.randrange(30)}"}
            return action, client.customize(item["id"], body)
        if action == "create" and (brand := pick(chance, "/car-brands")):
            payload = {"car_brand_id": brand["id"], "model_manufacturer_id": chance.choice(makers),
                       "model_name": f"M{chance.randrange(30)}", "market_country_id": 1}  # fmt: skip
            payload["tag_ids"] = [tag["id"] for tag in client.get("/tags")["items"][:3]]
            return action, client.send("POST", "/models", payload)
        if action == "tag":
            return action, client.send("POST", "/tags", {"name": f"T{chance.randrange(8)}"})
        if action == "untag" and (tag := pick(chance, "/tags")):
            query = {"expected_updated_at": tag["updated_at"], "expected_model_count": tag["model_count"]}
            return action, client.send("DELETE", f"/tags/{tag['id']}", **query, confirm="true")
        # Deleted brands are replaced, so that the load cannot run out of them.
        if action == "brand" and len(client.get("/car-brands")["items"]) < 3:
            return "new brand", client.send("POST", "/car-brands", {"name": f"B{chance.randrange(10**9)}"})
        if action == "brand" and (brand := pick(chance, "/car-brands")):
            query = {"expected_updated_at": brand["updated_at"], "confirm": "true"}
            return action, client.send("DELETE", f"/car-brands/{brand['id']}", **query)
        if action in ("edit", "tags", "delete") and (item := pick(chance, "/models")):
            if action == "delete":
                path = f"/models/{item['id']}"
                return action, client.send("DELETE", path, expected_revision=item["revision"], confirm="true")
            if action == "tags":
                return action, client.edit(item, tag_ids=[tag["id"] for tag in client.get("/tags")["items"][-3:]])
            maker = chance.choice(makers)
            return action, client.edit(item, model_name=f"M{chance.randrange(30)}", model_manufacturer_id=maker)
        return action, None

    def work(seed):
        chance = random.Random(seed)
        while unfinished():
            action, result = step(chance)
            if result is not None:
                with lock:
                    seen[action, outcome(result)] += 1

    with ThreadPoolExecutor(6) as pool:
        for future in [pool.submit(work, seed) for seed in range(6)]:
            future.result(60)
    codes = {code for _, code in seen}
    evidence = {f"{action} {code}": count for (action, code), count in sorted(seen.items(), key=str)}
    Path(os.environ["DCMS_EVIDENCE_DIR"], "random-load.json").write_text(json.dumps(evidence, indent=1))
    refusals = {"STALE_DATA_VERSION", "MODEL_NOT_FOUND", "REFERENCE_NOT_FOUND", "DUPLICATE_MODEL", "DUPLICATE_NAME"}
    refusals |= {"REFERENCE_IN_USE", "INVALID_MERGE_TARGET", "POTENTIAL_DUPLICATE"}
    refusals |= {"INSUFFICIENT_PREORDER_QUANTITY", "INSUFFICIENT_OWNED_QUANTITY"}
    assert codes <= refusals | {200, 201, 204}, seen
    for action, code in wanted:
        assert seen[action, code] > 0, seen
    orphans = (
        "SELECT COUNT(*) FROM diecast_models m LEFT JOIN collections c ON c.model_id = m.id WHERE c.model_id IS NULL"
    )
    assert sql(orphans) == ((0,),)
