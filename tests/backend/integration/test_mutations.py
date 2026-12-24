"""M2.06: merge and customize on the real database."""

import pytest

from app.repositories import models as repository
from app.services.mutations import MutationService
from app.services.transitions import MAX_QUANTITY


def same_maker(client, **values):
    """Two different items that share brand and maker."""
    brand, maker = client.brand(), client.maker()
    common = {"car_brand_id": brand, "model_manufacturer_id": maker}
    return [client.item(**common, **{**values, "color": color}) for color in ("Red", "Blue")]


def proposal(client, source, target):
    result = client.send("POST", f"/models/{source['id']}/merge/preview", {"target_id": target["id"]})
    assert result.status == 200, result.body
    return result.json()


def merge_body(source, target, **changes):
    state = {"owned_quantity": 0, "preorder_quantity": 0, "is_wishlist": False, "notes": None}
    body = {
        "expected_revision": source["revision"],
        "target_id": target["id"],
        "target_expected_revision": target["revision"],
        "confirm": True,
        "collection": state,
        "tag_ids": [],
    }
    return {**body, **changes}


def merge(client, source, body):
    return client.merge(source["id"], body)


def move(client, source, **body):
    body = {"expected_revision": source["revision"], "confirm": True, **body}
    return client.customize(source["id"], body)


def new_target(source, **values):
    """The identity of the source, customized, plus what the caller changes."""
    return {
        "car_brand_id": source["car_brand"]["id"],
        "model_manufacturer_id": source["model_manufacturer"]["id"],
        "model_name": source["model_name"],
        "color": source["color"],
        **values,
    }


def snapshot(sql):
    return (
        sql("SELECT id, revision, identity_key FROM diecast_models ORDER BY id"),
        sql("SELECT model_id, owned_quantity, preorder_quantity, is_wishlist, notes FROM collections ORDER BY 1"),
        sql("SELECT model_id, tag_id FROM diecast_model_tags ORDER BY 1, 2"),
    )


def pair(client):
    tags = [client.tag(), client.tag(), client.tag()]
    brand, maker = client.brand(), client.maker()
    common = {"car_brand_id": brand, "model_manufacturer_id": maker, "model_name": "Same"}
    source = client.item(
        **common,
        color="Red",
        tag_ids=tags[:2],
        collection={"owned_quantity": 2, "preorder_quantity": 1, "is_wishlist": True, "notes": "from source"},
    )
    target = client.item(
        **common, color="Blue", tag_ids=tags[1:], collection={"owned_quantity": 5, "notes": "from target"}
    )
    return source, target, tags


@pytest.mark.tc("TC-MUT-010", "TC-MUT-011", "TC-MUT-013", "TC-MUT-016")
def test_merge_preview_proposes_and_writes_nothing(client, sql):
    source, target, tags = pair(client)
    before = snapshot(sql)
    preview = proposal(client, source, target)
    assert snapshot(sql) == before
    assert (preview["source"], preview["target"]) == (source, target)
    assert preview["proposed"] == {
        "owned_quantity": 7,
        "preorder_quantity": 1,
        "is_wishlist": True,
        "notes": "from target",
        "tag_ids": sorted(tags),
        "cover_from": None,
    }
    assert (preview["quantity_overflow"], preview["notes_conflict"], preview["differing_fields"]) == (
        False,
        True,
        ["color"],
    )


@pytest.mark.tc("TC-MUT-011", "TC-MUT-012", "TC-MUT-013")
def test_merge_stores_the_confirmed_values_and_removes_the_source(client, sql):
    source, target, tags = pair(client)
    state = {"owned_quantity": 6, "preorder_quantity": 1, "is_wishlist": True, "notes": "from target\nfrom source"}
    result = merge(client, source, merge_body(source, target, collection=state, tag_ids=tags))
    assert result.status == 200, result.body
    merged = result.json()
    assert (merged["id"], merged["color"], merged["revision"]) == (target["id"], "Blue", "2")
    assert merged["collection"] == state
    assert sorted(tag["id"] for tag in merged["tags"]) == sorted(tags)
    assert client.send("GET", f"/models/{source['id']}").code == "MODEL_NOT_FOUND"
    assert client.count() == 1
    assert sql("SELECT COUNT(*) FROM collections") == ((1,),)
    assert sql("SELECT COUNT(*) FROM diecast_model_tags") == ((3,),)


