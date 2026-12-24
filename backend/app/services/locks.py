"""The one global lock order (contract CP-3). Breaking it could cause deadlocks."""

from collections.abc import Collection
from typing import Any

from app.repositories.locking import lock_rows

ORDER = ("countries", "car_brands", "model_manufacturers", "tags", "diecast_models")
# collections, diecast_model_tags and model_covers come last, in this order; they are only written under the lock of
# their model.


class OrderedLocks:
    """Takes row locks for one transaction and refuses to go backwards."""

    def __init__(self, connection: Any):
        self._connection = connection
        self._last = (-1, 0)

    def share(self, table: str, ids: Collection[int]) -> dict[int, dict[str, Any]]:
        return self._lock(table, ids, exclusive=False)

    def exclusive(self, table: str, ids: Collection[int]) -> dict[int, dict[str, Any]]:
        return self._lock(table, ids, exclusive=True)

    def _lock(self, table: str, ids: Collection[int], exclusive: bool) -> dict[int, dict[str, Any]]:
        if not ids:
            return {}
        rank = ORDER.index(table)
        if (rank, min(ids)) <= self._last:
            raise RuntimeError(f"lock on {table} is out of order")
        self._last = (rank, max(ids))
        return lock_rows(self._connection, table, ids, exclusive)
