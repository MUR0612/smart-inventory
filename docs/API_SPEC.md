# DCMS V1.0 — REST API
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. 1F.5.3 reconciled; detailed DTO/OpenAPI and preview transport require reviewed implementation contract (C-08). Amended 2026-12-22 (AMD-01, AMD-02, AMD-03, approved by Frank): see the last section. Amended 2026-12-23 (AMD-07, AMD-08, approved by Frank): **contract approved, not yet implemented**.

Same-origin /api/v1; JSON except file exchange. BIGINT ID/revision decimal strings (never JS Number); catalog INT IDs proposed JSON ints. UTC ISO timestamps; quantity integer, boolean true/false. Omitted PATCH unchanged, explicit null clears optional field; reject unknown/system fields. DTO model fields + classification labels + collection {owned_quantity, preorder_quantity, is_wishlist, notes} + tags + id/revision/timestamps. Return new aggregate(s) on mutation or 204 delete. Creation 201. List {items, pagination:{page,page_size,total_items,total_pages}}. Exception (AMD-03): GET /countries, /car-brands, /manufacturers and /tags are complete catalog lists, {items, total}; so is GET /tuners (AMD-08, not yet implemented).
Error envelope: {"error":{"code":"STALE_DATA_VERSION","message":"The item has changed.","details":{"current_revision":"7"}}}. Stable code localizes; no stack trace/SQL/secret in response.
| HTTP | Proposed codes |
|---|---|
| 400 | BAD_REQUEST, INVALID_MAPPING, INVALID_FORMAT, INVALID_QUANTITY |
| 403 | REQUEST_ORIGIN_NOT_ALLOWED |
| 404 | MODEL_NOT_FOUND, REFERENCE_NOT_FOUND, IMPORT_SESSION_NOT_FOUND, ROUTE_NOT_FOUND |
| 405 | METHOD_NOT_ALLOWED |
| 409 | DUPLICATE_MODEL, POTENTIAL_DUPLICATE, STALE_DATA_VERSION, REFERENCE_IN_USE, IMPORT_PREVIEW_STALE, IMPORT_SESSION_CONSUMED, CONCURRENT_OPERATION, DUPLICATE_NAME, INSUFFICIENT_PREORDER_QUANTITY, INSUFFICIENT_OWNED_QUANTITY |
| 410 | IMPORT_SESSION_EXPIRED (restart invalidation may be 404) |
| 413 | FILE_TOO_LARGE, ROW_LIMIT_EXCEEDED, PAYLOAD_TOO_LARGE |
| 415 | UNSUPPORTED_FILE_TYPE, UNSUPPORTED_MEDIA_TYPE |
| 422 | VALIDATION_ERROR, INVALID_MERGE_TARGET, QUANTITY_OVERFLOW |
| 503 | DATABASE_UNAVAILABLE |
| 500 | INTERNAL_ERROR |
Timeout after write = uncertain; fetch latest state, no blind retry. Conflict UI preserves unsaved input.

