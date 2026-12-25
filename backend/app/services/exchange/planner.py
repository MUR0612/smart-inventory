"""Decide what an import would do. Pure: the same file, choices and stored data give the same plan.

Preview shows a plan and its digest. Commit builds the plan again from the data it has locked; a different digest
means that something the user saw is no longer true.

Catalog entries that do not exist yet have negative placeholder IDs, so that rows can be compared with each other
before anything is written.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from ..duplicates import Match, common_reasons, compare, identity_of, loose_values
from ..identity import IdentityFields, identity_key, normalize, normalize_text
from ..transitions import MAX_QUANTITY, MAX_TAGS
from .values import Parsed

SHOWN_MATCHES = 5
SELECTABLE = frozenset({"new", "update", "unchanged"})
KINDS = {"brands": "car_brand", "manufacturers": "model_manufacturer", "tags": "tags"}
_EXTRA_FIELDS = ("vehicle_year_end", "market_country_id", "vehicle_category", "release_year", "customization_notes")
_IDENTITY_TEXT = (
    "model_name", "generation", "vehicle_variant", "vehicle_year", "tuner", "product_series", "product_code",
    "scale_denominator", "color", "livery", "race_number", "edition",
)  # fmt: skip


@dataclass(frozen=True)
class Choice:
    """What the user decided for one brand, manufacturer or tag name in the file."""

    id: int | None = None
    create: bool = False
    origin_country_code: str | None = None


@dataclass(frozen=True)
class Decision:
    """What the user decided for one row."""

    skip: bool = False
    apply_changes: bool = False  # only matters for the skip strategy
    match_model_id: int | None = None
    create_distinct: bool = False
    accept_numeric: bool = False
    values: Mapping[str, str] = field(default_factory=dict)
    fill: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Snapshot:
    """The stored data that a plan depends on."""

    countries: Mapping[str, int]  # code to ID
    catalogs: Mapping[str, Mapping[int, Mapping[str, Any]]]  # per kind: ID to row
    items: Mapping[int, Mapping[str, Any]]  # ID to model and state columns, plus "tag_ids"


@dataclass
class Row:
    number: int
    parsed: Parsed
    decision: Decision
    status: str = ""
    reasons: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    identity: IdentityFields | None = None
    extra: dict[str, Any] = field(default_factory=dict)  # given values outside the identity, as columns
    model_id: int | None = None
    revision: int | None = None
    model: dict[str, Any] = field(default_factory=dict)  # columns to insert, or to change
    state: dict[str, Any] = field(default_factory=dict)  # columns after the import
    tag_ids: list[int] = field(default_factory=list)  # all tags after the import
    changes: dict[str, dict[str, Any]] = field(default_factory=dict)
    matches: list[Match] = field(default_factory=list)

    def error(self, code: str, **more: Any) -> None:
        self.status = "error"
        self.reasons.append({"code": code, **more})

    def undecided(self, code: str, **more: Any) -> None:
        if self.status != "error":
            self.status = "needs_resolution"
        self.reasons.append({"code": code, **more})


@dataclass
class Entry:
    """A name from the file and the catalog entry that it stands for."""

    source: str
    status: str  # existing, new, suggested (an equal name, not yet confirmed) or unresolved
    id: int | None = None
    matched: str | None = None
    origin_country_id: int | None = None


@dataclass
class Plan:
    rows: list[Row]
    entries: dict[str, dict[str, Entry]]  # per kind: normalized name to entry

    def digest(self, context: Any, shown: Any) -> str:
        """``shown`` is what the user sees of this plan; a renamed brand or match changes it, not the IDs."""
        rows = [
            [r.number, r.status, r.model_id, r.revision, r.model, r.state, r.tag_ids, [m.id for m in r.matches]]
            for r in self.rows
        ]
        entries = {
            kind: [[key, e.status, e.id, e.origin_country_id] for key, e in sorted(found.items())]
            for kind, found in self.entries.items()
        }
        canonical = json.dumps(
            [context, rows, entries, shown], ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def plan(
    rows: Sequence[tuple[int, Parsed, Decision]],
    choices: Mapping[str, Mapping[str, Choice]],
    snapshot: Snapshot,
    strategy: str,
) -> Plan:
    planned = [Row(number, parsed, decision) for number, parsed, decision in rows]
    active = []
    for row in planned:
        if row.decision.skip:
            row.status = "skipped"
        elif row.parsed.errors:
            row.status, row.reasons = "error", list(row.parsed.errors)
        else:
            active.append(row)
    entries = {kind: _entries(kind, active, choices.get(kind, {}), snapshot) for kind in KINDS}
    index = _Index(snapshot.items)
    for row in active:
        _resolve(row, entries, snapshot)
        if not row.status:
            _decide(row, index, snapshot, strategy)
    _within_file(planned)
    return Plan(planned, entries)


def _names(row: Row, kind: str) -> list[str]:
    value = row.parsed.values.get(KINDS[kind])
    if value is None:
        return []
    return value if kind == "tags" else [value]


def _entries(kind: str, rows: list[Row], choices: Mapping[str, Choice], snapshot: Snapshot) -> dict[str, Entry]:
    stored = snapshot.catalogs[kind]
    by_name = {row["normalized_name"]: entry_id for entry_id, row in stored.items()}
    sources: dict[str, str] = {}
    for row in rows:
        for name in _names(row, kind):
            sources.setdefault(normalize_text(name), name)
    found, created = {}, 0
    for key in sorted(sources):
        choice, existing = choices.get(key), by_name.get(key)
        entry = Entry(sources[key], "unresolved")
        if choice is None:
            if existing is not None:
                entry.status, entry.id = "suggested", existing
        elif choice.create:
            # An entry with this name cannot be created twice; the user has to choose the stored one.
            if existing is None:
                created += 1
                entry.status, entry.id = "new", -created
                entry.origin_country_id = snapshot.countries.get(choice.origin_country_code or "")
        elif choice.id in stored:
            entry.status, entry.id, entry.matched = "existing", choice.id, "chosen"
        if entry.status in ("existing", "suggested") and kind == "brands":
            entry.origin_country_id = stored[entry.id]["origin_country_id"]
        found[key] = entry
    return found


def _resolve(row: Row, entries: dict[str, dict[str, Entry]], snapshot: Snapshot) -> None:
    """Replace names and country codes by IDs."""
    values = row.parsed.values
    for name in ("origin_country_code", "market_country_code"):
        if name in values and values[name] not in snapshot.countries:
            row.error("UNKNOWN_COUNTRY", field=name)
    ids: dict[str, list[int]] = {}
    for kind, column in KINDS.items():
        ids[kind] = []
        for name in _names(row, kind):
            entry = entries[kind][normalize_text(name)]
            if entry.status not in ("existing", "new"):
                row.undecided("UNRESOLVED_NAME", field=column, name=name)
            elif entry.id not in ids[kind]:
                ids[kind].append(entry.id)
    for name in row.parsed.numeric_codes:
        if name not in row.decision.values:
            row.warnings.append({"code": "NUMERIC_CODE", "field": name})
            if not row.decision.accept_numeric:
                row.undecided("CONFIRM_NUMERIC_CODE", field=name)
    if row.status:
        return
    brand = entries["brands"][normalize_text(values["car_brand"])]
    origin = values.get("origin_country_code")
    if origin is not None and snapshot.countries[origin] != brand.origin_country_id:
        row.warnings.append({"code": "BRAND_ORIGIN_KEPT", "field": "origin_country_code"})
    row.identity = IdentityFields(
        car_brand_id=brand.id,
        model_manufacturer_id=ids["manufacturers"][0],
        is_customized=values.get("is_customized", False),
        **{name: values.get(name) for name in _IDENTITY_TEXT},
    )
    row.tag_ids = ids["tags"]
    row.extra = {name: values[name] for name in _EXTRA_FIELDS if name in values}
    if "vehicle_year" in values:  # a filled cell states the whole period, also that it has no last year
        row.extra["vehicle_year_end"] = values.get("vehicle_year_end")
    if "market_country_code" in values:
        row.extra["market_country_id"] = snapshot.countries[values["market_country_code"]]


def _loose_values(identity: IdentityFields) -> dict[str, Any]:
    return loose_values(normalize(identity))


class _Index:
    """Stored items and new rows, findable the way the duplicate rules need them."""

    def __init__(self, items: Mapping[int, Mapping[str, Any]]):
        self.keys = {bytes(item["identity_key"]): item_id for item_id, item in items.items()}
        self.similar: dict[tuple[Any, ...], list[tuple[dict[str, Any], Mapping[str, Any]]]] = {}
        for item in items.values():
            self.add(_loose_values(identity_of(item)), item)

    @staticmethod
    def _groups(values: dict[str, Any]) -> list[tuple[Any, ...]]:
        maker = (values["model_manufacturer_id"], values["is_customized"])
        groups = [("name", *maker, values["car_brand_id"], values["model_name"])]
        if values["product_code"] is not None:
            groups.append(("code", *maker, values["product_code"]))
        return groups

    def add(self, values: dict[str, Any], row: Mapping[str, Any]) -> None:
        for group in self._groups(values):
            self.similar.setdefault(group, []).append((values, row))

    def matches(self, identity: IdentityFields) -> list[Match]:
        wanted = _loose_values(identity)
        found: dict[int, Match] = {}
        for group in self._groups(wanted):
            for values, row in self.similar.get(group, ()):
                if row["id"] in found or not common_reasons(wanted, values):
                    continue
                if match := compare(identity, row):
                    found[row["id"]] = match
        # Stored items first: they can be chosen, and the preview shows only the first matches.
        return [found[item] for item in sorted(found, key=lambda item: (item < 0, abs(item)))]


def _decide(row: Row, index: _Index, snapshot: Snapshot, strategy: str) -> None:
    chosen = row.decision.match_model_id
    existing = index.keys.get(identity_key(row.identity))
    if existing is None:
        row.matches = index.matches(row.identity)
        stored = [match for match in row.matches if match.id > 0]
        if chosen is not None:
            match = next((match for match in stored if match.id == chosen), None)
            if match is None:
                row.error("INVALID_MATCH")
                return
            existing = chosen
            row.warnings.append({"code": "IDENTITY_KEPT", "fields": match.differing_fields})
    elif chosen not in (None, existing):
        row.error("INVALID_MATCH")
        return
    if existing is not None:
        _update(row, snapshot.items[existing], strategy)
        return
    if row.matches and not row.decision.create_distinct:
        row.undecided("POTENTIAL_DUPLICATE")
    else:
        row.status = "new"
    _insert(row)
    if row.status == "new":
        index.add(_loose_values(row.identity), {**row.model, "id": -row.number, "revision": 0})


def _insert(row: Row) -> None:
    values = row.parsed.values
    row.model = {name: getattr(row.identity, name) for name in vars(row.identity)}
    row.model |= {name: row.extra.get(name) for name in _EXTRA_FIELDS}
    row.state = {
        "owned_quantity": values.get("owned_quantity", 0),
        "preorder_quantity": values.get("preorder_quantity", 0),
        "is_wishlist": values.get("is_wishlist", False),
        "notes": values.get("notes"),
    }


def _update(row: Row, item: Mapping[str, Any], strategy: str) -> None:
    """A blank cell keeps what is stored. The skip strategy never touches quantities."""
    values = row.parsed.values
    row.model_id, row.revision = item["id"], item["revision"]
    before = {
        "owned_quantity": item["owned_quantity"],
        "preorder_quantity": item["preorder_quantity"],
        "is_wishlist": bool(item["is_wishlist"]),
        "notes": item["notes"],
    }
    row.state, after_tags = dict(before), set(item["tag_ids"])
    offered = {name: value for name, value in row.extra.items() if value != item[name]}
    # A chosen match keeps its identity, and so its first year; the last year of another period does not fit it.
    if row.identity.vehicle_year != item["vehicle_year"]:
        offered.pop("vehicle_year_end", None)
    offered_state = {
        name: values[name] for name in ("is_wishlist", "notes") if name in values and values[name] != before[name]
    }
    new_tags = set(row.tag_ids) - after_tags
    if strategy != "skip" or row.decision.apply_changes:
        row.model = offered
        row.state |= offered_state
        after_tags |= new_tags
    elif offered or offered_state or new_tags:
        row.warnings.append({"code": "EXISTING_NOT_CHANGED"})
    if strategy != "skip":
        for name in ("owned_quantity", "preorder_quantity"):
            if name not in values:
                continue
            total = values[name] + (before[name] if strategy == "incremental" else 0)
            if total > MAX_QUANTITY:
                row.error("QUANTITY_OVERFLOW", field=name)
                return
            row.state[name] = total
    if len(after_tags) > MAX_TAGS:
        row.error("TOO_MANY_TAGS", field="tags")
        return
    row.tag_ids = sorted(after_tags, key=lambda tag: (tag < 0, abs(tag)))
    row.changes = {name: {"from": item[name], "to": value} for name, value in row.model.items()}
    row.changes |= {
        name: {"from": before[name], "to": value} for name, value in row.state.items() if value != before[name]
    }
    if after_tags != set(item["tag_ids"]):
        row.changes["tag_ids"] = {"from": sorted(item["tag_ids"]), "to": row.tag_ids}
    if "notes" in row.changes and before["notes"] is not None:
        row.warnings.append({"code": "NOTES_REPLACED", "field": "notes"})
    row.status = "update" if row.changes else "unchanged"


def _within_file(rows: list[Row]) -> None:
    """Two rows for one item are never added up; the user keeps one of them."""
    groups: dict[Any, list[Row]] = {}
    for row in rows:
        if row.status in ("error", "skipped") or row.identity is None:
            continue
        target = row.model_id if row.model_id is not None else identity_key(row.identity)
        groups.setdefault(target, []).append(row)
    for same in groups.values():
        if len(same) > 1:
            for row in same:
                row.undecided("DUPLICATE_IN_FILE", rows=[other.number for other in same if other is not row][:20])
