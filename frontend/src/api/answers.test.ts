import { expect, it } from "vitest";
// The contract that the back end is tested against; the same file generates schema.ts.
import contract from "../../../tests/backend/openapi.json";
import { item } from "../test/helpers.tsx";
import { answersWrite, EXPECTED, serverError, SHARED } from "./answers.ts";

interface Operation {
  responses: Record<string, { description: string }>;
}
const writes = Object.entries(contract.paths as unknown as Record<string, Record<string, Operation>>).flatMap(([path, verbs]) =>
  Object.entries(verbs)
    .filter(([verb]) => verb !== "get")
    .map(([verb, { responses }]) => [`${verb} ${path}`, responses] as const),
);
/** Sent by the server (readers.py) for a file that cannot be read, but not named in the contract of the upload. */
const NOT_IN_CONTRACT = "post /api/v1/imports/sessions 400 INVALID_FORMAT";

it("expects exactly the success statuses of the contract for every write", () => {
  const stated = writes.map(([write, responses]) => [write, Object.keys(responses).filter((status) => status.startsWith("2")).map(Number)]);
  expect(Object.fromEntries(Object.entries(EXPECTED).map(([write, { ok }]) => [write, ok]))).toEqual(Object.fromEntries(stated));
});

it("accepts exactly the refusals that the contract names for each write, and those that every route can send", () => {
  const shared = new Set(Object.entries(SHARED).flatMap(([status, codes]) => codes.map((code) => `${status} ${code}`)));
  const stated = writes.flatMap(([write, responses]) =>
    Object.entries(responses)
      .filter(([status]) => !status.startsWith("2"))
      .flatMap(([status, { description }]) => description.split(", ").map((code) => `${status} ${code}`))
      .filter((refusal) => !shared.has(refusal))
      .map((refusal) => `${write} ${refusal}`),
  );
  const accepted = Object.entries(EXPECTED).flatMap(([write, { refusals }]) => Object.entries(refusals).flatMap(([status, codes]) => codes.map((code) => `${write} ${status} ${code}`)));
  expect(accepted.sort()).toEqual([...stated, NOT_IN_CONTRACT].sort());
});

