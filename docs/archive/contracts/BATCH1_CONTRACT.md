# Batch 1 engineering contract (M2.02–M2.04)

Status: **approved by Frank on 2026-12-22 (CP-1 to CP-8) and implemented.** Test results: [TEST_EVIDENCE.md](../TEST_EVIDENCE.md).
Baseline `24f69cc`. This document fills in what the frozen specification leaves to review; it changes no
product decision. `CP-n` marks an item that was decided explicitly (list in section 6).

## 1. Database schema (CP-1)

The SQL below is executed as written by the evidence run in section 7.

```sql
CREATE TABLE schema_migrations (
  version      INT UNSIGNED NOT NULL,
  description  VARCHAR(200) NOT NULL,
  checksum     BINARY(32)   NOT NULL,
  applied_at   DATETIME(6)  NULL COMMENT 'NULL: started but not completed',
  PRIMARY KEY (version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE countries (
  id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  code  CHAR(2) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  name  VARCHAR(100) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_countries_code (code),
  CONSTRAINT ck_countries_code CHECK (REGEXP_LIKE(code, '^[A-Z]{2}$', 'c')),
  CONSTRAINT ck_countries_name CHECK (TRIM(name) <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE car_brands (
  id                 INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name               VARCHAR(100) NOT NULL,
  normalized_name    VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  origin_country_id  INT UNSIGNED NULL,
  created_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_car_brands_normalized_name (normalized_name),
  KEY ix_car_brands_origin_country_id (origin_country_id),
  CONSTRAINT fk_car_brands_origin_country FOREIGN KEY (origin_country_id) REFERENCES countries (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT ck_car_brands_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE model_manufacturers (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name             VARCHAR(100) NOT NULL,
  normalized_name  VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_model_manufacturers_normalized_name (normalized_name),
  CONSTRAINT ck_model_manufacturers_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE tags (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name             VARCHAR(100) NOT NULL,
  normalized_name  VARCHAR(200) COLLATE utf8mb4_0900_bin NOT NULL,
  created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_tags_normalized_name (normalized_name),
  CONSTRAINT ck_tags_name CHECK (TRIM(name) <> '' AND normalized_name <> '')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE diecast_models (
  id                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  car_brand_id           INT UNSIGNED NOT NULL,
  model_manufacturer_id  INT UNSIGNED NOT NULL,
  model_name             VARCHAR(150) NOT NULL,
  generation             VARCHAR(50)  NULL,
  vehicle_variant        VARCHAR(150) NULL,
  vehicle_year           SMALLINT UNSIGNED NULL,
  market_country_id      INT UNSIGNED NULL,
  vehicle_category       VARCHAR(20) CHARACTER SET ascii COLLATE ascii_bin NULL,
  tuner                  VARCHAR(100) NULL,
  product_series         VARCHAR(100) NULL,
  product_code           VARCHAR(100) NULL,
  scale_denominator      SMALLINT UNSIGNED NULL,
  edition                VARCHAR(150) NULL,
  release_year           SMALLINT UNSIGNED NULL,
  color                  VARCHAR(100) NULL,
  livery                 VARCHAR(200) NULL,
  race_number            VARCHAR(20)  NULL,
  is_customized          BOOLEAN NOT NULL DEFAULT FALSE,
  customization_notes    TEXT NULL,
  identity_key           BINARY(32) NOT NULL,
  revision               BIGINT UNSIGNED NOT NULL DEFAULT 1,
  created_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at             DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_diecast_models_identity_key (identity_key),
  KEY ix_diecast_models_car_brand_id (car_brand_id),
  KEY ix_diecast_models_manufacturer_id (model_manufacturer_id),
  KEY ix_diecast_models_market_country_id (market_country_id),
  KEY ix_diecast_models_vehicle_category (vehicle_category),
  KEY ix_diecast_models_scale_denominator (scale_denominator),
  KEY ix_diecast_models_product_code (product_code),
  KEY ix_diecast_models_created_at (created_at),
  CONSTRAINT fk_diecast_models_car_brand FOREIGN KEY (car_brand_id) REFERENCES car_brands (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_models_manufacturer FOREIGN KEY (model_manufacturer_id) REFERENCES model_manufacturers (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_models_market_country FOREIGN KEY (market_country_id) REFERENCES countries (id) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT ck_diecast_models_model_name CHECK (TRIM(model_name) <> ''),
  CONSTRAINT ck_diecast_models_vehicle_year CHECK (vehicle_year BETWEEN 1000 AND 9999),
  CONSTRAINT ck_diecast_models_release_year CHECK (release_year BETWEEN 1000 AND 9999),
  CONSTRAINT ck_diecast_models_scale CHECK (scale_denominator >= 1),
  CONSTRAINT ck_diecast_models_category CHECK (vehicle_category IN ('road', 'tuned', 'race', 'police', 'emergency', 'commercial', 'concept', 'other')),
  CONSTRAINT ck_diecast_models_is_customized CHECK (is_customized IN (0, 1)),
  CONSTRAINT ck_diecast_models_revision CHECK (revision >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE collections (
  model_id           BIGINT UNSIGNED NOT NULL,
  owned_quantity     INT UNSIGNED NOT NULL DEFAULT 0,
  preorder_quantity  INT UNSIGNED NOT NULL DEFAULT 0,
  is_wishlist        BOOLEAN NOT NULL DEFAULT FALSE,
  notes              TEXT NULL,
  created_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at         DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (model_id),
  KEY ix_collections_owned_quantity (owned_quantity),
  KEY ix_collections_preorder_quantity (preorder_quantity),
  KEY ix_collections_is_wishlist (is_wishlist),
  CONSTRAINT fk_collections_model FOREIGN KEY (model_id) REFERENCES diecast_models (id) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT ck_collections_is_wishlist CHECK (is_wishlist IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE diecast_model_tags (
  model_id  BIGINT UNSIGNED NOT NULL,
  tag_id    INT UNSIGNED NOT NULL,
  PRIMARY KEY (model_id, tag_id),
  KEY ix_diecast_model_tags_tag_model (tag_id, model_id),
  CONSTRAINT fk_diecast_model_tags_model FOREIGN KEY (model_id) REFERENCES diecast_models (id) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT fk_diecast_model_tags_tag FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

Notes for the reviewer

- `utf8mb4_0900_bin` compares code points without padding, so uniqueness is exactly "same normalized text".
  Accents stay distinct: `Citroën` and `Citroen` are two brands.
- `normalized_name` is wider than `name` because NFKC and casefold can lengthen text. Input whose normalized form
  exceeds 200 characters is a validation error, never a truncation. The index is at most 800 bytes (limit 3072).
- "One collection row per model" cannot be a constraint in MySQL. The service inserts both rows in one transaction,
  and an integrity query for orphans is part of the tests.
- MySQL's `TRIM` removes ASCII spaces only. The `CHECK` is a safety net; the service rejects all Unicode blanks.
- The three `collections` indexes and the category index have low selectivity. They are listed because DATA_MODEL
  asks for them; M2.07 keeps or drops them on `EXPLAIN` evidence with 10k rows.

## 2. Migrations (CP-1, CP-2)

| Topic | Contract |
|---|---|
| Files | `db/migrations/NNN_name.sql`, from 001 without gaps. `001_schema.sql` (section 1 without the registry table, which the runner creates), `002_seed_countries.sql` (249 ISO 3166-1 codes, English short names; the UI localizes by code) |
| Command | `docker compose run --rm migrate`: one-shot service in the Compose profile `tools`, app image, migration account. A plain `up` still starts exactly `app` + `db`. The app never holds the migration password and reports 503 until the schema is current |
| Lock | `GET_LOCK('dcms:<database>:migrate', 10)` on the one connection that runs everything; not obtained → exit without changes |
| Checks first | Every registered version must exist as a file with the same SHA-256 (file bytes, LF). Unknown version, drift, a gap or a row with `applied_at IS NULL` → stop, change nothing |
| Each version | Commit a row with `applied_at = NULL` → run statements → set `applied_at` |
| Failure | MySQL commits every DDL statement by itself, so a failed version **may be partly applied and is not rolled back**. The `NULL` row remains, the runner names version and statement number, readiness stays 503 and later runs refuse |
| Recovery | New, empty installation: remove the DCMS volume and start again. With data: restore the backup taken before the migration. The runner never repairs or skips by itself |
| Readiness | Highest version equals the version compiled into the app **and** no `NULL` row |

**CP-2, accounts.** ARCHITECTURE wants the application limited to "DML on necessary tables". M2.01 grants DML on the
whole schema, which would include `schema_migrations`. Proposal: create the application account without any table
privilege, give the migration account `GRANT OPTION` on this schema only, and let the runner grant
`SELECT, INSERT, UPDATE, DELETE` on six tables and `SELECT` on `countries` and `schema_migrations`.

## 3. Global lock order (CP-3)

Every transaction takes its locks in this order and never goes back. Inside one table: ascending primary key.

```mermaid
flowchart LR
  C[1 countries] --> B[2 car_brands] --> M[3 model_manufacturers] --> T[4 tags] --> D[5 diecast_models] --> S[6 collections] --> L[7 diecast_model_tags]
