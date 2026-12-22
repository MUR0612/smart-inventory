"""Import sessions, kept in memory only.

Nothing of an uploaded file is written to disk or to the database before the commit, and a restart of the
application ends every session. A session commits at most once; when the answer of a commit is lost, it is
spent as well, so that nothing is ever added twice.
"""

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.errors import AppError, ConcurrentOperation, ErrorCode

LIFETIME_SECONDS = 30 * 60
MAX_SESSIONS = 4  # each holds its file, at most 20 MiB
_REMEMBERED = 100  # ended sessions that can still say why


@dataclass
class Session:
    id: str
    kind: str
    data: bytes
    sheets: list[str]
    deadline: float
    expires_at: datetime
    options: Any = None  # of the latest preview
    token: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


class SessionStore:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._guard = threading.Lock()
        self._open: OrderedDict[str, Session] = OrderedDict()
        self._ended: OrderedDict[str, ErrorCode] = OrderedDict()

    def add(self, kind: str, data: bytes, sheets: list[str]) -> Session:
        session = Session(
            secrets.token_urlsafe(24),
            kind,
            data,
            sheets,
            self._clock() + LIFETIME_SECONDS,
            datetime.now(UTC) + timedelta(seconds=LIFETIME_SECONDS),
        )
        with self._guard:
            self._expire()
            while len(self._open) >= MAX_SESSIONS:
                idle = next((key for key, value in self._open.items() if not value.lock.locked()), None)
                if idle is None:
                    raise ConcurrentOperation()
                self._end(idle, ErrorCode.IMPORT_SESSION_EXPIRED)
            self._open[session.id] = session
        return session

    @contextmanager
    def use(self, session_id: str) -> Iterator[Session]:
        """One request at a time: preview, commit and cancel never overlap."""
        with self._guard:
            session = self._find(session_id)
            if not session.lock.acquire(blocking=False):
                raise ConcurrentOperation()
        try:
            yield session
        finally:
            session.lock.release()

    def end(self, session: Session, reason: ErrorCode | None = None) -> None:
        """Forget the file. ``reason`` is what later requests for this session are told."""
        with self._guard:
            self._end(session.id, reason)

    def count(self) -> int:
        with self._guard:
            self._expire()
            return len(self._open)

    def _find(self, session_id: str) -> Session:
        self._expire()
        if session := self._open.get(session_id):
            return session
        reason = self._ended.get(session_id)
        if reason == ErrorCode.IMPORT_SESSION_CONSUMED:
            raise AppError(409, reason, "This import has already been committed. Check the collection before retrying.")
        if reason == ErrorCode.IMPORT_SESSION_EXPIRED:
            raise AppError(410, reason, "This import has expired. Upload the file again.")
        raise AppError(404, ErrorCode.IMPORT_SESSION_NOT_FOUND, "This import does not exist. Upload the file again.")

    def _expire(self) -> None:
        now = self._clock()
        for key in [key for key, value in self._open.items() if now >= value.deadline and not value.lock.locked()]:
            self._end(key, ErrorCode.IMPORT_SESSION_EXPIRED)

    def _end(self, session_id: str, reason: ErrorCode | None) -> None:
        self._open.pop(session_id, None)
        if reason is not None:
            self._ended[session_id] = reason
            while len(self._ended) > _REMEMBERED:
                self._ended.popitem(last=False)
