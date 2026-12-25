"""Import: upload, preview without writing, then one atomic commit of the confirmed rows."""

import hashlib
import time
from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError, DatabaseUnavailable, ErrorCode
from app.db.errors import DuplicateKey
from app.db.uow import Database
from app.repositories import catalog
from app.repositories import models as repository

from ..duplicates import identity_of
from ..identity import identity_key, normalize_text
from ..locks import OrderedLocks
from . import columns, readers, values
from .options import Options
from .planner import KINDS, SELECTABLE, Decision, Plan, Row, Snapshot, plan
from .sessions import Session, SessionStore

_CATALOGS = ("car_brands", "model_manufacturers", "tags")
_KIND_TABLES = dict(zip(KINDS, _CATALOGS, strict=True))


@dataclass(frozen=True)
class _Source:
    """What a file says, independent of the stored data."""

    headers: list[str]
    mapping: dict[str, int]
    warnings: list[str]
    rows: list[tuple[int, values.Parsed, Decision]]


def _mapping_error(message: str, **details: Any) -> AppError:
    return AppError(400, ErrorCode.INVALID_MAPPING, message, details)


def _stale() -> AppError:
    message = "The data or the choices have changed. Check the preview again."
    return AppError(409, ErrorCode.IMPORT_PREVIEW_STALE, message)


def _map_columns(headers: list[str], wanted: Any) -> dict[str, int]:
    if wanted is None:
        keys = [header.strip().lower() for header in headers]
        repeated = sorted({key for key in keys if key in columns.FIELDS and keys.count(key) > 1})
        if repeated:
            raise _mapping_error("A column name appears twice. Map the columns yourself.", repeated=repeated)
        mapping = {name: keys.index(name) for name in columns.FIELDS if name in keys}
    else:
        mapping = dict(wanted)
        if set(mapping) - set(columns.FIELDS):
            raise _mapping_error("The mapping names a field that does not exist.")
        if any(not 0 <= index < len(headers) for index in mapping.values()):
            raise _mapping_error("The mapping names a column that does not exist.", headers=headers)
        if len(set(mapping.values())) != len(mapping):
            raise _mapping_error("One column is mapped to two fields.")
    missing = [name for name in columns.REQUIRED if name not in mapping]
    if missing:
        raise _mapping_error("Required columns are not mapped.", missing=missing, headers=headers)
    return mapping


def _read(session: Session, options: Options) -> _Source:
    sheet = options.sheet
    if sheet is None:
        sheet = default_sheet(session.sheets)
    if sheet not in session.sheets:
        raise _mapping_error("The sheet does not exist.", field="sheet")
    table = readers.read_table(session.kind, session.data, sheet, options.header_row)
    mapping = _map_columns(table.headers, options.mapping)

    exported, warnings = False, []
    if session.kind == "csv" and columns.MARKER_COLUMN in table.headers:
        marker = table.headers.index(columns.MARKER_COLUMN)
        version = str(columns.FORMAT_VERSION)
        exported = all(cells[marker] is not None and cells[marker].value == version for _, cells in table.rows)
        if not exported:
            warnings.append("UNRECOGNIZED_EXPORT_MARKER")

    unknown = set(options.rows) - {number for number, _ in table.rows}
    if unknown:
        raise _mapping_error("A choice names a row that the file does not have.", rows=sorted(unknown)[:20])
    rows = []
    for number, cells in table.rows:
        decision = options.rows.get(number, Decision())
        named = {name: cells[index] for name, index in mapping.items()}
        rows.append((number, values.parse_row(named, exported, decision.values, decision.fill), decision))
    return _Source(table.headers, mapping, warnings, rows)


def default_sheet(sheets: list[str]) -> str:
    return "Collection" if "Collection" in sheets else sheets[0]


def _snapshot(connection: Any) -> Snapshot:
    return Snapshot(
        countries={row["code"]: row["id"] for row in catalog.countries(connection)},
        catalogs={kind: catalog.names(connection, table) for kind, table in _KIND_TABLES.items()},
        items=repository.all_items(connection),
    )


