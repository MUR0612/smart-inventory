"""Import against real MySQL: preview writes nothing, commit is all or nothing."""

import threading

import pytest

from app.core.errors import DatabaseUnavailable
from app.repositories import models as repository
from app.services.exchange import sessions
from app.services.exchange.importer import ImportService
from support.exchange import Import, csv_file, everything, item_row, statuses, xlsx_file


def seed(client, **values):
    values.setdefault("model_name", "Supra")
    values.setdefault("car_brand_id", client.brand(name="Toyota"))
    values.setdefault("model_manufacturer_id", client.maker(name="Tomica"))
    return client.item(**values)


def counts(item):
    state = item["collection"]
    return state["owned_quantity"], state["preorder_quantity"], state["is_wishlist"]


def fetch(client, item):
    return client.get(f"/models/{item['id']}")


def reasons(row):
    return [reason["code"] for reason in row["reasons"]]


@pytest.mark.tc("TC-IMP-001", "TC-IMP-003")
def test_the_template_is_the_import_format(client):
    template = client.download("/imports/template")
    upload = Import(client, template, "template.xlsx")
    assert [sheet["name"] for sheet in upload.session["sheets"]] == ["Instructions", "Collection", "Reference"]
    assert upload.session["default_sheet"] == "Collection"
    found = upload.look()
    assert found["headers"][:3] == ["car_brand", "origin_country_code", "model_manufacturer"]
    assert len(found["mapping"]) == 25 and found["rows"] == []


@pytest.mark.tc("TC-IMP-002", "TC-IMP-003")
def test_own_headers_are_mapped_by_hand_and_missing_ones_are_named(client):
    data = xlsx_file({"Notes": [["nothing"]], "Mine": [["title"], ["Make", "Maker", "Name"], ["a", "b", "c"]]})
    upload = Import(client, data, "mine.xlsx")
    refused = upload.preview(sheet="Mine", header_row=2)
    assert (refused.status, refused.code) == (400, "INVALID_MAPPING")
    details = refused.json()["error"]["details"]
    assert details["missing"] == ["car_brand", "model_manufacturer", "model_name"]
    assert details["headers"] == ["Make", "Maker", "Name"]
    mapping = {"car_brand": 0, "model_manufacturer": 1, "model_name": 2}
    assert upload.look(sheet="Mine", header_row=2, mapping=mapping)["rows"][0]["values"]["model_name"] == "c"
    for wrong in ({**mapping, "model_name": 3}, {**mapping, "model_name": 1}, {**mapping, "price": 2}):
        assert upload.preview(sheet="Mine", header_row=2, mapping=wrong).code == "INVALID_MAPPING"
    assert upload.preview(sheet="Absent").code == "INVALID_MAPPING"
    assert upload.preview(sheet="Mine", header_row=2, rows=[{"row": 99}]).code == "INVALID_MAPPING"


@pytest.mark.tc("TC-IMP-012", "TC-IMP-013", "TC-IMP-016")
def test_names_are_confirmed_by_the_user_and_nothing_is_written_before_the_commit(client):
    stored = client.brand(name="Toyota")
    before = everything(client)
    upload = Import(
        client,
        csv_file(
            item_row("Supra", tags="JDM; rare"),
            {"car_brand": "Nissan", "model_manufacturer": "Kyosho", "model_name": "R34", "origin_country_code": "JP"},
        ),
    )
    found = upload.look()
    assert statuses(found) == ["needs_resolution", "needs_resolution"]
    brands = {entry["name"]: entry for entry in found["classifications"]["brands"]}
    # An equal name is only a suggestion.
    assert (brands["Toyota"]["status"], brands["Toyota"]["id"], brands["Toyota"]["matched"]) == (
        "suggested", stored, None)  # fmt: skip
    assert brands["Nissan"]["status"] == "unresolved"
    # A new brand must say where it is from, even to say that it is unknown.
    assert upload.preview(brands=[{"name": "Nissan", "create": True}]).status == 422
    choices = {
        "brands": [{"name": "Nissan", "create": True, "origin_country_code": "JP"}, {"name": "Toyota", "id": stored}],
        "manufacturers": [{"name": "Tomica", "create": True}, {"name": "Kyosho", "create": True}],
        "tags": [{"name": "JDM", "create": True}, {"name": "rare", "create": True}],
    }
    assert statuses(upload.look(**choices)) == ["new", "new"]
    assert everything(client) == before
    result = upload.done()
    assert result["created"] == 2 and result["created_entries"] == {"brands": 1, "manufacturers": 2, "tags": 2}
    nissan = next(entry for entry in client.get("/car-brands")["items"] if entry["name"] == "Nissan")
    assert nissan["origin_country_id"] is not None


