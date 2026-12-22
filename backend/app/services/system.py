"""Readiness: is the database reachable and at the schema this build needs?"""

import logging
from dataclasses import dataclass

from app.core.errors import DatabaseUnavailable, SchemaNotReady
from app.core.logging import log_event
from app.db.uow import Database
from app.repositories import system as repository


@dataclass(frozen=True)
class Readiness:
    database: str
    schema: str

    @property
    def ready(self) -> bool:
        return self.database == "up" and self.schema == "ok"


class SystemService:
    def __init__(self, database: Database, expected_schema_version: int):
        self._database = database
        self._expected = expected_schema_version

    def readiness(self) -> Readiness:
        try:
            with self._database.read() as connection:
                found = repository.applied_schema_version(connection)
        except SchemaNotReady:
            found = None
        except DatabaseUnavailable:
            return Readiness(database="down", schema="unknown")
        if found == self._expected:
            return Readiness(database="up", schema="ok")
        log_event(logging.WARNING, "schema_version_mismatch", schema_expected=self._expected, schema_found=found)
        return Readiness(database="up", schema="mismatch")

    def require_ready(self) -> None:
        """Gate for domain routes: never serve data from an unexpected schema."""
        state = self.readiness()
        if not state.ready:
            raise DatabaseUnavailable(details={"checks": {"database": state.database, "schema": state.schema}})
