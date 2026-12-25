/**
 * What the present data says about an import whose answer was lost.
 *
 * No list is walked page by page: another change can move an item between two pages (B04-13). Every row is asked for on
 * its own instead, by its ID or, for a new item, by the complete identity, which the server compares under its own rules.
 *
 * The present data is not the result of the transaction. It is evidence only where nothing else explains it, and only
 * when every row says the same, because one import stores all of its rows or none. Anything else stays unclear.
 *
 * Only "stored" may end the check. "before" proves nothing: the database may still be completing the transaction, and
 * what it stored may have been deleted since.
 */
import { read, write } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import type { DuplicateCheck, Entry, Item } from "../../api/types.ts";
import { periodOf } from "../item-form/form.ts";
import type { Preview, Row } from "./importState.ts";
import type { Unresolved } from "./unresolved.ts";

/**
 * stored: exactly what the import would have written is there, and nothing was changed after it.
 * before: nothing of the import is seen, which does not prove that it was not stored.
 */
export type Finding = "stored" | "before" | "unclear";
export interface Compared {
  row: Row;
  item: Item | null;
  finding: Finding;
}
export interface Reconciled {
  rows: Compared[];
  conclusion: Finding;
}

const AT_ONCE = 6;

async function eachRow<T, R>(rows: readonly T[], work: (row: T) => Promise<R>): Promise<R[]> {
  const results: R[] = [];
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(AT_ONCE, rows.length) }, async () => {
      while (next < rows.length) {
        const index = next;
        next += 1;
        results[index] = await work(rows[index] as T);
      }
    }),
  );
  return results;
}

async function itemOf(id: string, signal: AbortSignal): Promise<Item | null> {
  try {
    return await read("/api/v1/models/{model_id}", { path: { model_id: id }, signal });
  } catch (error) {
    if (error instanceof ApiError && error.code === "MODEL_NOT_FOUND") return null;
    throw error;
  }
}

function valueNow(item: Item, field: string): unknown {
  if (field === "tags") return item.tags.map(({ name }) => name).sort();
  if (field === "market_country_code") return item.market_country?.code ?? null;
  if (Object.hasOwn(item.collection, field)) return item.collection[field as keyof Item["collection"]];
  return Object.hasOwn(item, field) ? item[field as keyof Item] : undefined;
}

function same(now: unknown, wanted: unknown): boolean {
  if (now === undefined || wanted === undefined) return false;
  return JSON.stringify(now) === JSON.stringify(Array.isArray(wanted) ? (wanted as unknown[]).map(String).sort() : wanted);
}

/** An import raises the revision of an item that it changes by one, once. */
async function changedRow(row: Row, id: string, signal: AbortSignal): Promise<Compared> {
  const item = await itemOf(id, signal);
  if (!item || row.revision === null) return { row, item, finding: "unclear" };
  if (item.revision === row.revision) return { row, item, finding: "before" };
  const changes = Object.entries(row.changes);
  const once = BigInt(item.revision) === BigInt(row.revision) + 1n;
  const stored = once && changes.length > 0 && changes.every(([field, { to }]) => same(valueNow(item, field), to));
  return { row, item, finding: stored ? "stored" : "unclear" };
}

const IDENTITY = ["generation", "vehicle_variant", "vehicle_year", "tuner", "product_series", "product_code", "scale_denominator", "color", "livery", "race_number", "edition"] as const;
const DETAILS = ["model_name", ...IDENTITY, "vehicle_year_end", "vehicle_category", "release_year", "customization_notes", "market_country_code", "notes"] as const;

type Kind = keyof Preview["classifications"];
type Entries = Record<Kind, readonly Pick<Entry, "id" | "name" | "created_at">[]>;

