"""Row locks. Only app.services.locks may call this: it knows the global order."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import Connection, select

from app.db import tables


def lock_rows(connection: Connection, table: str, ids: Iterable[int], exclusive: bool) -> dict[int, dict[str, Any]]:
    """Lock rows by primary key, ascending, and return those that exist."""
    source = getattr(tables, table)
    query = select(source).where(source.c.id.in_(sorted(ids))).order_by(source.c.id)
    rows = connection.execute(query.with_for_update(read=not exclusive)).mappings()
    return {row["id"]: dict(row) for row in rows}
