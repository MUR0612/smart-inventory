"""Translate driver failures into application errors."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import exc as sa_exc

from app.core.errors import AppError, ConcurrentOperation, DatabaseUnavailable, SchemaNotReady
from app.core.logging import database_errno

_CONCURRENCY = frozenset({1205, 1213, 3572})  # lock wait timeout, deadlock, NOWAIT
_NOT_MIGRATED = frozenset({1044, 1142, 1146})  # no right to the database or table, no such table
_REFUSED = frozenset({1040, 1045, 1049, 1053, 1129, 1203, 1226, 1290})  # limits, login, shutdown, closed for a restore
_CONNECTION = frozenset({2002, 2003, 2005, 2006, 2013, 2014, 2026, 2055, 3159, 4031})  # network, TLS, timeout
_DUPLICATE_KEY = 1062
_STILL_REFERENCED = 1451


class DuplicateKey(Exception):
    """A unique key refused the row. Raised inside a transaction, which then rolls back."""


class StillReferenced(Exception):
    """A foreign key protects the row from deletion."""


@contextmanager
def integrity_errors() -> Iterator[None]:
    """Name the two constraint failures that a correct request can run into."""
    try:
        yield
    except sa_exc.IntegrityError as error:
        errno = database_errno(error)
        if errno == _DUPLICATE_KEY:
            raise DuplicateKey from error
        if errno == _STILL_REFERENCED:
            raise StillReferenced from error
        raise


def translate(error: BaseException) -> AppError | None:
    """The matching application error for a transaction that did not commit, if any."""
    if isinstance(error, sa_exc.TimeoutError):  # no pooled connection became free in time
        return DatabaseUnavailable()
    if not isinstance(error, sa_exc.DBAPIError):
        return None
    errno = database_errno(error)
    if errno in _CONCURRENCY:
        return ConcurrentOperation()
    if errno in _NOT_MIGRATED:
        return SchemaNotReady()
    if errno in _REFUSED | _CONNECTION or error.connection_invalidated or isinstance(error, sa_exc.InterfaceError):
        return DatabaseUnavailable()
    return None