@pytest.mark.tc("TC-MUT-012")
def test_merge_can_drop_every_tag_and_note(client):
    source, target, _ = pair(client)
    merged = merge(client, source, merge_body(source, target)).json()
    assert (merged["tags"], merged["collection"]["notes"], merged["revision"]) == ([], None, "2")


@pytest.mark.tc("TC-MUT-014", "TC-SUP-M206-001")
def test_an_item_cannot_be_both_sides(client, sql):
    item = client.item(collection={"owned_quantity": 3})
    before = snapshot(sql)
    for result in (
        client.send("POST", f"/models/{item['id']}/merge/preview", {"target_id": item["id"]}),
        merge(client, item, merge_body(item, item)),
        move(client, item, quantity=1, target_id=item["id"], target_expected_revision=item["revision"]),
        client.send("POST", f"/models/{item['id']}/customize/preview", {"quantity": 1, "target_id": item["id"]}),
    ):
        assert (result.status, result.code) == (422, "INVALID_MERGE_TARGET")
    assert snapshot(sql) == before


@pytest.mark.tc("TC-MUT-015", "TC-CON-013", "TC-API-011")
def test_refused_merges_change_nothing(client, sql):
    source, target, _ = pair(client)
    before = snapshot(sql)
    missing = {"id": "999999", "revision": "1"}
    full = {"owned_quantity": MAX_QUANTITY + 1, "preorder_quantity": 0, "is_wishlist": False, "notes": None}
    cases = (
        (source, merge_body(source, target, expected_revision="9"), "STALE_DATA_VERSION"),
        (source, merge_body(source, target, target_expected_revision="9"), "STALE_DATA_VERSION"),
        (source, merge_body(source, missing), "MODEL_NOT_FOUND"),
        (missing, merge_body(missing, target), "MODEL_NOT_FOUND"),
        (source, merge_body(source, target, tag_ids=[999999]), "REFERENCE_NOT_FOUND"),
        (source, merge_body(source, target, collection=full), "VALIDATION_ERROR"),
        (source, merge_body(source, target, confirm=False), "VALIDATION_ERROR"),
        (source, merge_body(source, target, confirm=1), "VALIDATION_ERROR"),
        (source, merge_body(source, target, collection={"owned_quantity": 1}), "VALIDATION_ERROR"),
    )
    for item, body, code in cases:
        assert merge(client, item, body).code == code, (body, code)
        assert snapshot(sql) == before
    body = merge_body(source, target, target_expected_revision="9")
    details = merge(client, source, body).json()["error"]["details"]
    assert details == {"current_revision": "1", "model_id": target["id"]}


@pytest.mark.tc("TC-MUT-015")
def test_a_default_sum_that_does_not_fit_is_announced(client):
    source, target = same_maker(client, collection={"owned_quantity": MAX_QUANTITY})
    preview = proposal(client, source, target)
    assert preview["quantity_overflow"] is True
    assert preview["proposed"]["owned_quantity"] == 2 * MAX_QUANTITY


@pytest.mark.tc("TC-CON-013", "TC-MUT-016")
def test_a_change_after_the_preview_needs_a_new_preview(client, sql):
    source, target = same_maker(client)
    proposal(client, source, target)
    assert client.edit(target, edition="Changed meanwhile").status == 200
    before = snapshot(sql)
    assert merge(client, source, merge_body(source, target)).code == "STALE_DATA_VERSION"
    assert snapshot(sql) == before


