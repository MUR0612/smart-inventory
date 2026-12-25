"""Collection items: reading, create, edit, delete, state changes, and what counts as a duplicate."""

from collections import Counter
from collections.abc import Callable, Collection, Iterable
from dataclasses import asdict, dataclass
from typing import Any

from app.core.errors import AppError, ConcurrentOperation, ErrorCode
from app.core.search import SearchQuery
from app.db.errors import DuplicateKey
from app.db.uow import Database
from app.repositories import catalog, search
from app.repositories import models as repository

from .catalog import reference_not_found
from .duplicates import Match, compare, identity_of, shortlist
from .identity import IdentityFields, identity_key, normalize
from .locks import OrderedLocks
from .transitions import State
from .vehicle_years import period_end

SHOWN_MATCHES = 20


@dataclass(frozen=True)
class DuplicateReport:
    exact: dict[str, Any] | None
    potential: list[Match]

    def details(self) -> dict[str, Any]:
        if self.exact:
            matches = [Match(self.exact["id"], self.exact["revision"], self.exact["model_name"], [], [])]
        else:
            matches = self.potential
        shown = [asdict(match) for match in matches[:SHOWN_MATCHES]]
        for match in shown:
            match["id"], match["revision"] = str(match["id"]), str(match["revision"])
        result = "exact" if self.exact else "potential" if matches else "new"
        return {"result": result, "match_ids": [str(match.id) for match in matches], "matches": shown}


def model_not_found(details: dict[str, str] | None = None) -> AppError:
    return AppError(404, ErrorCode.MODEL_NOT_FOUND, "The item does not exist.", details)


def check_revision(row: dict[str, Any] | None, expected: int, which: int | None = None) -> None:
    """``which`` names the item in operations that involve two."""
    named = {} if which is None else {"model_id": str(which)}
    if row is None:
        raise model_not_found(named)
    if row["revision"] != expected:
        details = {"current_revision": str(row["revision"]), **named}
        raise AppError(409, ErrorCode.STALE_DATA_VERSION, "The item has changed.", details)


def state_of(row: dict[str, Any]) -> State:
    return State(row["owned_quantity"], row["preorder_quantity"], bool(row["is_wishlist"]))


def _duplicate(report: DuplicateReport) -> AppError:
    if report.exact:
        return AppError(409, ErrorCode.DUPLICATE_MODEL, "This item already exists.", report.details())
    return AppError(409, ErrorCode.POTENTIAL_DUPLICATE, "Similar items exist. Confirm to continue.", report.details())


