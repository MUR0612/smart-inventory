/**
 * What an answer of the server must look like before it is believed. A proxy or a damaged connection can answer as
 * well, and a write may only be called "stored" or "refused" when the server itself said so (B03-01, B04-01).
 */
import type { components } from "./schema.ts";
import type { WritePath, WriteVerb } from "./types.ts";

type Schemas = components["schemas"];
type Fields = Record<string, unknown>;
type Check = (value: unknown) => boolean;

export function isRecord(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

const text: Check = (value) => typeof value === "string";
const nonempty: Check = (value) => typeof value === "string" && value.length > 0;
const yesNo: Check = (value) => typeof value === "boolean";
const pattern = (regex: RegExp): Check => (value) => typeof value === "string" && regex.exec(value)?.[0] === value;
const integer = (min: number, max = Infinity): Check =>
  (value) => typeof value === "number" && Number.isInteger(value) && value >= min && value <= max;
const UINT_MAX = 4_294_967_295;
const count = integer(0);
const quantity = integer(0, UINT_MAX);
const catalogId = integer(1, UINT_MAX);
const year = integer(1000, 9999);
/** The end of a production period: 0 is a car still in production. */
const yearEnd: Check = (value) => value === 0 || year(value);
const digest = pattern(/^[0-9a-f]{64}$/);
const decimal = pattern(/^[1-9]\d{0,19}$/);
const bigId: Check = (value) => typeof value === "string" && decimal(value) && (value.length < 20 || value <= "18446744073709551615");
const utc = (format: RegExp): Check => (value) => {
  if (typeof value !== "string" || format.exec(value)?.[0] !== value || value.startsWith("0000")) return false;
  // Compare the whole UTC second back to the input since Date normalizes some impossible dates.
  const second = value.slice(0, 19);
  const parsed = new Date(`${second}Z`);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 19) === second;
};
const moment = utc(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$/);
// ImportSession uses Pydantic's UTC datetime serializer, which can omit a zero fraction.
const expiry = utc(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{6})?Z$/);
const optional = (check: Check): Check => (value) => value === null || check(value);
const list = (check: Check, min = 0, max = Infinity): Check =>
  (value) => Array.isArray(value) && value.length >= min && value.length <= max && value.every(check);
const map = (check: Check): Check => (value) => isRecord(value) && Object.values(value).every(check);
const oneOf = (...values: string[]): Check => (value) => typeof value === "string" && values.includes(value);
/** Every field of the contract is there with its type. A field that the contract gains or loses does not compile. */
const shape = <T>(fields: { [K in keyof T]-?: Check }) => {
  const checks = Object.entries<Check>(fields);
  return (value: unknown): value is T => isRecord(value) && checks.every(([name, check]) => Object.hasOwn(value, name) && check(value[name]));
};

const label = shape<Schemas["Label"]>({ id: catalogId, name: nonempty });
const countryCode = pattern(/^[A-Z]{2}$/);
const country = shape<Schemas["Country"]>({ id: catalogId, code: countryCode, name: nonempty });
const item = shape<Schemas["ItemDetail"]>({
  id: bigId,
  revision: bigId,
  car_brand: shape<Schemas["BrandLabel"]>({ id: catalogId, name: nonempty, origin_country: optional(country) }),
  model_manufacturer: label,
  model_name: nonempty,
  generation: optional(text),
  vehicle_variant: optional(text),
  vehicle_year: optional(year),
  vehicle_year_end: optional(yearEnd),
  market_country: optional(country),
  vehicle_category: optional(oneOf("road", "tuned", "race", "police", "emergency", "commercial", "concept", "other")),
  tuner: optional(text),
  product_series: optional(text),
  product_code: optional(text),
  scale_denominator: optional(integer(1, 65_535)),
  edition: optional(text),
  release_year: optional(year),
  color: optional(text),
  livery: optional(text),
  race_number: optional(text),
  is_customized: yesNo,
  customization_notes: optional(text),
  collection: shape<Schemas["State"]>({ owned_quantity: quantity, preorder_quantity: quantity, is_wishlist: yesNo, notes: optional(text) }),
  tags: list(label, 0, 50),
  cover: optional(shape<Schemas["Cover"]>({ digest, width: integer(1, 1280), height: integer(1, 1280) })),
  created_at: moment,
  updated_at: moment,
});
const ENTRY = { id: catalogId, name: nonempty, model_count: count, created_at: moment, updated_at: moment };
const entry = shape<Schemas["Entry"]>(ENTRY);
const brand = shape<Schemas["Brand"]>({ ...ENTRY, origin_country_id: optional(catalogId) });
const duplicateReport = shape<Schemas["DuplicateReport"]>({
  result: oneOf("exact", "potential", "new"),
  match_ids: list(bigId),
  matches: list(shape<Schemas["DuplicateMatch"]>({
    id: bigId, revision: bigId, model_name: nonempty,
    reasons: list(oneOf("SAME_PRODUCT_CODE", "COMPATIBLE_DETAILS"), 0, 2), differing_fields: list(text),
  }), 0, 20),
});
function duplicates(value: unknown, result?: "exact" | "potential"): boolean {
  if (!duplicateReport(value) || (result !== undefined && value.result !== result)) return false;
  const { match_ids: ids, matches } = value;
  if (value.result === "new") return ids.length === 0 && matches.length === 0;
  if (value.result === "exact" && ids.length !== 1) return false;
  return ids.length > 0 && new Set(ids).size === ids.length && matches.length === Math.min(ids.length, 20) &&
    matches.every((match, index) => match.id === ids[index] &&
      (value.result === "exact" ? match.reasons.length === 0 && match.differing_fields.length === 0 : match.reasons.length > 0));
}

