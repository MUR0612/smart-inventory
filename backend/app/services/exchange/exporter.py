"""Export every item, or every item that matches the filters, from one consistent view of the data."""

from datetime import UTC, datetime
from typing import Any

from app.core.search import SearchQuery
from app.db.uow import Database
from app.repositories import catalog, search
from app.repositories import models as repository

from ..vehicle_years import period_text
from . import columns, readers, writers
from .values import CATEGORIES

MEDIA_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
_BATCH = 1000
_EVERYTHING = 2**62


def portable(row: dict[str, Any]) -> dict[str, Any]:
    """One stored item with names and codes in place of IDs."""
    item = {name: row.get(name) for name in columns.FIELDS}
    item |= {
        "car_brand": row["brand_name"],
        "vehicle_year": period_text(row["vehicle_year"], row["vehicle_year_end"]),
        "origin_country_code": row["origin_code"],
        "model_manufacturer": row["maker_name"],
        "market_country_code": row["market_code"],
        "is_customized": bool(row["is_customized"]),
        "is_wishlist": bool(row["is_wishlist"]),
        "tags": [tag["name"] for tag in row["tags"]],
    }
    return item


class ExportService:
    def __init__(self, database: Database):
        self._database = database

    def export(self, file_format: str, scope: str, query: SearchQuery) -> tuple[bytes, str, bool]:
        """``query`` is the filtered view of the user; scope "all" comes with an empty one. No paging."""
        items = []
        with self._database.read() as connection:
            ids, _ = search.find(connection, query, 0, _EVERYTHING)
            for start in range(0, len(ids), _BATCH):
                items += [portable(row) for row in repository.details(connection, ids[start : start + _BATCH])]
        now = datetime.now(UTC)
        exported_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        if file_format == "csv":
            content = writers.csv_bytes(items)
        elif file_format == "json":
            content = writers.json_bytes(items, scope, exported_at)
        else:
            content = writers.xlsx_bytes(items, scope, exported_at)
        importable = readers.reimportable(file_format, content, len(items))
        return content, f"dcms-export-{now:%Y%m%d-%H%M%S}.{file_format}", importable

    def template(self) -> bytes:
        with self._database.read() as connection:
            countries = [(row["code"], row["name"]) for row in catalog.countries(connection)]
        return writers.template_bytes(countries, CATEGORIES)