class CollectionService:
    def __init__(self, database: Database):
        self._database = database

    # --- reading

    def items(self, query: SearchQuery, page: int, page_size: int) -> tuple[list[dict[str, Any]], int]:
        with self._database.read() as connection:
            ids, total = search.find(connection, query, (page - 1) * page_size, page_size)
            return [present(row) for row in repository.details(connection, ids)], total

    def overview(self, include_distributions: bool = False) -> dict[str, Any]:
        with self._database.read() as connection:
            numbers: dict[str, Any] = search.totals(connection)
            if include_distributions:
                numbers["owned_distribution"] = self._distribution(connection)
            return numbers

    @staticmethod
    def _distribution(connection: Any) -> dict[str, list[dict[str, Any]]]:
        """Owned units by brand, manufacturer, scale and brand origin, all summed up from the same rows."""
        units = search.owned_units(connection)
        brands = catalog.names(connection, "car_brands")
        makers = catalog.names(connection, "model_manufacturers")
        countries = {row["id"]: row for row in catalog.countries(connection)}

        def entry(rows: dict[int, dict[str, Any]], key: int) -> dict[str, Any]:
            return {"id": key, "name": rows[key]["name"]}

        return {
            "car_brands": [
                {**entry(brands, key), "owned_quantity": sum_}
                for key, sum_ in ranked((row[0], row[3]) for row in units)
            ],
            "manufacturers": [
                {**entry(makers, key), "owned_quantity": sum_}
                for key, sum_ in ranked((row[1], row[3]) for row in units)
            ],
            "scales": [
                {"scale_denominator": key, "owned_quantity": sum_}
                for key, sum_ in ranked((row[2], row[3]) for row in units)
            ],
            "origin_countries": [
                {"country": countries.get(key), "owned_quantity": sum_}
                for key, sum_ in ranked((brands[row[0]]["origin_country_id"], row[3]) for row in units)
            ],
        }

    def tuners(self) -> list[dict[str, Any]]:
        with self._database.read() as connection:
            return search.tuners(connection)

    def item(self, model_id: int) -> dict[str, Any]:
        with self._database.read() as connection:
            return self._detail(connection, model_id)

    def check_duplicates(self, candidate: dict[str, Any], exclude: int | None) -> DuplicateReport:
        """Advice before a write. The write itself checks again, under locks."""
        with self._database.read() as connection:
            for field, kind in (("car_brand_id", "car_brands"), ("model_manufacturer_id", "model_manufacturers")):
                if not catalog.entries(connection, kind, candidate[field]):
                    raise reference_not_found(field)
            return self._find_duplicates(connection, IdentityFields(**candidate), exclude)

    # --- writing

    def create(
        self, fields: dict[str, Any], state: dict[str, Any], tag_ids: Collection[int], confirmed: Collection[int]
    ) -> dict[str, Any]:
        identity = identity_of(fields)
        end = period_end(identity.vehicle_year, fields.get("vehicle_year_end"))
        fields = {**fields, "vehicle_year_end": end}
        try:
            with self._database.write() as tx:
                locks = OrderedLocks(tx.connection)
                self._lock_references(locks, fields, tag_ids, identity=True)
                self._refuse_duplicates(tx.connection, identity, None, confirmed)
                model_id = repository.add_model(tx.connection, {**fields, "identity_key": identity_key(identity)})
                repository.add_state(tx.connection, model_id, state)
                repository.link_tags(tx.connection, model_id, tag_ids)
                created = self._detail(tx.connection, model_id)
                tx.commit()
        except DuplicateKey as error:
            raise self._lost_race(identity) from error
        return created

    def edit(
        self,
        model_id: int,
        expected_revision: int,
        fields: dict[str, Any],
        state: dict[str, Any],
        tag_ids: Collection[int] | None,
        confirmed: Collection[int],
    ) -> dict[str, Any]:
        """Change what differs. All changes together are one new revision; no change is none."""
        identity = None
        try:
            with self._database.write() as tx:
                # Read without a lock to learn which catalog rows must be locked first.
                before = repository.row(tx.connection, model_id)
                check_revision(before, expected_revision)
                # A new first year without a last one ends the period; a last one alone joins the stored first.
                if "vehicle_year" in fields or "vehicle_year_end" in fields:
                    start = fields.get("vehicle_year", before["vehicle_year"])
                    fields = {**fields, "vehicle_year_end": period_end(start, fields.get("vehicle_year_end"))}
                changes = {name: value for name, value in fields.items() if before[name] != value}
                after = {**before, **changes}
                identity = identity_of(after)
                key = identity_key(identity)
                new_identity = key != before["identity_key"]
                linked = repository.tag_ids(tx.connection, model_id)
                wanted = linked if tag_ids is None else set(tag_ids)

                locks = OrderedLocks(tx.connection)
                references = after if new_identity else changes
                self._lock_references(locks, references, wanted - linked, identity=new_identity)
                locked = locks.exclusive("diecast_models", [model_id]).get(model_id)
                check_revision(locked, expected_revision)
                # The revision is unchanged, so everything read above is still true.
                if new_identity:
                    self._refuse_duplicates(tx.connection, identity, model_id, confirmed)

                notes_change = "notes" in state and state["notes"] != repository.notes(tx.connection, model_id)
                if changes or notes_change or wanted != linked:
                    if new_identity:
                        changes["identity_key"] = key
                    repository.change_model(tx.connection, model_id, changes)
                    if notes_change:
                        repository.change_state(tx.connection, model_id, {"notes": state["notes"]})
                    repository.unlink_tags(tx.connection, model_id, linked - wanted)
                    repository.link_tags(tx.connection, model_id, wanted - linked)
                edited = self._detail(tx.connection, model_id)
                tx.commit()
        except DuplicateKey as error:
            raise self._lost_race(identity) from error
        return edited

    def delete(self, model_id: int, expected_revision: int) -> None:
        with self._database.write() as tx:
            locked = OrderedLocks(tx.connection).exclusive("diecast_models", [model_id]).get(model_id)
            check_revision(locked, expected_revision)
            repository.remove(tx.connection, model_id)
            tx.commit()

    def change_state(self, model_id: int, expected_revision: int, change: Callable[[State], State]) -> dict[str, Any]:
        """Apply one quantity or wishlist operation under the lock of the item.

        A change is one new revision; an operation that changes nothing is none.
        """
        with self._database.write() as tx:
            locked = OrderedLocks(tx.connection).exclusive("diecast_models", [model_id]).get(model_id)
            check_revision(locked, expected_revision)
            before = state_of(repository.state(tx.connection, model_id))
            after = change(before)
            if after != before:
                repository.change_model(tx.connection, model_id, {})
                repository.change_state(tx.connection, model_id, asdict(after))
            changed = self._detail(tx.connection, model_id)
            tx.commit()
        return changed

    # --- shared steps

    @staticmethod
    def _reference(found: Collection[int], field: str) -> None:
        if not found:
            raise reference_not_found(field)

    def _lock_references(
        self, locks: OrderedLocks, fields: dict[str, Any], tag_ids: Collection[int], identity: bool
    ) -> None:
        """Lock every catalog row the write depends on, in the global order."""
        market = fields.get("market_country_id")
        if market is not None:
            self._reference(locks.share("countries", [market]), "market_country_id")
        if identity:
            self._reference(locks.share("car_brands", [fields["car_brand_id"]]), "car_brand_id")
            # Exclusive: serializes the duplicate check with every other write for this maker.
            self._reference(
                locks.exclusive("model_manufacturers", [fields["model_manufacturer_id"]]), "model_manufacturer_id"
            )
        if len(locks.share("tags", tag_ids)) != len(tag_ids):
            raise reference_not_found("tag_ids")

    @staticmethod
    def _find_duplicates(connection: Any, identity: IdentityFields, exclude: int | None) -> DuplicateReport:
        existing = repository.with_key(connection, identity_key(identity))
        if existing and existing["id"] != exclude:
            if normalize(identity_of(existing)) != normalize(identity):
                raise RuntimeError("two different items have the same identity key")
            return DuplicateReport(existing, [])
        light = repository.of_maker(connection, identity.model_manufacturer_id, identity.is_customized)
        ids = [item_id for item_id in shortlist(identity, light) if item_id != exclude]
        found = (compare(identity, row) for row in (repository.rows(connection, ids) if ids else []))
        return DuplicateReport(None, [match for match in found if match])

    def _refuse_duplicates(
        self, connection: Any, identity: IdentityFields, exclude: int | None, confirmed: Collection[int]
    ) -> None:
        report = self._find_duplicates(connection, identity, exclude)
        if report.exact or {match.id for match in report.potential} - set(confirmed):
            raise _duplicate(report)

    def _lost_race(self, identity: IdentityFields) -> AppError:
        """The unique key refused a row that the check before had not seen."""
        with self._database.read() as connection:
            existing = repository.with_key(connection, identity_key(identity))
        return _duplicate(DuplicateReport(existing, [])) if existing else ConcurrentOperation()

    @staticmethod
    def _detail(connection: Any, model_id: int) -> dict[str, Any]:
        found = repository.details(connection, [model_id])
        if not found:
            raise model_not_found()
        return present(found[0])


def ranked(units: Iterable[tuple[int | None, int]]) -> list[tuple[int | None, int]]:
    """The sum of each key: largest first, equal ones by key, and the unknown one (None) always last."""
    sums: Counter[int | None] = Counter()
    for key, number in units:
        sums[key] += number
    return sorted(sums.items(), key=lambda item: (item[0] is None, -item[1], item[0]))


def present(row: dict[str, Any]) -> dict[str, Any]:
    """Nest the flat row the way the API shows it."""

    def country(prefix: str) -> dict[str, Any] | None:
        if row[f"{prefix}_id"] is None:
            return None
        return {name: row[f"{prefix}_{name}"] for name in ("id", "code", "name")}

    return {
        **row,
        "car_brand": {"id": row["car_brand_id"], "name": row["brand_name"], "origin_country": country("origin")},
        "model_manufacturer": {"id": row["model_manufacturer_id"], "name": row["maker_name"]},
        "market_country": country("market"),
        "collection": {name: row[name] for name in ("owned_quantity", "preorder_quantity", "is_wishlist", "notes")},
        "cover": None
        if row["cover_digest"] is None
        else {"digest": row["cover_digest"].hex(), "width": row["cover_width"], "height": row["cover_height"]},
    }