@pytest.mark.tc("TC-IMP-012", "TC-IMP-023")
def test_only_the_names_of_confirmed_rows_are_created(client):
    upload = Import(client, csv_file(item_row("A", tags="keep"), item_row("B", car_brand="Other", tags="drop")))
    upload.creating()
    result = upload.done(rows=[2])
    assert result["created_entries"] == {"brands": 1, "manufacturers": 1, "tags": 1}
    assert [entry["name"] for entry in client.get("/car-brands")["items"]] == ["Toyota"]
    assert [entry["name"] for entry in client.get("/tags")["items"]] == ["keep"]


@pytest.mark.tc("TC-IMP-014", "TC-IMP-024")
def test_equal_rows_in_one_file_are_never_added_up(client):
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1), item_row(" SUPRA ", owned_quantity=2)))
    found = upload.creating()
    assert statuses(found) == ["needs_resolution", "needs_resolution"]
    assert found["rows"][0]["reasons"] == [{"code": "DUPLICATE_IN_FILE", "rows": [3]}]
    refused = upload.commit(rows=[2, 3])
    assert (refused.status, refused.code) == (422, "VALIDATION_ERROR")
    assert upload.commit(rows=[]).status == 422
    assert client.count() == 0 and client.get("/car-brands")["total"] == 0
    upload.creating(rows=[{"row": 3, "action": "skip"}])
    assert upload.done()["created"] == 1
    assert client.get("/models")["items"][0]["collection"]["owned_quantity"] == 1


@pytest.mark.tc("TC-IMP-015")
def test_a_potential_duplicate_shows_the_differences_and_needs_a_decision(client):
    item = seed(client, color="red", product_code="T-01", collection={"owned_quantity": 1})
    row = item_row("Supra", color="blue", product_code="T01", owned_quantity=5)
    upload = Import(client, csv_file(row))
    found = upload.creating()
    assert statuses(found) == ["needs_resolution"] and reasons(found["rows"][0]) == ["POTENTIAL_DUPLICATE"]
    (match,) = found["rows"][0]["matches"]
    assert match["model_id"] == item["id"] and "color" in match["differing_fields"]
    assert upload.creating(rows=[{"row": 2, "match_model_id": "999999"}])["rows"][0]["status"] == "error"
    # "It is that item": its identity stays, the quantities are imported.
    found = upload.creating(strategy="snapshot", rows=[{"row": 2, "match_model_id": item["id"]}])
    assert statuses(found) == ["update"] and found["rows"][0]["warnings"][0]["code"] == "IDENTITY_KEPT"
    upload.done()
    after = fetch(client, item)
    assert (after["color"], counts(after)[0], client.count()) == ("red", 5, 1)


@pytest.mark.tc("TC-IMP-015")
def test_similar_rows_need_to_be_confirmed_as_distinct(client):
    upload = Import(client, csv_file(item_row("Supra", color="red"), item_row("Supra")))
    found = upload.creating()
    assert statuses(found) == ["new", "needs_resolution"]
    assert found["rows"][1]["matches"][0]["row"] == 2
    upload.creating(rows=[{"row": 3, "create_distinct": True}])
    assert upload.done()["created"] == 2


ROW = {"owned_quantity": 3, "preorder_quantity": "", "is_wishlist": "false", "notes": "from file", "tags": "new tag"}


def existing_with_data(client):
    collection = {"owned_quantity": 2, "preorder_quantity": 4, "is_wishlist": True, "notes": "kept"}
    return seed(client, collection=collection, tag_ids=[client.tag(name="old tag")], vehicle_category="road")