@pytest.mark.tc("TC-CON-010", "TC-CON-012")
@pytest.mark.parametrize("step", ["change_state", "unlink_tags", "link_tags", "remove"])
def test_a_failure_inside_a_merge_rolls_back_everything(client, monkeypatch, sql, step):
    source, target, tags = pair(client)
    before = snapshot(sql)
    original = getattr(repository, step)

    def fail_after(*args):
        original(*args)
        raise RuntimeError("injected")

    monkeypatch.setattr(repository, step, fail_after)
    assert merge(client, source, merge_body(source, target, tag_ids=tags[:1])).status == 500
    monkeypatch.undo()
    assert snapshot(sql) == before


@pytest.mark.tc("TC-MUT-005", "TC-MUT-007", "TC-MUT-009", "TC-CRUD-010")
def test_units_move_to_a_new_customized_item(client):
    tag = client.tag()
    source = client.item(
        color="Red", collection={"owned_quantity": 3, "preorder_quantity": 2, "is_wishlist": True, "notes": "mine"}
    )
    target_fields = new_target(source, customization_notes="repainted", notes="built by me", tag_ids=[tag])
    result = move(client, source, quantity=3, new_target=target_fields)
    assert result.status == 201, result.body
    after, target = result.json()["source"], result.json()["target"]
    assert result.header("location") == f"/api/v1/models/{target['id']}"
    assert after["collection"] == {**source["collection"], "owned_quantity": 0}
    assert (after["revision"], after["is_customized"]) == ("2", False)
    assert (target["revision"], target["is_customized"], target["customization_notes"]) == ("1", True, "repainted")
    assert target["collection"] == {
        "owned_quantity": 3,
        "preorder_quantity": 0,
        "is_wishlist": False,
        "notes": "built by me",
    }
    assert [entry["id"] for entry in target["tags"]] == [tag]
    assert client.count() == 2


@pytest.mark.tc("TC-MUT-006", "TC-MUT-009")
def test_units_move_to_an_existing_customized_item(client):
    source = client.item(collection={"owned_quantity": 3, "preorder_quantity": 1, "is_wishlist": True})
    target = client.item(is_customized=True, collection={"owned_quantity": 1, "preorder_quantity": 4})
    body = {"quantity": 2, "target_id": target["id"], "target_expected_revision": target["revision"]}
    result = move(client, source, **body)
    assert result.status == 200, result.body
    after, grown = result.json()["source"], result.json()["target"]
    assert after["collection"] == {**source["collection"], "owned_quantity": 1}
    assert grown["collection"] == {**target["collection"], "owned_quantity": 3}
    assert (after["revision"], grown["revision"]) == ("2", "2")


@pytest.mark.tc("TC-MUT-008", "TC-MUT-015", "TC-API-011")
def test_refused_transfers_change_nothing(client, sql):
    source = client.item(color="Red", collection={"owned_quantity": 2})
    custom = client.item(is_customized=True, collection={"owned_quantity": MAX_QUANTITY})
    plain = client.item()
    before = snapshot(sql)

    def existing(target, **changes):
        return {"quantity": 1, "target_id": target["id"], "target_expected_revision": target["revision"], **changes}

    cases = (
        ({"quantity": 3, "new_target": new_target(source)}, "INSUFFICIENT_OWNED_QUANTITY"),
        (existing(custom), "QUANTITY_OVERFLOW"),
        (existing(plain), "INVALID_MERGE_TARGET"),
        (existing(custom, target_expected_revision="9"), "STALE_DATA_VERSION"),
        (existing(custom, expected_revision="9"), "STALE_DATA_VERSION"),
        (existing({"id": "999999", "revision": "1"}), "MODEL_NOT_FOUND"),
        ({"quantity": 1, "new_target": new_target(source, tag_ids=[999999])}, "REFERENCE_NOT_FOUND"),
        ({"quantity": 1, "new_target": new_target(source, car_brand_id=999999)}, "REFERENCE_NOT_FOUND"),
        ({"quantity": 1, "new_target": new_target(source, model_manufacturer_id=999999)}, "REFERENCE_NOT_FOUND"),
        ({"quantity": 1, "new_target": new_target(source, market_country_id=999999)}, "REFERENCE_NOT_FOUND"),
        ({"quantity": 1, "new_target": new_target(source, is_customized=False)}, "VALIDATION_ERROR"),
        ({"quantity": 1}, "VALIDATION_ERROR"),
        ({"quantity": 1, "new_target": new_target(source), "target_id": custom["id"]}, "VALIDATION_ERROR"),
        ({"quantity": 1, "target_id": custom["id"]}, "VALIDATION_ERROR"),
        ({"quantity": 1, "new_target": new_target(source), "confirm": False}, "VALIDATION_ERROR"),
        ({"quantity": 0, "new_target": new_target(source)}, "VALIDATION_ERROR"),
    )
    for body, code in cases:
        assert move(client, source, **body).code == code, (body, code)
        assert snapshot(sql) == before


