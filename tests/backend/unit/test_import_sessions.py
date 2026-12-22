"""The life of an import session: expiry, single use, one request at a time."""

import pytest

from app.core.errors import AppError, ErrorCode
from app.services.exchange import sessions
from app.services.exchange.sessions import SessionStore


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def code(store, session_id):
    with pytest.raises(AppError) as caught, store.use(session_id):
        pass
    return caught.value.status, caught.value.code


@pytest.mark.tc("TC-IMP-025")
def test_a_session_expires_after_thirty_minutes():
    clock = Clock()
    store = SessionStore(clock)
    session = store.add("csv", b"a", [""])
    clock.now = sessions.LIFETIME_SECONDS - 0.1
    with store.use(session.id):
        pass
    clock.now = sessions.LIFETIME_SECONDS
    assert code(store, session.id) == (410, ErrorCode.IMPORT_SESSION_EXPIRED)
    assert store.count() == 0


@pytest.mark.tc("TC-IMP-026", "TC-IMP-027", "TC-IMP-028")
def test_ended_sessions_answer_why_and_keep_no_file():
    store = SessionStore()
    consumed, cancelled = store.add("csv", b"a", [""]), store.add("csv", b"b", [""])
    store.end(consumed, ErrorCode.IMPORT_SESSION_CONSUMED)
    store.end(cancelled)
    assert code(store, consumed.id) == (409, ErrorCode.IMPORT_SESSION_CONSUMED)
    assert code(store, cancelled.id) == (404, ErrorCode.IMPORT_SESSION_NOT_FOUND)
    # A new store is what a restarted application has.
    assert code(SessionStore(), consumed.id) == (404, ErrorCode.IMPORT_SESSION_NOT_FOUND)
    assert store.count() == 0


@pytest.mark.tc("TC-CON-016")
def test_one_request_at_a_time_and_a_bounded_number_of_files():
    store = SessionStore()
    first = store.add("csv", b"a", [""])
    with store.use(first.id):
        with pytest.raises(AppError) as caught, store.use(first.id):
            pass
        assert caught.value.code == ErrorCode.CONCURRENT_OPERATION
        others = [store.add("csv", b"x", [""]) for _ in range(sessions.MAX_SESSIONS)]
    assert store.count() == sessions.MAX_SESSIONS  # the one in use was not dropped, the oldest idle one was
    with store.use(first.id):
        pass
    assert code(store, others[0].id) == (410, ErrorCode.IMPORT_SESSION_EXPIRED)
