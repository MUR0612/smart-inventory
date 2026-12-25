# DCMS V1.0 — Data model
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. 1F.5.3 approved reconciliation; detailed DDL review remains a Phase 2 prerequisite. Eight business tables plus migration table are implemented (schema version 3). The eighth, model_covers (CA-02, DECISIONS D27), came with migration 003: see the section Cover images.
 
## Schema
MySQL 8.4, InnoDB, utf8mb4, UTC DATETIME(6), strict mode. All FK types match parent signedness. 
| Table | Columns |
|---|---|
| countries | id INT UNSIGNED PK; code CHAR(2) unique ISO; name VARCHAR(100) |
| car_brands | id INT UNSIGNED PK; name VARCHAR(100); normalized_name unique; origin_country_id INT UNSIGNED NULL FK countries; timestamps |
| model_manufacturers | id INT UNSIGNED PK; name VARCHAR(100); normalized_name unique; timestamps |
| tags | id INT UNSIGNED PK; name VARCHAR(100); normalized_name unique; timestamps |
| diecast_models | see fields below; unique identity_key |
| collections | model_id BIGINT UNSIGNED PK/FK; owned_quantity INT UNSIGNED DEFAULT 0 NOT NULL; preorder_quantity same; is_wishlist BOOLEAN DEFAULT FALSE NOT NULL; notes TEXT NULL; timestamps |
| diecast_model_tags | model_id BIGINT UNSIGNED FK; tag_id INT UNSIGNED FK; composite PK; reverse index tag_id/model_id |
| schema_migrations | version unique PK, description, SHA-256 checksum, applied_at |

### Model fields
| Field | DDL candidate | Input |
|---|---|---|
| id | BIGINT UNSIGNED PK auto-increment | system |
| car_brand_id | INT UNSIGNED FK NOT NULL | required |
| model_manufacturer_id | INT UNSIGNED FK NOT NULL | required |
| model_name | VARCHAR(150) NOT NULL | required |
| generation | VARCHAR(50) NULL | common |
| vehicle_variant | VARCHAR(150) NULL | common, real-car trim |
| vehicle_year | SMALLINT UNSIGNED NULL | common, true vehicle year |
| vehicle_year_end | SMALLINT UNSIGNED NULL | common, last year of the production period (migration 004, D49): null one year, 0 still made, else later than vehicle_year; not part of the identity |
| market_country_id | INT UNSIGNED FK NULL | advanced, independent market |
| vehicle_category | VARCHAR(20) NULL | common, stable enum |
| tuner | VARCHAR(100) NULL | advanced, independent optional brand |
| product_series | VARCHAR(100) NULL | common |
| product_code | VARCHAR(100) NULL | common, string preserve zeros |
| scale_denominator | SMALLINT UNSIGNED NULL | common, 64 = 1:64 |
| edition | VARCHAR(150) NULL | advanced, model-product version |
| release_year | SMALLINT UNSIGNED NULL | advanced, model release year |
| color | VARCHAR(100) NULL | common |
| livery | VARCHAR(200) NULL | common |
| race_number | VARCHAR(20) NULL | advanced, string |
| is_customized | BOOLEAN NOT NULL DEFAULT FALSE | advanced |
| customization_notes | TEXT NULL | advanced |
| identity_key | BINARY(32) NOT NULL UNIQUE | system |
| revision | BIGINT UNSIGNED DEFAULT 1 NOT NULL | aggregate version |
| created_at, updated_at | DATETIME(6) NOT NULL | system |

Blank optional text = NULL, required nonblank. Validate normalized/display lengths. Booleans 0/1; counts integer 0–4294967295, prevent overflow; scale positive (1–65535), NULL unknown. Years four digits if present (1000–9999 proposal). Enum proposal: road, tuned, race, police, emergency, commercial, concept, other; unknown NULL. Historical country of brand founding, not current parent company; market independent. Unknown origin is NULL, never fabricated (B-03). Tuner is an optional field, not a table of its own.

## Integrity
One collection row per model created atomically. Cascades model→state/links and tag→links (increment affected model revisions atomically). Restrict deletion of referenced countries/brands/makers. Unique normalized names for brands/makers/tags: binary-safe equality with bounded index and Unicode cases tested on MySQL. Index foreign fields, category, scale, product code, timestamp, state filters; verify query plans. System initialization only necessary ISO countries, no sample brands/models/tags. Synthetic seed in test environment only.

## Identity v1
Exact identity is normalized fixed-order JSON array, SHA-256 bytes, stable FK IDs. Approved ordered elements (B-01, ADR-117): car_brand_id, model_manufacturer_id, model_name, generation, vehicle_variant, vehicle_year, tuner, product_series, product_code, scale_denominator, color, livery, race_number, edition, is_customized. Exclude counts, wishlist, tags, notes, timestamps, revision, category, market, release year, brand origin and customization_notes. Identical reissues share identity; distinguish materially different editions using edition.
Approved normalization: NFKC, trim, collapse whitespace to single ASCII space, casefold; blank optional → JSON null; preserve hyphens and leading zeros; strip one leading # in race number; null distinct from literal Standard. Serialize Python json.dumps(array, ensure_ascii=False, separators=(',', ':'), allow_nan=False), UTF-8, no BOM/newline. Numbers integers, bool true/false. Golden vectors lock bytes; compare normalized fields if suspected hash collision; reject, never conflate. Destination recomputes keys with local IDs.
Exact: block duplicate write, present existing item. Potential: maker/product code or compatible brand/model/scale metadata, explicit confirmation with differences. New: no match. Incomplete identity requires manual resolution; matching heuristics require review; no automatic merge.
 