## Routes
Paths below relative to /api/v1. Every write to existing item uses expected_revision, and high-risk operations use explicit confirmation after read-only impact preview. Preview never substitutes for commit validation.
| Method/path | Input / output |
|---|---|
| GET /system/live; /system/health; /system/version | process is running (no database check); app/DB/migration health (503 when unavailable); app/API version |
| GET /overview | distinct and summed owned/preorder counts, wishlist count, useful summary |
| GET /overview?include_distributions=true | **AMD-07, not yet implemented**: the same six counts plus owned_distribution |
| GET /tuners | **AMD-08, not yet implemented**: read-only list of tuning brand names in use |
| GET /models | filter/search/sort/page |
| POST /models/duplicate-check | candidate fields, optional excluded ID; exact/potential/new, no write |
| POST /models | validated fields, initial counts/wishlist/notes/tags, potential-confirmation if needed |
| GET /models/{id} | aggregate detail |
| PATCH /models/{id} | metadata/note/tag updates; not bypass quantity actions |
| DELETE /models/{id} | query: expected_revision and confirm=true |
| POST /models/{id}/preorder | add positive qty, keep_wishlist optional (AMD-05) |
| POST /models/{id}/receive | positive qty from preorder→owned |
| POST /models/{id}/cancel-preorder | decrease preorder |
| PATCH /models/{id}/wishlist | set boolean |
| POST /models/{id}/purchase | positive qty, keep_wishlist optional; applies to any existing model item, wishlist flag not required |
| PATCH /models/{id}/quantities | explicit owned/preorder values at least one |
| POST /models/{id}/customize | qty, source version, target ID/version or new target fields |
| POST /models/{id}/merge | target ID/version, source version, confirmed totals/tags/notes |
| POST /models/{id}/merge/preview; /models/{id}/customize/preview | read-only proposed impact and confirmation bound to revisions and chosen values |
| GET /countries; /countries/{id} | read-only system seed |
| GET, POST /{resource} | car-brands/manufacturers/tags list/create |
| GET, PATCH, DELETE /{resource}/{id} | car-brands/manufacturers/tags view/update/restricted deletion |
| GET /imports/template | XLSX template |
| POST /imports/sessions | multipart upload → session ID, expiry, sheet/header information |
| POST /imports/sessions/{sid}/preview | mappings/strategy/classification/row resolutions → token, row status, impacts, versions |
| POST /imports/sessions/{sid}/commit | token, confirmed selected rows → atomic revalidated write |
| GET, DELETE /imports/sessions/{sid} | status or cancel and clean |
| GET /exports | format=xlsx/csv/json, scope=all/filtered, download |
Static paths before parameter routes. No legacy auth/order/reservation/service-token APIs; no web restore endpoint.

## List semantics
GET /models accepts q, status (all/owned/preorder/wishlist), country_id (origin), market_country_id, car_brand_id, model_manufacturer_id, scale_denominator, scale_unknown, vehicle_category, tag_id, tag_mode (any/all), sort, direction, page and page_size. Different dimensions combine with AND; repeat a filter for alternatives, and use tag_mode=all to require every tag. scale_unknown=true includes unknown scales as an alternative. Unknown parameters return 422.

Search compares a trimmed, whitespace-collapsed substring (max 150 characters) with model name and product code, case and accent insensitively. Wildcards are literal. Sort keys are created_at (default descending), updated_at, model_name, brand, manufacturer, vehicle_year, release_year, scale_denominator, product_code, owned_quantity and preorder_quantity. Nulls come last; ties use ID in the sort direction. The default page size is 50, selectable 25/50/100. Totals use identical filters. All includes zero-count models. Export uses the same filters without pagination.

## Approved, not yet implemented (AMD-07, AMD-08)
The current API and the OpenAPI snapshot do not have these yet: `GET /tuners` does not exist, `GET /models` and `GET /exports` answer 422 to `tuner`, and `GET /overview` returns six counts only.

### Collection distributions (AMD-07)
`GET /overview?include_distributions=true`. The parameter is an optional boolean. Omitted or false: exactly the current six fields; the key `owned_distribution` is absent (not null) and no distribution query runs. True: the six fields plus `owned_distribution`. Example with synthetic data:

```json
{
  "item_count": 37,
  "owned_quantity_total": 36,
  "preorder_quantity_total": 4,
  "owned_item_count": 30,
  "preorder_item_count": 3,
  "wishlist_item_count": 6,
  "owned_distribution": {
    "car_brands": [{"id": 3, "name": "Honda", "owned_quantity": 36}],
    "manufacturers": [{"id": 1, "name": "Mini GT", "owned_quantity": 36}],
    "scales": [{"scale_denominator": 64, "owned_quantity": 35}, {"scale_denominator": null, "owned_quantity": 1}],
    "origin_countries": [
      {"country": {"id": 110, "code": "JP", "name": "Japan"}, "owned_quantity": 34},
      {"country": null, "owned_quantity": 2}
    ]
  }
}
```