@pytest.mark.tc("TC-MUT-005", "TC-ID-017", "TC-ID-019")
def test_a_new_target_passes_the_duplicate_rules(client, sql):
    source = client.item(color="Red", collection={"owned_quantity": 5})
    first = move(client, source, quantity=1, new_target=new_target(source)).json()
    source = first["source"]
    exact = move(client, source, quantity=1, new_target=new_target(source, customization_notes="only a note"))
    assert exact.code == "DUPLICATE_MODEL"
    similar = new_target(source, edition="Second")
    asked = move(client, source, quantity=1, new_target=similar)
    assert asked.code == "POTENTIAL_DUPLICATE"
    before = snapshot(sql)
    confirmed = {**similar, "confirmed_duplicate_ids": asked.json()["error"]["details"]["match_ids"]}
    preview = client.send(
        "POST", f"/models/{source['id']}/customize/preview", {"quantity": 1, "new_target": confirmed}
    ).json()
    assert (preview["duplicate"]["result"], preview["source_owned_after"], preview["target_owned_after"]) == (
        "potential",
        3,
        1,
    )
    assert snapshot(sql) == before
    assert move(client, source, quantity=1, new_target=confirmed).status == 201


@pytest.mark.tc("TC-MUT-010", "TC-MUT-016")
def test_transfer_preview_of_an_existing_target_writes_nothing(client, sql):
    source = client.item(collection={"owned_quantity": 2})
    target = client.item(is_customized=True, collection={"owned_quantity": 1})
    before = snapshot(sql)
    path = f"/models/{source['id']}/customize/preview"
    preview = client.send("POST", path, {"quantity": 2, "target_id": target["id"]}).json()
    assert (preview["source"], preview["target"], preview["duplicate"]) == (source, target, None)
    assert (preview["source_owned_after"], preview["target_owned_after"]) == (0, 3)
    refused = client.send("POST", path, {"quantity": 3, "target_id": target["id"]})
    assert refused.code == "INSUFFICIENT_OWNED_QUANTITY"
    assert snapshot(sql) == before


@pytest.mark.tc("TC-CON-009")
@pytest.mark.parametrize("step", ["add_state", "link_tags", "change_state"])
def test_a_failure_inside_a_transfer_rolls_back_everything(client, monkeypatch, sql, step):
    source = client.item(color="Red", collection={"owned_quantity": 2})
    before = snapshot(sql)
    original = getattr(repository, step)

    def fail_after(*args):
        original(*args)
        raise RuntimeError("injected")

    monkeypatch.setattr(repository, step, fail_after)
    body = new_target(source, tag_ids=[])
    assert move(client, source, quantity=1, new_target=body).status == 500
    monkeypatch.undo()
    assert snapshot(sql) == before


@pytest.mark.tc("TC-CON-009")
def test_a_failure_after_the_source_of_an_existing_transfer_rolls_back(client, monkeypatch, sql):
    source = client.item(collection={"owned_quantity": 2})
    target = client.item(is_customized=True)
    before = snapshot(sql)
    original, calls = repository.change_state, []

    def fail_on_the_target(*args):
        calls.append(args)
        if len(calls) == 2:
            raise RuntimeError("injected")
        original(*args)

    monkeypatch.setattr(repository, "change_state", fail_on_the_target)
    result = move(client, source, quantity=1, target_id=target["id"], target_expected_revision=target["revision"])
    assert result.status == 500
    monkeypatch.undo()
    assert snapshot(sql) == before


