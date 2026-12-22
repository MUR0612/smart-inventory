"""Rules for countries, car brands, model manufacturers and tags."""

from datetime import datetime
from typing import Any

from app.core.errors import AppError, ErrorCode
from app.db.errors import DuplicateKey, StillReferenced
from app.db.uow import Database
from app.repositories import catalog as repository
from app.repositories import models as model_repository
from app.repositories.catalog import Kind

from .identity import normalize_text
from .locks import OrderedLocks


def reference_not_found(field: str) -> AppError:
    return AppError(404, ErrorCode.REFERENCE_NOT_FOUND, "A referenced entry does not exist.", {"field": field})


def _duplicate_name() -> AppError:
    return AppError(409, ErrorCode.DUPLICATE_NAME, "An entry with this name already exists.")


def _in_use(count: int) -> AppError:
    return AppError(409, ErrorCode.REFERENCE_IN_USE, "The entry is still in use.", {"model_count": count})


def _stale(updated_at: datetime, **more: Any) -> AppError:
    current = {"current_updated_at": updated_at.isoformat(timespec="microseconds") + "Z", **more}
    return AppError(409, ErrorCode.STALE_DATA_VERSION, "The entry has changed.", current)


class CatalogService:
    def __init__(self, database: Database):
        self._database = database

    def countries(self) -> list[dict[str, Any]]:
        with self._database.read() as connection:
            return repository.countries(connection)

    def country(self, country_id: int) -> dict[str, Any]:
        with self._database.read() as connection:
            found = repository.countries(connection, country_id)
        if not found:
            raise reference_not_found("id")
        return found[0]

    def entries(self, kind: Kind) -> list[dict[str, Any]]:
        with self._database.read() as connection:
            return repository.entries(connection, kind)

    def entry(self, kind: Kind, entry_id: int) -> dict[str, Any]:
        with self._database.read() as connection:
            return self._entry(connection, kind, entry_id)

    def create(self, kind: Kind, values: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._database.write() as tx:
                self._check_origin(OrderedLocks(tx.connection), values)
                entry_id = repository.add(tx.connection, kind, self._columns(values))
                created = self._entry(tx.connection, kind, entry_id)
                tx.commit()
        except DuplicateKey as error:
            raise _duplicate_name() from error
        return created

    def edit(self, kind: Kind, entry_id: int, expected: datetime, values: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._database.write() as tx:
                locks = OrderedLocks(tx.connection)
                self._check_origin(locks, values)
                current = self._lock(locks, kind, entry_id, expected)
                changes = {name: value for name, value in values.items() if current[name] != value}
                if changes:
                    repository.change(tx.connection, kind, entry_id, self._columns(changes))
                edited = self._entry(tx.connection, kind, entry_id)
                tx.commit()
        except DuplicateKey as error:
            raise _duplicate_name() from error
        return edited

    def delete(self, kind: Kind, entry_id: int, expected: datetime) -> None:
        """Brands and manufacturers: only while no item uses them."""
        try:
            with self._database.write() as tx:
                self._lock(OrderedLocks(tx.connection), kind, entry_id, expected)
                if count := repository.usage(tx.connection, kind, entry_id):
                    raise _in_use(count)
                repository.remove(tx.connection, kind, entry_id)
                tx.commit()
        except StillReferenced as error:
            raise _in_use(1) from error

    def delete_tag(self, tag_id: int, expected: datetime, expected_count: int) -> None:
        """Remove a tag from all its items. Each of them gets a new revision."""
        with self._database.write() as tx:
            locks = OrderedLocks(tx.connection)
            tag = self._lock(locks, "tags", tag_id, expected)
            locks.exclusive("diecast_models", model_repository.linked_to_tag(tx.connection, tag_id))
            # Read again: an edit that finished while we waited may have removed the tag from its item.
            linked = model_repository.linked_to_tag(tx.connection, tag_id)
            if len(linked) != expected_count:
                raise _stale(tag["updated_at"], current_model_count=len(linked))
            model_repository.raise_revisions(tx.connection, linked)
            repository.remove(tx.connection, "tags", tag_id)
            tx.commit()

    @staticmethod
    def _columns(values: dict[str, Any]) -> dict[str, Any]:
        return {**values, "normalized_name": normalize_text(values["name"])} if "name" in values else values

    @staticmethod
    def _check_origin(locks: OrderedLocks, values: dict[str, Any]) -> None:
        country_id = values.get("origin_country_id")
        if country_id is not None and not locks.share("countries", [country_id]):
            raise reference_not_found("origin_country_id")

    @staticmethod
    def _lock(locks: OrderedLocks, kind: Kind, entry_id: int, expected: datetime) -> dict[str, Any]:
        row = locks.exclusive(kind, [entry_id]).get(entry_id)
        if row is None:
            raise reference_not_found("id")
        if row["updated_at"] != expected:
            raise _stale(row["updated_at"])
        return row

    @staticmethod
    def _entry(connection: Any, kind: Kind, entry_id: int) -> dict[str, Any]:
        found = repository.entries(connection, kind, entry_id)
        if not found:
            raise reference_not_found("id")
        return found[0]