const IMPORT_ROWS = 10_000;
const IMPORT_COLUMNS = 100;
const FILE_BYTES = 20 * 1024 * 1024;
const rowNumber = integer(1, 100_000);
const rowCount = integer(0, IMPORT_ROWS);
const headers = list(text, 1, IMPORT_COLUMNS);
const names = list(
  shape<Schemas["Classification"]>({ name: text, status: oneOf("existing", "new", "suggested", "unresolved"), id: optional(catalogId), stored_name: optional(text), matched: optional(oneOf("chosen")), origin_country_code: optional(countryCode) }),
);
const importPreview = shape<Schemas["Preview"]>({
  token: digest,
  headers,
  mapping: map(integer(0, IMPORT_COLUMNS - 1)),
  warnings: list(text),
  classifications: shape<Schemas["Classifications"]>({ brands: names, manufacturers: names, tags: names }),
  summary: shape<Schemas["PreviewSummary"]>({ new: rowCount, update: rowCount, unchanged: rowCount, skipped: rowCount, error: rowCount, needs_resolution: rowCount }),
  rows: list(
    shape<Schemas["PreviewRow"]>({
      row: rowNumber,
      status: oneOf("new", "update", "unchanged", "skipped", "error", "needs_resolution"),
      reasons: list(isRecord),
      warnings: list(isRecord),
      values: isRecord,
      model_id: optional(bigId),
      revision: optional(bigId),
      changes: map(isRecord),
      matches: list(shape<Schemas["PreviewMatch"]>({ model_id: optional(bigId), row: optional(rowNumber), model_name: text, reasons: list(text), differing_fields: list(text) }), 0, 5),
    }),
    0, IMPORT_ROWS,
  ),
});
const session = shape<Schemas["ImportSession"]>({
  session_id: pattern(/^[A-Za-z0-9_-]{32}$/),
  expires_at: expiry,
  file_type: oneOf("xlsx", "csv"),
  default_sheet: text,
  sheets: list(shape<Schemas["Sheet"]>({ name: text, first_rows: list(list(text, 0, IMPORT_COLUMNS), 0, 5) }), 1, 20),
});
const importSession: Check = (value) => session(value) && value.sheets.some(({ name }) => name === value.default_sheet);
const importCommit = shape<Schemas["CommitResult"]>({
  created: rowCount,
  updated: rowCount,
  unchanged: rowCount,
  created_entries: shape<Schemas["CreatedEntries"]>({ brands: rowCount, manufacturers: rowCount, tags: integer(0, 50 * IMPORT_ROWS) }),
  rows: list(shape<Schemas["CommitRow"]>({ row: rowNumber, result: oneOf("new", "update", "unchanged"), model_id: bigId }), 1, IMPORT_ROWS),
});
const importResult: Check = (value) => importCommit(value) &&
  value.rows.filter((row) => row.result === "new").length === value.created &&
  value.rows.filter((row) => row.result === "update").length === value.updated &&
  value.rows.filter((row) => row.result === "unchanged").length === value.unchanged;
