"""Cover images over the API and on real MySQL (API_SPEC AMD-09, DATA_MODEL Cover images)."""

import hashlib
import io
import threading
from concurrent.futures import ThreadPoolExecutor

import pymysql
import pytest
from PIL import Image

from app.core.errors import DatabaseUnavailable
from app.db.uow import Transaction
from app.services import covers as service
from app.services.mutations import MutationService
from support import mysql
from support.asgi import ORIGIN, call
from support.exchange import Import, csv_file
from support.pictures import BLUE, GREEN, RED, corners, encoded, noise, plain

NOT_FOUND = (404, "COVER_NOT_FOUND")
STALE = (409, "STALE_DATA_VERSION")


def outcome(result) -> tuple:
    return result.status, result.code


def rows(sql) -> dict[int, tuple]:
    found = sql("SELECT model_id, content, digest, width, height, created_at FROM model_covers")
    return {row[0]: row[1:] for row in found}


def pair(client, source_cover=None, target_cover=None) -> tuple:
    """Two items of one brand and maker, with the given covers."""
    names = {"car_brand_id": client.brand(), "model_manufacturer_id": client.maker()}
    found = []
    for name, cover in (("source", source_cover), ("target", target_cover)):
        item = client.item(**names, model_name=name, collection={"owned_quantity": 2})
        found.append(client.with_cover(item, cover) if cover else item)
    return tuple(found)


def merge_body(source, target, **changes) -> dict:
    return {
        "expected_revision": source["revision"],
        "target_id": target["id"],
        "target_expected_revision": target["revision"],
        "confirm": True,
        "collection": {"owned_quantity": 4, "preorder_quantity": 0, "is_wishlist": False, "notes": None},
        "tag_ids": [],
        **changes,
    }


@pytest.mark.tc("AC-01-1", "AC-01-19")
def test_upload_read_replace_and_remove(client, sql):
    item = client.item()
    assert item["cover"] is None and client.get("/models")["items"][0]["cover"] is None
    seen = set()
    for number, kind in enumerate(("JPEG", "PNG", "WEBP"), start=2):
        result = client.put_cover(item, encoded(corners(400, 300 + number), kind), f"image/{kind.lower()}")
        assert result.status == 200, result.body
        item = result.json()
        cover = item["cover"]
        assert item["revision"] == str(number) and (cover["width"], cover["height"]) == (400, 300 + number)
        assert item == client.get(f"/models/{item['id']}") == client.get("/models")["items"][0]
        seen.add(cover["digest"])
        picture = client.get_cover(item)
        assert (picture.status, picture.header("content-type")) == (200, "image/jpeg")
        assert hashlib.sha256(picture.body).hexdigest() == cover["digest"]
        assert (picture.header("etag"), picture.header("cache-control")) == (
            f'"{cover["digest"]}"',
            "private, no-cache",
        )
        assert picture.header("x-content-type-options") == "nosniff"
        assert "img-src 'self'" in picture.header("content-security-policy")
        assert Image.open(io.BytesIO(picture.body)).size == (400, 300 + number)
    assert len(seen) == 3 and len(rows(sql)) == 1
    removed = client.delete_cover(item)
    assert removed.status == 200 and removed.json()["cover"] is None and removed.json()["revision"] == "5"
    assert rows(sql) == {}
    again = client.delete_cover(removed.json())
    assert outcome(again) == NOT_FOUND and client.get(f"/models/{item['id']}")["revision"] == "5"


@pytest.mark.tc("AC-01-15", "AC-01-19")
def test_a_picture_is_only_given_for_its_own_digest(client):
    first = client.with_cover(client.item(), plain(RED))
    old = first["cover"]["digest"]
    second = client.with_cover(first, plain(BLUE))
    etag = f'"{second["cover"]["digest"]}"'
    assert outcome(client.get_cover(second, old)) == NOT_FOUND
    assert outcome(client.get_cover(second, old, if_none_match=f'"{old}"')) == NOT_FOUND
    for given in (etag, f"W/{etag}", f'"x", {etag}', "*"):
        unchanged = client.get_cover(second, if_none_match=given)
        assert (unchanged.status, unchanged.body, unchanged.header("etag")) == (304, b"", etag)
        assert unchanged.header("cache-control") == "private, no-cache"
    assert client.get_cover(second, if_none_match=f'"{old}"').status == 200
    assert client.delete_cover(second).status == 200
    gone = client.get_cover(second, if_none_match=etag)
    assert outcome(gone) == NOT_FOUND and gone.header("cache-control") == "no-store"
    missing = client.send("GET", f"/models/999999/cover?v={old}")
    assert outcome(missing) == (404, "MODEL_NOT_FOUND")
    for wrong in ("", "v=", f"v={old[:-1]}", f"v={old.upper()}", f"v={old}0", "v=../../etc/passwd"):
        refused = client.send("GET", f"/models/{second['id']}/cover?{wrong}")
        assert outcome(refused) == (422, "VALIDATION_ERROR") and refused.header("cache-control") == "no-store"