@pytest.mark.tc("TC-SUP-M206-002")
def test_previews_name_what_is_missing(client, sql):
    source = client.item(collection={"owned_quantity": 1})
    before = snapshot(sql)
    gone = client.send("POST", f"/models/{source['id']}/merge/preview", {"target_id": "999999"})
    assert (gone.code, gone.json()["error"]["details"]) == ("MODEL_NOT_FOUND", {"model_id": "999999"})
    body = {"quantity": 1, "new_target": new_target(source, car_brand_id=999999)}
    unknown = client.send("POST", f"/models/{source['id']}/customize/preview", body)
    assert (unknown.code, unknown.json()["error"]["details"]) == ("REFERENCE_NOT_FOUND", {"field": "car_brand_id"})
    assert snapshot(sql) == before


@pytest.mark.tc("TC-CON-004", "TC-DB-016")
def test_the_unique_key_protects_a_transfer_when_the_check_sees_nothing(client, monkeypatch, sql):
    """The duplicate appears after the preview, and the check under lock is switched off."""
    source = client.item(color="Red", collection={"owned_quantity": 2})
    chosen = {"quantity": 1, "new_target": new_target(source)}
    preview = client.send("POST", f"/models/{source['id']}/customize/preview", chosen).json()
    client.item(**new_target(source), is_customized=True)
    before = snapshot(sql)
    monkeypatch.setattr(MutationService, "_refuse_duplicates", lambda *_: None)
    body = {**chosen, "expected_revision": source["revision"], "confirm": True, "confirmation": preview["confirmation"]}
    assert commit(client, source, "customize", body).code == "DUPLICATE_MODEL"
    monkeypatch.undo()
    assert snapshot(sql) == before


def commit(client, source, operation, body):
    """The commit alone, without the preview that the helpers run first."""
    return client.send("POST", f"/models/{source['id']}/{operation}", body)


@pytest.mark.tc("TC-CON-013", "TC-MUT-012", "TC-SUP-M206-003")
def test_a_merge_needs_the_confirmation_of_exactly_these_values(client, sql):
    source, target, tags = pair(client)
    body = merge_body(source, target, tag_ids=tags[:1])
    chosen = {name: body[name] for name in ("target_id", "collection", "tag_ids")}
    path = f"/models/{source['id']}/merge/preview"
    confirmation = client.send("POST", path, chosen).json()["confirmation"]
    proposed = client.send("POST", path, {"target_id": target["id"]}).json()["confirmation"]
    before = snapshot(sql)
    missing = commit(client, source, "merge", body)
    assert missing.code == "VALIDATION_ERROR"
    for changed in (
        {"confirmation": "0" * 64},  # never previewed
        {"confirmation": proposed},  # the proposal was previewed, something else is sent
        {"collection": {**body["collection"], "owned_quantity": 1}},
        {"collection": {**body["collection"], "notes": "other"}},
        {"tag_ids": tags},
    ):
        result = commit(client, source, "merge", {"confirmation": confirmation, **body, **changed})
        assert (result.status, result.code) == (409, "CONFIRMATION_MISMATCH"), changed
        assert snapshot(sql) == before
    edited = client.edit(target, edition="Later").json()
    renewed = {**body, "target_expected_revision": edited["revision"], "confirmation": confirmation}
    assert commit(client, source, "merge", renewed).code == "CONFIRMATION_MISMATCH"  # new revision, old preview
    assert commit(client, source, "merge", {**body, "confirmation": confirmation}).code == "STALE_DATA_VERSION"
    fresh = client.send("POST", path, chosen).json()["confirmation"]
    assert commit(client, source, "merge", {**renewed, "confirmation": fresh}).status == 200