// The proposal shows the sum even if it exceeds the stored quantity or tag limit.
const proposedQuantity = integer(0, 2 * UINT_MAX);
const merge = shape<Schemas["MergePreview"]>({
  source: item,
  target: item,
  proposed: shape<Schemas["MergeProposal"]>({ owned_quantity: proposedQuantity, preorder_quantity: proposedQuantity, is_wishlist: yesNo, notes: optional(text), tag_ids: list(catalogId, 0, 100), cover_from: optional(oneOf("target", "source")) }),
  quantity_overflow: yesNo,
  tag_limit_exceeded: yesNo,
  notes_conflict: yesNo,
  cover_conflict: yesNo,
  differing_fields: list(text),
  confirmation: optional(digest),
});
const mergePreview: Check = (value) => merge(value) &&
  value.quantity_overflow === (!quantity(value.proposed.owned_quantity) || !quantity(value.proposed.preorder_quantity)) &&
  value.tag_limit_exceeded === (value.proposed.tag_ids.length > 50);
const customizePreview = shape<Schemas["CustomizePreviewResult"]>({ source: item, target: optional(item), duplicate: optional(duplicates), source_owned_after: quantity, target_owned_after: quantity, confirmation: optional(digest) });
const customized = shape<Schemas["CustomizeResult"]>({ source: item, target: item });

const online = oneOf("off", "not_needed", "used", "failed");
const vehicleSearch = shape<Schemas["SearchResult"]>({ candidates: list(isRecord, 0, 20), online });
const photoPreview = shape<Schemas["PhotoPreview"]>({ photo: optional(isRecord), online });
const completion = shape<Schemas["CompletionResult"]>({ rows: list(isRecord, 0, 200), online });

interface Expected {
  /** The success statuses. */
  ok: readonly number[];
  /** null: an empty answer (204). */
  body: Check | null;
  /** The refusals that belong to this route, by status. Those that every route can send are in SHARED. */
  refusals: Readonly<Record<number, readonly string[]>>;
}
type Write = { [M in WriteVerb]: `${M} ${WritePath<M>}` }[WriteVerb];

const [BUSY, STALE, TWICE] = ["CONCURRENT_OPERATION", "STALE_DATA_VERSION", ["DUPLICATE_MODEL", "POTENTIAL_DUPLICATE"]] as const;
const answers = (ok: number | readonly number[], body: Check | null, refusals: Expected["refusals"]): Expected => ({ ok: typeof ok === "number" ? [ok] : ok, body, refusals });

const NO_ENTRY = { 404: ["REFERENCE_NOT_FOUND"] };
const added = (body: Check) => answers(201, body, { ...NO_ENTRY, 409: ["DUPLICATE_NAME", BUSY] });
const renamed = (body: Check) => answers(200, body, { ...NO_ENTRY, 409: [STALE, "DUPLICATE_NAME", BUSY] });
const entryGone = (...more: string[]) => answers(204, null, { ...NO_ENTRY, 409: [...more, STALE, BUSY] });
/** A change of one item that is answered with the item. */
const change = (conflicts: readonly string[] = [], more: Expected["refusals"] = {}) => answers(200, item, { 404: ["MODEL_NOT_FOUND"], 409: [STALE, BUSY, ...conflicts], ...more });
const NO_ITEM_OR_ENTRY = { 404: ["MODEL_NOT_FOUND", "REFERENCE_NOT_FOUND"] };
const SESSION = { 404: ["IMPORT_SESSION_NOT_FOUND"], 409: ["IMPORT_PREVIEW_STALE", "IMPORT_SESSION_CONSUMED", BUSY], 410: ["IMPORT_SESSION_EXPIRED"] };
const FILE = { 413: ["FILE_TOO_LARGE", "ROW_LIMIT_EXCEEDED"], 415: ["UNSUPPORTED_FILE_TYPE"] };
const OVERFLOW = { 422: ["QUANTITY_OVERFLOW"] };
const NOT_CUSTOMIZABLE = { 422: ["INVALID_MERGE_TARGET", "QUANTITY_OVERFLOW"] };

