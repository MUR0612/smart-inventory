"""Transaction Unit of Work: one connection, one explicit transaction.

    with database.write() as tx:
        repository.change(tx.connection, ...)
        tx.commit()

Leaving the block without ``commit()`` rolls back. Nothing is ever retried here.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.core.errors import DatabaseUnavailable
from app.core.logging import log_event

from .errors import translate

_active: ContextVar[bool] = ContextVar("dcms_unit_of_work_active", default=False)


class Transaction:
    def __init__(self, connection: Connection):
        self._connection = connection
        self.finished = False

    @property
    def connection(self) -> Connection:
        if self.finished:
            raise RuntimeError("the transaction has already been committed")
        return self._connection

    def commit(self) -> None:
        connection = self.connection
        self.finished = True
        try:
            connection.commit()
        except DBAPIError as error:
            known = translate(error)
            if known is not None and not isinstance(known, DatabaseUnavailable):
                connection.rollback()  # the server answered: it refused the commit
                raise known from error
            # No usable answer to COMMIT: it may or may not have been applied.
            connection.invalidate()
            log_event(logging.ERROR, "commit_outcome_unknown", exc=error, outcome="unknown")
            raise DatabaseUnavailable(outcome="unknown") from error


class Database:
    """Opens transactions. Services receive this object, never the engine."""

    def __init__(self, engine: Engine):
        self._engine = engine

    @contextmanager
    def write(self) -> Iterator[Transaction]:
        with self._connection() as connection:
            yield Transaction(connection)

    @contextmanager
    def read(self) -> Iterator[Connection]:
        """Read-only snapshot: every statement in the block sees the same data."""
        with self._connection() as connection:
            connection.execution_options(isolation_level="REPEATABLE READ")
            connection.execute(text("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY"))
            yield connection

    def dispose(self) -> None:
        self._engine.dispose()

    @contextmanager
    def _connection(self) -> Iterator[Connection]:
        if _active.get():
            raise RuntimeError("units of work cannot be nested")
        token = _active.set(True)
        try:
            with self._engine.connect() as connection:
                try:
                    yield connection
                finally:
                    self._roll_back(connection)
        except SQLAlchemyError as error:
            known = translate(error)
            if known is None:
                raise
            log_event(
                logging.WARNING,
                "database_operation_failed",
                exc=error,
                error_code=known.code.value,
                outcome="not_committed",
            )
            raise known from error
        finally:
            _active.reset(token)

    @staticmethod
    def _roll_back(connection: Connection) -> None:
        """End whatever is still open; a connection that cannot do so is discarded."""
        if connection.invalidated:
            return
        try:
            connection.rollback()
        except SQLAlchemyError:
            connection.invalidate()
