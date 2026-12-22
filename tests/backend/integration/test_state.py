"""M2.05: quantity and wishlist operations on the real database."""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.core.errors import AppError
from app.repositories import models as repository
from app.services import transitions
from app.services.transitions import MAX_QUANTITY, State


def act(client, item, operation, **body):
    method = "PATCH" if operation in ("wishlist", "quantities") else "POST"
    body = {"expected_revision": item["revision"], **body}
    return client.send(method, f"/models/{item['id']}/{operation}", body)


def done(client, item, operation, **body):
    result = act(client, item, operation, **body)
    assert result.status == 200, result.body
    return result.json()


def counts(item):
    state = item["collection"]
    return state["owned_quantity"], state["preorder_quantity"], state["is_wishlist"]


@pytest.mark.tc("TC-PRE-001", "TC-PRE-002", "TC-PRE-003", "TC-PRE-009", "TC-CRUD-016", "TC-API-004")
def test_preorder_and_arrival(client):
    item = client.item(collection={"owned_quantity": 1, "notes": "keep me"})
    ordered = done(client, item, "preorder", quantity=3)
    assert (counts(ordered), ordered["revision"]) == ((1, 3, False), "2")
    partly = done(client, ordered, "receive", quantity=2)
    assert (counts(partly), partly["revision"]) == ((3, 1, False), "3")
    complete = done(client, partly, "receive", quantity=1)
    assert (counts(complete), complete["collection"]["notes"]) == ((4, 0, False), "keep me")
    assert client.get(f"/models/{item['id']}") == complete
    assert complete["updated_at"] > item["updated_at"]


@pytest.mark.tc("TC-PRE-006", "TC-PRE-007")
def test_cancellation(client):
    item = client.item(collection={"owned_quantity": 2, "preorder_quantity": 3, "is_wishlist": True})
    partly = done(client, item, "cancel-preorder", quantity=1)
    assert counts(partly) == (2, 2, True)
    all_of_it = done(client, partly, "cancel-preorder", quantity=2)
    assert counts(all_of_it) == (2, 0, True)
    empty = done(client, all_of_it, "quantities", owned_quantity=0)
    assert (counts(empty), client.count()) == ((0, 0, True), 1)  # nothing is deleted by reaching zero


@pytest.mark.tc("TC-PRE-004", "TC-PRE-008", "TC-PRE-016")
def test_refused_operations_change_nothing(client):
    item = client.item(collection={"owned_quantity": MAX_QUANTITY, "preorder_quantity": 2, "is_wishlist": True})
    for operation, quantity, expected in (
        ("receive", 3, (409, "INSUFFICIENT_PREORDER_QUANTITY")),
        ("cancel-preorder", 3, (409, "INSUFFICIENT_PREORDER_QUANTITY")),
        ("receive", 1, (422, "QUANTITY_OVERFLOW")),
        ("purchase", 1, (422, "QUANTITY_OVERFLOW")),
        ("preorder", MAX_QUANTITY - 1, (422, "QUANTITY_OVERFLOW")),
    ):
        result = act(client, item, operation, quantity=quantity)
        assert (result.status, result.code) == expected, operation
        assert client.get(f"/models/{item['id']}") == item
    assert act(client, item, "receive", quantity=3).json()["error"]["details"] == {"available": 2}


@pytest.mark.tc("TC-PRE-005", "TC-MUT-004", "TC-API-008")
@pytest.mark.parametrize("operation", ["preorder", "receive", "cancel-preorder", "purchase"])
def test_invalid_quantities(client, operation):
    item = client.item(collection={"preorder_quantity": 5})
    for quantity in (0, -1, 1.5, "1", True, None, MAX_QUANTITY + 1):
        result = act(client, item, operation, quantity=quantity)
        assert (result.status, result.code) == (422, "VALIDATION_ERROR"), quantity
    assert act(client, item, operation).status == 422
    assert client.send("POST", f"/models/{item['id']}/{operation}", {"quantity": 1}).status == 422
    assert client.get(f"/models/{item['id']}") == item


@pytest.mark.tc("TC-PRE-010", "TC-PRE-011", "TC-PRE-012", "TC-PRE-013", "TC-PRE-014", "TC-PRE-015")
def test_wishlist_and_conversion(client):
    for operation, expected in (("purchase", (2, 0)), ("preorder", (0, 2))):
        wished = client.item(collection={"is_wishlist": True})
        assert counts(done(client, wished, operation, quantity=2)) == (*expected, False)
        kept = client.item(collection={"is_wishlist": True})
        assert counts(done(client, kept, operation, quantity=2, keep_wishlist=True)) == (*expected, True)
        plain = client.item()
        assert counts(done(client, plain, operation, quantity=2, keep_wishlist=True)) == (*expected, False)
    item = client.item(collection={"owned_quantity": 1, "preorder_quantity": 1})
    wished = done(client, item, "wishlist", is_wishlist=True)
    assert (counts(wished), wished["revision"]) == ((1, 1, True), "2")
    assert counts(done(client, wished, "wishlist", is_wishlist=False)) == (1, 1, False)