@pytest.mark.tc("TC-IMP-017")
def test_skip_leaves_an_existing_item_alone(client):
    item = existing_with_data(client)
    upload = Import(client, csv_file(item_row("Supra", **ROW)))
    found = upload.creating()
    assert statuses(found) == ["unchanged"] and found["rows"][0]["changes"] == {}
    assert found["rows"][0]["warnings"] == [{"code": "EXISTING_NOT_CHANGED"}]
    assert upload.done() == {
        "created": 0, "updated": 0, "unchanged": 1,
        "created_entries": {"brands": 0, "manufacturers": 0, "tags": 0},
        "rows": [{"row": 2, "result": "unchanged", "model_id": item["id"]}],
    }  # fmt: skip
    assert fetch(client, item) == item and client.get("/tags")["total"] == 1


@pytest.mark.tc("TC-IMP-017", "TC-IMP-022")
def test_skip_applies_reviewed_details_but_never_quantities(client):
    item = existing_with_data(client)
    upload = Import(client, csv_file(item_row("Supra", **ROW)))
    found = upload.creating(rows=[{"row": 2, "apply_changes": True}])
    changes = found["rows"][0]["changes"]
    assert set(changes) == {"is_wishlist", "notes", "tags"}
    assert changes["notes"] == {"from": "kept", "to": "from file"}
    assert changes["tags"] == {"from": ["old tag"], "to": ["new tag", "old tag"]}
    assert {"code": "NOTES_REPLACED", "field": "notes"} in found["rows"][0]["warnings"]
    upload.done()
    after = fetch(client, item)
    assert counts(after) == (2, 4, False) and after["collection"]["notes"] == "from file"
    assert [tag["name"] for tag in after["tags"]] == ["new tag", "old tag"] and after["revision"] == "2"


@pytest.mark.tc("TC-IMP-018", "TC-IMP-019", "TC-IMP-020", "TC-IMP-011")
@pytest.mark.parametrize(("strategy", "expected"), [("snapshot", (3, 4)), ("incremental", (5, 4))])
def test_counts_replace_or_add_and_blank_cells_keep(client, strategy, expected):
    item = existing_with_data(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=3)))
    upload.creating(strategy=strategy)
    upload.done()
    after = fetch(client, item)
    assert counts(after) == (*expected, True)
    assert after["collection"]["notes"] == "kept" and after["vehicle_category"] == "road"
    assert [tag["name"] for tag in after["tags"]] == ["old tag"]


@pytest.mark.tc("TC-IMP-018", "TC-IMP-011")
def test_an_explicit_zero_and_false_are_applied(client):
    item = existing_with_data(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=0, preorder_quantity=0, is_wishlist="no")))
    upload.creating(strategy="snapshot")
    upload.done()
    assert counts(fetch(client, item)) == (0, 0, False)


@pytest.mark.tc("TC-IMP-019")
def test_adding_beyond_the_largest_quantity_is_a_row_error(client):
    seed(client, collection={"owned_quantity": 2**32 - 1})
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1)))
    found = upload.creating(strategy="incremental")
    assert statuses(found) == ["error"] and reasons(found["rows"][0]) == ["QUANTITY_OVERFLOW"]
    assert upload.commit(rows=[2]).status == 422


@pytest.mark.tc("TC-IMP-021", "TC-IMP-009")
def test_new_items_start_with_zero_false_and_unknown(client):
    upload = Import(client, csv_file(item_row("Supra")))
    upload.creating(strategy="incremental")
    upload.done()
    (item,) = client.get("/models")["items"]
    assert counts(item) == (0, 0, False) and item["is_customized"] is False
    assert item["scale_denominator"] is None and item["collection"]["notes"] is None


@pytest.mark.tc("TC-IMP-010", "TC-IMP-023")
def test_bad_rows_are_reported_and_the_chosen_good_ones_go_in_together(client):
    rows = [
        item_row("A"),
        item_row("B", vehicle_year="98"),
        item_row("C", origin_country_code="ZZ"),
        item_row("", owned_quantity="-1"),
        item_row("D"),
    ]
    upload = Import(client, csv_file(*rows))
    found = upload.creating()
    assert statuses(found) == ["new", "error", "error", "error", "new"]
    assert found["summary"] == {
        "new": 2, "update": 0, "unchanged": 0, "skipped": 0, "error": 3, "needs_resolution": 0}  # fmt: skip
    assert reasons(found["rows"][3]) == ["INVALID_QUANTITY", "REQUIRED"]
    assert upload.commit(rows=[2, 3]).status == 422 and client.count() == 0
    assert upload.done()["created"] == 2


