"""M2.09: one collection through every module in turn. Each step works on what the one before it left."""

import pytest

from support.exchange import Import, csv_file, exported, item_row, statuses


def totals(client):
    """The overview, and the same numbers counted from the export."""
    items = exported(client)
    owned, preorder = ([item[name] for item in items] for name in ("owned_quantity", "preorder_quantity"))
    counted = {
        "item_count": len(items),
        "owned_quantity_total": sum(owned),
        "preorder_quantity_total": sum(preorder),
        "owned_item_count": sum(n > 0 for n in owned),
        "preorder_item_count": sum(n > 0 for n in preorder),
        "wishlist_item_count": sum(item["is_wishlist"] for item in items),
    }
    assert client.get("/overview") == counted
    return counted["item_count"], counted["owned_quantity_total"], counted["preorder_quantity_total"]


def ok(result, status=200):
    assert result.status == status, result.body
    return result.json() if result.body else None


@pytest.mark.tc("TC-SUP-M209-001")
def test_a_collection_through_import_states_customize_merge_and_export(client):
    rows = [
        item_row("Supra", product_code="001", owned_quantity=2, tags="jdm;gift"),
        item_row("GT-R", product_code="002", preorder_quantity=3, tags="jdm"),
        item_row("NSX", product_code="003", is_wishlist="true", notes="look for red"),
    ]
    first = Import(client, csv_file(*rows))
    first.creating()
    assert first.done()["created"] == 3
    assert totals(client) == (3, 2, 3)
    found = {item["model_name"]: item for item in client.get("/models")["items"]}
    supra, gtr, nsx = (client.get(f"/models/{found[name]['id']}") for name in ("Supra", "GT-R", "NSX"))

    # An import that is open while the items change must not write over the changes.
    waiting = Import(client, csv_file({**rows[1], "preorder_quantity": 9}))
    waiting.creating(strategy="snapshot")
    assert statuses(waiting.found) == ["update"]

    def move(item, action, **body):
        return ok(
            client.send("POST", f"/models/{item['id']}/{action}", {"expected_revision": item["revision"], **body})
        )

    gtr = move(gtr, "receive", quantity=2)
    assert (gtr["collection"]["owned_quantity"], gtr["collection"]["preorder_quantity"]) == (2, 1)
    nsx = move(nsx, "preorder", quantity=1, keep_wishlist=True)
    nsx = move(nsx, "purchase", quantity=1)
    assert not nsx["collection"]["is_wishlist"]
    assert totals(client) == (3, 5, 2)
    assert waiting.commit().status == 409
    assert totals(client) == (3, 5, 2)

    target = {
        "car_brand_id": supra["car_brand"]["id"],
        "model_manufacturer_id": supra["model_manufacturer"]["id"],
        "model_name": "Supra",
        "customization_notes": "new wheels",
        "tag_ids": [supra["tags"][0]["id"]],
    }
    moved = ok(
        client.customize(
            supra["id"],
            {"expected_revision": supra["revision"], "confirm": True, "quantity": 1, "new_target": target},
        ),
        201,
    )
    assert totals(client) == (4, 5, 2)

    both = {"owned_quantity": 4, "preorder_quantity": 2, "is_wishlist": False, "notes": "merged"}
    body = {
        "expected_revision": nsx["revision"],
        "target_id": gtr["id"],
        "target_expected_revision": gtr["revision"],
        "confirm": True,
        "collection": both,
        "tag_ids": [gtr["tags"][0]["id"]],
    }
    ok(client.merge(nsx["id"], body))
    assert client.send("GET", f"/models/{nsx['id']}").status == 404
    assert totals(client) == (3, 6, 2)

    # Deleting a tag reaches every item that has it, and their revisions.
    before = client.get(f"/models/{gtr['id']}")
    tag = next(entry for entry in client.get("/tags")["items"] if entry["name"] == "jdm")
    query = {"expected_updated_at": tag["updated_at"], "expected_model_count": tag["model_count"], "confirm": "true"}
    ok(client.send("DELETE", f"/tags/{tag['id']}", **query), 204)
    assert client.get(f"/models/{gtr['id']}")["revision"] != before["revision"]
    assert "jdm" not in {name for item in exported(client) for name in item["tags"]}
    assert client.edit(before, color="stale").status == 409

    # The export after all this is a fixed point: importing it again finds the same items and changes nothing.
    state = exported(client)
    for file_format in ("csv", "xlsx"):
        again = Import(client, client.download("/exports", format=file_format), f"again.{file_format}")
        again.creating(strategy="snapshot")
        assert statuses(again.found) == ["unchanged"] * 3, again.found["rows"]
        again.done()
    assert exported(client) == state and totals(client) == (3, 6, 2)
    assert client.get(f"/models/{moved['target']['id']}")["customization_notes"] == "new wheels"
