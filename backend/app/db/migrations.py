"""Versioned SQL migrations with a checksum registry.

MySQL commits every DDL statement by itself, so a failed migration can leave part
of its changes behind. Nothing here pretends to roll that back: the version stays
registered as "started", and every later run refuses until a person has decided
how to recover.
"""

import hashlib
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Connection, CursorResult, Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import log_event

LOCK_WAIT_SECONDS = 10
# A schema change waits for transactions that still use the table. Requests are given far less (app.db.engine),
# which would fail an upgrade, and then ask for a restore, only because the application was still running.
SCHEMA_LOCK_WAIT_SECONDS = 120
_FILE = re.compile(r"(\d{3})_([a-z0-9_]+)\.sql")
_REGISTRY = """
CREATE TABLE schema_migrations (
  version      INT UNSIGNED NOT NULL,
  description  VARCHAR(200) NOT NULL,
  checksum     BINARY(32)   NOT NULL,
  applied_at   DATETIME(6)  NULL COMMENT 'NULL: started but not completed',
  PRIMARY KEY (version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
"""
# What the application may do. It can neither change the registry nor the seed.
_READ_ONLY = ("countries", "schema_migrations")
_READ_WRITE = (
    "car_brands",
    "model_manufacturers",
    "tags",
    "diecast_models",
    "collections",
    "diecast_model_tags",
    "model_covers",
)


class MigrationError(RuntimeError):
    """The database was not brought up to date. The message says what to do."""


@dataclass(frozen=True)
class Migration:
    version: int
    description: str
    checksum: bytes
    statements: tuple[str, ...]


def load_migrations(directory: Path) -> list[Migration]:
    migrations = []
    for number, path in enumerate(sorted(directory.iterdir()), start=1):
        match = _FILE.fullmatch(path.name)
        if not match:
            raise MigrationError(f"{path.name} is not a valid migration file name")
        if int(match[1]) != number:
            raise MigrationError(f"migration {number:03} is missing")
        content = path.read_bytes()
        if b"\r" in content:
            raise MigrationError(f"{path.name} must have LF line endings, or its checksum depends on the computer")
        migrations.append(
            Migration(number, match[2].replace("_", " "), hashlib.sha256(content).digest(), _split(content.decode()))
        )
    if not migrations:
        raise MigrationError("no migration files found")
    return migrations


def _split(sql: str) -> tuple[str, ...]:
    """Statements end with a semicolon at the end of a line; procedures are not supported."""
    lines = [line for line in sql.splitlines() if not line.lstrip().startswith("--")]
    parts = re.split(r";[ \t]*(?:\n|$)", "\n".join(lines))
    if parts[-1].strip():
        raise MigrationError("the last statement of a migration must end with a semicolon")
    return tuple(part.strip() for part in parts if part.strip())


def migrate(engine: Engine, directory: Path, application_user: str) -> int:
    """Bring the database to the newest version. Returns how many versions were applied."""
    migrations = load_migrations(directory)
    try:
        with (
            engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection,
            _exclusive(connection),
        ):
            connection.execute(text("SET SESSION lock_wait_timeout = :seconds"), {"seconds": SCHEMA_LOCK_WAIT_SECONDS})
            pending = _pending(connection, migrations)
            for migration in pending:
                _apply(connection, migration)
            _grant(connection, application_user)
    except SQLAlchemyError as error:
        raise MigrationError("the database could not be reached or refused a step outside the migrations") from error
    return len(pending)


def _run(connection: Connection, sql: str) -> CursorResult:
    """Send SQL exactly as written: a percent sign is not a placeholder."""
    return connection.exec_driver_sql(sql, execution_options={"no_parameters": True})


@contextmanager
def _exclusive(connection: Connection) -> Iterator[None]:
    """A server-side lock held by this connection. It also ends if the process dies."""
    name = f"dcms:{connection.engine.url.database}:migrate"
    query = text("SELECT GET_LOCK(:name, :seconds)")
    if connection.execute(query, {"name": name, "seconds": LOCK_WAIT_SECONDS}).scalar() != 1:
        raise MigrationError("another migration is running; nothing was changed")
    try:
        yield
    finally:
        if not connection.invalidated:
            connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": name})


def _pending(connection: Connection, migrations: list[Migration]) -> list[Migration]:
    """Everything that is not applied yet, after proving that the past is unchanged."""
    tables = set(_run(connection, "SHOW TABLES").scalars())
    if "schema_migrations" not in tables:
        if tables:
            raise MigrationError("the database is not empty and was not created by DCMS; nothing was changed")
        _run(connection, _REGISTRY)
        return migrations
    known = {migration.version: migration for migration in migrations}
    rows = _run(connection, "SELECT version, checksum, applied_at FROM schema_migrations ORDER BY version")
    applied = rows.all()
    for position, (version, checksum, applied_at) in enumerate(applied, start=1):
        if version not in known:
            raise MigrationError(
                f"the database has version {version}, which this release does not know; use a newer one"
            )
        if version != position:
            raise MigrationError(f"version {position} was never applied although {version} was")
        if applied_at is None:
            raise MigrationError(
                f"version {version} was interrupted and may be partly applied. "
                "Restore the backup taken before it, or remove the volume of a new, empty installation"
            )
        if checksum != known[version].checksum:
            raise MigrationError(f"the file of version {version} was changed after it had been applied")
    return migrations[len(applied) :]


def _apply(connection: Connection, migration: Migration) -> None:
    number = 0
    try:
        connection.execute(
            text("INSERT INTO schema_migrations (version, description, checksum) VALUES (:version, :text, :checksum)"),
            {"version": migration.version, "text": migration.description, "checksum": migration.checksum},
        )
        for statement in migration.statements:
            number += 1
            _run(connection, statement)
        connection.execute(
            text("UPDATE schema_migrations SET applied_at = UTC_TIMESTAMP(6) WHERE version = :version"),
            {"version": migration.version},
        )
    except SQLAlchemyError as error:
        raise MigrationError(
            f"version {migration.version} failed at statement {number} of {len(migration.statements)}. "
            "Earlier statements were not rolled back"
        ) from error
    log_event(logging.INFO, "migration_applied", schema_found=migration.version)


def _grant(connection: Connection, user: str) -> None:
    """Table-level rights for the application account. Repeating them changes nothing.

    Identifiers cannot be bound as parameters; the user name was checked to be a
    plain identifier when the configuration was loaded.
    """
    for rights, tables in (("SELECT", _READ_ONLY), ("SELECT, INSERT, UPDATE, DELETE", _READ_WRITE)):
        for table in tables:
            _run(connection, f"GRANT {rights} ON `{table}` TO `{user}`@`%`")
