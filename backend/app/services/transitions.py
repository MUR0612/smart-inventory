"""How quantities and the wishlist flag change (DATA_MODEL "State and concurrency").

Pure functions: no database, no locks. A function either returns the complete new
state or raises; a caller can never see half of a change.
"""

from dataclasses import dataclass, replace

from app.core.errors import AppError, ErrorCode

MAX_QUANTITY = 2**32 - 1
MAX_TAGS = 50  # of one item, in every write


@dataclass(frozen=True)
class State:
    owned_quantity: int
    preorder_quantity: int
    is_wishlist: bool


def _overflow(value: int) -> int:
    if value > MAX_QUANTITY:
        raise AppError(422, ErrorCode.QUANTITY_OVERFLOW, "The quantity would be too large.")
    return value


def _positive(quantity: int) -> None:
    if quantity < 1:
        raise ValueError("the quantity of an operation must be positive")


def _take(available: int, quantity: int, code: ErrorCode, message: str) -> int:
    if quantity > available:
        raise AppError(409, code, message, {"available": available})
    return available - quantity


def _take_preorder(state: State, quantity: int) -> int:
    return _take(
        state.preorder_quantity,
        quantity,
        ErrorCode.INSUFFICIENT_PREORDER_QUANTITY,
        "There are not that many preordered.",
    )


def take_owned(state: State, quantity: int) -> State:
    _positive(quantity)
    left = _take(state.owned_quantity, quantity, ErrorCode.INSUFFICIENT_OWNED_QUANTITY, "You do not own that many.")
    return replace(state, owned_quantity=left)


def add_owned(state: State, quantity: int) -> State:
    _positive(quantity)
    return replace(state, owned_quantity=_overflow(state.owned_quantity + quantity))


def preorder(state: State, quantity: int, keep_wishlist: bool) -> State:
    _positive(quantity)
    return replace(
        state,
        preorder_quantity=_overflow(state.preorder_quantity + quantity),
        is_wishlist=state.is_wishlist and keep_wishlist,
    )


def purchase(state: State, quantity: int, keep_wishlist: bool) -> State:
    return replace(add_owned(state, quantity), is_wishlist=state.is_wishlist and keep_wishlist)


def receive(state: State, quantity: int) -> State:
    """Arrival: preorder to owned. The wishlist flag is not a conversion and stays."""
    _positive(quantity)
    left = _take_preorder(state, quantity)
    return replace(add_owned(state, quantity), preorder_quantity=left)


def cancel_preorder(state: State, quantity: int) -> State:
    _positive(quantity)
    return replace(state, preorder_quantity=_take_preorder(state, quantity))


def set_wishlist(state: State, value: bool) -> State:
    return replace(state, is_wishlist=value)


def correct(state: State, owned: int | None, preorder_count: int | None) -> State:
    """Manual correction: the given counts replace the stored ones; nothing moves between them."""
    return replace(
        state,
        owned_quantity=state.owned_quantity if owned is None else owned,
        preorder_quantity=state.preorder_quantity if preorder_count is None else preorder_count,
    )


@dataclass(frozen=True)
class Merged:
    """The default result of a merge. The sums may exceed what can be stored."""

    owned_quantity: int
    preorder_quantity: int
    is_wishlist: bool

    @property
    def overflows(self) -> bool:
        return max(self.owned_quantity, self.preorder_quantity) > MAX_QUANTITY


def merge_defaults(source: State, target: State) -> Merged:
    return Merged(
        source.owned_quantity + target.owned_quantity,
        source.preorder_quantity + target.preorder_quantity,
        source.is_wishlist or target.is_wishlist,
    )