/** Every write of the contract. A new one does not compile until it is listed here. */
export const EXPECTED: Record<Write, Expected> = {
  "post /api/v1/car-brands": added(brand),
  "post /api/v1/reference/vehicles/search": answers(200, vehicleSearch, {}),
  "post /api/v1/reference/photos/preview": answers(200, photoPreview, {}),
  "put /api/v1/reference/photos/confirm": answers(204, null, { 404: ["REFERENCE_NOT_FOUND"], 503: ["REFERENCE_CACHE_UNAVAILABLE"] }),
  "post /api/v1/reference/photos/unconfirm": answers(204, null, { 503: ["REFERENCE_CACHE_UNAVAILABLE"] }),
  "post /api/v1/reference/complete": answers(200, completion, {}),
  "patch /api/v1/car-brands/{entry_id}": renamed(brand),
  "delete /api/v1/car-brands/{entry_id}": entryGone("REFERENCE_IN_USE"),
  "post /api/v1/manufacturers": added(entry),
  "patch /api/v1/manufacturers/{entry_id}": renamed(entry),
  "delete /api/v1/manufacturers/{entry_id}": entryGone("REFERENCE_IN_USE"),
  "post /api/v1/tags": added(entry),
  "patch /api/v1/tags/{entry_id}": renamed(entry),
  "delete /api/v1/tags/{entry_id}": entryGone(),
  "post /api/v1/imports/sessions": answers(201, importSession, { 400: ["INVALID_FORMAT"], 409: [BUSY], ...FILE }),
  "delete /api/v1/imports/sessions/{session_id}": answers(204, null, SESSION),
  "post /api/v1/imports/sessions/{session_id}/preview": answers(200, importPreview, { 400: ["INVALID_FORMAT", "INVALID_MAPPING"], ...SESSION, ...FILE }),
  "post /api/v1/imports/sessions/{session_id}/commit": answers(200, importResult, SESSION),
  "post /api/v1/models": answers(201, item, { ...NO_ENTRY, 409: [...TWICE, BUSY] }),
  "post /api/v1/models/duplicate-check": answers(200, duplicates, NO_ENTRY),
  "patch /api/v1/models/{model_id}": change(TWICE, NO_ITEM_OR_ENTRY),
  "delete /api/v1/models/{model_id}": { ...change(), ok: [204], body: null },
  "put /api/v1/models/{model_id}/cover": change([], { 413: ["FILE_TOO_LARGE"], 415: ["UNSUPPORTED_FILE_TYPE"], 422: ["INVALID_IMAGE"] }),
  "delete /api/v1/models/{model_id}/cover": change([], { 404: ["MODEL_NOT_FOUND", "COVER_NOT_FOUND"] }),
  "patch /api/v1/models/{model_id}/quantities": change(),
  "patch /api/v1/models/{model_id}/wishlist": change(),
  "post /api/v1/models/{model_id}/purchase": change([], OVERFLOW),
  "post /api/v1/models/{model_id}/preorder": change([], OVERFLOW),
  "post /api/v1/models/{model_id}/receive": change(["INSUFFICIENT_PREORDER_QUANTITY"], OVERFLOW),
  "post /api/v1/models/{model_id}/cancel-preorder": change(["INSUFFICIENT_PREORDER_QUANTITY"]),
  "post /api/v1/models/{model_id}/merge/preview": answers(200, mergePreview, { ...NO_ITEM_OR_ENTRY, 422: ["INVALID_MERGE_TARGET"] }),
  "post /api/v1/models/{model_id}/merge": change(["CONFIRMATION_MISMATCH"], { ...NO_ITEM_OR_ENTRY, 422: ["INVALID_MERGE_TARGET"] }),
  "post /api/v1/models/{model_id}/customize/preview": answers(200, customizePreview, { ...NO_ITEM_OR_ENTRY, 409: ["INSUFFICIENT_OWNED_QUANTITY"], ...NOT_CUSTOMIZABLE }),
  "post /api/v1/models/{model_id}/customize": answers([200, 201], customized, { ...NO_ITEM_OR_ENTRY, 409: ["INSUFFICIENT_OWNED_QUANTITY", STALE, BUSY, ...TWICE, "CONFIRMATION_MISMATCH"], ...NOT_CUSTOMIZABLE }),
};

