"""Read-only catalog data and local-first vehicle lookup."""

import re
import unicodedata
from contextlib import suppress
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from app.services.identity import normalize_text
from app.services.text import InvalidText, clean_line

from .cache import Cache, key, read_json, record
from .wikimedia import QID, WIKIDATA, Unavailable, Wikimedia

DATA_DIR = Path(__file__).with_name("data")
MAX_CANDIDATES = 20
Online = Literal["off", "not_needed", "used", "failed"]
WikidataId = Annotated[str, Field(pattern=QID)]


class CatalogEntry(BaseModel):
    name: str
    aliases: list[str]
    country_code: str | None
    slug: str


class _CatalogRow(BaseModel):
    name: str
    aliases: list[str]
    country_code: str | None


class Catalog(BaseModel):
    car_brands: list[CatalogEntry]
    manufacturers: list[CatalogEntry]
    tuners: list[CatalogEntry]


class _Vehicle(BaseModel):
    brand: str
    model_name: str
    generation: str | None
    variant: str | None
    production_start: int | None
    production_end: int | None
    wikidata_id: WikidataId | None


class _VehicleRow(_Vehicle):
    aliases: list[str]


class Candidate(_Vehicle):
    source: Literal["local", "wikidata"]
    source_url: str | None


class SearchResult(BaseModel):
    candidates: list[Candidate]
    online: Online


def _slug(name: str) -> str:
    plain = "".join(char for char in unicodedata.normalize("NFKD", name) if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def _array(value: Any) -> list:
    return value if isinstance(value, list) else []


def _catalog_entries(path: Path) -> list[CatalogEntry]:
    entries = []
    for value in _array(read_json(path)):
        if row := record(_CatalogRow, value):
            entries.append(CatalogEntry(**row.model_dump(), slug=_slug(row.name)))
    return entries


def _entity_url(qid: str | None) -> str | None:
    return f"https://{WIKIDATA}/wiki/{qid}" if qid is not None else None


class VehicleReference:
    def __init__(self, cache: Cache, wikimedia: Wikimedia, data_dir: Path = DATA_DIR):
        self._cache, self._wikimedia = cache, wikimedia
        self.catalog = Catalog(**{kind: _catalog_entries(data_dir / f"{kind}.json") for kind in Catalog.model_fields})
        self._brands = {
            normalize_text(name): entry.name
            for entry in self.catalog.car_brands
            for name in (entry.name, *entry.aliases)
            if normalize_text(name)
        }
        # A canonical spelling takes precedence if it is another entry's alias.
        self._brands.update({normalize_text(entry.name): entry.name for entry in self.catalog.car_brands})
        self._vehicles: dict[str | None, list[tuple[set[str], Candidate]]] = {}
        for value in _array(read_json(data_dir / "vehicles.json")):
            if row := record(_VehicleRow, value):
                names = {normalize_text(name) for name in (row.model_name, *row.aliases)}
                candidate = Candidate(
                    **row.model_dump(exclude={"aliases"}), source="local", source_url=_entity_url(row.wikidata_id)
                )
                self._vehicles.setdefault(normalize_text(row.brand), []).append((names - {None}, candidate))

    def search_key(self, brand: str, query: str) -> tuple[str | None, str | None]:
        return normalize_text(self._brand(brand)), normalize_text(query)

    def _brand(self, brand: str) -> str:
        return self._brands.get(normalize_text(brand), brand)

    def search(self, brand: str, query: str, online: bool) -> SearchResult:
        brand = self._brand(brand)
        brand_key, query_key = normalize_text(brand), normalize_text(query)
        if not brand_key or not query_key:
            return SearchResult(candidates=[], online="not_needed" if online else "off")
        local = self._local(brand_key, query_key)
        if local:
            return SearchResult(candidates=local, online="not_needed" if online else "off")
        path = self._cache.path("vehicles", key(brand_key, query_key))
        cached = [
            candidate for item in _array(read_json(path))[:MAX_CANDIDATES] if (candidate := record(Candidate, item))
        ]
        if cached or not online:
            return SearchResult(candidates=cached, online="not_needed" if online else "off")
        try:
            candidates = self._remote(brand, query)
        except Unavailable:
            return SearchResult(candidates=[], online="failed")
        if candidates:
            with suppress(OSError):  # A search can still be useful with an unwritable cache.
                self._cache.write_json(path, [candidate.model_dump() for candidate in candidates])
        return SearchResult(candidates=candidates, online="used")

    def _local(self, brand: str, query: str) -> list[Candidate]:
        exact, prefix = [], []
        for names, candidate in self._vehicles.get(brand, ()):
            if query in names:
                exact.append(candidate)
            elif any(name.startswith(query) for name in names):
                prefix.append(candidate)
        return (exact + prefix)[:MAX_CANDIDATES]

    def _remote(self, brand: str, query: str) -> list[Candidate]:
        text = f"{brand} {query}"
        wanted = normalize_text(text)
        result = self._wikimedia.api(
            WIKIDATA, action="wbsearchentities", type="item", language="en", search=text, limit=str(MAX_CANDIDATES)
        )
        hits = result.get("search")
        if not isinstance(hits, list):
            raise Unavailable
        candidates, seen = [], set()
        for hit in hits[:MAX_CANDIDATES]:
            if not isinstance(hit, dict):
                continue
            match = hit.get("match")
            name = match.get("text") if isinstance(match, dict) else None
            qid = hit.get("id")
            if not isinstance(name, str) or not isinstance(qid, str) or qid in seen or not re.fullmatch(QID, qid):
                continue
            # Use the matching public name. Search results can include unrelated entities.
            normalized = normalize_text(name) or ""
            if normalized != wanted and not normalized.startswith(wanted + " "):
                continue
            try:
                clean = clean_line(name)
            except InvalidText:
                continue
            model = clean.split(" ", len(brand.split()))[-1] if clean else ""
            if model and len(model) <= 150:
                candidates.append(
                    Candidate(
                        brand=brand,
                        model_name=model,
                        generation=None,
                        variant=None,
                        production_start=None,
                        production_end=None,
                        wikidata_id=qid,
                        source="wikidata",
                        source_url=_entity_url(qid),
                    )
                )
                seen.add(qid)
        return candidates