```

`S` = `SELECT … FOR SHARE`, `X` = `SELECT … FOR UPDATE`. Isolation is READ COMMITTED.

| Operation | countries | brands | makers | tags | models | state / links |
|---|---|---|---|---|---|---|
| Create item | S market | S | **X** | S each | insert | insert |
| Edit, identity fields change | S market | S | **X** | S added | X | write |
| Edit, other fields only | S if changed | – | – | S added | X | write |
| Delete item | – | – | – | – | X, delete | cascade |
| Create / edit brand | S origin | insert / X | – | – | – | – |
| Create / rename maker or tag | – | – | insert / X | insert / X | – | – |
| Delete brand or maker | – | X, delete | X, delete | – | FK check only | – |
| Delete tag | – | – | – | X, then delete last | X all linked, revision + 1 | cascade |
| Later: quantities, wishlist (M2.05) | – | – | – | – | X | write |
| Later: customize, merge | – | S | X | S each | X both, ascending | write |
| Later: import batch | S all | S all | X all | S all | X all, ascending | write |

- **The maker row is locked exclusively** because every exact or potential duplicate shares the maker. Two concurrent
  creates that could be duplicates are therefore checked one after the other. The unique key stays the final guard.
- An edit reads the item without a lock to learn which catalog rows it needs, locks them, then locks the item and
  compares `expected_revision`. If the item changed in between: `STALE_DATA_VERSION`, nothing written.
- Tag deletion locks the tag, reads its links, locks those models, then reads the links **again**: an edit that
  finished meanwhile may have removed some. Only models still linked get a new revision. The final `DELETE` of
  the already locked tag takes no new lock out of order; its cascade reaches only links of locked models.
- Unlinking a tag does not lock the tag row; InnoDB needs no parent lock to delete a child row.
- Deadlock or lock timeout: full rollback, 409 `CONCURRENT_OPERATION`, no automatic retry (implemented in M2.01).

## 4. Duplicates (CP-4)

**Exact:** equal identity key → 409 `DUPLICATE_MODEL` with the existing item; cannot be confirmed away. If the key is
equal but the normalized fields differ (hash collision), the write fails with 500 and is logged; items are never conflated.

**Potential:** evaluated against items with the **same maker and the same `is_customized` value**. Text is compared in
*loose* form: normalized identity text without anything that is not a letter or digit (`GT-R` = `gtr`, `001` ≠ `1`).

| Reason | Rule |
|---|---|
| `SAME_PRODUCT_CODE` | both have a product code and the loose codes are equal, whatever else differs |
| `COMPATIBLE_DETAILS` | same car brand, loose-equal model name, and **every** other identity field is loose-equal or unknown on at least one side |

A different, known colour, scale, year or edition is therefore not a warning (unless the product code is the same).
Otherwise every second variant of a popular car would ask for confirmation, and people would stop reading it.

Candidates are found through the maker index and compared in Python with the same normalizer as the identity, so
the result does not depend on a MySQL collation.

**Confirmation:** the write returns 409 `POTENTIAL_DUPLICATE` with all matching IDs and, for the first 20, reasons and
differing field names. The client repeats the request with `confirmed_duplicate_ids`. The server checks again under
lock and accepts only if every current match was confirmed; a new match asks again. No token, no server state,
nothing is merged. The same rule applies to edits that change identity fields.

## 5. API (CP-5)

Base `/api/v1`. Request bodies are strict: unknown fields, `"5"`, `5.0` and `true` for an integer are 422.
IDs and revisions of items are decimal strings (`^[1-9][0-9]{0,19}$`, at most 2^64−1); catalog IDs are JSON integers.
Times are `2026-12-22T06:00:00.123456Z`. Text is trimmed and inner whitespace collapsed (notes keep line breaks);
blank optional text becomes `null`; control characters and unpaired surrogates are 422.

| Route | Success | Errors besides 400/403/413/415/422/500/503 |
|---|---|---|
| `GET /models?page=1&page_size=50` (25, 50, 100) | 200 `{items, pagination}` as in API_SPEC, newest first | – |
| `POST /models` | 201 ItemDetail, `Location` | 404 `REFERENCE_NOT_FOUND`; 409 `DUPLICATE_MODEL`, `POTENTIAL_DUPLICATE`, `CONCURRENT_OPERATION` |
| `POST /models/duplicate-check` | 200 DuplicateReport, no write | 404 `REFERENCE_NOT_FOUND` |
| `GET /models/{id}` | 200 ItemDetail | 404 `MODEL_NOT_FOUND` |
| `PATCH /models/{id}` | 200 ItemDetail | as create, plus 404 `MODEL_NOT_FOUND`, 409 `STALE_DATA_VERSION` |
| `DELETE /models/{id}?expected_revision=7&confirm=true` | 204 | 404 `MODEL_NOT_FOUND`; 409 `STALE_DATA_VERSION`, `CONCURRENT_OPERATION` |
| `GET /countries`, `GET /countries/{id}` | 200; the list is complete `{items, total}` (AMD-03) | 404 `REFERENCE_NOT_FOUND` |
| `GET /car-brands`, `/manufacturers`, `/tags` | 200 `{items, total}`, complete list by name, with `model_count` (AMD-03) | – |
| `POST` on these three | 201 entry, `Location` | 404 `REFERENCE_NOT_FOUND` (origin country); 409 `DUPLICATE_NAME` |
| `GET`, `PATCH` on `/{id}` | 200 entry | 404 `REFERENCE_NOT_FOUND`; 409 `DUPLICATE_NAME`, `STALE_DATA_VERSION` |
| `DELETE …/{id}?expected_updated_at=…&confirm=true` | 204 | 404; 409 `REFERENCE_IN_USE`, `STALE_DATA_VERSION`. Tags also need `expected_model_count`, the number shown in the confirmation |

**ItemCreate** — `car_brand_id`*, `model_manufacturer_id`* (1–4294967295), `model_name`* (150), `generation` (50),
`vehicle_variant` (150), `vehicle_year`, `release_year` (1000–9999), `market_country_id`, `vehicle_category` (enum),
`tuner`, `product_series`, `product_code`, `color` (100), `scale_denominator` (1–65535), `edition` (150), `livery` (200),
`race_number` (20), `is_customized` (false), `customization_notes` (10,000), `collection {owned_quantity (0),
preorder_quantity (0), is_wishlist (false), notes (10,000)}`, `tag_ids` (≤ 50, no repeats), `confirmed_duplicate_ids`.
`*` required, numbers are maximum lengths, everything else is optional.

**ItemPatch** — `expected_revision`* and any of the fields above. An omitted field stays, `null` clears an optional field,
`null` for a required one is 422. `tag_ids` replaces the whole set. `collection` accepts only `notes`; quantities and
wishlist have their own operations. A change of anything raises the revision by exactly 1; a request that changes
nothing returns the item with its revision untouched.

**ItemDetail** — `id`, `revision`, all item fields, plus objects with labels instead of bare IDs:
`car_brand {id, name, origin_country}`, `model_manufacturer {id, name}`, `market_country {id, code, name} | null`,
`collection {…}`, `tags [{id, name}]`, `created_at`, `updated_at`.

**DuplicateReport** — `result` (`exact`, `potential`, `new`), `match_ids`, `matches [{id, revision, model_name, reasons,
differing_fields}]` (first 20). The request is the identity part of ItemCreate plus optional `exclude_model_id`.

`STALE_DATA_VERSION` carries `details.current_revision` (items) or `details.current_updated_at` (catalog). When a tag
deletion fails because the number of linked items changed, it carries both `current_updated_at` and
`current_model_count`, read inside the same transaction while the tag row is locked.

The DTOs are Pydantic models in `backend/app/api/v1/schemas.py`. The snapshot `tests/backend/openapi.json` is compared in the
tests, so any later contract change is visible in review.

Corrections after approval: `GET /models` uses the `pagination` object that API_SPEC prescribes; the draft had shown another
shape by mistake. Text made only of characters that MySQL sorts like nothing (34 vowel marks and stretching characters, for
example U+0640) counts as blank, because the `CHECK` constraints refuse it.

## 6. Decisions

All approved as recommended.

| Item | Question | Recommendation |
|---|---|---|
| CP-1 | Exact DDL, names, widths and collations of section 1, including `applied_at NULL` as "started" marker, and the migration behavior of section 2 | Approve |
| CP-2 | Table-level application privileges, granted by the migration account | Approve |
| CP-3 | Global lock order, with the exclusive maker lock | Approve |
| CP-4 | Potential-duplicate rules and stateless confirmation | Approve |
| CP-5 | DTOs and routes of section 5, `expected_updated_at` for catalog entries, confirmations of deletions in the query string | Approve |
| CP-6 | Countries are read-only in V1.0 (system seed; additions only by migration). API_SPEC lists write routes but leaves the "seed/edit rules" to review | Approve |
| CP-7 | Codes that API_SPEC does not list: `ROUTE_NOT_FOUND`, `METHOD_NOT_ALLOWED`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE` (already used by M2.01), `DUPLICATE_NAME`; `details.outcome` on 409/503; route `/system/live` | Approve as additive |
| CP-8 | Identity details that the frozen text does not spell out: whitespace is trimmed again after removing `#`; `#` alone is blank; each step runs once, so invisible characters such as U+200B stay significant | Confirm |

