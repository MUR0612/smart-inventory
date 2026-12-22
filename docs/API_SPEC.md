# DCMS V1.0 — REST API
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. 1F.5.3 reconciled; detailed DTO/OpenAPI and preview transport require reviewed implementation contract (C-08). Amended 2026-12-22 (AMD-01, AMD-02, AMD-03, approved by Frank): see the last section.

Same-origin /api/v1; JSON except file exchange. BIGINT ID/revision decimal strings (never JS Number); catalog INT IDs proposed JSON ints. UTC ISO timestamps; quantity integer, boolean true/false. Omitted PATCH unchanged, explicit null clears optional field; reject unknown/system fields. DTO model fields + classification labels + collection {owned_quantity, preorder_quantity, is_wishlist, notes} + tags + id/revision/timestamps. Return new aggregate(s) on mutation or 204 delete. Creation 201. List {items, pagination:{page,page_size,total_items,total_pages}}. Exception (AMD-03): GET /countries, /car-brands, /manufacturers and /tags are complete catalog lists, {items, total}. 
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

Accepted contract history: [Batch 1](archive/contracts/BATCH1_CONTRACT.md) and [Batch 2](archive/contracts/BATCH2_CONTRACT.md).
[Data exchange and recovery](DATA_EXCHANGE.md) retains the approved product requirements. [Batch 3](contracts/BATCH3_CONTRACT.md) describes import, export and recovery, accepted on 2026-12-23 (DECISIONS ACC-04).
