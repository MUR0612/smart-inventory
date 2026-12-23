"""Filtered, sorted and paged lookup of items, the tuning brands in use, and the overview numbers.

Filters of different kinds must all hold; several values of one kind are
alternatives. Sorting uses only the columns listed here.
"""

from typing import Any

from sqlalchemy import ColumnElement, Connection, and_, case, exists, func, or_, select

from app.core.search import SearchQuery
from app.db import tables

_models = tables.diecast_models
_states = tables.collections
_links = tables.diecast_model_tags
_brands = tables.car_brands
_makers = tables.model_manufacturers

SORTS = {
    "created_at": _models.c.created_at,
    "updated_at": _models.c.updated_at,
    "model_name": _models.c.model_name,
    "brand": _brands.c.name,
    "manufacturer": _makers.c.name,
    "vehicle_year": _models.c.vehicle_year,
    "release_year": _models.c.release_year,
    "scale_denominator": _models.c.scale_denominator,
    "product_code": _models.c.product_code,
    "owned_quantity": _states.c.owned_quantity,
    "preorder_quantity": _states.c.preorder_quantity,
}
STATUSES = {
    "owned": _states.c.owned_quantity > 0,
    "preorder": _states.c.preorder_quantity > 0,
    "wishlist": _states.c.is_wishlist == 1,
}

# When two tuning brand names are the same (DECISIONS D18): case, width and kana script do not count, accents and
# voiced marks do. The columns keep their own collation; the list of names and the filter both use this one.
_TUNER = _models.c.tuner.collate("utf8mb4_0900_as_ci")


def literal_pattern(text: str) -> str:
    """A LIKE pattern that finds ``text`` anywhere, with no character acting as a wildcard."""
    for special in ("\\", "%", "_"):
        text = text.replace(special, "\\" + special)
    return f"%{text}%"


def _conditions(query: SearchQuery) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if query.text:
        pattern = literal_pattern(query.text)
        conditions.append(
            or_(_models.c.model_name.like(pattern, escape="\\"), _models.c.product_code.like(pattern, escape="\\"))
        )
    if query.statuses:
        conditions.append(or_(*(STATUSES[name] for name in query.statuses)))
    for column, values in (
        (_brands.c.origin_country_id, query.origin_country_ids),
        (_models.c.market_country_id, query.market_country_ids),
        (_models.c.car_brand_id, query.car_brand_ids),
        (_models.c.model_manufacturer_id, query.manufacturer_ids),
        (_models.c.vehicle_category, query.categories),
        (_TUNER, query.tuners),
    ):
        if values:
            conditions.append(column.in_(values))
    scales = [_models.c.scale_denominator.in_(query.scales)] if query.scales else []
    if query.scale_unknown:
        scales.append(_models.c.scale_denominator.is_(None))
    if scales:
        conditions.append(or_(*scales))
    if query.tag_ids:
        linked = [
            exists().where(_links.c.model_id == _models.c.id, _links.c.tag_id.in_(ids))
            for ids in ([[tag] for tag in query.tag_ids] if query.all_tags else [list(query.tag_ids)])
        ]
        conditions.append(and_(*linked))
    return conditions


def _joined(statement: Any) -> Any:
    """Every item once, items first: each other table is then one lookup by primary key per item.

    The order is fixed because MySQL can choose a far worse one. A restart soon after a large import or a restore
    can leave its table statistics at "no rows"; it then paired every item with every brand, 2 s for 10,000 items.
    """
    return (
        statement.prefix_with("STRAIGHT_JOIN")
        .select_from(_models)
        .join(_states, _states.c.model_id == _models.c.id)
        .join(_brands, _brands.c.id == _models.c.car_brand_id)
        .join(_makers, _makers.c.id == _models.c.model_manufacturer_id)
    )


def find(connection: Connection, query: SearchQuery, offset: int, limit: int) -> tuple[list[int], int]:
    """The IDs of one page, and how many items match altogether."""
    conditions = _conditions(query)
    total = connection.execute(_joined(select(func.count())).where(*conditions)).scalar_one()
    column = SORTS[query.sort]
    direction = column.desc() if query.descending else column.asc()
    tie = _models.c.id.desc() if query.descending else _models.c.id.asc()
    # Unknown values come last in both directions; the ID makes the order complete.
    page = _joined(select(_models.c.id)).where(*conditions).order_by(column.is_(None), direction, tie)
    return list(connection.execute(page.offset(offset).limit(limit)).scalars()), total


def totals(connection: Connection) -> dict[str, int]:
    def count_if(condition: ColumnElement[bool]) -> Any:
        # Not SUM(condition): SQLAlchemy would give that sum the type boolean and turn any number into 1.
        return func.count(case((condition, 1)))

    statement = select(
        func.count().label("item_count"),
        func.coalesce(func.sum(_states.c.owned_quantity), 0).label("owned_quantity_total"),
        func.coalesce(func.sum(_states.c.preorder_quantity), 0).label("preorder_quantity_total"),
        count_if(STATUSES["owned"]).label("owned_item_count"),
        count_if(STATUSES["preorder"]).label("preorder_item_count"),
        count_if(STATUSES["wishlist"]).label("wishlist_item_count"),
    ).select_from(_states)
    return {name: int(value) for name, value in connection.execute(statement).mappings().one().items()}


def owned_units(connection: Connection) -> list[tuple[int, int, int | None, int]]:
    """(brand, manufacturer, scale, owned units) for every combination that is owned.

    Only the two tables with one row per item are read, so no join can count a unit twice.
    """
    statement = (
        select(
            _models.c.car_brand_id,
            _models.c.model_manufacturer_id,
            _models.c.scale_denominator,
            func.sum(_states.c.owned_quantity),
        )
        .prefix_with("STRAIGHT_JOIN")  # see _joined
        .join_from(_models, _states, _states.c.model_id == _models.c.id)
        .where(STATUSES["owned"])
        .group_by(_models.c.car_brand_id, _models.c.model_manufacturer_id, _models.c.scale_denominator)
    )
    return [(brand, maker, scale, int(units)) for brand, maker, scale, units in connection.execute(statement)]


def tuners(connection: Connection) -> list[dict[str, Any]]:
    """Every tuning brand in use, in the order of the collation, with its number of items.

    Of several spellings the first in binary order stands for all, so the answer depends on the data only.
    """
    name = func.min(_models.c.tuner.collate("utf8mb4_0900_bin"))
    statement = (
        select(name.label("name"), func.count().label("model_count"))
        .where(func.trim(_models.c.tuner) != "")  # also leaves out NULL
        .group_by(_TUNER)
        .order_by(_TUNER)
    )
    return [dict(row) for row in connection.execute(statement).mappings()]
