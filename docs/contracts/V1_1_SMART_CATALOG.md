# DCMS V1.1 — shared contract (Smart Catalog & Assisted Entry)

Authorization DCMS-V1.1-01 (owner directive, 2026-12-25). Baseline `48bd1ba`. Synthetic collection data only.
No schema change, no new service, no commit or push. The routes below are additive.

## File ownership

| Owner | Writes only |
|---|---|
| Agent 01 | `backend/app/services/reference/data/{car_brands,vehicles}.json` |
| Agent 02 | `frontend/src/assets/logos/car/`, `.../data/logos_car.json` |
| Agent 03 | `.../data/manufacturers.json`, `frontend/src/assets/logos/maker/`, `.../data/logos_maker.json` |
| Agent 04 | `.../data/tuners.json`, `frontend/src/assets/logos/tuner/`, `.../data/logos_tuner.json` |
| Agent 05 | `frontend/` except `src/assets/logos/` |
| Agent 06 (Codex, own worktree) | `backend/app/**/*.py`, `tests/backend/`, `compose.yaml`, `Dockerfile` |
| Agent 07 | integration, after 01–06 |

Nobody runs `docker compose build/up` for project `dcms`, rebuilds `dcms-app:local`, reads `.env`, or runs
git commands that write.

## Data files (`backend/app/services/reference/data/`, UTF-8 JSON)

Catalog (`car_brands.json`, `manufacturers.json`, `tuners.json`): an array of
`{"name", "aliases": [], "category": "car_brand"|"model_manufacturer"|"tuner", "country_code": "JP"|null,
"wikidata_id": "Q…"|null, "source"}`. `name` is the common badge spelling (at most 100 characters, unique in the
file after NFKC + casefold); aliases include common Japanese and Chinese names where well known. A product line
(e.g. a series of one maker) is an alias or is left out, never a maker of its own.

`vehicles.json`: an array of `{"brand" (a car_brands name), "model_name", "aliases": [], "generation": str|null,
"variant": str|null, "production_start": int|null, "production_end": int|null, "wikidata_id": str|null,
"source"}`. Unknown is null, never guessed. A production year is not the year of an item.

