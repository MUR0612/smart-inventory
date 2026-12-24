"""Collection items: the model row, its state row, its tag links and its cover image."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import Connection, delete, func, insert, select, update

from app.db import tables
from app.db.errors import integrity_errors

_models = tables.diecast_models
_states = tables.collections
_links = tables.diecast_model_tags
_covers = tables.model_covers

# Everything but the image itself, which only cover_content() reads.
_COVER_FACTS = ("digest", "width", "height")


def details(connection: Connection, ids: Iterable[int]) -> list[dict[str, Any]]:
    """Complete items in the order of ``ids``, with labels instead of bare references."""
    wanted = list(ids)
    if not wanted:
        return []
    brand, maker = tables.car_brands, tables.model_manufacturers
    origin, market = tables.countries.alias("origin"), tables.countries.alias("market")
    query = (
        select(
            _models,
            *(_states.c[name] for name in ("owned_quantity", "preorder_quantity", "is_wishlist", "notes")),
            brand.c.name.label("brand_name"),
            maker.c.name.label("maker_name"),
            *(origin.c[name].label(f"origin_{name}") for name in ("id", "code", "name")),
            *(market.c[name].label(f"market_{name}") for name in ("id", "code", "name")),
            *(_covers.c[name].label(f"cover_{name}") for name in _COVER_FACTS),
        )
        .prefix_with("STRAIGHT_JOIN")  # see search._joined
        .join_from(_models, _states, _states.c.model_id == _models.c.id)
        .join(brand, brand.c.id == _models.c.car_brand_id)
        .join(maker, maker.c.id == _models.c.model_manufacturer_id)
        .outerjoin(origin, origin.c.id == brand.c.origin_country_id)
        .outerjoin(market, market.c.id == _models.c.market_country_id)
        .outerjoin(_covers, _covers.c.model_id == _models.c.id)
        .where(_models.c.id.in_(wanted))
    )
    found = {row["id"]: dict(row) for row in connection.execute(query).mappings()}
    for row in found.values():
        row["tags"] = []
    tag_query = (
        select(_links.c.model_id, tables.tags.c.id, tables.tags.c.name)
        .join_from(_links, tables.tags, tables.tags.c.id == _links.c.tag_id)
        .where(_links.c.model_id.in_(wanted))
        .order_by(tables.tags.c.name, tables.tags.c.id)
    )
    for model_id, tag_id, name in connection.execute(tag_query):
        found[model_id]["tags"].append({"id": tag_id, "name": name})
    return [found[item] for item in wanted if item in found]


def row(connection: Connection, model_id: int) -> dict[str, Any] | None:
    found = connection.execute(select(_models).where(_models.c.id == model_id)).mappings().one_or_none()
    return dict(found) if found else None


def rows(connection: Connection, ids: Iterable[int]) -> list[dict[str, Any]]:
    query = select(_models).where(_models.c.id.in_(list(ids))).order_by(_models.c.id)
    return [dict(found) for found in connection.execute(query).mappings()]


def with_key(connection: Connection, key: bytes) -> dict[str, Any] | None:
    found = connection.execute(select(_models).where(_models.c.identity_key == key)).mappings().one_or_none()
    return dict(found) if found else None


def of_maker(connection: Connection, maker_id: int, is_customized: bool) -> list[tuple[int, int, str, str | None]]:
    """(id, brand, model name, product code): just enough to pick possible duplicates."""
    query = select(_models.c.id, _models.c.car_brand_id, _models.c.model_name, _models.c.product_code).where(
        _models.c.model_manufacturer_id == maker_id, _models.c.is_customized == is_customized
    )
    return [tuple(found) for found in connection.execute(query)]


def add_model(connection: Connection, values: dict[str, Any]) -> int:
    with integrity_errors():
        return connection.execute(insert(_models).values(values)).lastrowid


def add_state(connection: Connection, model_id: int, values: dict[str, Any]) -> None:
    connection.execute(insert(_states).values(model_id=model_id, **values))


def change_model(connection: Connection, model_id: int, values: dict[str, Any]) -> None:
    """Write the given columns. Every call is one new revision, even without columns."""
    with integrity_errors():
        connection.execute(
            update(_models).where(_models.c.id == model_id).values(revision=_models.c.revision + 1, **values)
        )


def change_state(connection: Connection, model_id: int, values: dict[str, Any]) -> None:
    connection.execute(update(_states).where(_states.c.model_id == model_id).values(values))


def state(connection: Connection, model_id: int) -> dict[str, Any]:
    query = select(_states).where(_states.c.model_id == model_id)
    return dict(connection.execute(query).mappings().one())


def notes(connection: Connection, model_id: int) -> str | None:
    return connection.execute(select(_states.c.notes).where(_states.c.model_id == model_id)).scalar_one()


def tag_ids(connection: Connection, model_id: int) -> set[int]:
    return set(connection.execute(select(_links.c.tag_id).where(_links.c.model_id == model_id)).scalars())


def link_tags(connection: Connection, model_id: int, ids: Iterable[int]) -> None:
    if values := [{"model_id": model_id, "tag_id": tag_id} for tag_id in sorted(ids)]:
        connection.execute(insert(_links), values)


def unlink_tags(connection: Connection, model_id: int, ids: Iterable[int]) -> None:
    if wanted := sorted(ids):
        connection.execute(delete(_links).where(_links.c.model_id == model_id, _links.c.tag_id.in_(wanted)))


def linked_to_tag(connection: Connection, tag_id: int) -> list[int]:
    query = select(_links.c.model_id).where(_links.c.tag_id == tag_id).order_by(_links.c.model_id)
    return list(connection.execute(query).scalars())


def raise_revisions(connection: Connection, ids: Iterable[int]) -> None:
    if wanted := list(ids):
        connection.execute(update(_models).where(_models.c.id.in_(wanted)).values(revision=_models.c.revision + 1))


def remove(connection: Connection, model_id: int) -> None:
    """Also removes the state row, the tag links and the cover (ON DELETE CASCADE)."""
    connection.execute(delete(_models).where(_models.c.id == model_id))


def covers(connection: Connection, ids: Iterable[int]) -> dict[int, dict[str, Any]]:
    """Digest and size of the covers that exist, by item."""
    query = select(_covers.c.model_id, *(_covers.c[name] for name in _COVER_FACTS)).where(
        _covers.c.model_id.in_(list(ids))
    )
    return {row["model_id"]: dict(row) for row in connection.execute(query).mappings()}


def cover_content(connection: Connection, model_id: int) -> bytes:
    return connection.execute(select(_covers.c.content).where(_covers.c.model_id == model_id)).scalar_one()


def store_cover(connection: Connection, model_id: int, values: dict[str, Any], replace: bool) -> None:
    if replace:
        change = update(_covers).where(_covers.c.model_id == model_id)
        connection.execute(change.values(created_at=func.utc_timestamp(6), **values))
    else:
        connection.execute(insert(_covers).values(model_id=model_id, **values))


def remove_cover(connection: Connection, model_id: int) -> None:
    connection.execute(delete(_covers).where(_covers.c.model_id == model_id))


def move_cover(connection: Connection, source_id: int, target_id: int) -> None:
    """The target must not have one."""
    connection.execute(update(_covers).where(_covers.c.model_id == source_id).values(model_id=target_id))


def all_items(connection: Connection) -> dict[int, dict[str, Any]]:
    """Every item with its state and tag IDs, for comparing a whole import file with what is stored."""
    query = select(
        _models, *(_states.c[name] for name in ("owned_quantity", "preorder_quantity", "is_wishlist", "notes"))
    ).join_from(_models, _states, _states.c.model_id == _models.c.id)
    found = {row["id"]: {**row, "tag_ids": set()} for row in connection.execute(query).mappings()}
    for model_id, tag_id in connection.execute(select(_links.c.model_id, _links.c.tag_id)):
        if model_id in found:
            found[model_id]["tag_ids"].add(tag_id)
    return found


# Bulk inserts for imports: up to 10,000 items cannot afford one round trip per row.
BULK = 1000


def add_models(connection: Connection, values: list[dict[str, Any]]) -> dict[bytes, int]:
    """Returns identity key to new ID. Every dictionary must have the same keys."""
    found: dict[bytes, int] = {}
    for start in range(0, len(values), BULK):
        batch = values[start : start + BULK]
        with integrity_errors():
            connection.execute(insert(_models), batch)
        keys = [value["identity_key"] for value in batch]
        query = select(_models.c.identity_key, _models.c.id).where(_models.c.identity_key.in_(keys))
        found |= {bytes(key): model_id for key, model_id in connection.execute(query)}
    return found


def add_states(connection: Connection, values: list[dict[str, Any]]) -> None:
    for start in range(0, len(values), BULK):
        connection.execute(insert(_states), values[start : start + BULK])


def add_links(connection: Connection, links: list[tuple[int, int]]) -> None:
    """(model ID, tag ID) pairs that do not exist yet."""
    values = [{"model_id": model_id, "tag_id": tag_id} for model_id, tag_id in sorted(links)]
    for start in range(0, len(values), BULK):
        connection.execute(insert(_links), values[start : start + BULK])