@pytest.mark.tc("TC-IMP-006", "TC-IMP-007")
def test_codes_keep_their_zeros_and_number_cells_must_be_confirmed(client):
    header = ["car_brand", "model_manufacturer", "model_name", "product_code", "race_number"]
    data = xlsx_file({"Collection": [header, ["B", "M", "text", "0012", "07"], ["B", "M", "number", 12, "7"]]})
    upload = Import(client, data, "codes.xlsx")
    found = upload.creating()
    assert statuses(found) == ["new", "needs_resolution"]
    assert found["rows"][1]["warnings"] == [{"code": "NUMERIC_CODE", "field": "product_code"}]
    assert statuses(upload.creating(rows=[{"row": 3, "accept_numeric": True}])) == ["new", "new"]
    upload.creating(rows=[{"row": 3, "product_code": "0013"}])
    upload.done()
    stored = client.get("/models", sort="model_name", direction="asc")["items"]
    assert [(item["model_name"], item["product_code"]) for item in stored] == [("number", "0013"), ("text", "0012")]


@pytest.mark.tc("TC-IMP-027", "TC-IMP-028")
def test_a_session_commits_once_and_a_cancelled_one_is_gone(client):
    item = seed(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=2)))
    upload.creating(strategy="incremental")
    upload.done()
    again = upload.commit(rows=[2])
    assert (again.status, again.code) == (409, "IMPORT_SESSION_CONSUMED")
    assert upload.preview().code == "IMPORT_SESSION_CONSUMED"
    assert counts(fetch(client, item))[0] == 2

    cancelled = Import(client, csv_file(item_row("Supra")))
    cancelled.look()
    assert client.send("GET", cancelled.path).status == 200
    assert client.send("DELETE", cancelled.path).status == 204
    gone = cancelled.commit()
    assert (gone.status, gone.code) == (404, "IMPORT_SESSION_NOT_FOUND")
    assert client.send("DELETE", cancelled.path).status == 404


@pytest.mark.tc("TC-API-013", "TC-IMP-025", "TC-IMP-026")
def test_an_expired_session_and_one_from_before_a_restart_cannot_commit(client, state, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(state.imports.sessions, "_clock", lambda: now[0])
    upload = Import(client, csv_file(item_row("Supra")))
    upload.creating()
    now[0] += sessions.LIFETIME_SECONDS
    late = upload.commit()
    assert (late.status, late.code) == (410, "IMPORT_SESSION_EXPIRED") and client.count() == 0

    upload = Import(client, csv_file(item_row("Supra")))
    upload.creating()
    # Not monkeypatch: undoing it would delete an attribute of a Starlette State instead of restoring it.
    running, state.imports = state.imports, ImportService(state.database)  # what a restarted process has
    try:
        assert upload.commit().code == "IMPORT_SESSION_NOT_FOUND" and client.count() == 0
    finally:
        state.imports = running


@pytest.mark.tc("TC-IMP-028", "TC-IMP-029")
def test_commit_needs_the_token_of_the_latest_preview(client):
    upload = Import(client, csv_file(item_row("Supra"), item_row("Celica")))
    assert upload.commit(rows=[2], token="0" * 64).code == "IMPORT_PREVIEW_STALE"
    first = upload.creating()["token"]
    upload.creating(rows=[{"row": 3, "action": "skip"}])
    assert upload.token != first
    stale = upload.commit(rows=[2], token=first)
    assert (stale.status, stale.code) == (409, "IMPORT_PREVIEW_STALE") and client.count() == 0
    upload.done()


def edit_item(client, item):
    assert client.send("PATCH", f"/models/{item['id']}/wishlist", {
        "expected_revision": item["revision"], "is_wishlist": True}).status == 200  # fmt: skip


def rename_brand(client, _):
    (brand,) = client.get("/car-brands")["items"]
    body = {"expected_updated_at": brand["updated_at"], "name": "Toyota Motor"}
    assert client.send("PATCH", f"/car-brands/{brand['id']}", body).status == 200


def add_the_new_item(client, item):
    client.item(model_name="Celica", car_brand_id=item["car_brand"]["id"],
                model_manufacturer_id=item["model_manufacturer"]["id"])  # fmt: skip


def delete_item(client, item):
    query = {"expected_revision": item["revision"], "confirm": "true"}
    assert client.send("DELETE", f"/models/{item['id']}", **query).status == 204


@pytest.mark.tc("TC-IMP-029", "TC-CON-013", "TC-CON-014", "TC-CON-015")
@pytest.mark.parametrize("meddle", [edit_item, rename_brand, add_the_new_item, delete_item])
def test_a_change_after_the_preview_stops_the_whole_batch(client, meddle):
    item = seed(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1), item_row("Celica")))
    assert statuses(upload.creating(strategy="incremental")) == ["update", "new"]
    meddle(client, item)
    before = everything(client)
    result = upload.commit()
    assert (result.status, result.code) == (409, "IMPORT_PREVIEW_STALE")
    assert everything(client) == before
    # A new preview shows the new truth, and can be committed.
    upload.creating(strategy="incremental")
    upload.done()


