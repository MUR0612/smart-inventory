"""Properties of the quantity and wishlist rules, checked on generated states."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core.errors import AppError
from app.services import transitions
from app.services.transitions import MAX_QUANTITY, State

# The same examples on every run, so a failure can be repeated.
settings.register_profile("dcms", derandomize=True, database=None, max_examples=300)
settings.load_profile("dcms")

# Small numbers meet each other often; the edges of the range are where overflow lives.
counts = st.one_of(st.integers(0, 5), st.integers(MAX_QUANTITY - 5, MAX_QUANTITY), st.integers(0, MAX_QUANTITY))
amounts = st.one_of(st.integers(1, 5), st.integers(MAX_QUANTITY - 5, MAX_QUANTITY), st.integers(1, MAX_QUANTITY))
states = st.builds(State, counts, counts, st.booleans())


def attempt(function, *args):
    try:
        return function(*args), None
    except AppError as error:
        return None, error.code.value


def valid(state: State) -> bool:
    return 0 <= state.owned_quantity <= MAX_QUANTITY and 0 <= state.preorder_quantity <= MAX_QUANTITY


@pytest.mark.tc("TC-PRE-002", "TC-PRE-003", "TC-PRE-004", "TC-PRE-016")
@given(states, amounts)
def test_arrival_moves_units_and_never_creates_them(state, quantity):
    after, error = attempt(transitions.receive, state, quantity)
    if quantity > state.preorder_quantity:
        assert error == "INSUFFICIENT_PREORDER_QUANTITY"
    elif state.owned_quantity + quantity > MAX_QUANTITY:
        assert error == "QUANTITY_OVERFLOW"
    else:
        assert valid(after)
        assert after.owned_quantity + after.preorder_quantity == state.owned_quantity + state.preorder_quantity
        assert after.preorder_quantity == state.preorder_quantity - quantity
        assert after.is_wishlist == state.is_wishlist


@pytest.mark.tc("TC-PRE-006", "TC-PRE-007", "TC-PRE-008")
@given(states, amounts)
def test_cancellation_touches_only_the_preorder_count(state, quantity):
    after, error = attempt(transitions.cancel_preorder, state, quantity)
    if quantity > state.preorder_quantity:
        assert error == "INSUFFICIENT_PREORDER_QUANTITY"
    else:
        assert valid(after)
        assert after == State(state.owned_quantity, state.preorder_quantity - quantity, state.is_wishlist)


@pytest.mark.tc("TC-PRE-001", "TC-PRE-012", "TC-PRE-013", "TC-PRE-014", "TC-PRE-015", "TC-PRE-016")
@given(states, amounts, st.booleans())
def test_conversion_adds_to_one_count_and_clears_the_wishlist_unless_kept(state, quantity, keep):
    for function, added, other in (
        (transitions.purchase, "owned_quantity", "preorder_quantity"),
        (transitions.preorder, "preorder_quantity", "owned_quantity"),
    ):
        after, error = attempt(function, state, quantity, keep)
        if getattr(state, added) + quantity > MAX_QUANTITY:
            assert error == "QUANTITY_OVERFLOW"
            continue
        assert valid(after)
        assert getattr(after, added) == getattr(state, added) + quantity
        assert getattr(after, other) == getattr(state, other)
        # Keeping never sets the flag on an item that did not have it.
        assert after.is_wishlist == (state.is_wishlist and keep)


@pytest.mark.tc("TC-MUT-001", "TC-MUT-002", "TC-MUT-003", "TC-PRE-011")
@given(states, st.none() | counts, st.none() | counts, st.booleans())
def test_correction_and_wishlist_change_only_what_they_name(state, owned, preorder, wish):
    after = transitions.correct(state, owned, preorder)
    assert after.owned_quantity == (state.owned_quantity if owned is None else owned)
    assert after.preorder_quantity == (state.preorder_quantity if preorder is None else preorder)
    assert after.is_wishlist == state.is_wishlist
    toggled = transitions.set_wishlist(state, wish)
    assert toggled == State(state.owned_quantity, state.preorder_quantity, wish)


@pytest.mark.tc("TC-MUT-007", "TC-MUT-008", "TC-MUT-009")
@given(states, states, amounts)
def test_transfer_conserves_the_owned_total(source, target, quantity):
    left, error = attempt(transitions.take_owned, source, quantity)
    if quantity > source.owned_quantity:
        assert error == "INSUFFICIENT_OWNED_QUANTITY"
        return
    grown, error = attempt(transitions.add_owned, target, quantity)
    if target.owned_quantity + quantity > MAX_QUANTITY:
        assert error == "QUANTITY_OVERFLOW"
        return
    assert left.owned_quantity + grown.owned_quantity == source.owned_quantity + target.owned_quantity
    assert (left.preorder_quantity, left.is_wishlist) == (source.preorder_quantity, source.is_wishlist)
    assert (grown.preorder_quantity, grown.is_wishlist) == (target.preorder_quantity, target.is_wishlist)


@pytest.mark.tc("TC-MUT-011", "TC-MUT-013", "TC-MUT-015")
@given(states, states)
def test_merge_defaults_are_sums_and_either_wishlist(source, target):
    merged = transitions.merge_defaults(source, target)
    assert merged == transitions.merge_defaults(target, source)
    assert merged.owned_quantity == source.owned_quantity + target.owned_quantity
    assert merged.preorder_quantity == source.preorder_quantity + target.preorder_quantity
    assert merged.is_wishlist == (source.is_wishlist or target.is_wishlist)
    assert merged.overflows == (max(merged.owned_quantity, merged.preorder_quantity) > MAX_QUANTITY)


@given(states, st.integers(-5, 0))
def test_an_operation_without_units_is_a_programming_error(state, quantity):
    for function in (transitions.take_owned, transitions.add_owned, transitions.receive, transitions.cancel_preorder):
        with pytest.raises(ValueError, match="positive"):
            function(state, quantity)
    with pytest.raises(ValueError, match="positive"):
        transitions.preorder(state, quantity, False)
