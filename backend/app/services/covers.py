"""The cover image of an item (API_SPEC AMD-09): stored, read and removed in one transaction each."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.core.errors import AppError, ConcurrentOperation, ErrorCode
from app.db.uow import Database
from app.repositories import models as repository

from .collection import CollectionService, check_revision, model_not_found
from .images import to_cover
from .locks import OrderedLocks

# Uploads that are being received, wait for the decoder or are decoded. Each can hold MAX_UPLOAD_BYTES.
MAX_UPLOADS = 4


def cover_not_found() -> AppError:
    return AppError(404, ErrorCode.COVER_NOT_FOUND, "There is no such cover image.")


class CoverService(CollectionService):
    def __init__(self, database: Database):
        super().__init__(database)
        self._places = threading.BoundedSemaphore(MAX_UPLOADS)
        self._decoder = threading.Lock()

    @contextmanager
    def place(self) -> Iterator[None]:
        """To be taken before the body is read. Refuses at once when all are taken: nothing queues without limit."""
        if not self._places.acquire(blocking=False):
            raise ConcurrentOperation()
        try:
            yield
        finally:
            self._places.release()

    def replace(self, model_id: int, expected_revision: int, data: bytes, content_type: str) -> dict[str, Any]:
        """Store the picture as the cover. Storing the bytes that are there already is no change."""
        with self._decoder:  # one at a time: decoding needs far more memory than the file has bytes
            cover = to_cover(data, content_type)
        with self._database.write() as tx:
            self._lock(tx.connection, model_id, expected_revision)
            before = repository.covers(tx.connection, [model_id]).get(model_id)
            if before is None or before["digest"] != cover.digest:
                values = {
                    "content": cover.content,
                    "digest": cover.digest,
                    "width": cover.width,
                    "height": cover.height,
                }
                repository.change_model(tx.connection, model_id, {})
                repository.store_cover(tx.connection, model_id, values, replace=before is not None)
            changed = self._detail(tx.connection, model_id)
            tx.commit()
        return changed

    def remove(self, model_id: int, expected_revision: int) -> dict[str, Any]:
        with self._database.write() as tx:
            self._lock(tx.connection, model_id, expected_revision)
            if not repository.covers(tx.connection, [model_id]):
                raise cover_not_found()
            repository.change_model(tx.connection, model_id, {})
            repository.remove_cover(tx.connection, model_id)
            changed = self._detail(tx.connection, model_id)
            tx.commit()
        return changed

    def content(self, model_id: int, digest: bytes, known: bool) -> bytes | None:
        """The stored bytes, or None if the client has them (``known``). Checked against the database every time."""
        with self._database.read() as connection:
            if repository.row(connection, model_id) is None:
                raise model_not_found()
            found = repository.covers(connection, [model_id]).get(model_id)
            if found is None or found["digest"] != digest:
                raise cover_not_found()
            return None if known else repository.cover_content(connection, model_id)

    @staticmethod
    def _lock(connection: Any, model_id: int, expected_revision: int) -> None:
        locked = OrderedLocks(connection).exclusive("diecast_models", [model_id]).get(model_id)
        check_revision(locked, expected_revision)