CP-6 and CP-7 change a frozen document; API_SPEC records them as amendments AMD-02 and AMD-01. The catalog list
shape in CP-5 also departs from API_SPEC; that was found in review DCMS-B1-IR-01 and approved separately as AMD-03.

Recorded for M2.05: in API_SPEC the route table gives `keep_wishlist` only to `/purchase`; the row for `/preorder` says just
"add positive qty", while the reviewed obligations say that purchase **and** preorder clear the wishlist by default with
optional retain. The frozen default-clear and optional-retain behavior remains authoritative for both.

## 7. Evidence for the draft

Run on 2026-12-22 against a disposable MySQL 8.4.13 with synthetic data, using the SQL text of section 1. This supports
the review; it is not a test result of implemented features, and no planned test case is marked as passed by it.

| Check | Result |
|---|---|
| Section 1 executes as written | 7 business tables + registry |
| Constraint, range, foreign key, uniqueness, cascade and precision checks | as specified; every invalid value refused |
| Unique `normalized_name` against Python equality, 29 difficult Unicode names | identical (21 distinct) |
| CP-2 privileges | application cannot change the registry or countries, run DDL or grant; migration account cannot reach other schemas |
| CP-3 lock order: 8 connections, 15 s, random create/edit/delete/tag/catalog operations | 5,580 commits, **0 deadlocks, 0 lock timeouts** |
| Control: same load, item locked before tags | 136 deadlocks, so the test can detect a wrong order |

A stress run cannot prove the absence of deadlocks; the argument for that is the single order in section 3.