@pytest.mark.tc("TC-CON-015")
def test_a_change_between_the_first_read_and_the_locks_is_seen_under_the_locks(client, state, monkeypatch):
    item = seed(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1)))
    upload.creating(strategy="incremental")
    original, seen = ImportService._lock, []

    def late_writer(locks, found):
        # Another request commits after the plan was read and before the rows are locked.
        thread = threading.Thread(target=lambda: seen.append(edit_item(client, item)))
        thread.start()
        thread.join(30)
        original(locks, found)

    monkeypatch.setattr(ImportService, "_lock", staticmethod(late_writer))
    assert upload.commit().code == "IMPORT_PREVIEW_STALE"
    assert seen == [None] and counts(fetch(client, item)) == (0, 0, True)


@pytest.mark.tc("TC-CON-011", "TC-IMP-023")
@pytest.mark.parametrize("step", ["add_models", "add_states", "add_links", "change_model", "change_state"])
def test_a_failure_halfway_leaves_nothing_behind(client, monkeypatch, step):
    seed(client)
    rows = [item_row("Supra", owned_quantity=1), item_row("Celica", tags="t"), item_row("MR2", car_brand="Other")]
    upload = Import(client, csv_file(*rows))
    upload.creating(strategy="incremental")
    before = everything(client)
    original, calls = getattr(repository, step), []

    def failing(*args, **kwargs):
        original(*args, **kwargs)  # the step is done, then the request fails
        calls.append(1)
        raise RuntimeError("injected")

    monkeypatch.setattr(repository, step, failing)
    assert upload.commit().status == 500 and calls
    assert everything(client) == before
    monkeypatch.undo()
    assert upload.done()["created"] == 2  # the same session and preview still hold


@pytest.mark.tc("TC-CON-019", "TC-IMP-028")
def test_an_unknown_commit_outcome_spends_the_session(client, state, monkeypatch):
    item = seed(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1)))
    upload.creating(strategy="incremental")
    original = state.imports._write

    def answer_lost(*args):
        original(*args)
        raise DatabaseUnavailable(outcome="unknown")

    monkeypatch.setattr(state.imports, "_write", answer_lost)
    lost = upload.commit()
    assert lost.status == 503 and lost.json()["error"]["details"]["outcome"] == "unknown"
    assert upload.commit().code == "IMPORT_SESSION_CONSUMED"
    assert counts(fetch(client, item))[0] == 1  # added once, never twice


@pytest.mark.tc("TC-CON-016", "TC-IMP-028")
def test_two_commits_at_once_write_once(client, state, monkeypatch):
    item = seed(client)
    upload = Import(client, csv_file(item_row("Supra", owned_quantity=1)))
    upload.creating(strategy="incremental")
    original, entered, release = state.imports._write, threading.Event(), threading.Event()

    def slow(*args):
        entered.set()
        assert release.wait(20)
        return original(*args)

    monkeypatch.setattr(state.imports, "_write", slow)
    results = []
    first = threading.Thread(target=lambda: results.append(upload.commit()))
    first.start()
    assert entered.wait(20)
    second = upload.commit()
    cancel = client.send("DELETE", upload.path)
    release.set()
    first.join(30)
    assert (second.status, second.code) == (409, "CONCURRENT_OPERATION") and cancel.status == 409
    assert results[0].status == 200 and counts(fetch(client, item))[0] == 1


