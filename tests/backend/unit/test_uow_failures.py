"""Commit and rollback failures that a real server cannot be made to produce on demand.

The database behavior itself is covered with real MySQL in tests/backend/integration.
"""

import pymysql
import pytest
from sqlalchemy.exc import OperationalError

from app.core.errors import ConcurrentOperation, DatabaseUnavailable
from app.db.uow import Database, Transaction


def failure(errno: int) -> OperationalError:
    return OperationalError("COMMIT", None, pymysql.err.OperationalError(errno, "synthetic"))


class FakeConnection:
    invalidated = False

    def __init__(self, commit_error=None, rollback_error=None):
        self.errors = {"commit": commit_error, "rollback": rollback_error}
        self.calls = []

    def _call(self, name):
        self.calls.append(name)
        if self.errors[name]:
            raise self.errors[name]

    def commit(self):
        self._call("commit")

    def rollback(self):
        self._call("rollback")

    def invalidate(self):
        self.calls.append("invalidate")


@pytest.mark.tc("TC-CON-018")
def test_commit_refused_by_the_server_is_a_known_outcome():
    connection = FakeConnection(commit_error=failure(1213))
    with pytest.raises(ConcurrentOperation) as caught:
        Transaction(connection).commit()
    assert caught.value.details == {"outcome": "not_committed"}
    assert connection.calls == ["commit", "rollback"]


@pytest.mark.tc("TC-SUP-M201-015")
@pytest.mark.parametrize("errno", [2013, 2006, 1105])
def test_any_other_commit_failure_is_unknown(errno):
    connection = FakeConnection(commit_error=failure(errno))
    with pytest.raises(DatabaseUnavailable) as caught:
        Transaction(connection).commit()
    assert caught.value.outcome == "unknown"
    assert connection.calls == ["commit", "invalidate"]


@pytest.mark.tc("TC-SUP-M201-014")
def test_connection_that_cannot_roll_back_is_discarded():
    connection = FakeConnection(rollback_error=failure(2013))
    Database._roll_back(connection)
    assert connection.calls == ["rollback", "invalidate"]
