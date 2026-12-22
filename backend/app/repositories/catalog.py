"""Countries, car brands, model manufacturers and tags."""

from typing import Any, Literal

from sqlalchemy import Connection, delete, func, insert, select, update

from app.db import tables
from app.db.errors import integrity_errors

Kind = Literal["car_brands", "model_manufacturers", "tags"]
_USED_BY = {
    "car_brands": tables.diecast_models.c.car_brand_id,
    "model_manufacturers": tables.diecast_models.c.model_manufacturer_id,
    "tags": tables.diecast_model_tags.c.tag_id,
}


def countries(connection: Connection, country_id: int | None = None) -> list[dict[str, Any]]:
    query = select(tables.countries).order_by(tables.countries.c.name, tables.countries.c.id)
    if country_id is not None:
        query = query.where(tables.countries.c.id == country_id)
    return [dict(row) for row in connection.execute(query).mappings()]


def entries(connection: Connection, kind: Kind, entry_id: int | None = None) -> list[dict[str, Any]]:
    """Entries by name, each with the number of items that use it."""
    source = getattr(tables, kind)
    count = select(func.count()).where(_USED_BY[kind] == source.c.id).scalar_subquery()
    columns = [source.c.id, source.c.name, source.c.created_at, source.c.updated_at, count.label("model_count")]
    if kind == "car_brands":
        columns.append(source.c.origin_country_id)
    query = select(*columns).order_by(source.c.name, source.c.id)
    if entry_id is not None:
        query = query.where(source.c.id == entry_id)
    return [dict(row) for row in connection.execute(query).mappings()]


def usage(connection: Connection, kind: Kind, entry_id: int) -> int:
    return connection.execute(select(func.count()).where(_USED_BY[kind] == entry_id)).scalar_one()


def add(connection: Connection, kind: Kind, values: dict[str, Any]) -> int:
    with integrity_errors():
        return connection.execute(insert(getattr(tables, kind)).values(values)).lastrowid


def change(connection: Connection, kind: Kind, entry_id: int, values: dict[str, Any]) -> None:
    source = getattr(tables, kind)
    with integrity_errors():
        connection.execute(update(source).where(source.c.id == entry_id).values(values))


def remove(connection: Connection, kind: Kind, entry_id: int) -> None:
    source = getattr(tables, kind)
    with integrity_errors():
        connection.execute(delete(source).where(source.c.id == entry_id))


def names(connection: Connection, kind: Kind) -> dict[int, dict[str, Any]]:
    """Every entry by ID, without the usage counts."""
    return {row["id"]: dict(row) for row in connection.execute(select(getattr(tables, kind))).mappings()}