/** From the checks that stand before every route (request policy, error handlers), and the two failures. */
export const SHARED: Expected["refusals"] = {
  400: ["BAD_REQUEST"],
  403: ["REQUEST_ORIGIN_NOT_ALLOWED"],
  404: ["ROUTE_NOT_FOUND"],
  405: ["METHOD_NOT_ALLOWED"],
  413: ["PAYLOAD_TOO_LARGE"],
  415: ["UNSUPPORTED_MEDIA_TYPE"],
  422: ["VALIDATION_ERROR"],
  500: ["INTERNAL_ERROR"],
  503: ["DATABASE_UNAVAILABLE"],
};

function expectedOf(write: string): Expected | undefined {
  return Object.hasOwn(EXPECTED, write) ? EXPECTED[write as Write] : undefined;
}

const UPLOAD = "post /api/v1/imports/sessions";
const COMMIT = "post /api/v1/imports/sessions/{session_id}/commit";
const TAG_DELETE = "delete /api/v1/tags/{entry_id}";
const IMPORT_KINDS = ["brands", "manufacturers", "tags"];
const REQUIRED_COLUMNS = oneOf("car_brand", "model_manufacturer", "model_name");
const MAPPED_COLUMN = oneOf(
  "car_brand", "origin_country_code", "model_manufacturer", "model_name", "generation", "vehicle_variant",
  "vehicle_year", "market_country_code", "vehicle_category", "tuner", "product_series", "product_code",
  "scale_denominator", "edition", "release_year", "color", "livery", "race_number", "is_customized",
  "customization_notes", "owned_quantity", "preorder_quantity", "is_wishlist", "notes", "tags",
);
const numericLimits = ["ge", "gt", "le", "lt"];
const requestId = optional(pattern(/^[A-Za-z0-9-]{8,64}$/));
const invalidRows = list(rowNumber, 0, 20);

function validationField(field: unknown): boolean {
  if (!isRecord(field) || !list((part) => text(part) || count(part))(field.loc) || !nonempty(field.type)) return false;
  if (!Object.hasOwn(field, "limits")) return true;
  const limits = field.limits;
  return isRecord(limits) && Object.keys(limits).length > 0 &&
    ["max_length", "min_length"].every((key) => !Object.hasOwn(limits, key) || count(limits[key])) &&
    numericLimits.every((key) => !Object.hasOwn(limits, key) || (typeof limits[key] === "number" && Number.isFinite(limits[key])));
}

function validationDetails(write: string, message: string, details: Fields): boolean {
  if (write === UPLOAD && message === 'Send one file in the field "file".') return true;
  if (write === COMMIT && message === "Select rows that the preview shows as ready.") return invalidRows(details.rows);
  // Request validation (also used by the merge cover check).
  return list(validationField, 1, 100)(details.fields);
}

function mappingDetails(message: string, details: Fields): boolean {
  // The code alone cannot distinguish an empty variant from a truncated refusal with fields.
  switch (message) {
    case "The mapping names a field that does not exist.":
    case "One column is mapped to two fields.":
      return true;
    case "A column name appears twice. Map the columns yourself.":
      // Only known column names are repeated by automatic mapping.
      return list(MAPPED_COLUMN, 1, 25)(details.repeated);
    case "The mapping names a column that does not exist.":
      return headers(details.headers);
    case "Required columns are not mapped.":
      return headers(details.headers) && list(REQUIRED_COLUMNS, 1, 3)(details.missing);
    case "The sheet does not exist.":
      return details.field === "sheet";
    case "A choice names a row that the file does not have.":
      return list(rowNumber, 1, 20)(details.rows);
    case "Two choices are for the same name.":
      return oneOf(...IMPORT_KINDS)(details.field);
    case "The country code does not exist.":
      return details.field === "origin_country_code";
    default:
      return false;
  }
}

function referenceField(write: string, field: unknown): boolean {
  const identity = ["car_brand_id", "model_manufacturer_id"];
  if (write.endsWith("/duplicate-check")) return oneOf(...identity)(field);
  if (write.includes("/{model_id}/merge")) return field === "tag_ids";
  if (write.includes("/models")) return oneOf(...identity, "market_country_id", "tag_ids")(field);
  if (write === "post /api/v1/car-brands" || write === "patch /api/v1/car-brands/{entry_id}") {
    return field === "id" || field === "origin_country_id";
  }
  return field === "id";
}

