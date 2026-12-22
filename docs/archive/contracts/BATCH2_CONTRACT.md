# Batch 2 engineering contract (M2.05–M2.07)

2026-12-22. Frank authorized Batch 2 and delegated its detailed engineering design (no per-item pre-approval).
This document records that design for review; it is not a prior approval of any item. Baseline `daf898b`.
Field-level shapes: `backend/app/api/v1/schemas.py` and the OpenAPI snapshot `tests/backend/openapi.json`.
No schema change and no migration: the Batch 1 tables are enough.

## 1. State operations (M2.05)

Base `/api/v1/models/{id}`. Each request carries `expected_revision` and returns the ItemDetail. A change raises the
revision by exactly 1; a request that changes nothing (same wishlist value, same counts) raises none.

| Route | Body | Effect |
|---|---|---|
| `POST /preorder` | `quantity`, `keep_wishlist` (false) | preorder + n; wishlist cleared unless kept |
| `POST /purchase` | `quantity`, `keep_wishlist` (false) | owned + n; wishlist cleared unless kept |
| `POST /receive` | `quantity` | preorder − n, owned + n; wishlist unchanged |
| `POST /cancel-preorder` | `quantity` | preorder − n |
| `PATCH /wishlist` | `is_wishlist` | flag only |
| `PATCH /quantities` | `owned_quantity` and/or `preorder_quantity` | replaces the named counts |

`quantity` is a JSON integer 1–4294967295. `keep_wishlist` never sets a flag that was not set.

## 2. Merge and customize (M2.06)

Preview writes nothing and reads one consistent view. It returns `confirmation`, a SHA-256 over the operation, the IDs
and revisions of both items and every chosen value. The commit needs `confirm: true` and that `confirmation`, states
the same revisions and values, and repeats every check under locks. A commit that differs from its preview is
`409 CONFIRMATION_MISMATCH`; an item changed since is `409 STALE_DATA_VERSION`. There is no server state and no secret:
the digest keeps a commit and its preview together, it does not prove that a person looked (there is no login).
`confirmed_duplicate_ids` is not part of the digest: it answers the preview's duplicate report and is checked under lock.
`confirmation` is `null` while the values cannot be committed (overflowing default, more than 50 tags, exact duplicate).

| Route | Body | Success |
|---|---|---|
| `POST /models/{source}/merge/preview` | `target_id`, optional `collection` and `tag_ids` (the choices to confirm; default: the proposal) | both items, proposed values, `quantity_overflow`, `tag_limit_exceeded`, `notes_conflict`, `differing_fields`, `confirmation` |
| `POST /models/{source}/merge` | `expected_revision`, `target_id`, `target_expected_revision`, `confirm`, `collection {owned_quantity, preorder_quantity, is_wishlist, notes}` (all required), `tag_ids` (required), `confirmation` | 200 target; source deleted |
| `POST /models/{source}/customize/preview` | `quantity`, and `target_id` or `new_target` | source, target or duplicate report, owned counts after, `confirmation` |
| `POST /models/{source}/customize` | `expected_revision`, `quantity`, `confirm`, `confirmation`, and `target_id` + `target_expected_revision`, or `new_target` | 200 `{source, target}`; 201 with `Location` when the target is new |

- Proposed merge: sums, wishlist OR, tag union, the target's notes (the source's if the target has none). A sum above
  the column range is reported, not cut; the commit then has to state a value that fits.
- An item holds at most 50 tags; a larger union must be reduced by the client. Previews also refuse references
  (tags, market country) that the commit would refuse.
- The target keeps its identity and other metadata. Confirmed totals may differ from the sums (manual correction).
- `new_target` is the identity and metadata of an item plus `notes`, `tag_ids`, `confirmed_duplicate_ids`. It is always
  customized and passes the same exact and potential duplicate rules as `POST /models`.
- Customize moves owned units only; preorder, wishlist and notes of the source stay. The source may reach zero.

## 3. Locks

The order of CP-3 is unchanged. State operations lock only the item (`diecast_models`, exclusive). Merge and customize
lock: countries (market of a new target) → brands of both (shared) → makers of both (exclusive) → chosen tags (shared)
→ items, ascending (exclusive). Items are read once without locks to learn the catalog rows, then the revisions are
compared again under the locks.

## 4. Search, filters, sorting, overview (M2.07)

`GET /models`: `q`, `status`, `country_id` (brand origin), `market_country_id`, `car_brand_id`,
`model_manufacturer_id`, `scale_denominator`, `scale_unknown`, `vehicle_category`, `tag_id`, `tag_mode=any|all`,
`sort`, `direction`, `page`, `page_size`.

- Different filters must all hold. Repeating a parameter gives alternatives; `scale_unknown=true` is one more
  alternative of the scale filter. `status=all` removes the status filter. `tag_mode=all` needs every named tag.
- `q` (at most 150 characters; trimmed and inner whitespace collapsed to one space, as stored names are) is a substring of model name or product code, compared by the column
  collation (case and accent insensitive). `%`, `_` and `\` are plain characters. Brand and maker names are not searched.
- `sort`: `created_at` (default, descending), `updated_at`, `model_name`, `brand`, `manufacturer`, `vehicle_year`,
  `release_year`, `scale_denominator`, `product_code`, `owned_quantity`, `preorder_quantity`. Unknown values come last in
  both directions; equal values are ordered by ID in the sort direction.
- Unknown parameters are refused (422), so that a misspelled filter never returns an unfiltered list.
- `GET /overview`: `item_count`, `owned_quantity_total`, `preorder_quantity_total`, `owned_item_count`,
  `preorder_item_count`, `wishlist_item_count`.

**Indexes.** Measured with 10,000 synthetic items (`tests/backend/integration/perf_query.py`, run `1cf63ce0`): p95
between 26 and 136 ms, within the targets of E-02 (list 300 ms, search and overview 500 ms). The optimizer did not use
the low-selectivity indexes of `collections` or of the category in the plans taken (statistics not refreshed after the
load). They are kept: removing them needs a migration and no measured gain asks for it. This is not the benchmark of
TC-PERF (no fixed host limits, no HTTP server).

## 5. Errors

| Code | Status | When |
|---|---|---|
| `INSUFFICIENT_PREORDER_QUANTITY` | 409 | receive or cancel more than preordered; `details.available` |
| `INSUFFICIENT_OWNED_QUANTITY` | 409 | customize more than owned; `details.available` |
| `QUANTITY_OVERFLOW` | 422 | a computed count would exceed 4294967295 |
| `CONFIRMATION_MISMATCH` | 409 | merge or customize commit that differs from its preview |
| `INVALID_MERGE_TARGET` | 422 | source equals target, or a customize target that is not customized |
| `VALIDATION_ERROR` | 422 | wrong type or range of any input, including a quantity below 1 and a missing confirmation |

API_SPEC proposes 400 `INVALID_QUANTITY`. It is not used here: input errors stay 422 `VALIDATION_ERROR` as in Batch 1;
the code remains free for import rows. In two-item operations `STALE_DATA_VERSION` and `MODEL_NOT_FOUND` also carry
`details.model_id`.

## 6. Migration lock wait (F-3, ACC-01 B-4)

The migration session waits up to 120 s for a table's metadata lock (requests: 5 s). README tells to stop the app
before an upgrade. A version that still fails stays marked as started, as before.
