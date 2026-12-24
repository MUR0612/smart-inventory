"""Queries about the database itself."""

from typing import Any

from sqlalchemy import Connection, func, select, text

from app.db import tables


def applied_schema_version(connection: Connection) -> int | None:
    """Highest completed migration. None if one was started but never completed."""
    query = text("SELECT MAX(version) AS version, COUNT(*) = COUNT(applied_at) AS complete FROM schema_migrations")
    row = connection.execute(query).one()
    return row.version if row.complete else None


def identity_rows(connection: Connection) -> list[dict[str, Any]]:
    return [dict(row) for row in connection.execute(select(tables.diecast_models)).mappings()]


def items_without_state(connection: Connection) -> int:
    models, states = tables.diecast_models, tables.collections
    query = (
        select(func.count())
        .select_from(models)
        .outerjoin(states, states.c.model_id == models.c.id)
        .where(states.c.model_id.is_(None))
    )
    return connection.execute(query).scalar_one()


def server_identity(connection: Connection) -> str:
    """MySQL keeps this ID in the data directory. A restore always fills a new volume, and so gets another one."""
    return connection.execute(text("SELECT @@server_uuid")).scalar_one()


def damaged_covers(connection: Connection) -> int:
    query = text("SELECT COUNT(*) FROM model_covers WHERE digest <> UNHEX(SHA2(content, 256))")
    return connection.execute(query).scalar_one()