class ImportService:
    def __init__(self, database: Database, clock: Callable[[], float] = time.monotonic):
        self._database = database
        self.sessions = SessionStore(clock)

    # --- upload and cancel

    def upload(self, filename: str, data: bytes) -> dict[str, Any]:
        kind = readers.file_type(filename, data)
        sheets = readers.sheet_names(kind, data)
        session = self.sessions.add(kind, data, sheets)
        return self._describe(session)

    def status(self, session_id: str) -> dict[str, Any]:
        with self.sessions.use(session_id) as session:
            return self._describe(session)

    def cancel(self, session_id: str) -> None:
        with self.sessions.use(session_id) as session:
            self.sessions.end(session)

    @staticmethod
    def _describe(session: Session) -> dict[str, Any]:
        return {
            "session_id": session.id,
            "expires_at": session.expires_at,
            "file_type": session.kind,
            "default_sheet": default_sheet(session.sheets),
            "sheets": [
                {"name": name, "first_rows": readers.sample(session.kind, session.data, name)}
                for name in session.sheets
            ],
        }

    # --- preview

    def preview(self, session_id: str, options: Options) -> dict[str, Any]:
        with self.sessions.use(session_id) as session:
            source = _read(session, options)
            with self._database.read() as connection:
                snapshot = _snapshot(connection)
            found = self._plan(source, options, snapshot)
            shown = self._shown(snapshot, found)
            session.options, session.token = options, self._digest(session, options, found, shown)
            return {
                "token": session.token,
                "headers": source.headers,
                "mapping": source.mapping,
                "warnings": source.warnings,
                "summary": self._summary(found),
                **shown,
            }

    def _shown(self, snapshot: Snapshot, found: Plan) -> dict[str, Any]:
        codes = {country_id: code for code, country_id in snapshot.countries.items()}
        tags = {entry_id: stored["name"] for entry_id, stored in snapshot.catalogs["tags"].items()}
        tags |= {entry.id: entry.source for entry in found.entries["tags"].values() if entry.status == "new"}
        return {
            "classifications": self._classifications(found, snapshot, codes),
            "rows": [self._row_view(row, codes, tags) for row in found.rows],
        }

    @staticmethod
    def _plan(source: _Source, options: Options, snapshot: Snapshot) -> Plan:
        choices = {}
        for kind in KINDS:
            given = options.choices.get(kind, {})
            choices[kind] = {normalize_text(name): choice for name, choice in given.items()}
            if len(choices[kind]) != len(given):
                raise _mapping_error("Two choices are for the same name.", field=kind)
        for choice in choices.get("brands", {}).values():
            if choice.origin_country_code is not None and choice.origin_country_code not in snapshot.countries:
                raise _mapping_error("The country code does not exist.", field="origin_country_code")
        return plan(source.rows, choices, snapshot, options.strategy)

    @staticmethod
    def _digest(session: Session, options: Options, found: Plan, shown: dict[str, Any]) -> str:
        context = [hashlib.sha256(session.data).hexdigest(), options.canonical()]
        return found.digest(context, shown)

    @staticmethod
    def _summary(found: Plan) -> dict[str, int]:
        summary = dict.fromkeys(("new", "update", "unchanged", "skipped", "error", "needs_resolution"), 0)
        for row in found.rows:
            summary[row.status] += 1
        return summary

    @staticmethod
    def _classifications(found: Plan, snapshot: Snapshot, codes: dict[int, str]) -> dict[str, list[dict[str, Any]]]:
        result = {}
        for kind, entries in found.entries.items():
            result[kind] = [
                {
                    "name": entry.source,
                    "status": entry.status,
                    "id": entry.id if entry.id and entry.id > 0 else None,
                    "stored_name": (
                        snapshot.catalogs[kind][entry.id]["name"] if entry.status in ("existing", "suggested") else None
                    ),
                    "matched": entry.matched,
                    "origin_country_code": codes.get(entry.origin_country_id),
                }
                for _, entry in sorted(entries.items())
            ]
        return result

    @staticmethod
    def _row_view(row: Row, codes: dict[int, str], tags: dict[int, str]) -> dict[str, Any]:
        changes = {}
        for field_name, change in row.changes.items():
            if field_name == "market_country_id":
                field_name, change = "market_country_code", {key: codes.get(value) for key, value in change.items()}
            elif field_name == "tag_ids":
                field_name, change = "tags", {key: sorted(tags[tag] for tag in value) for key, value in change.items()}
            changes[field_name] = change
        return {
            "row": row.number,
            "status": row.status,
            "reasons": row.reasons,
            "warnings": row.warnings,
            "values": row.parsed.values,
            "model_id": None if row.model_id is None else str(row.model_id),
            "revision": None if row.revision is None else str(row.revision),
            "changes": changes,
            # A negative ID is another row of this file.
            "matches": [
                {
                    "model_id": str(match.id) if match.id > 0 else None,
                    "row": -match.id if match.id < 0 else None,
                    "model_name": match.model_name,
                    "reasons": match.reasons,
                    "differing_fields": match.differing_fields,
                }
                for match in row.matches[:5]
            ],
        }

    # --- commit

    def commit(self, session_id: str, token: str, selected: Collection[int]) -> dict[str, Any]:
        with self.sessions.use(session_id) as session:
            if session.token is None or token != session.token:
                raise _stale()
            options = session.options
            source = _read(session, options)
            try:
                result = self._write(session, source, options, set(selected))
            except DuplicateKey as error:
                raise _stale() from error
            except DatabaseUnavailable as error:
                if error.outcome == "unknown":
                    self.sessions.end(session, ErrorCode.IMPORT_SESSION_CONSUMED)
                raise
            self.sessions.end(session, ErrorCode.IMPORT_SESSION_CONSUMED)
            return result

    def _write(self, session: Session, source: _Source, options: Options, selected: set[int]) -> dict[str, Any]:
        with self._database.write() as tx:
            # Once without locks to learn what to lock, then again under the locks: that one counts.
            seen = self._confirmed_plan(tx.connection, session, source, options)
            self._lock(OrderedLocks(tx.connection), seen)
            found = self._confirmed_plan(tx.connection, session, source, options)
            allowed = {row.number for row in found.rows if row.status in SELECTABLE}
            if not selected or selected - allowed:
                raise AppError(
                    422, ErrorCode.VALIDATION_ERROR, "Select rows that the preview shows as ready.",
                    {"rows": sorted(selected - allowed)[:20]},
                )  # fmt: skip
            result = self._apply(tx.connection, found, [row for row in found.rows if row.number in selected])
            tx.commit()
        return result

    def _confirmed_plan(self, connection: Any, session: Session, source: _Source, options: Options) -> Plan:
        snapshot = _snapshot(connection)
        found = self._plan(source, options, snapshot)
        if self._digest(session, options, found, self._shown(snapshot, found)) != session.token:
            raise _stale()
        return found

    @staticmethod
    def _lock(locks: OrderedLocks, found: Plan) -> None:
        rows = [row for row in found.rows if row.status in SELECTABLE]
        entry_ids = {
            kind: {entry.id for entry in found.entries[kind].values() if entry.status == "existing"} for kind in KINDS
        }
        countries = {row.model.get("market_country_id") for row in rows} - {None}
        countries |= {entry.origin_country_id for entry in found.entries["brands"].values()} - {None}
        locks.share("countries", countries)
        locks.share("car_brands", entry_ids["brands"])
        # Exclusive, as for every write that can create a duplicate within a manufacturer.
        locks.exclusive("model_manufacturers", entry_ids["manufacturers"])
        locks.share("tags", entry_ids["tags"])
        locks.exclusive("diecast_models", {row.model_id for row in rows if row.model_id is not None})

    def _apply(self, connection: Any, found: Plan, rows: list[Row]) -> dict[str, Any]:
        created = self._create_entries(connection, found, rows)

        def tags_of(row: Row) -> list[int]:
            return [created["tags"].get(tag, tag) for tag in row.tag_ids]

        new = {}  # row number to (identity key, columns)
        for row in rows:
            if row.status != "new":
                continue
            model = {
                **row.model,
                "car_brand_id": created["brands"].get(row.model["car_brand_id"], row.model["car_brand_id"]),
                "model_manufacturer_id": created["manufacturers"].get(
                    row.model["model_manufacturer_id"], row.model["model_manufacturer_id"]
                ),
            }
            key = identity_key(identity_of(model))
            new[row.number] = (key, {**model, "identity_key": key})
        ids = repository.add_models(connection, [model for _, model in new.values()])
        states, links, results = [], [], []
        for row in rows:
            model_id = row.model_id
            if row.status == "new":
                model_id = ids[new[row.number][0]]
                states.append({"model_id": model_id, **row.state})
                links += [(model_id, tag) for tag in tags_of(row)]
            elif row.status == "update":
                repository.change_model(connection, model_id, row.model)
                repository.change_state(connection, model_id, row.state)
                if "tag_ids" in row.changes:
                    linked = repository.tag_ids(connection, model_id)
                    links += [(model_id, tag) for tag in set(tags_of(row)) - linked]
            results.append({"row": row.number, "result": row.status, "model_id": str(model_id)})
        repository.add_states(connection, states)
        repository.add_links(connection, links)
        counts = {status: sum(item["result"] == status for item in results) for status in SELECTABLE}
        return {
            "created": counts["new"],
            "updated": counts["update"],
            "unchanged": counts["unchanged"],
            "created_entries": {kind: len(found_ids) for kind, found_ids in created.items()},
            "rows": results,
        }

    @staticmethod
    def _create_entries(connection: Any, found: Plan, rows: list[Row]) -> dict[str, dict[int, int]]:
        """Only the new names that a selected row really uses. Returns placeholder ID to stored ID."""
        used: dict[str, set[int]] = {kind: set() for kind in KINDS}
        for row in rows:
            if row.status == "new":
                used["brands"].add(row.model["car_brand_id"])
                used["manufacturers"].add(row.model["model_manufacturer_id"])
            if row.status in ("new", "update"):
                used["tags"].update(row.tag_ids)
        created: dict[str, dict[int, int]] = {kind: {} for kind in KINDS}
        for kind, table in _KIND_TABLES.items():
            for key, entry in sorted(found.entries[kind].items()):
                if entry.status != "new" or entry.id not in used[kind]:
                    continue
                stored = {"name": entry.source, "normalized_name": key}
                if kind == "brands":
                    stored["origin_country_id"] = entry.origin_country_id
                created[kind][entry.id] = catalog.add(connection, table, stored)
        return created