const CATALOG = "patch /api/v1/car-brands/{entry_id}";
const DELETE_BRAND = "delete /api/v1/car-brands/{entry_id}";
const DELETE_TAG = "delete /api/v1/tags/{entry_id}";
const CREATE = "post /api/v1/models";
const PURCHASE = "post /api/v1/models/{model_id}/purchase";
const RECEIVE = "post /api/v1/models/{model_id}/receive";
const COVER = "put /api/v1/models/{model_id}/cover";
const MERGE = "post /api/v1/models/{model_id}/merge";
const MERGE_PREVIEW = `${MERGE}/preview` as const;
const CUSTOMIZE = "post /api/v1/models/{model_id}/customize";
const CUSTOMIZE_PREVIEW = `${CUSTOMIZE}/preview` as const;
const UPLOAD = "post /api/v1/imports/sessions";
const PREVIEW = `${UPLOAD}/{session_id}/preview` as const;
const COMMIT = `${UPLOAD}/{session_id}/commit` as const;
const time = "2024-02-29T23:59:59.999999Z";
const exactMatch = { id: "7", revision: "9", model_name: "RX-7", reasons: [], differing_fields: [] };
const exact = { result: "exact", match_ids: ["7"], matches: [exactMatch] };
const similar = Array.from({ length: 21 }, (_, index) => String(index + 1));
const potential = {
  result: "potential", match_ids: similar,
  matches: similar.slice(0, 20).map((id) => ({ ...exactMatch, id, reasons: ["COMPATIBLE_DETAILS"], differing_fields: ["color"] })),
};
const fieldError = { loc: ["body", "collection", "owned_quantity"], type: "less_than_equal", limits: { le: 4_294_967_295 } };
const fields = { fields: [fieldError] };
const message = {
  validation: "Some values are not valid.",
  select: "Select rows that the preview shows as ready.",
  upload: 'Send one file in the field "file".',
  missing: "Required columns are not mapped.",
  outside: "The mapping names a column that does not exist.",
  repeated: "A column name appears twice. Map the columns yourself.",
  sheet: "The sheet does not exist.",
  choice: "Two choices are for the same name.",
  country: "The country code does not exist.",
  row: "A choice names a row that the file does not have.",
};
const refusal = (code: string, message: string, details: unknown) => ({ error: { code, message, details } });
const refusals = [
  [PURCHASE, 400, "BAD_REQUEST", "The request body is not valid JSON.", {}],
  [PURCHASE, 403, "REQUEST_ORIGIN_NOT_ALLOWED", "This request is not allowed from its origin.", {}],
  [PURCHASE, 404, "ROUTE_NOT_FOUND", "This address does not exist.", {}],
  [PURCHASE, 405, "METHOD_NOT_ALLOWED", "This method is not supported here.", {}],
  [PURCHASE, 413, "PAYLOAD_TOO_LARGE", "The request is too large.", {}],
  [PURCHASE, 415, "UNSUPPORTED_MEDIA_TYPE", "This content type is not supported.", {}],
  [UPLOAD, 415, "UNSUPPORTED_MEDIA_TYPE", "Send the file as multipart/form-data.", {}],
  [PURCHASE, 404, "MODEL_NOT_FOUND", "The item does not exist.", {}],
  [MERGE, 404, "MODEL_NOT_FOUND", "The item does not exist.", { model_id: "7" }],
  [MERGE_PREVIEW, 404, "MODEL_NOT_FOUND", "The item does not exist.", { model_id: "7" }],
  [CATALOG, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "id" }],
  [CATALOG, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "origin_country_id" }],
  [CREATE, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "car_brand_id" }],
  ["post /api/v1/reference/photos/unconfirm", 503, "REFERENCE_CACHE_UNAVAILABLE", "The reference photo cache is unavailable.", {}],
  [CREATE, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "model_manufacturer_id" }],
  [CREATE, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "market_country_id" }],
  [MERGE, 404, "REFERENCE_NOT_FOUND", "A referenced entry does not exist.", { field: "tag_ids" }],
  [CREATE, 409, "DUPLICATE_MODEL", "This item already exists.", exact],
  [CREATE, 409, "POTENTIAL_DUPLICATE", "Similar items exist. Confirm to continue.", potential],
  [CATALOG, 409, "DUPLICATE_NAME", "An entry with this name already exists.", {}],
  [PURCHASE, 409, "STALE_DATA_VERSION", "The item has changed.", { current_revision: "8" }],
  [MERGE, 409, "STALE_DATA_VERSION", "The item has changed.", { current_revision: "8", model_id: "7" }],
  [CUSTOMIZE, 409, "STALE_DATA_VERSION", "The item has changed.", { current_revision: "8", model_id: "7" }],
  [CATALOG, 409, "STALE_DATA_VERSION", "The entry has changed.", { current_updated_at: time }],
  [DELETE_TAG, 409, "STALE_DATA_VERSION", "The entry has changed.", { current_updated_at: time }],
  [DELETE_TAG, 409, "STALE_DATA_VERSION", "The entry has changed.", { current_updated_at: time, current_model_count: 0 }],
  [DELETE_BRAND, 409, "REFERENCE_IN_USE", "The entry is still in use.", { model_count: 3 }],
  [PURCHASE, 409, "CONCURRENT_OPERATION", "Another operation is using this data. Nothing was changed.", { outcome: "not_committed" }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, fields],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ loc: ["body", "<unknown field>"], type: "extra_forbidden" }] }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ loc: ["body", "quantity"], type: "missing" }] }],
  [MERGE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ loc: ["body", "cover_from"], type: "no_cover" }] }],
  [PREVIEW, 422, "VALIDATION_ERROR", message.validation, { fields: [{ loc: ["body", "rows", 0, "row"], type: "greater_than_equal", limits: { ge: 1 } }] }],
  [UPLOAD, 422, "VALIDATION_ERROR", message.upload, {}],
  [COMMIT, 422, "VALIDATION_ERROR", message.select, { rows: [] }],
  [COMMIT, 422, "VALIDATION_ERROR", message.select, { rows: [1, 100_000] }],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "There are not that many preordered.", { available: 0 }],
  [CUSTOMIZE_PREVIEW, 409, "INSUFFICIENT_OWNED_QUANTITY", "You do not own that many.", { available: 4_294_967_294 }],
  [PURCHASE, 422, "QUANTITY_OVERFLOW", "The quantity would be too large.", {}],
  [MERGE, 422, "INVALID_MERGE_TARGET", "Source and target must be different items.", {}],
  [MERGE, 409, "CONFIRMATION_MISMATCH", "This is not what was previewed. Preview again, then confirm.", {}],
  [COVER, 413, "FILE_TOO_LARGE", "The file is too large.", { max_bytes: 20_971_520 }],
  [UPLOAD, 413, "FILE_TOO_LARGE", "The file is too large.", { max_bytes: 20_971_520 }],
  [PREVIEW, 413, "ROW_LIMIT_EXCEEDED", "The file has too many rows or columns.", { max_rows: 10_000, max_columns: 100 }],
  [UPLOAD, 415, "UNSUPPORTED_FILE_TYPE", "Only XLSX and CSV files can be imported.", {}],
  [UPLOAD, 400, "INVALID_FORMAT", "The file cannot be read as a table.", {}],
  [COVER, 422, "INVALID_IMAGE", "The picture cannot be used.", { reason: "unreadable" }],
  [COVER, 422, "INVALID_IMAGE", "The picture cannot be used.", { reason: "too_many_pixels" }],
  [COVER, 422, "INVALID_IMAGE", "The picture cannot be used.", { reason: "animated" }],
  ["delete /api/v1/models/{model_id}/cover", 404, "COVER_NOT_FOUND", "There is no such cover image.", {}],
  [PREVIEW, 400, "INVALID_MAPPING", message.repeated, { repeated: ["model_name"] }],
  [PREVIEW, 400, "INVALID_MAPPING", "The mapping names a field that does not exist.", {}],
  [PREVIEW, 400, "INVALID_MAPPING", "One column is mapped to two fields.", {}],
  [PREVIEW, 400, "INVALID_MAPPING", message.outside, { headers: ["one", "", "three"] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.missing, { headers: ["one"], missing: ["model_name"] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.sheet, { field: "sheet" }],
  [PREVIEW, 400, "INVALID_MAPPING", message.row, { rows: [1, 100_000] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.choice, { field: "brands" }],
  [PREVIEW, 400, "INVALID_MAPPING", message.country, { field: "origin_country_code" }],
  [COMMIT, 404, "IMPORT_SESSION_NOT_FOUND", "This import does not exist. Upload the file again.", {}],
  [COMMIT, 410, "IMPORT_SESSION_EXPIRED", "This import has expired. Upload the file again.", {}],
  [COMMIT, 409, "IMPORT_SESSION_CONSUMED", "This import has already been committed. Check the collection before retrying.", {}],
  [COMMIT, 409, "IMPORT_PREVIEW_STALE", "The data or the choices have changed. Check the preview again.", {}],
  [PURCHASE, 503, "DATABASE_UNAVAILABLE", "The database is not available.", { outcome: "not_committed" }],
  [PURCHASE, 503, "DATABASE_UNAVAILABLE", "The database is not available.", { outcome: "not_committed", checks: { database: "up", schema: "mismatch" } }],
  [PURCHASE, 503, "DATABASE_UNAVAILABLE", "The database is not available.", { outcome: "not_committed", checks: { database: "down", schema: "unknown" } }],
] as const;

it.each(refusals)("accepts %s %i %s with its complete details (%s)", (route, status, code, message, details) => {
  const extra = { ...details, extra: ["allowed"] };
  const body = refusal(code, message, extra);
  expect(serverError(status, { ...body, extra: true, error: { ...body.error, extra: true } }, route))
    .toEqual({ code, details: extra, refused: true });
});

it.each([
  [503, "DATABASE_UNAVAILABLE", "The result of the change could not be confirmed.", { outcome: "unknown" }],
  [500, "INTERNAL_ERROR", "An unexpected error occurred.", { request_id: "test-request" }],
] as const)("keeps a valid %i %s in the unknown state", (status, code, message, details) => {
  expect(serverError(status, refusal(code, message, details), PURCHASE)).toEqual({ code, details, refused: false });
});

it("has a valid example for every known write error code", () => {
  const known = new Set([...Object.values(SHARED).flat(), ...Object.values(EXPECTED).flatMap(({ refusals }) => Object.values(refusals).flat())]);
  expect(new Set([...refusals.map(([, , code]) => code), "INTERNAL_ERROR"])).toEqual(known);
});

it.each([
  [RECEIVE, 409, "", "x", {}],
  [RECEIVE, 409, undefined, "x", {}],
  [PURCHASE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: 0 }],
  [RECEIVE, 422, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: 0 }],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", null],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", undefined],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", {}],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: "bad" }],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: 1.5 }],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: -1 }],
  [RECEIVE, 409, "INSUFFICIENT_PREORDER_QUANTITY", "x", { available: 4_294_967_296 }],
  [MERGE, 409, "STALE_DATA_VERSION", "x", { current_revision: "8" }],
  [MERGE_PREVIEW, 404, "MODEL_NOT_FOUND", "x", {}],
  [PURCHASE, 409, "STALE_DATA_VERSION", "x", { current_revision: "18446744073709551616" }],
  [CATALOG, 409, "STALE_DATA_VERSION", "x", { current_revision: "8" }],
  [CATALOG, 409, "STALE_DATA_VERSION", "x", { current_updated_at: "2026-02-30T00:00:00.000000Z" }],
  [DELETE_TAG, 409, "STALE_DATA_VERSION", "x", { current_updated_at: time, current_model_count: "3" }],
  [DELETE_BRAND, 409, "REFERENCE_IN_USE", "x", { model_count: 0 }],
  [MERGE, 404, "REFERENCE_NOT_FOUND", "x", { field: "origin_country_id" }],
  [CREATE, 409, "DUPLICATE_MODEL", "x", potential],
  [CREATE, 409, "POTENTIAL_DUPLICATE", "x", { ...potential, matches: [] }],
  [CREATE, 409, "DUPLICATE_MODEL", "x", { ...exact, matches: [{ ...exactMatch, revision: 9 }] }],
  [COVER, 413, "FILE_TOO_LARGE", "x", { max_bytes: 20_971_521 }],
  [UPLOAD, 413, "ROW_LIMIT_EXCEEDED", "x", { max_rows: 10_000 }],
  [COVER, 422, "INVALID_IMAGE", "x", { reason: "unknown" }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, {}],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ loc: ["body"] }] }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ ...fieldError, loc: ["body", false] }] }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ ...fieldError, limits: { le: "9" } }] }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.validation, { fields: [{ ...fieldError, limits: { max_length: -1 } }] }],
  [PURCHASE, 422, "VALIDATION_ERROR", message.upload, {}],
  [PREVIEW, 422, "VALIDATION_ERROR", message.select, { rows: [1] }],
  [COMMIT, 422, "VALIDATION_ERROR", message.select, { rows: [100_001] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.repeated, { repeated: ["other"] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.missing, { headers: ["model_name"] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.row, { rows: [] }],
  [PREVIEW, 400, "INVALID_MAPPING", message.choice, { field: "sheet" }],
  [PREVIEW, 400, "INVALID_MAPPING", message.sheet, {}],
  [PURCHASE, 503, "DATABASE_UNAVAILABLE", "x", { outcome: "maybe" }],
  [PURCHASE, 503, "DATABASE_UNAVAILABLE", "x", { outcome: "not_committed", checks: { database: "down" } }],
  [PURCHASE, 409, "CONCURRENT_OPERATION", "x", {}],
  [PURCHASE, 409, "CONCURRENT_OPERATION", "x", { outcome: "unknown" }],
  [PURCHASE, 500, "INTERNAL_ERROR", "x", { outcome: "not_committed" }],
] as const)("rejects %s %i %s with %j %j", (route, status, code, message, details) => {
  expect(serverError(status, { error: { code, message, details } }, route)).toBeNull();
});

const stock = item("7", { updated_at: time, revision: "18446744073709551615" });
const tagged = { id: 1, name: "Road", model_count: 0, created_at: time, updated_at: time };
const covered = { ...stock, cover: { digest: "f".repeat(64), width: 1280, height: 960 } };
const session = { session_id: "A".repeat(32), expires_at: time, file_type: "csv", default_sheet: "", sheets: [{ name: "", first_rows: [] }] };
const confirmation = "a".repeat(64);
const proposal = {
  source: stock, target: item("9"),
  proposed: { owned_quantity: 4, preorder_quantity: 0, is_wishlist: false, notes: null, tag_ids: [], cover_from: null },
  quantity_overflow: false, tag_limit_exceeded: false, notes_conflict: false, cover_conflict: false, differing_fields: [], confirmation,
};
const customize = { source: stock, target: null, duplicate: exact, source_owned_after: 0, target_owned_after: 2, confirmation: null };
const summary = { new: 0, update: 0, unchanged: 0, skipped: 0, error: 0, needs_resolution: 0 };
const preview = { token: confirmation, headers: ["car_brand", "model_manufacturer", "model_name"], mapping: { car_brand: 0, model_manufacturer: 1, model_name: 2 }, warnings: [], classifications: { brands: [], manufacturers: [], tags: [] }, summary, rows: [] };
const committed = { created: 1, updated: 0, unchanged: 0, created_entries: { brands: 1, manufacturers: 0, tags: 0 }, rows: [{ row: 2, result: "new", model_id: "7" }] };

it.each([
  [CREATE, 201, stock],
  ["post /api/v1/models/duplicate-check", 200, { result: "new", match_ids: [], matches: [] }],
  ["post /api/v1/models/duplicate-check", 200, potential],
  [PURCHASE, 200, { ...stock, extension: true, collection: { ...stock.collection, owned_quantity: 4_294_967_295, preorder_quantity: 0, future: null } }],
  [COVER, 200, covered],
  ["delete /api/v1/models/{model_id}/cover", 200, stock],
  [CATALOG, 200, { ...tagged, origin_country_id: null }],
  ["post /api/v1/tags", 201, tagged],
  [DELETE_TAG, 204, undefined],
  ["delete /api/v1/models/{model_id}", 204, undefined],
  [MERGE, 200, stock],
  [MERGE_PREVIEW, 200, proposal],
  [MERGE_PREVIEW, 200, {
    ...proposal, source: { ...stock, collection: { ...stock.collection, owned_quantity: 4_294_967_295 } },
    target: item("9", { collection: { ...stock.collection, owned_quantity: 4_294_967_295 } }),
    proposed: { ...proposal.proposed, owned_quantity: 8_589_934_590 }, quantity_overflow: true, confirmation: null,
  }],
  [CUSTOMIZE_PREVIEW, 200, customize],
  [CUSTOMIZE_PREVIEW, 200, { ...customize, target: item("9", { is_customized: true }), duplicate: null, confirmation }],
  [CUSTOMIZE, 200, { source: stock, target: item("9", { is_customized: true }) }],
  [CUSTOMIZE, 201, { source: stock, target: item("9", { is_customized: true }) }],
  [UPLOAD, 201, session],
  [UPLOAD, 201, { ...session, expires_at: "2026-12-24T06:00:00Z" }],
  [PREVIEW, 200, preview],
  [COMMIT, 200, committed],
] as const)("accepts %s %i with a valid success body", (route, status, body) => {
  expect(answersWrite(route, status, body)).toBe(true);
});

it.each([
  "0", "2026-12-24", "2026-12-24T06:00:00Z", "2026-12-24T06:00:00.123Z",
  "2026-12-24T06:00:00.123456+00:00", "2026-12-24t06:00:00.123456z", "2026-12-24T06:00:00.123456Z\n",
  "2026-02-30T06:00:00.000000Z", "2026-02-29T06:00:00.000000Z", "2026-04-31T06:00:00.000000Z",
  "2026-12-24T24:00:00.000000Z", "2026-12-24T06:00:60.000000Z", "0000-12-24T06:00:00.000000Z",
])("rejects a stored item's invalid timestamp %j", (updated_at) => {
  expect(answersWrite(PURCHASE, 200, { ...stock, updated_at })).toBe(false);
});

it.each([
  [PURCHASE, 201, stock],
  [PURCHASE, 200, refusal("QUANTITY_OVERFLOW", "The quantity would be too large.", {})],
  [PURCHASE, 204, undefined],
  [PURCHASE, 200, { ...stock, collection: { owned_quantity: 1 } }],
  [PURCHASE, 200, { ...stock, collection: { ...stock.collection, owned_quantity: -1 } }],
  [PURCHASE, 200, { ...stock, collection: { ...stock.collection, owned_quantity: 0.5 } }],
  [PURCHASE, 200, { ...stock, collection: { ...stock.collection, preorder_quantity: 4_294_967_296 } }],
  [COVER, 200, { ...covered, cover: { ...covered.cover, width: 1281 } }],
  [CATALOG, 200, { ...tagged, origin_country_id: null, model_count: -1 }],
  [DELETE_TAG, 204, {}],
  [DELETE_TAG, 200, undefined],
  [MERGE_PREVIEW, 200, { ...proposal, confirmation: "" }],
  [MERGE_PREVIEW, 200, { ...proposal, proposed: { ...proposal.proposed, owned_quantity: 4_294_967_296 } }],
  [MERGE_PREVIEW, 200, { ...proposal, proposed: { ...proposal.proposed, owned_quantity: 8_589_934_591 } }],
  [CUSTOMIZE_PREVIEW, 200, { ...customize, source_owned_after: -1 }],
  [CUSTOMIZE, 201, { source: stock, target: null }],
  [UPLOAD, 201, { ...session, expires_at: "2026-12-24T06:00:00.123Z" }],
  [UPLOAD, 201, { ...session, expires_at: "2026-04-31T06:00:00Z" }],
  [UPLOAD, 201, { ...session, session_id: "" }],
  [UPLOAD, 201, { ...session, default_sheet: "missing" }],
  [PREVIEW, 200, { ...preview, token: "bad" }],
  [PREVIEW, 200, { ...preview, summary: { ...summary, new: 10_001 } }],
  [COMMIT, 200, { ...committed, rows: [] }],
  [COMMIT, 200, { ...committed, created: 2 }],
  [COMMIT, 200, { ...committed, rows: [{ row: -2, result: "new", model_id: "7" }] }],
] as const)("rejects %s %i with an invalid success body (%j)", (route, status, body) => {
  expect(answersWrite(route, status, body)).toBe(false);
});