function refusalDetails(write: string, code: string, message: string, details: Fields): boolean {
  const pair = write.includes("/{model_id}/merge") || write.includes("/{model_id}/customize");
  switch (code) {
    case "STALE_DATA_VERSION":
      if (write.includes("{model_id}")) return bigId(details.current_revision) && (!pair || bigId(details.model_id));
      // Tag deletion can fail either the timestamp comparison or the linked-item count comparison.
      return moment(details.current_updated_at) &&
        (write !== TAG_DELETE || !Object.hasOwn(details, "current_model_count") || count(details.current_model_count));
    case "MODEL_NOT_FOUND":
      return !pair || bigId(details.model_id);
    case "REFERENCE_NOT_FOUND":
      return referenceField(write, details.field);
    case "REFERENCE_IN_USE":
      return integer(1)(details.model_count);
    case "DUPLICATE_MODEL":
      return duplicates(details, "exact");
    case "POTENTIAL_DUPLICATE":
      return duplicates(details, "potential");
    case "INSUFFICIENT_PREORDER_QUANTITY":
    case "INSUFFICIENT_OWNED_QUANTITY":
      return quantity(details.available);
    case "FILE_TOO_LARGE":
      return details.max_bytes === FILE_BYTES;
    case "ROW_LIMIT_EXCEEDED":
      return details.max_rows === IMPORT_ROWS && details.max_columns === IMPORT_COLUMNS;
    case "INVALID_IMAGE":
      return oneOf("unreadable", "too_many_pixels", "animated")(details.reason);
    case "INVALID_MAPPING":
      return mappingDetails(message, details);
    case "VALIDATION_ERROR":
      return validationDetails(write, message, details);
    case "DATABASE_UNAVAILABLE": {
      if (!Object.hasOwn(details, "checks")) return oneOf("unknown", "not_committed")(details.outcome);
      const checks = details.checks;
      return details.outcome === "not_committed" && isRecord(checks) &&
        ((checks.database === "down" && checks.schema === "unknown") ||
          (checks.database === "up" && checks.schema === "mismatch"));
    }
    case "CONCURRENT_OPERATION":
      return details.outcome === "not_committed";
    case "INTERNAL_ERROR":
      return requestId(details.request_id);
    case "BAD_REQUEST":
    case "REQUEST_ORIGIN_NOT_ALLOWED":
    case "ROUTE_NOT_FOUND":
    case "METHOD_NOT_ALLOWED":
    case "PAYLOAD_TOO_LARGE":
    case "UNSUPPORTED_MEDIA_TYPE":
    case "DUPLICATE_NAME":
    case "QUANTITY_OVERFLOW":
    case "INVALID_MERGE_TARGET":
    case "CONFIRMATION_MISMATCH":
    case "UNSUPPORTED_FILE_TYPE":
    case "INVALID_FORMAT":
    case "COVER_NOT_FOUND":
    case "REFERENCE_CACHE_UNAVAILABLE":
    case "IMPORT_SESSION_NOT_FOUND":
    case "IMPORT_SESSION_EXPIRED":
    case "IMPORT_SESSION_CONSUMED":
    case "IMPORT_PREVIEW_STALE":
      return true;
    default:
      return false;
  }
}

export function answersWrite(write: string, status: number, body: unknown): boolean {
  const expected = expectedOf(write);
  if (!expected?.ok.includes(status)) return false;
  return expected.body === null ? body === undefined : expected.body(body);
}

export interface ServerError {
  code: string;
  details: Fields;
  /** The server says that nothing was changed. */
  refused: boolean;
}

/**
 * null when these are not the server's own words: an incomplete envelope, or for a write a code that this route does
 * not send with this status and details. For a read (no `write`) the code only chooses the message.
 */
export function serverError(status: number, body: unknown, write?: string): ServerError | null {
  const error = isRecord(body) ? body.error : null;
  if (!isRecord(error) || typeof error.message !== "string" || !isRecord(error.details) || typeof error.code !== "string") return null;
  const { code, details, message } = error;
  if (write === undefined) return { code, details, refused: true };
  const expected = expectedOf(write);
  if (!expected || (!SHARED[status]?.includes(code) && !expected.refusals[status]?.includes(code))) return null;
  if (!nonempty(message) || !refusalDetails(write, code, message, details)) return null;
  const said = details.outcome;
  if (code !== "DATABASE_UNAVAILABLE" && said !== undefined && said !== "not_committed") return null;
  const refused = status < 500 || code === "REFERENCE_CACHE_UNAVAILABLE" || (code === "DATABASE_UNAVAILABLE" && said === "not_committed");
  return { code, details, refused };
}
