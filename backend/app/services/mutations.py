"""Operations on two items at once: merge and customize (DATA_MODEL, lock order CP-3).

Each has a preview that writes nothing and a commit. The preview returns a
confirmation: a digest of the versions of both items and every chosen value.
The commit must send it back with exactly those values, and repeats all checks
under locks. It keeps a commit and its preview together, it does not prove that
a person looked.

A confirmation is only good for the database and the run of the application that
gave it. After a restore, IDs, revisions and times can all be the same and yet
mean something else, such as a tag ID that was used again. A restored volume is
another database server, and a switch, also one back, restarts the application.
"""

import hashlib
import json
import secrets
from collections.abc import Collection
from dataclasses import asdict, dataclass, fields, replace
from typing import Any

from app.core.errors import AppError, ErrorCode
from app.db.errors import DuplicateKey
from app.db.uow import Database
from app.repositories import catalog, system
from app.repositories import models as repository

from .catalog import reference_not_found
from .collection import CollectionService, check_revision, model_not_found, state_of
from .duplicates import identity_of
from .identity import IdentityFields, identity_key, normalize
from .locks import OrderedLocks
from .transitions import MAX_TAGS, add_owned, merge_defaults, take_owned
from .vehicle_years import period_end

# Fields that are not part of the identity, but that a person wants to see before a merge.
_OTHER_FIELDS = ("vehicle_year_end", "vehicle_category", "market_country_id", "release_year", "customization_notes")


@dataclass(frozen=True)
class NewTarget:
    """The customized item that a transfer creates."""

    fields: dict[str, Any]
    notes: str | None
    tag_ids: Collection[int]
    confirmed_duplicate_ids: Collection[int]


def _with_period(new: NewTarget) -> NewTarget:
    """The new item as it will be stored; preview and commit must confirm the same values."""
    end = period_end(new.fields.get("vehicle_year"), new.fields.get("vehicle_year_end"), "new_target")
    return replace(new, fields={**new.fields, "vehicle_year_end": end})


@dataclass(frozen=True)
class MergedCover:
    """Which cover the merged item gets, and the two that were seen (DECISIONS D24)."""

    side: str | None
    source: str | None
    target: str | None

    @classmethod
    def choose(cls, found: dict[int, dict[str, Any]], source_id: int, target_id: int, wanted: str | None):
        """The cover of the target, else that of the source, unless the client names one that exists."""
        digests = {
            side: found[item]["digest"].hex() if item in found else None
            for side, item in (("source", source_id), ("target", target_id))
        }
        if wanted is not None and digests[wanted] is None:
            fields = [{"loc": ["body", "cover_from"], "type": "no_cover"}]
            raise AppError(422, ErrorCode.VALIDATION_ERROR, "Some values are not valid.", {"fields": fields})
        return cls(wanted or next((side for side in ("target", "source") if digests[side]), None), **digests)

    @property
    def conflict(self) -> bool:
        return None not in (self.source, self.target)