@pytest.mark.tc("AC-01-3", "AC-01-5")
def test_refused_uploads_change_nothing(client, state, sql):
    item = client.with_cover(client.item(), plain(RED))
    before = rows(sql), client.get(f"/models/{item['id']}")
    frames = [Image.new("RGB", (40, 40), colour) for colour in (RED, GREEN)]
    cases = [
        (b"<svg/>", "image/jpeg", (415, "UNSUPPORTED_FILE_TYPE")),
        (b"<svg/>", "image/svg+xml", (415, "UNSUPPORTED_FILE_TYPE")),
        (plain(), "image/heic", (415, "UNSUPPORTED_FILE_TYPE")),
        (plain(), "image/png", (415, "UNSUPPORTED_FILE_TYPE")),
        (plain(), "application/json", (415, "UNSUPPORTED_FILE_TYPE")),
        (plain(), "multipart/form-data; boundary=x", (415, "UNSUPPORTED_FILE_TYPE")),
        (b"", "image/jpeg", (415, "UNSUPPORTED_FILE_TYPE")),
        (encoded(noise(300, 300))[:5000], "image/jpeg", (422, "INVALID_IMAGE")),
        (encoded(frames[0], "PNG", save_all=True, append_images=frames[1:]), "image/png", (422, "INVALID_IMAGE")),
    ]
    for data, content_type, expected in cases:
        assert outcome(client.put_cover(item, data, content_type)) == expected, content_type
    # Too large: declared, not declared, and declared smaller than what is then sent.
    too_large = (413, "FILE_TOO_LARGE")
    limit = 20 * 1024 * 1024
    declared = client.put_cover(item, b"", length=str(limit + 1), chunks=[b"x"])
    assert outcome(declared) == too_large and declared.chunks_read == 0
    chunks = [b"\xff\xd8\xff" + b"\0" * (4 * 1024 * 1024)] * 8
    for length in (None, "100"):
        streamed = client.put_cover(item, b"", length=length, chunks=list(chunks))
        assert outcome(streamed) == too_large and streamed.chunks_read == 5
    # The client is gone after half of a picture that would be good.
    picture = plain(BLUE)
    client.put_cover(item, picture, chunks=[picture[: len(picture) // 2], None])
    assert state.covers._places._value == service.MAX_UPLOADS
    # Exactly the limit passes the size check, and is a damaged file.
    full = b"\xff\xd8\xff" + b"\0" * (limit - 3)
    assert outcome(client.put_cover(item, full)) == (422, "INVALID_IMAGE")
    wrong_origin = call(
        client.app,
        "PUT",
        f"/api/v1/models/{item['id']}/cover?expected_revision={item['revision']}",
        {"origin": "https://evil.example", "content-type": "image/jpeg", "content-length": "3"},
        [b"abc"],
    )
    assert outcome(wrong_origin) == (403, "REQUEST_ORIGIN_NOT_ALLOWED")
    assert (rows(sql), client.get(f"/models/{item['id']}")) == before


@pytest.mark.tc("AC-01-3")
def test_only_this_one_route_takes_a_picture(client):
    item = client.item()
    headers = {"origin": ORIGIN, "content-type": "image/jpeg", "content-length": "3"}
    for method, path in (("POST", "/models"), ("PUT", f"/models/{item['id']}"), ("POST", f"/models/{item['id']}/cover"),
                         ("PUT", f"/models/{item['id']}/cover/x"), ("PATCH", f"/models/{item['id']}")):  # fmt: skip
        result = call(client.app, method, f"/api/v1{path}", headers, [b"abc"])
        assert (result.status, result.chunks_read) == (415, 0), (method, path)


@pytest.mark.tc("AC-01-6", "AC-01-20")
def test_revisions_and_unchanged_content(client, sql):
    item = client.item()
    first = client.with_cover(item, plain(RED))
    before = rows(sql)
    for result in (client.put_cover(item, plain(BLUE)), client.put_cover(item, plain(RED)), client.delete_cover(item)):
        assert outcome(result) == STALE and result.json()["error"]["details"]["current_revision"] == "2"
    same = client.put_cover(first, plain(RED))
    assert same.status == 200 and same.json() == first
    # The same picture in another file gives the same stored bytes.
    assert client.put_cover(first, encoded(Image.open(io.BytesIO(plain(RED))), "PNG"), "image/png").json() == first
    assert rows(sql) == before
    unknown = {"id": "999999", "revision": "1"}
    for result in (client.put_cover(unknown, plain()), client.delete_cover(unknown)):
        assert outcome(result) == (404, "MODEL_NOT_FOUND")
    unconfirmed = client.send("DELETE", f"/models/{item['id']}/cover", expected_revision=first["revision"])
    assert outcome(unconfirmed) == (422, "VALIDATION_ERROR") and rows(sql) == before


@pytest.mark.tc("AC-01-6")
def test_two_replacements_of_one_revision(client, sql):
    item = client.with_cover(client.item(), plain(GREEN))
    for _ in range(5):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda colour: client.put_cover(item, plain(colour)), (RED, BLUE)))  # noqa: B023
        assert sorted(result.status for result in results) == [200, 409], [result.body for result in results]
        (winner,) = (result.json() for result in results if result.status == 200)
        assert winner == client.get(f"/models/{item['id']}") and int(winner["revision"]) == int(item["revision"]) + 1
        ((stored, digest, *_),) = rows(sql).values()
        assert digest.hex() == winner["cover"]["digest"] == hashlib.sha256(stored).hexdigest()
        item = client.with_cover(winner, plain(GREEN))


@pytest.mark.tc("AC-01-5", "AC-01-7")
def test_failed_and_unknown_commits(client, state, sql, monkeypatch):
    item = client.with_cover(client.item(), plain(RED))
    before = rows(sql)

    def refuse(self):
        raise DatabaseUnavailable()

    real = Transaction.commit
    monkeypatch.setattr(Transaction, "commit", refuse)
    for result in (client.put_cover(item, plain(BLUE)), client.delete_cover(item)):
        assert outcome(result) == (503, "DATABASE_UNAVAILABLE")
        assert result.json()["error"]["details"]["outcome"] == "not_committed"
    assert rows(sql) == before

    commits = []

    def lost_answer(self):
        commits.append(1)
        real(self)
        raise DatabaseUnavailable(outcome="unknown")

    monkeypatch.setattr(Transaction, "commit", lost_answer)
    result = client.put_cover(item, plain(BLUE))
    assert outcome(result) == (503, "DATABASE_UNAVAILABLE") and len(commits) == 1
    assert result.json()["error"]["details"]["outcome"] == "unknown"
    monkeypatch.undo()
    # The server did not try again; reading the item shows what happened.
    after = client.get(f"/models/{item['id']}")
    assert int(after["revision"]) == int(item["revision"]) + 1 and after["cover"] != item["cover"]


@pytest.mark.tc("AC-01-8")
def test_what_keeps_a_cover_and_what_removes_it(client, sql):
    item = client.with_cover(client.item(collection={"owned_quantity": 1}), plain(RED))
    cover, before = item["cover"], rows(sql)
    steps = [
        ("PATCH", "quantities", {"owned_quantity": 0}),
        ("PATCH", "wishlist", {"is_wishlist": True}),
        ("POST", "preorder", {"quantity": 2}),
        ("POST", "receive", {"quantity": 1}),
        ("POST", "cancel-preorder", {"quantity": 1}),
        ("POST", "purchase", {"quantity": 1}),
    ]
    for method, path, body in steps:
        body = {"expected_revision": item["revision"], **body}
        result = client.send(method, f"/models/{item['id']}/{path}", body)
        assert result.status == 200, result.body
        item = result.json()
        assert item["cover"] == cover
    item = client.edit(item, model_name="renamed").json()
    assert item["cover"] == cover and rows(sql) == before
    path = f"/models/{item['id']}"
    assert client.send("DELETE", path, expected_revision=item["revision"], confirm="true").status == 204
    assert rows(sql) == {}


@pytest.mark.tc("AC-01-9")
@pytest.mark.parametrize(
    ("source_cover", "target_cover", "wanted", "side"),
    [
        (None, None, None, None),
        (None, None, "target", 422),
        (None, None, "source", 422),
        (None, BLUE, None, "target"),
        (None, BLUE, "target", "target"),
        (None, BLUE, "source", 422),
        (RED, None, None, "source"),
        (RED, None, "source", "source"),
        (RED, None, "target", 422),
        (RED, BLUE, None, "target"),
        (RED, BLUE, "target", "target"),
        (RED, BLUE, "source", "source"),
    ],
)
def test_the_cover_of_a_merged_item(client, sql, source_cover, target_cover, wanted, side):
    source, target = pair(client, source_cover and plain(source_cover), target_cover and plain(target_cover))
    before = rows(sql)
    choice = {} if wanted is None else {"cover_from": wanted}
    preview = client.send("POST", f"/models/{source['id']}/merge/preview", {"target_id": target["id"], **choice})
    if side == 422:
        committed = client.send(
            "POST", f"/models/{source['id']}/merge", {**merge_body(source, target), **choice, "confirmation": "0" * 64}
        )
        for result in (preview, committed):
            assert outcome(result) == (422, "VALIDATION_ERROR")
            assert result.json()["error"]["details"]["fields"][0]["loc"] == ["body", "cover_from"]
        assert rows(sql) == before
        return
    found = preview.json()
    assert found["cover_conflict"] is (source_cover is not None and target_cover is not None)
    assert found["proposed"]["cover_from"] == ("target" if target_cover else "source" if source_cover else None)
    assert (found["source"]["cover"], found["target"]["cover"]) == (source["cover"], target["cover"])
    merged = client.merge(source["id"], merge_body(source, target, **choice))
    assert merged.status == 200, merged.body
    kept = {"source": source, "target": target}[side]["cover"] if side else None
    assert merged.json()["cover"] == kept
    kept_row = {None: {}, "source": before.get(int(source["id"])), "target": before.get(int(target["id"]))}[side]
    assert rows(sql) == ({int(target["id"]): kept_row} if side else {})


@pytest.mark.tc("AC-01-9")
def test_the_confirmation_covers_the_choice(client, sql):
    source, target = pair(client, plain(RED), plain(BLUE))
    path = f"/models/{source['id']}/merge"
    body = merge_body(source, target)
    before = rows(sql)

    def confirmation(**choice):
        chosen = {name: body[name] for name in ("target_id", "collection", "tag_ids")}
        return client.send("POST", f"{path}/preview", {**chosen, **choice}).json()["confirmation"]

    by_default, for_source = confirmation(), confirmation(cover_from="source")
    assert by_default == confirmation(cover_from="target") != for_source
    for given, choice in (
        (by_default, {"cover_from": "source"}),
        (for_source, {}),
        (for_source, {"cover_from": "target"}),
    ):
        refused = client.send("POST", path, {**body, **choice, "confirmation": given})
        assert outcome(refused) == (409, "CONFIRMATION_MISMATCH")
    assert outcome(client.send("POST", f"{path}/preview", {"target_id": target["id"], "cover_from": "both"}))[0] == 422
    assert rows(sql) == before
    changed = client.with_cover(target, plain(GREEN))
    refused = client.send("POST", path, {**body, "confirmation": by_default})
    assert outcome(refused) == STALE and refused.json()["error"]["details"]["model_id"] == target["id"]
    assert client.get(f"/models/{target['id']}") == changed


@pytest.mark.tc("AC-01-9")
def test_a_failed_merge_loses_no_cover(client, sql, monkeypatch):
    source, target = pair(client, plain(RED), plain(BLUE))
    before = rows(sql)

    def refuse(self):
        raise DatabaseUnavailable()

    monkeypatch.setattr(Transaction, "commit", refuse)
    assert client.merge(source["id"], merge_body(source, target, cover_from="source")).status == 503
    monkeypatch.undo()
    assert rows(sql) == before and client.get(f"/models/{source['id']}") == source


@pytest.mark.tc("AC-01-9")
def test_a_confirmation_ends_with_the_application_and_with_the_database(client, state, sql, monkeypatch):
    """S1: the drill of scripts/run_tests.py shows the same with a real restore and switch."""
    source, target = pair(client)
    chosen = {name: merge_body(source, target)[name] for name in ("target_id", "collection", "tag_ids")}
    given = client.send("POST", f"/models/{source['id']}/merge/preview", chosen).json()["confirmation"]
    customized = client.item(is_customized=True)
    move = {"quantity": 1, "target_id": customized["id"]}
    moving = client.send("POST", f"/models/{source['id']}/customize/preview", move).json()["confirmation"]
    move |= {
        "expected_revision": source["revision"],
        "target_expected_revision": customized["revision"],
        "confirm": True,
    }

    def both_refused():
        for path, body in (("merge", merge_body(source, target, confirmation=given)),
                           ("customize", {**move, "confirmation": moving})):  # fmt: skip
            refused = client.send("POST", f"/models/{source['id']}/{path}", body)
            assert outcome(refused) == (409, "CONFIRMATION_MISMATCH"), path
        assert client.get(f"/models/{source['id']}") == source and client.get(f"/models/{target['id']}") == target

    with monkeypatch.context() as patch:  # another run of the application on the same database
        patch.setattr(state.mutations, "_run", MutationService(state.database)._run)
        both_refused()
    with monkeypatch.context() as patch:  # the same run, on another database server
        patch.setattr("app.repositories.system.server_identity", lambda connection: "another")
        both_refused()
    merged = client.send("POST", f"/models/{source['id']}/merge", merge_body(source, target, confirmation=given))
    assert merged.status == 200, merged.body


@pytest.mark.tc("AC-01-10")
def test_customizing_copies_no_cover(client, sql):
    source, existing = client.with_cover(client.item(collection={"owned_quantity": 2}), plain(RED)), None
    existing = client.with_cover(client.item(is_customized=True), plain(BLUE))
    before = rows(sql)
    body = {
        "expected_revision": source["revision"],
        "quantity": 1,
        "target_id": existing["id"],
        "target_expected_revision": existing["revision"],
        "confirm": True,
    }
    moved = client.customize(source["id"], body).json()
    assert (moved["source"]["cover"], moved["target"]["cover"]) == (source["cover"], existing["cover"])
    new = {"car_brand_id": source["car_brand"]["id"], "model_manufacturer_id": source["model_manufacturer"]["id"],
           "model_name": "newly customized", "is_customized": True}  # fmt: skip
    body = {"expected_revision": moved["source"]["revision"], "quantity": 1, "new_target": new, "confirm": True}
    result = client.customize(source["id"], body)
    assert result.status == 201, result.body
    after = result.json()
    assert after["target"]["cover"] is None and after["source"]["cover"] == source["cover"]
    assert after["source"]["collection"]["owned_quantity"] == 0 and rows(sql) == before


@pytest.mark.tc("AC-01-11")
def test_import_and_export_leave_covers_alone(client, sql):
    item = client.item(model_name="kept", collection={"owned_quantity": 1})
    item = client.with_cover(item, plain(RED))
    before = rows(sql)
    digest = item["cover"]["digest"]
    for kind in ("csv", "json", "xlsx"):
        data = client.download("/exports", format=kind)
        assert digest.encode() not in data and before[int(item["id"])][0] not in data
    exported = client.get("/exports", format="json")
    assert len(exported["items"][0]) == 25 and "cover" not in exported["items"][0]
    names = item["car_brand"]["name"], item["model_manufacturer"]["name"]
    lines = [
        {"car_brand": names[0], "model_manufacturer": names[1], "model_name": name, "owned_quantity": quantity}
        for name, quantity in (("kept", 5), ("imported", 1))
    ]
    session = Import(client, csv_file(*lines))
    found = session.creating(strategy="snapshot")
    assert sorted(row["status"] for row in found["rows"]) == ["new", "update"], found["rows"]
    session.done()
    items = {found["model_name"]: found for found in client.get("/models")["items"]}
    assert items["kept"]["cover"] == item["cover"] and items["kept"]["revision"] != item["revision"]
    assert items["imported"]["cover"] is None and rows(sql) == before


@pytest.mark.tc("AC-01-21")
def test_one_picture_at_a_time_and_a_bounded_number_waiting(client, state, monkeypatch):
    items = [client.item() for _ in range(service.MAX_UPLOADS + 3)]
    running, highest, entered, release = [0], [0], threading.Event(), threading.Event()
    real = service.to_cover

    def slow(data, content_type):
        running[0] += 1
        highest[0] = max(highest[0], running[0])
        entered.set()
        release.wait(15)
        try:
            return real(data, content_type)
        finally:
            running[0] -= 1

    monkeypatch.setattr(service, "to_cover", slow)
    with ThreadPoolExecutor(len(items)) as pool:
        accepted = [pool.submit(client.put_cover, item, plain()) for item in items[: service.MAX_UPLOADS]]
        assert entered.wait(10)
        while state.covers._places._value:
            pass
        for item in items[service.MAX_UPLOADS :]:
            refused = client.put_cover(item, plain())
            assert outcome(refused) == (409, "CONCURRENT_OPERATION")
            assert refused.json()["error"]["details"]["outcome"] == "not_committed"
        assert client.get("/overview")["item_count"] == len(items)  # everything else still answers
        assert client.add("/tags", name="while waiting")["id"]
        release.set()
        assert [future.result().status for future in accepted] == [200] * service.MAX_UPLOADS
    assert highest[0] == 1 and state.covers._places._value == service.MAX_UPLOADS
    assert client.get(f"/models/{items[-1]['id']}") == items[-1]


@pytest.mark.tc("AC-01-25")
def test_other_queries_never_read_the_content(client, state, monkeypatch):
    from sqlalchemy import event

    first = client.with_cover(client.item(tuner="HKS", collection={"owned_quantity": 1}), plain(RED))
    statements = []
    engine = state.database._engine
    event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    paths = ("/models", f"/models/{first['id']}", "/models?q=Model&tuner=HKS", "/overview",
                 "/overview?include_distributions=true", "/tuners",
             "/exports?format=json", "/exports?format=csv")  # fmt: skip
    for path in paths:
        assert client.send("GET", path).status == 200
    second = client.item()
    preview = client.send("POST", f"/models/{first['id']}/merge/preview", {"target_id": second["id"]})
    assert preview.status == 200 and client.edit(first, model_name="other").status == 200
    assert len(statements) > 10 and not [text for text in statements if "content" in text.lower()]
    assert any("model_covers.digest" in text for text in statements)
    assert client.get_cover(first).status == 200 and "model_covers.content" in statements[-1]


@pytest.mark.tc("AC-01-2")
def test_the_table_refuses_what_the_service_would_never_store(client, sql):
    model = int(client.item()["id"])
    insert = "INSERT INTO model_covers (model_id, content, digest, width, height) VALUES (%s, %s, %s, %s, %s)"
    digest = b"d" * 32
    refused = ((model, b"", digest, 1, 1), (model, b"x" * 524289, digest, 1, 1), (model, b"x", digest, 0, 1),
                   (model, b"x", digest, 1281, 1), (model, b"x", digest, 1, 1281),
               (999999, b"x", digest, 1, 1))  # fmt: skip
    for values in refused:
        with pytest.raises(pymysql.err.MySQLError) as caught:
            sql(insert, *values)
        assert caught.value.args[0] in (3819, 1452)
    sql(insert, model, b"x" * 524288, digest, 1280, 1280)
    with pytest.raises(pymysql.err.IntegrityError):
        sql(insert, model, b"y", digest, 1, 1)


@pytest.mark.tc("AC-01-12")
def test_the_check_after_a_restore_finds_changed_content(client, sql, monkeypatch, capsys):
    from app import verify_data

    client.with_cover(client.item(), plain(RED))
    assert verify_data.main() == 0 and '"damaged_covers": 0' in capsys.readouterr().out
    with mysql.raw_connect(mysql.app_settings()) as connection:
        mysql.query(connection, "UPDATE model_covers SET content = CONCAT(content, 'x')")
    assert verify_data.main() == 1 and '"damaged_covers": 1' in capsys.readouterr().out