/** What Python's str.split() takes for a space. JavaScript's own list differs, for example in U+FEFF. */
// eslint-disable-next-line no-control-regex -- these control characters are spaces for the server
const SPACES = /[\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/;
const loose = (name: unknown) =>
  typeof name === "string" ? name.normalize("NFKC").split(SPACES).filter(Boolean).join(" ").toUpperCase().toLowerCase() : null;

/**
 * The entry that a name of the file meant. An existing one is bound by the ID of the preview, whatever its name is now.
 * A new one must have exactly the name that the import gives it and be no older than the import. null: not known.
 */
function entryOf(name: unknown, kind: Kind, { classifications, since }: Unresolved, entries: Entries): number | null {
  const wanted = loose(name);
  const [found, ...others] = wanted === null ? [] : classifications[kind].filter((one) => loose(one.name) === wanted);
  if (!found || others.length > 0) return null;
  if (found.status === "existing") return found.id;
  if (found.status !== "new") return null;
  return entries[kind].find((entry) => entry.name === found.name && Date.parse(entry.created_at) >= since)?.id ?? null;
}

async function newRow(row: Row, unresolved: Unresolved, entries: Entries, signal: AbortSignal): Promise<Compared> {
  // Identity has the start of the production period only; the end is compared as a detail.
  const values: Record<string, unknown> = { ...row.values, ...periodOf(row.values) };
  const brand = entryOf(values.car_brand, "brands", unresolved, entries);
  const maker = entryOf(values.model_manufacturer, "manufacturers", unresolved, entries);
  if (brand === null || maker === null) return { row, item: null, finding: "unclear" };
  const report = await write("post", "/api/v1/models/duplicate-check", {
    body: {
      car_brand_id: brand,
      model_manufacturer_id: maker,
      model_name: values.model_name,
      is_customized: values.is_customized ?? false,
      ...Object.fromEntries(IDENTITY.map((field) => [field, values[field] ?? null])),
    } as DuplicateCheck,
  });
  signal.throwIfAborted();
  if (report.result !== "exact") return { row, item: null, finding: "before" };
  const [id] = report.match_ids;
  const item = id === undefined ? null : await itemOf(id, signal);
  if (!item) return { row, item, finding: "unclear" };
  const tags = Array.isArray(values.tags) ? (values.tags as unknown[]).map((tag) => entryOf(tag, "tags", unresolved, entries)) : [];
  const stored =
    item.revision === "1" &&
    Date.parse(item.created_at) >= unresolved.since &&
    item.car_brand.id === brand &&
    item.model_manufacturer.id === maker &&
    item.is_customized === (values.is_customized ?? false) &&
    item.collection.owned_quantity === (values.owned_quantity ?? 0) &&
    item.collection.preorder_quantity === (values.preorder_quantity ?? 0) &&
    item.collection.is_wishlist === (values.is_wishlist ?? false) &&
    DETAILS.every((field) => same(valueNow(item, field), values[field] ?? null)) &&
    same(item.tags.map((tag) => String(tag.id)).sort(), [...new Set(tags)]);
  return { row, item, finding: stored ? "stored" : "unclear" };
}

export async function reconcile(unresolved: Unresolved, signal: AbortSignal): Promise<Reconciled> {
  // A row that changes nothing cannot tell whether the import was stored.
  const telling = unresolved.rows.filter(({ status }) => status !== "unchanged");
  const adds = telling.some(({ model_id }) => model_id === null);
  const [brands, manufacturers, tags] = adds
    ? await Promise.all([read("/api/v1/car-brands", { signal }), read("/api/v1/manufacturers", { signal }), read("/api/v1/tags", { signal })])
    : [{ items: [] }, { items: [] }, { items: [] }];
  const entries: Entries = { brands: brands.items, manufacturers: manufacturers.items, tags: tags.items };
  const rows = await eachRow(telling, (row) => (row.model_id === null ? newRow(row, unresolved, entries, signal) : changedRow(row, row.model_id, signal)));
  const all = (finding: Finding) => rows.every((one) => one.finding === finding);
  return { rows, conclusion: all("stored") ? "stored" : all("before") ? "before" : "unclear" };
}

/** Two readings that found the same items in the same state. */
export function sameEvidence(one: Reconciled, other: Reconciled): boolean {
  const facts = ({ conclusion, rows }: Reconciled) => JSON.stringify([conclusion, rows.map(({ row, item, finding }) => [row.row, item?.id, item?.revision, finding])]);
  return facts(one) === facts(other);
}