- Every value is SUM(owned_quantity) over items with owned_quantity > 0. An owned item that is also preordered or wished for counts with its owned quantity; preorder quantities and the wishlist flag add nothing. No group has quantity 0.
- The four dimensions are car brand, model manufacturer, scale and brand origin country (not the market country). Unknown scale and unknown origin stay as a null group.
- Each dimension adds up to owned_quantity_total. With nothing owned, all four arrays are empty.
- All groups are returned; the server does not cut to a top N. Order: quantity descending, then ID (scale: denominator) ascending; the null group is always last.
- Totals and distributions are read in one `Database.read()` snapshot. Joins must not multiply quantities, and SUM(DISTINCT owned_quantity) is not an acceptable repair. No cache, precomputed statistics or new table.

### Tuning brand filter (AMD-08)
`GET /models` and `GET /exports` accept a repeatable `tuner` parameter.
- At most 100 values of at most 100 characters each, cleaned and validated with `clean_line()` as on writes, and passed as bound parameters. A value that is blank, also after cleaning, returns 422 VALIDATION_ERROR.
- Values of this parameter are alternatives (OR); it combines with other filters by AND. Omitted means no tuner filter. A valid name that is not in use gives an empty result. Repeated values do not repeat items.
- `tuner` is independent of `is_customized`. There is no filter for items without a tuning brand.
- Items, total_items, total_pages and the export use the same conditions.

**Equality of names** (DECISIONS D18, P3-07): case is ignored; full-width and half-width forms are equal; hiragana and katakana forms are equal; accents and Japanese voiced marks (dakuten, handakuten) stay different. Candidate grouping and filtering use the same rule. The proposed implementation is `utf8mb4_0900_as_ci` in the query only; table and column collations do not change. **Not verified on MySQL.** Every rule above, hiragana against katakana included, and other Unicode edges are to be established by tests on real MySQL. If the collation does not meet the rule, the implementation batch proposes the smallest fix; it does not relax the rule.

`GET /tuners` is read-only and returns, like the catalog lists of AMD-03, the complete list without pagination:

```json
{"items": [{"name": "HKS", "model_count": 4}, {"name": "Liberty Walk", "model_count": 2}], "total": 2}
```

- Source: the non-blank tuner values of the whole database, including items with no units. The current page, status and filters do not change it. NULL and blank values are not listed.
- `model_count` is the number of items in the database, not owned units. `total` is the number of candidate groups. There is no id and no timestamp.
- `name` is the smallest original string of its group in binary order. Name and list order are stable while the data is unchanged; the sort key is chosen and recorded at implementation (P3-07).
- Invariant: while the data is unchanged, `GET /models?tuner=<name>` with no other filter returns total_items equal to that candidate's model_count.
- Different spellings such as `LBWK` and `Liberty Walk` are different candidates; there are no aliases (D19).

Filtering does not change stored tuner text, Identity v1, its SHA-256 key, write normalization, duplicate detection, item and state transactions, customization transfer, portable format v1 or the backup format. Equality for this filter is not identity equality.

### Export with filters
`scope=filtered` applies all filters and the sort, including `tuner`, takes no page or page_size, and exports every matching item. `scope=all` accepts no filter, including `status` and `tuner` (422, as now). For the same data, the items and their order in XLSX, CSV and JSON equal those of all list pages together. Each request reads its own snapshot, so after a data change an export can differ from a count shown earlier. `X-DCMS-Reimportable` and the exchange limits are unchanged.

## Reviewed implementation obligations
All mutations of existing aggregates require expected_revision (decimal string); two-model mutations validate both. Positive quantities, unsigned bounds and rollback enforced server-side. Purchase/preorder clears wishlist by default with optional retain; wishlist conversion uses those endpoints. Preview and explicit confirmation for high-risk actions must bind revisions and chosen quantities/fields; stale requires fresh preview. Exact preview transport, DTOs, catalog INT ID format, query grammar, status/error details and OpenAPI tests must be reviewed before coding the corresponding slice. No automatic retry of uncertain writes. STALE_DATA_VERSION details: current_revision for items, current_updated_at for catalog entries; a tag deletion refused because the linked-item count changed carries current_updated_at and current_model_count.

## Accepted implementation details