@pytest.mark.tc("TC-CON-013", "TC-SUP-M206-003")
def test_a_transfer_needs_the_confirmation_of_exactly_these_values(client, sql):
    source = client.item(color="Red", collection={"owned_quantity": 5})
    target = client.item(is_customized=True)
    path = f"/models/{source['id']}/customize/preview"
    existing = {"quantity": 2, "target_id": target["id"]}
    described = {"quantity": 2, "new_target": new_target(source)}
    tokens = [client.send("POST", path, chosen).json()["confirmation"] for chosen in (existing, described)]
    before = snapshot(sql)
    base = {"expected_revision": source["revision"], "confirm": True}
    to_target = {**base, **existing, "target_expected_revision": target["revision"], "confirmation": tokens[0]}
    to_new = {**base, **described, "confirmation": tokens[1]}
    for body in (
        {**to_target, "quantity": 3},
        {**to_target, "confirmation": tokens[1]},
        {**to_new, "quantity": 1},
        {**to_new, "new_target": new_target(source, notes="added after the preview")},
    ):
        assert commit(client, source, "customize", body).code == "CONFIRMATION_MISMATCH", body
        assert snapshot(sql) == before
    assert commit(client, source, "customize", to_new).status == 201


@pytest.mark.tc("TC-MUT-011", "TC-SUP-M206-004")
def test_a_tag_union_above_the_limit_must_be_reduced(client):
    tags = [client.tag() for _ in range(51)]
    source, target = same_maker(client)
    source = client.edit(source, tag_ids=tags[:26]).json()
    target = client.edit(target, tag_ids=tags[26:]).json()
    preview = proposal(client, source, target)
    assert (preview["tag_limit_exceeded"], preview["confirmation"]) == (True, None)
    assert len(preview["proposed"]["tag_ids"]) == 51
    assert merge(client, source, merge_body(source, target, tag_ids=tags)).code == "VALIDATION_ERROR"
    result = merge(client, source, merge_body(source, target, tag_ids=tags[:50]))
    assert result.status == 200 and len(result.json()["tags"]) == 50


@pytest.mark.tc("TC-MUT-010", "TC-SUP-M206-002")
def test_previews_refuse_references_that_the_commit_would_refuse(client):
    source = client.item(collection={"owned_quantity": 1})
    target = client.item()
    path = f"/models/{source['id']}/customize/preview"
    for values, field in (({"market_country_id": 999999}, "market_country_id"), ({"tag_ids": [999999]}, "tag_ids")):
        result = client.send("POST", path, {"quantity": 1, "new_target": new_target(source, **values)})
        assert (result.code, result.json()["error"]["details"]) == ("REFERENCE_NOT_FOUND", {"field": field})
    merged = client.send(
        "POST", f"/models/{source['id']}/merge/preview", {"target_id": target["id"], "tag_ids": [999999]}
    )
    assert merged.code == "REFERENCE_NOT_FOUND"


@pytest.mark.tc("TC-SUP-M209-003")
def test_a_preview_from_before_a_restore_confirms_nothing(client, sql):
    """After a restore the same revision can come again with other content. The rewind below is what a restore does."""
    source, target, _ = pair(client)
    chosen = {"target_id": target["id"], "collection": merge_body(source, target)["collection"], "tag_ids": []}
    changed = client.edit(source, edition="before the restore").json()
    bodies = {
        "merge": ({**chosen, "target_expected_revision": target["revision"]}, chosen),
        "customize": ({"quantity": 1, "new_target": new_target(source)},) * 2,
    }
    old = {
        action: client.send("POST", f"/models/{source['id']}/{action}/preview", preview).json()["confirmation"]
        for action, (_, preview) in bodies.items()
    }
    sql("UPDATE diecast_models SET revision = 1, edition = NULL WHERE id = %s", int(source["id"]))
    again = client.edit(source, edition="after the restore").json()
    assert again["revision"] == changed["revision"]
    before = snapshot(sql)
    for action, (body, _) in bodies.items():
        body = {"expected_revision": again["revision"], "confirm": True, "confirmation": old[action], **body}
        result = client.send("POST", f"/models/{source['id']}/{action}", body)
        assert (result.status, result.code) == (409, "CONFIRMATION_MISMATCH"), result.body
    assert snapshot(sql) == before