## State and concurrency
All writes check expected revision under row lock; changes of model/state/tags increment shared model revision once per transaction. Lock multiple model IDs ascending, then dependent rows in defined order; document global FK/classification ordering before coding. Deadlock/lock timeout rollback; no blind retries of uncertain writes. 
- Arrival n: owned+n, preorder−n, require positive n <= preorder. Cancel preorder decreases only. Correction explicit counts, not implicit arrival.
- Wishlist conversion: add positive n to chosen count, clear wish by default, optional retain; the conversion action is offered for wishlist items, while POST /models/{id}/purchase accepts any existing model item and does not require the wishlist flag.
- Customize transfer: owned−n source, owned+n existing/new customized target, source preorder/wishlist unchanged. Use explicit target fields and check both revisions if existing; note alone not distinct identity.
- Merge: selected target identity preserved; quantities sum by default, editable approved totals; tags union, wishlist OR by default, explicit notes choice; delete source atomically. Validate overflow and revisions.
- Zero count retained in All. Confirm permanent deletion with impacts and stale-version check.

## Reviewed Batch 1–2 persistence rules

Exact schema and seed: [migration 001](../db/migrations/001_schema.sql) and [migration 002](../db/migrations/002_seed_countries.sql). Migration takes a connection-scoped lock and checks version sequence and checksums. It persists a started marker before running each version. MySQL may retain earlier DDL after failure; readiness rejects unfinished or unexpected versions. Recovery for a database with data uses the pre-migration backup. The migrator has schema-local grant rights. The app has DML on six tables and read-only access on countries and the registry. Stop the app before upgrades. The migration session waits up to 120 seconds for metadata locks; request sessions wait 5 seconds.

The lock order is countries → brands → manufacturers → tags → models → collection state → tag links. Lock multiple model IDs in ascending order. Identity writes take the maker lock exclusively; merge/customize lock relevant catalog rows and models and recheck both revisions. Tag deletion locks the tag and affected models, rereads links and advances remaining affected revisions atomically. Roll back on deadlock or lock timeout without automatic retry.

Potential duplicates share the maker and customization flag. They have the same nonblank loose product code, or the same brand and loose model name with every other identity field equal or unknown on at least one side. Loose text retains letters and digits after identity normalization. Recheck current matching IDs under the maker lock and require all to have been confirmed; an exact duplicate stays blocked. CP-8 strips one leading race-number # then trims again; a lone # becomes null and the normalization runs once.

## Cover images (CA-02) — IMPLEMENTED (server side)
Decisions D23–D27, P3-08, P3-09. SQL: `db/migrations/003_model_covers.sql`. A model item has at most one cover; it belongs to the item, not to a unit.

| model_covers column | Type | Rule |
|---|---|---|
| model_id | BIGINT UNSIGNED NOT NULL | PK; FK to diecast_models.id, ON DELETE CASCADE, ON UPDATE RESTRICT |
| content | MEDIUMBLOB NOT NULL | the re-encoded JPEG, 1 to 524288 bytes (CHECK) |
| digest | BINARY(32) NOT NULL | SHA-256 of exactly the bytes in content |
| width, height | SMALLINT UNSIGNED NOT NULL | pixels of the stored image, 1 to 1280 each (CHECK) |
| created_at | DATETIME(6) NOT NULL | UTC time at which this content was stored; a replacement sets it again |

- No cover means no row. Original file, file name, path and metadata are never stored. Content is not shared or deduplicated between items.
- Image bytes stay out of diecast_models. List, detail, statistics, filter and exchange queries read at most digest, width and height, never content.
- **Migration 003** creates the table and raises the schema version from 2 to 3. It adds an empty table and needs no backfill; items without a row have no cover. The application account gets DML on model_covers in addition to its present rights. Compatibility with schema 2 backups and volumes: [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §7.
- Identity v1, its SHA-256 key and duplicate detection do not use the cover.

**Transactions.** Upload, replacement and removal each run in one transaction: lock the model row, check expected_revision under the lock, write or delete the cover row, advance revision and updated_at, commit. The cover row comes last in the lock order: countries → brands → manufacturers → tags → models → collection state → tag links → model covers. Validation and re-encoding finish before the transaction starts. A failed transaction leaves the former cover. If the new stored bytes equal the current ones, revision and updated_at stay; the revision check still applies. An unknown commit outcome follows the existing contract, without automatic retry.

| Operation | Cover |
|---|---|
| Create item | none; can be uploaded afterwards |
| Replace; remove | atomic |
| Delete item | removed by the FK cascade |
| Owned quantity reaches zero; wishlist change; preorder created, received or cancelled | kept: none of these deletes the item |
| Import updates an existing item; creates an item | kept; none |
| Full backup and restore | included |
| Customization transfer to an existing item | both items keep their own |
| Customization transfer to a new item | the new item has none; the source keeps its cover, also at quantity zero |

**Merge (D24).** Neither item has a cover: none. Only the target has one: it stays. Only the source has one: it moves to the target. Both have one: the target's stays unless the user chooses the source's; the other is permanently removed. The move happens before the source is deleted, in the merge transaction, so a failed merge loses no cover.

## Implementation review boundary
Use VARCHAR + CHECK for vehicle category; validate four-digit years, positive scale, boolean 0/1, nonblank required fields and unsigned bounds. Use binary-safe normalized-name uniqueness. Final DDL, index widths, exact names and EXPLAIN evidence require review. Model manufacturer field naming in this package is model_manufacturer_id; earlier manufacturer_id naming must be reconciled explicitly in DDL/DTO review. Tag deletion must increment affected model revisions. Reject source=target customization/merge; customization target must be customized and total owned quantity conserved. Merge confirmed totals may differ from default sums; treat overrides as explicit correction. No new tables, with one later exception: model_covers (D27).
