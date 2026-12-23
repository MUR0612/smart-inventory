"""What a search for items asks. Values of one tuple are alternatives; different filters must all hold."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchQuery:
    text: str | None = None
    statuses: tuple[str, ...] = ()
    origin_country_ids: tuple[int, ...] = ()
    market_country_ids: tuple[int, ...] = ()
    car_brand_ids: tuple[int, ...] = ()
    manufacturer_ids: tuple[int, ...] = ()
    scales: tuple[int, ...] = ()
    scale_unknown: bool = False
    categories: tuple[str, ...] = ()
    tuners: tuple[str, ...] = ()
    tag_ids: tuple[int, ...] = ()
    all_tags: bool = False
    sort: str = "created_at"
    descending: bool = True