def _digest(place: str, operation: str, values: dict[str, Any]) -> str:
    canonical = json.dumps([place, operation, values], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _version(row: dict[str, Any]) -> list[Any]:
    """Which state of an item was seen. After a restore the same revision can come again with other content, but not
    with the same time."""
    return [row["id"], row["revision"], row["updated_at"].isoformat()]


def _merge_digest(
    place: str,
    source: dict[str, Any],
    target: dict[str, Any],
    state: dict[str, Any],
    tag_ids: Collection[int],
    cover: "MergedCover",
) -> str:
    return _digest(
        place,
        "merge",
        {
            "source": _version(source),
            "target": _version(target),
            "collection": state,
            "tag_ids": sorted(tag_ids),
            "cover": asdict(cover),
        },
    )


def _customize_digest(
    place: str,
    source: dict[str, Any],
    quantity: int,
    target: dict[str, Any] | None = None,
    new: "NewTarget | None" = None,
) -> str:
    # confirmed_duplicate_ids is left out: it answers a question of the preview, and is checked again under lock.
    described = None if new is None else [new.fields, new.notes, sorted(new.tag_ids)]
    seen = target and _version(target)
    values = {"source": _version(source), "quantity": quantity, "target": seen, "new_target": described}
    return _digest(place, "customize", values)


def _require_previewed(given: str, expected: str) -> None:
    if given != expected:
        message = "This is not what was previewed. Preview again, then confirm."
        raise AppError(409, ErrorCode.CONFIRMATION_MISMATCH, message)


def _invalid_target(message: str) -> AppError:
    return AppError(422, ErrorCode.INVALID_MERGE_TARGET, message)


def _require_two(source_id: int, target_id: int) -> None:
    if source_id == target_id:
        raise _invalid_target("Source and target must be different items.")


def _require_customized(target: dict[str, Any]) -> None:
    if not target["is_customized"]:
        raise _invalid_target("Units can only be moved to a customized item.")


def _differences(source: dict[str, Any], target: dict[str, Any]) -> list[str]:
    ours, theirs = normalize(identity_of(source)), normalize(identity_of(target))
    identity = [f.name for f in fields(IdentityFields) if getattr(ours, f.name) != getattr(theirs, f.name)]
    return identity + [name for name in _OTHER_FIELDS if source[name] != target[name]]


class MutationService(CollectionService):
    def __init__(self, database: Database):
        super().__init__(database)
        self._run = secrets.token_hex(16)

    def _place(self, connection: Any) -> str:
        """This run of the application on this database (see above)."""
        return f"{self._run}:{system.server_identity(connection)}"

    # --- merge

    def preview_merge(
        self,
        source_id: int,
        target_id: int,
        state: dict[str, Any] | None,
        tag_ids: Collection[int] | None,
        cover_from: str | None = None,
    ) -> dict[str, Any]:
        """Propose values, and confirm the ones the client chose (the proposal where it chose nothing)."""
        _require_two(source_id, target_id)
        with self._database.read() as connection:
            source, target = (self._existing(connection, item) for item in (source_id, target_id))
            defaults = merge_defaults(state_of(source), state_of(target))
            union = sorted(repository.tag_ids(connection, source_id) | repository.tag_ids(connection, target_id))
            notes = target["notes"] if target["notes"] is not None else source["notes"]
            proposed = {**asdict(defaults), "notes": notes}
            self._require_tags(connection, tag_ids or ())
            chosen_tags = union if tag_ids is None else tag_ids
            covers = repository.covers(connection, (source_id, target_id))
            cover = MergedCover.choose(covers, source_id, target_id, cover_from)
            confirmation = None  # nothing to confirm while the values cannot be committed
            if len(chosen_tags) <= MAX_TAGS and (state is not None or not defaults.overflows):
                place = self._place(connection)
                confirmation = _merge_digest(place, source, target, state or proposed, chosen_tags, cover)
            return {
                "source": self._detail(connection, source_id),
                "target": self._detail(connection, target_id),
                "proposed": {
                    **proposed,
                    "tag_ids": union,
                    "cover_from": MergedCover.choose(covers, source_id, target_id, None).side,
                },
                "quantity_overflow": defaults.overflows,
                "tag_limit_exceeded": len(union) > MAX_TAGS,
                "notes_conflict": None not in (source["notes"], target["notes"]) and source["notes"] != target["notes"],
                "cover_conflict": cover.conflict,
                "differing_fields": _differences(source, target),
                "confirmation": confirmation,
            }

    def merge(
        self,
        source_id: int,
        source_revision: int,
        target_id: int,
        target_revision: int,
        state: dict[str, Any],
        tag_ids: Collection[int],
        confirmation: str,
        cover_from: str | None = None,
    ) -> dict[str, Any]:
        """Give the target the confirmed values and delete the source, in one transaction."""
        _require_two(source_id, target_id)
        expected = {source_id: source_revision, target_id: target_revision}
        with self._database.write() as tx:
            rows = self._read_both(tx.connection, expected)
            self._lock_pair(OrderedLocks(tx.connection), rows, expected, tag_ids)
            covers = repository.covers(tx.connection, (source_id, target_id))
            cover = MergedCover.choose(covers, source_id, target_id, cover_from)
            previewed = _merge_digest(
                self._place(tx.connection), rows[source_id], rows[target_id], state, tag_ids, cover
            )
            _require_previewed(confirmation, previewed)
            linked, wanted = repository.tag_ids(tx.connection, target_id), set(tag_ids)
            repository.change_model(tx.connection, target_id, {})
            repository.change_state(tx.connection, target_id, state)
            repository.unlink_tags(tx.connection, target_id, linked - wanted)
            repository.link_tags(tx.connection, target_id, wanted - linked)
            if cover.side == "source":
                repository.remove_cover(tx.connection, target_id)
                repository.move_cover(tx.connection, source_id, target_id)
            repository.remove(tx.connection, source_id)
            merged = self._detail(tx.connection, target_id)
            tx.commit()
        return merged

    # --- customize

    def preview_customize(
        self, source_id: int, quantity: int, target_id: int | None, new: NewTarget | None
    ) -> dict[str, Any]:
        if target_id is not None:
            _require_two(source_id, target_id)
        new = None if new is None else _with_period(new)
        with self._database.read() as connection:
            source = self._existing(connection, source_id)
            after = take_owned(state_of(source), quantity)
            preview: dict[str, Any] = {
                "source": self._detail(connection, source_id),
                "target": None,
                "duplicate": None,
                "source_owned_after": after.owned_quantity,
                "target_owned_after": quantity,
                "confirmation": None,
            }
            if new is None:
                target = self._existing(connection, target_id)
                _require_customized(target)
                preview["target"] = self._detail(connection, target_id)
                preview["target_owned_after"] = add_owned(state_of(target), quantity).owned_quantity
                preview["confirmation"] = _customize_digest(self._place(connection), source, quantity, target=target)
            else:
                for field, kind in (("car_brand_id", "car_brands"), ("model_manufacturer_id", "model_manufacturers")):
                    if not catalog.entries(connection, kind, new.fields[field]):
                        raise reference_not_found(field)
                market = new.fields.get("market_country_id")
                if market is not None and not catalog.countries(connection, market):
                    raise reference_not_found("market_country_id")
                self._require_tags(connection, new.tag_ids)
                report = self._find_duplicates(connection, identity_of(new.fields), None)
                preview["duplicate"] = report.details()
                if not report.exact:
                    preview["confirmation"] = _customize_digest(self._place(connection), source, quantity, new=new)
            return preview

    def customize_existing(
        self,
        source_id: int,
        source_revision: int,
        quantity: int,
        target_id: int,
        target_revision: int,
        confirmation: str,
    ) -> dict[str, Any]:
        _require_two(source_id, target_id)
        expected = {source_id: source_revision, target_id: target_revision}
        with self._database.write() as tx:
            rows = self._read_both(tx.connection, expected)
            _require_customized(rows[target_id])
            self._lock_pair(OrderedLocks(tx.connection), rows, expected, ())
            source = take_owned(state_of(repository.state(tx.connection, source_id)), quantity)
            target = add_owned(state_of(repository.state(tx.connection, target_id)), quantity)
            previewed = _customize_digest(self._place(tx.connection), rows[source_id], quantity, target=rows[target_id])
            _require_previewed(confirmation, previewed)
            for item, after in ((source_id, source), (target_id, target)):
                repository.change_model(tx.connection, item, {})
                repository.change_state(tx.connection, item, asdict(after))
            result = self._both(tx.connection, source_id, target_id)
            tx.commit()
        return result

    def customize_new(
        self, source_id: int, source_revision: int, quantity: int, new: NewTarget, confirmation: str
    ) -> dict[str, Any]:
        new = _with_period(new)
        identity = identity_of(new.fields)
        try:
            with self._database.write() as tx:
                before = repository.row(tx.connection, source_id)
                check_revision(before, source_revision, source_id)
                locks = OrderedLocks(tx.connection)
                market = new.fields.get("market_country_id")
                if market is not None:
                    self._reference(locks.share("countries", [market]), "market_country_id")
                brand, maker = new.fields["car_brand_id"], new.fields["model_manufacturer_id"]
                brands = locks.share("car_brands", {brand, before["car_brand_id"]})
                self._reference({brand} & brands.keys(), "car_brand_id")
                makers = locks.exclusive("model_manufacturers", {maker, before["model_manufacturer_id"]})
                self._reference({maker} & makers.keys(), "model_manufacturer_id")
                if len(locks.share("tags", new.tag_ids)) != len(new.tag_ids):
                    raise reference_not_found("tag_ids")
                locked = locks.exclusive("diecast_models", [source_id]).get(source_id)
                check_revision(locked, source_revision, source_id)

                source = take_owned(state_of(repository.state(tx.connection, source_id)), quantity)
                self._refuse_duplicates(tx.connection, identity, None, new.confirmed_duplicate_ids)
                _require_previewed(
                    confirmation, _customize_digest(self._place(tx.connection), before, quantity, new=new)
                )
                target_id = repository.add_model(tx.connection, {**new.fields, "identity_key": identity_key(identity)})
                repository.add_state(
                    tx.connection,
                    target_id,
                    {"owned_quantity": quantity, "preorder_quantity": 0, "is_wishlist": False, "notes": new.notes},
                )
                repository.link_tags(tx.connection, target_id, new.tag_ids)
                repository.change_model(tx.connection, source_id, {})
                repository.change_state(tx.connection, source_id, asdict(source))
                result = self._both(tx.connection, source_id, target_id)
                tx.commit()
        except DuplicateKey as error:
            raise self._lost_race(identity) from error
        return result

    # --- shared steps

    @staticmethod
    def _require_tags(connection: Any, tag_ids: Collection[int]) -> None:
        if any(not catalog.entries(connection, "tags", tag_id) for tag_id in tag_ids):
            raise reference_not_found("tag_ids")

    @staticmethod
    def _existing(connection: Any, model_id: int) -> dict[str, Any]:
        """Model columns and state columns of one item, in a read-only view."""
        row = repository.row(connection, model_id)
        if row is None:
            raise model_not_found({"model_id": str(model_id)})
        return {**row, **repository.state(connection, model_id), "id": model_id}

    @staticmethod
    def _read_both(connection: Any, expected: dict[int, int]) -> dict[int, dict[str, Any]]:
        """Without locks, to learn which catalog rows must be locked first."""
        rows = {}
        for item, revision in expected.items():
            rows[item] = repository.row(connection, item)
            check_revision(rows[item], revision, item)
        return rows

    def _lock_pair(
        self,
        locks: OrderedLocks,
        rows: dict[int, dict[str, Any]],
        expected: dict[int, int],
        tag_ids: Collection[int],
    ) -> None:
        """Brands, makers, chosen tags, then both items ascending. Unchanged revisions keep ``rows`` true."""
        locks.share("car_brands", {row["car_brand_id"] for row in rows.values()})
        locks.exclusive("model_manufacturers", {row["model_manufacturer_id"] for row in rows.values()})
        if len(locks.share("tags", tag_ids)) != len(tag_ids):
            raise reference_not_found("tag_ids")
        locked = locks.exclusive("diecast_models", expected)
        for item, revision in expected.items():
            check_revision(locked.get(item), revision, item)

    def _both(self, connection: Any, source_id: int, target_id: int) -> dict[str, Any]:
        return {"source": self._detail(connection, source_id), "target": self._detail(connection, target_id)}