@pytest.mark.tc("TC-MUT-001", "TC-MUT-002", "TC-MUT-003", "TC-MUT-004")
def test_manual_correction(client):
    item = client.item(collection={"owned_quantity": 4, "preorder_quantity": 5})
    owned = done(client, item, "quantities", owned_quantity=7)
    assert counts(owned) == (7, 5, False)
    preorder = done(client, owned, "quantities", preorder_quantity=0)
    assert counts(preorder) == (7, 0, False)
    both = done(client, preorder, "quantities", owned_quantity=0, preorder_quantity=MAX_QUANTITY)
    assert counts(both) == (0, MAX_QUANTITY, False)
    for body in ({}, {"owned_quantity": None}, {"owned_quantity": -1}, {"owned_quantity": 1.0}, {"is_wishlist": True}):
        assert act(client, both, "quantities", **body).status == 422, body
    assert client.get(f"/models/{item['id']}") == both


@pytest.mark.tc("TC-SUP-M205-001")
def test_no_difference_is_no_new_revision(client):
    item = client.item(collection={"owned_quantity": 2, "is_wishlist": True})
    assert done(client, item, "quantities", owned_quantity=2) == item
    assert done(client, item, "wishlist", is_wishlist=True) == item


@pytest.mark.tc("TC-CON-001", "TC-API-009", "TC-API-011")
def test_every_operation_needs_the_current_revision(client):
    item = client.item(collection={"owned_quantity": 3, "preorder_quantity": 3})
    changed = done(client, item, "purchase", quantity=1)
    bodies = {
        "preorder": {"quantity": 1},
        "receive": {"quantity": 1},
        "cancel-preorder": {"quantity": 1},
        "purchase": {"quantity": 1},
        "wishlist": {"is_wishlist": True},
        "quantities": {"owned_quantity": 0},
    }
    for operation, body in bodies.items():
        stale = act(client, item, operation, **body)
        assert (stale.status, stale.code) == (409, "STALE_DATA_VERSION"), operation
        assert stale.json()["error"]["details"] == {"current_revision": "2"}
        missing = act(client, {"id": "999999", "revision": "1"}, operation, **body)
        assert (missing.status, missing.code) == (404, "MODEL_NOT_FOUND"), operation
    assert client.get(f"/models/{item['id']}") == changed


@pytest.mark.tc("TC-CON-009", "TC-SUP-M205-002")
def test_a_failure_between_the_two_writes_rolls_back(client, monkeypatch):
    item = client.item(collection={"preorder_quantity": 2})

    def fail(*_):
        raise RuntimeError("injected")

    monkeypatch.setattr(repository, "change_state", fail)
    assert act(client, item, "receive", quantity=1).status == 500
    monkeypatch.undo()
    assert client.get(f"/models/{item['id']}") == item


operations = st.one_of(
    st.tuples(st.just("preorder"), st.integers(1, 4), st.booleans()),
    st.tuples(st.just("purchase"), st.integers(1, 4), st.booleans()),
    st.tuples(st.just("receive"), st.integers(1, 6), st.none()),
    st.tuples(st.just("cancel-preorder"), st.integers(1, 6), st.none()),
    st.tuples(st.just("wishlist"), st.none(), st.booleans()),
)


def expected(state: State, operation: str, quantity: int, flag: bool) -> State:
    if operation == "wishlist":
        return transitions.set_wishlist(state, flag)
    if operation in ("preorder", "purchase"):
        return getattr(transitions, operation)(state, quantity, flag)
    return getattr(transitions, operation.replace("-", "_"))(state, quantity)


@pytest.mark.tc("TC-PRE-002", "TC-PRE-004", "TC-PRE-008", "TC-SUP-M205-003")
@settings(derandomize=True, database=None, max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.lists(operations, min_size=1, max_size=12))
def test_any_sequence_of_operations_matches_the_rules(client_factory, sequence):
    """The stored state and revision follow the pure rules after every step, refused ones included."""
    client = client_factory
    item = client.item()
    model, revision = State(0, 0, False), 1
    for operation, quantity, flag in sequence:
        body = {"is_wishlist": flag} if operation == "wishlist" else {"quantity": quantity}
        if operation in ("preorder", "purchase"):
            body["keep_wishlist"] = flag
        result = act(client, item, operation, **body)
        try:
            after = expected(model, operation, quantity, flag)
        except AppError as error:
            assert result.code == error.code.value
        else:
            assert result.status == 200, result.body
            revision += after != model
            model = after
        item = client.get(f"/models/{item['id']}")
        assert counts(item) == (model.owned_quantity, model.preorder_quantity, model.is_wishlist)
        assert item["revision"] == str(revision)


@pytest.fixture(scope="module")
def client_factory(_real_app):
    """A client that lives across the generated examples; each example makes its own item."""
    from support.client import Client

    yield Client(_real_app[1])
    _real_app[0].state.database.dispose()
