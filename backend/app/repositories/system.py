"""Queries about the database itself."""

from sqlalchemy import Connection, text


def applied_schema_version(connection: Connection) -> int | None:
    """Highest completed migration. None if one was started but never completed."""
    query = text("SELECT MAX(version) AS version, COUNT(*) = COUNT(applied_at) AS complete FROM schema_migrations")
    row = connection.execute(query).one()
    return row.version if row.complete else None