@pytest.mark.tc("TC-IMP-030", "TC-IMP-032", "TC-SEC-016")
def test_uploads_are_bounded_and_typed(client, state):
    from app.services.exchange.readers import MAX_FILE_BYTES

    at_limit = csv_file(item_row("x", notes="n"))
    at_limit += b"\n" * (MAX_FILE_BYTES - len(at_limit))
    assert client.upload("at-limit.csv", at_limit).status in (201, 413)  # 413 only for the scanned-row limit
    exact = b"a\n" + b'"' + b"x" * 100_000 + b'"\n'
    assert client.upload("big-cell.csv", exact).status == 201
    over = client.upload("over.csv", b"a" * (MAX_FILE_BYTES + 1))
    assert (over.status, over.code) == (413, "FILE_TOO_LARGE")
    far_over = client.upload("far.csv", b"a" * (MAX_FILE_BYTES + 100_000))
    assert (far_over.status, far_over.code) == (413, "FILE_TOO_LARGE")
    assert client.upload("a.json", b"{}").code == "UNSUPPORTED_FILE_TYPE"
    assert client.upload("a.xlsx", b"PK junk").code == "INVALID_FORMAT"
    assert client.upload("a.csv", b"a\n1\n", field="other").status == 422
    assert client.count() == 0


@pytest.mark.tc("TC-IMP-031")
def test_ten_thousand_rows_preview_and_commit(client):
    import time

    client.timeout = 180.0
    rows = [item_row(f"Model {number}", owned_quantity=1, tags="bulk") for number in range(10_000)]
    upload = Import(client, csv_file(*rows))
    assert upload.creating()["summary"]["new"] == 10_000
    started = time.perf_counter()
    upload.look(**{**upload.chosen})
    previewed = time.perf_counter()
    assert upload.done()["created"] == 10_000 and client.count() == 10_000
    committed = time.perf_counter()
    print(f"10k preview {previewed - started:.1f} s, commit {committed - previewed:.1f} s")
    for file_format in ("csv", "json", "xlsx"):
        started = time.perf_counter()
        assert client.download("/exports", format=file_format)
        print(f"10k export {file_format} {time.perf_counter() - started:.1f} s")


@pytest.mark.tc("TC-IMP-018", "TC-IMP-022")
def test_market_category_year_and_customization_notes_reach_new_and_existing_items(client):
    item = seed(client)
    given = {"market_country_code": "JP", "vehicle_category": "race", "release_year": 2001,
             "customization_notes": "n"}  # fmt: skip
    upload = Import(client, csv_file(item_row("Supra", **given), item_row("Celica", **given)))
    found = upload.creating(strategy="snapshot")
    assert found["rows"][0]["changes"]["market_country_code"] == {"from": None, "to": "JP"}
    upload.done()
    stored = client.get("/models")["items"]
    assert len(stored) == 2 and fetch(client, item)["revision"] == "2"
    for one in stored:
        assert one["market_country"]["code"] == "JP" and one["vehicle_category"] == "race"
        assert one["release_year"] == 2001 and one["customization_notes"] == "n"


@pytest.mark.tc("TC-IMP-012")
def test_an_existing_name_is_not_taken_without_confirmation(client):
    seed(client)
    upload = Import(client, csv_file(item_row("Celica")))
    found = upload.look()
    assert statuses(found) == ["needs_resolution"] and reasons(found["rows"][0]) == ["UNRESOLVED_NAME"] * 2
    assert upload.commit(rows=[2]).status == 422 and client.count() == 1
    upload.creating()
    assert upload.done()["created"] == 1


@pytest.mark.tc("TC-IMP-029", "TC-CON-015")
def test_renaming_a_hand_picked_name_stops_the_commit(client):
    stored = client.brand(name="Toyota")
    upload = Import(client, csv_file(item_row("Celica", car_brand="Toyota (old spelling)")))
    upload.creating(brands=[{"name": "Toyota (old spelling)", "id": stored}])
    rename_brand(client, None)
    result = upload.commit()
    assert (result.status, result.code) == (409, "IMPORT_PREVIEW_STALE") and client.count() == 0