Logo manifest (`logos_{car,maker,tuner}.json`): an array of
`{"name", "slug", "file": str|null, "status": "ok"|"unverified"|"not_found", "source_url", "author", "license"}`.
Only `status: ok` (public domain, CC0, CC BY, CC BY-SA, confirmed from the source's own metadata) has a file.
Logos are written by `scripts/fetch_logos.py`. Trademarks stay with their owners.

Slug: NFKD, drop combining marks, lower case, runs of other than a–z 0–9 become `-`, trim `-`
("Mine's" → `mine-s`, "Citroën" → `citroen`). A name with no a–z 0–9 has no logo.

## API (all under `/api/v1/reference`; JSON; POST/PUT/DELETE follow the Origin rules)

- `GET /catalog` → `{"car_brands": [Entry], "manufacturers": [Entry], "tuners": [Entry]}` with
  `Entry = {"name", "aliases": [], "country_code": str|null, "slug"}`. Local files only.
- `POST /vehicles/search` `{"brand": str, "query": str, "online": bool}` →
  `{"candidates": [Candidate], "online": "off"|"not_needed"|"used"|"failed"}` with
  `Candidate = {"brand", "model_name", "generation", "variant", "production_start", "production_end",
  "source": "local"|"wikidata", "source_url": str|null, "wikidata_id": str|null}`. At most 20.
  Local data and cache first; the network only if nothing matched and `online` is true.
- `POST /photos/preview` `{"wikidata_id": str, "online": bool}` → `{"photo": Photo|null,
  "online": …}` with `Photo = {"photo_id", "width", "height", "author", "license", "source_url"}`.
  The image is the entity's Commons image (P18). No URL is ever accepted from the client.
- `GET /photos/{photo_id}` → `image/jpeg` from the local cache; 404 when it is gone.
- `GET /photos` → `{"items": [{"brand", "model_name", "generation": str|null, "photo": Photo}]}`: confirmed ones.
- `PUT /photos/confirm` `{"brand", "model_name", "generation": str|null, "photo_id"}` → 204.
- `POST /photos/unconfirm` `{"brand", "model_name", "generation": str|null}` → 204.
- `POST /complete` `{"rows": [{"row": int, "brand", "model_name", "generation": str|null}], "online": bool}`
  (at most 200 rows) → `{"rows": [{"row", "candidates": [Candidate]}], "online": …}`.

Matching keys: NFKC, trim, collapse spaces, casefold. An item uses a confirmed photo when brand, model name and
generation match. Display order: own cover, confirmed reference photo, placeholder plate.

## Import completion

`RowChoice` gains `fill: {"generation"?: str, "vehicle_variant"?: str}`. It applies only where the file's value is
empty, is part of the preview token, and runs through the same duplicate check and atomic commit. Never fills
`vehicle_year` or `release_year`. No network inside preview or commit.

## Network and cache

Outbound only to `www.wikidata.org`, `commons.wikimedia.org`, `upload.wikimedia.org`, `thumb.wikimedia.org` (HTTPS, redirects only to
these), `User-Agent: DCMS-SmartCatalog/1.1 (personal local collection tool)`, timeout 8 s, at most one request a
second, size limits, images decoded and re-encoded. Sends only brand, model name and public Wikidata IDs.
Cache: `DCMS_REFERENCE_DIR` (default `/var/lib/dcms-reference`), volume `reference_cache`, rebuildable, not part
of backups. If it is missing or unwritable, the core application works unchanged. `online` is the user's choice,
off by default.

## Vehicle years as a period (authorization DCMS-V1.1-02, owner change 2026-12-25)

The owner now records the production period as the vehicle year ("1984-1989"). This replaces the earlier rules
"no schema change" and "never fills `vehicle_year`". `release_year` is the release year of the diecast model: it is
never taken from car data and is labelled so (zh-TW 模型發售年份, en "Model release year", ja 模型発売年).
No trim data is added.

- Schema: `db/migrations/004_*.sql` adds `diecast_models.vehicle_year_end SMALLINT UNSIGNED NULL` with a CHECK:
  null, or `vehicle_year` is not null and (`vehicle_year_end = 0` or `vehicle_year < vehicle_year_end <= 9999`).
  0 means the car is still in production; null means a single year. `EXPECTED_SCHEMA_VERSION = 4`.
- API: item create, patch and every item read that carries `vehicle_year` also carry `vehicle_year_end: int|null`.
  End without start, or end before start: 422 on `vehicle_year_end`. End equal to start is stored as null.
  A patch that sends `vehicle_year` and omits `vehicle_year_end` clears the end; a patch that sends only the end is
  checked against the stored start. `POST` duplicate check does not take the end.
- Identity v1 is unchanged: only `vehicle_year` (the start) is part of it. Sorting stays by `vehicle_year`.
- Still in production (owner, 2026-12-25): the API value is `vehicle_year_end = 0` and the text is "2025-"
  (also "2025–", "2025~", "2025〜"). It is accepted wherever a period is.
- Import and export: the column stays `vehicle_year`. A cell is "1984" or "1984-1989" (also "–", "~", "〜", spaces
  around the separator; same start and end means one year). Export writes "1984-1989". A non-blank cell gives both
  parts, so a plan may show `vehicle_year_end` among the changes. A bad text is `INVALID_YEAR` on `vehicle_year`;
  formula, error and date cells keep their existing codes.
- `RowChoice.fill` also takes `vehicle_year` (the same cell text). It applies only where the file's cell is empty.
- Form: one text field for the vehicle year, "1984" or "1984-1989". Lists and pages show "1984-1989".
- Car lookup and import completion fill empty fields only: `generation`, `vehicle_variant` (when the candidate has
  one) and `vehicle_year` as "start-end", or "start-" when `production_end` is null. In the local vehicle data a
  null end next to a start now means still in production. The user sees what will be filled before choosing it.