Core wire shapes, limits and types are in the [OpenAPI snapshot](../tests/backend/openapi.json) and checked by integration tests. Catalog edits and deletes use the observed expected_updated_at; deletes also require confirm=true, and tag deletion requires expected_model_count. Collection PATCH accepts notes, with dedicated endpoints for quantities and wishlist. A no-op keeps the revision. Positive state quantities are integers through 4294967295; keep_wishlist defaults to false and never sets an unset flag.

Potential duplicate responses include all match IDs and details for up to 20 matches. confirmed_duplicate_ids must cover all current potential matches after revalidation; exact matches cannot be overridden. Two-item previews do not write. Merge/customize commits require confirm: true, the preview’s confirmation and matching revisions and values. A changed item returns STALE_DATA_VERSION; a commit differing from its preview returns CONFIRMATION_MISMATCH, also when a restore came between the two. Two-item STALE_DATA_VERSION and MODEL_NOT_FOUND include details.model_id. The confirmation binds content and is not proof that a human approved.

## Notes for the frontend

- **Development server:** the API accepts only its own Host and, for writes, the matching Origin. There is no CORS and no setting for another origin. A Vite server on another port must proxy `/api` to `http://127.0.0.1:8080` and set both headers, `Host: 127.0.0.1:8080` and `Origin: http://127.0.0.1:8080`, on the proxied request (`changeOrigin` alone changes only Host). The page must call `/api` on its own address, so that the browser sends `Sec-Fetch-Site: same-origin`.
- **Not in the OpenAPI snapshot:** 405, 413 and 415 of the JSON routes, the 503 of `/system/health`, and the binary bodies of `/exports` and `/imports/template`. `/exports` lists `page` and `page_size`, but refuses them with 422: leave both out, and send `scope=filtered` with the filters. All errors use the envelope above; both downloads carry Content-Type and Content-Disposition.

## Amendments
Change control per REQUIREMENTS; decision record in DECISIONS.md. No database or migration impact. UI impact: AMD-02 removes country editing; AMD-03 means catalog screens receive whole lists.
- **AMD-01 (CP-7, additive):** codes ROUTE_NOT_FOUND, METHOD_NOT_ALLOWED, PAYLOAD_TOO_LARGE, UNSUPPORTED_MEDIA_TYPE and DUPLICATE_NAME; route GET /system/live. 409 CONCURRENT_OPERATION and 503 DATABASE_UNAVAILABLE of a failed operation carry `details.outcome`: `not_committed` or `unknown`. After `unknown` the client reads the current state before anything else.
- **AMD-02 (CP-6):** countries are read-only in V1.0. New countries come only with a migration. Replaces the write routes listed before for this resource.
- **AMD-03:** the four catalog lists (GET /countries, /car-brands, /manufacturers, /tags) are exceptions to the general list format: each returns every entry as `{items, total}`, with no `page` or `page_size` parameter and no `pagination` object. All other lists, including GET /models, keep the paginated format.

- **AMD-05 (ACC-01 B-5, additive):** `/preorder` accepts `keep_wishlist` like `/purchase`. The reviewed obligations above already give both the default clear with optional retain.

- **AMD-06 (additive):** 409 `CONFIRMATION_MISMATCH`: a merge or customize commit does not match its preview.

- **AMD-07 (CA-01, DECISIONS P3-06; additive):** optional `include_distributions` on `GET /overview`. Approved 2026-12-23, not yet implemented.
- **AMD-08 (CA-01, DECISIONS P3-06; additive):** `tuner` on `GET /models` and `GET /exports`, and `GET /tuners`, a further exception to the paginated list format. Approved 2026-12-23, not yet implemented.
- A server without AMD-07 ignores `include_distributions`; one without AMD-08 refuses `tuner`. Release frontend and backend together.

Accepted contract history: [Batch 1](archive/contracts/BATCH1_CONTRACT.md) and [Batch 2](archive/contracts/BATCH2_CONTRACT.md).
[Data exchange and recovery](DATA_EXCHANGE.md) retains the approved product requirements. [Batch 3](contracts/BATCH3_CONTRACT.md) describes import, export and recovery, accepted on 2026-12-23 (DECISIONS ACC-04).
