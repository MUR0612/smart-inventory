"""Collection items: the model row, its state row and its tag links."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import Connection, delete, func, insert, select, update

from app.db import tables
from app.db.errors import integrity_errors

_models = tables.diecast_models
_states = tables.collections
_links = tables.diecast_model_tags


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
        )
        .join_from(_models, _states, _states.c.model_id == _models.c.id)
        .join(brand, brand.c.id == _models.c.car_brand_id)
        .join(maker, maker.c.id == _models.c.model_manufacturer_id)
        .outerjoin(origin, origin.c.id == brand.c.origin_country_id)
        .outerjoin(market, market.c.id == _models.c.market_country_id)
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


def newest(connection: Connection, offset: int, limit: int) -> tuple[list[int], int]:
    query = select(_models.c.id).order_by(_models.c.created_at.desc(), _models.c.id.desc()).offset(offset).limit(limit)
    total = connection.execute(select(func.count()).select_from(_models)).scalar_one()
    return list(connection.execute(query).scalars()), total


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
    """Also removes the state row and the tag links (ON DELETE CASCADE)."""
    connection.execute(delete(_models).where(_models.c.id == model_id))
