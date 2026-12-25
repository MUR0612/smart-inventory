/** The values of the item form and what is sent of them. No React, no requests. */
import type { ApiError } from "../../api/errors.ts";
import type { DuplicateCheck, Item, ItemCreate, ItemPatch } from "../../api/types.ts";
import type { MessageKey } from "../../i18n/i18n.ts";

export const MAX_QUANTITY = 4_294_967_295;
export const MAX_TAGS = 50;

/** Every field that the form can change on an item that exists, as it stands in its control. */
export interface ItemValues {
  car_brand_id: string;
  model_name: string;
  model_manufacturer_id: string;
  scale_denominator: string;
  generation: string;
  vehicle_variant: string;
  vehicle_year: string;
  edition: string;
  color: string;
  livery: string;
  race_number: string;
  product_series: string;
  release_year: string;
  is_customized: boolean;
  tuner: string;
  customization_notes: string;
  product_code: string;
  vehicle_category: string;
  market_country_id: string;
  tag_ids: readonly number[];
  notes: string;
}
export type ItemField = keyof ItemValues;

/** Only for a new item. Later changes of quantities and the wishlist have their own operations. */
export interface StartValues {
  owned_quantity: string;
  preorder_quantity: string;
  is_wishlist: boolean;
}
export type StartField = keyof StartValues;
export type NewFor = "collection" | "preorder" | "wishlist";

export const EMPTY: ItemValues = {
  car_brand_id: "",
  model_name: "",
  model_manufacturer_id: "",
  scale_denominator: "",
  generation: "",
  vehicle_variant: "",
  vehicle_year: "",
  edition: "",
  color: "",
  livery: "",
  race_number: "",
  product_series: "",
  release_year: "",
  is_customized: false,
  tuner: "",
  customization_notes: "",
  product_code: "",
  vehicle_category: "",
  market_country_id: "",
  tag_ids: [],
  notes: "",
};

export function startFor(target: NewFor): StartValues {
  return {
    owned_quantity: target === "collection" ? "1" : "0",
    preorder_quantity: target === "preorder" ? "1" : "0",
    is_wishlist: target === "wishlist",
  };
}

export const LABELS: Record<ItemField | StartField, MessageKey> = {
  car_brand_id: "field.brand",
  model_name: "field.model_name",
  model_manufacturer_id: "field.maker",
  scale_denominator: "field.scale",
  generation: "field.generation",
  vehicle_variant: "field.vehicle_variant",
  vehicle_year: "field.vehicle_year",
  edition: "field.edition",
  color: "field.color",
  livery: "field.livery",
  race_number: "field.race_number",
  product_series: "field.series",
  release_year: "field.release_year",
  is_customized: "field.customized",
  tuner: "field.tuner",
  customization_notes: "field.customization_notes",
  product_code: "field.product_code",
  vehicle_category: "field.category",
  market_country_id: "field.market",
  tag_ids: "field.tags",
  notes: "field.notes",
  owned_quantity: "field.owned",
  preorder_quantity: "field.preorder",
  is_wishlist: "field.wishlist",
};

/** The longest text that the server stores (001_schema.sql). */
export const LENGTHS = {
  model_name: 150,
  generation: 50,
  vehicle_variant: 150,
  edition: 150,
  color: 100,
  livery: 200,
  race_number: 20,
  product_series: 100,
  tuner: 100,
  product_code: 100,
} as const;

/** The three layers of the form (Design Brief). */
export const LAYERS: readonly (readonly (ItemField | StartField)[])[] = [
  ["car_brand_id", "model_name", "model_manufacturer_id", "scale_denominator", "owned_quantity", "preorder_quantity"],
  [
    "generation",
    "vehicle_variant",
    "vehicle_year",
    "edition",
    "color",
    "livery",
    "race_number",
    "product_series",
    "release_year",
    "is_customized",
    "tuner",
    "customization_notes",
    "product_code",
  ],
  ["vehicle_category", "market_country_id", "tag_ids", "notes", "is_wishlist"],
];

/** A production period as it is shown and typed: "1984", "1984-1989", or "2025-" for a car still in production. */
export function periodText(start: number | null | undefined, end: number | null | undefined): string {
  if (typeof start !== "number") return "";
  if (end === 0) return `${start}-`;
  return typeof end === "number" && end !== start ? `${start}-${end}` : String(start);
}

export interface Period {
  vehicle_year: number | null;
  /** 0: still in production. null: one year. */
  vehicle_year_end: number | null;
}

/** null: the text is not a period. The same start and end means one year. */
export function parsePeriod(text: string): Period | null {
  const plain = text.normalize("NFKC").trim();
  if (plain === "") return { vehicle_year: null, vehicle_year_end: null };
  const found = /^(\d{4})(\s*[-–~〜]\s*(\d{4})?)?$/.exec(plain);
  if (!found) return null;
  const [, first, separator, last] = found;
  const start = Number(first);
  if (start < 1000) return null;
  if (separator !== undefined && last === undefined) return { vehicle_year: start, vehicle_year_end: 0 };
  const end = last === undefined ? start : Number(last);
  if (end < start) return null;
  return { vehicle_year: start, vehicle_year_end: end === start ? null : end };
}

/** The period of the values of an import row, which may give numbers or the text of the cell. */
export function periodOf(values: Readonly<Record<string, unknown>>): Period {
  const { vehicle_year: start, vehicle_year_end: end } = values;
  if (typeof start === "string") return parsePeriod(start) ?? { vehicle_year: null, vehicle_year_end: null };
  return { vehicle_year: typeof start === "number" ? start : null, vehicle_year_end: typeof end === "number" ? end : null };
}

export function valuesOf(item: Item): ItemValues {
  const text = (value: string | number | null) => (value === null ? "" : String(value));
  return {
    car_brand_id: String(item.car_brand.id),
    model_name: item.model_name,
    model_manufacturer_id: String(item.model_manufacturer.id),
    scale_denominator: text(item.scale_denominator),
    generation: text(item.generation),
    vehicle_variant: text(item.vehicle_variant),
    vehicle_year: periodText(item.vehicle_year, item.vehicle_year_end),
    edition: text(item.edition),
    color: text(item.color),
    livery: text(item.livery),
    race_number: text(item.race_number),
    product_series: text(item.product_series),
    release_year: text(item.release_year),
    is_customized: item.is_customized,
    tuner: text(item.tuner),
    customization_notes: text(item.customization_notes),
    product_code: text(item.product_code),
    vehicle_category: text(item.vehicle_category),
    market_country_id: text(item.market_country?.id ?? null),
    tag_ids: item.tags.map(({ id }) => id),
    notes: text(item.collection.notes),
  };
}

function same(field: ItemField, a: ItemValues, b: ItemValues): boolean {
  if (field !== "tag_ids") return a[field] === b[field];
  return a.tag_ids.length === b.tag_ids.length && a.tag_ids.every((id) => b.tag_ids.includes(id));
}

/** The fields that differ. What the user did not touch is never sent, so it cannot be cleared by accident. */
export function changedFields(from: ItemValues, to: ItemValues): ItemField[] {
  return (Object.keys(from) as ItemField[]).filter((field) => !same(field, from, to));
}

/** After somebody else changed the item: what the user typed stays, everything else follows the stored item. */
export function rebase(typed: ItemValues, before: ItemValues, now: ItemValues): ItemValues {
  const kept = Object.fromEntries(changedFields(before, typed).map((field) => [field, typed[field]]));
  return { ...now, ...kept };
}

const isWhole = (text: string) => /^\d{1,10}$/.test(text.trim());

/** Quick checks next to the field. The server decides. */
export function problemsOf(values: ItemValues, start: StartValues | null): Partial<Record<ItemField | StartField, MessageKey>> {
  const problems: Partial<Record<ItemField | StartField, MessageKey>> = {};
  for (const field of ["car_brand_id", "model_name", "model_manufacturer_id"] as const)
    if (values[field].trim() === "") problems[field] = "form.required";
  const number = (field: "scale_denominator" | "release_year", least: number, most: number, message: MessageKey) => {
    const text = values[field].trim();
    if (text !== "" && !(isWhole(text) && Number(text) >= least && Number(text) <= most)) problems[field] = message;
  };
  number("scale_denominator", 1, 65_535, "form.scaleRule");
  if (parsePeriod(values.vehicle_year) === null) problems.vehicle_year = "form.periodRule";
  number("release_year", 1000, 9999, "form.yearRule");
  if (values.tag_ids.length > MAX_TAGS) problems.tag_ids = "form.tagRule";
  if (start)
    for (const field of ["owned_quantity", "preorder_quantity"] as const)
      if (!isWhole(start[field]) || Number(start[field]) > MAX_QUANTITY) problems[field] = "form.quantityRule";
  return problems;
}

const NUMBERS: readonly ItemField[] = ["car_brand_id", "model_manufacturer_id", "scale_denominator", "release_year", "market_country_id"];

function sent(field: ItemField, values: ItemValues): unknown {
  const value = values[field];
  if (typeof value !== "string") return value;
  if (value.trim() === "") return null;
  return NUMBERS.includes(field) ? Number(value) : value;
}

/** What one control stands for: the vehicle year is sent as its start and its end, always both. */
function sentPairs(field: ItemField, values: ItemValues): [string, unknown][] {
  if (field !== "vehicle_year") return [[field, sent(field, values)]];
  // A text that is no period is stopped by problemsOf before anything is sent.
  return Object.entries(parsePeriod(values.vehicle_year) ?? { vehicle_year: null, vehicle_year_end: null });
}

type Shared = Omit<ItemCreate, "collection" | "confirmed_duplicate_ids">;

/** Everything of a new item except where it goes: used for creating and for the target of a customization. */
export function describe(values: ItemValues): Shared {
  const fields = (Object.keys(values) as ItemField[]).filter((field) => field !== "notes");
  return Object.fromEntries(fields.flatMap((field) => sentPairs(field, values)).filter(([, value]) => value !== null)) as Shared;
}

const NOT_IDENTITY: readonly string[] = ["vehicle_year_end", "tag_ids", "market_country_id", "vehicle_category", "release_year", "customization_notes"];

/** The fields that decide whether two items are the same (Identity v1), for the duplicate check of the server. */
export function identityOf(values: ItemValues): DuplicateCheck {
  return Object.fromEntries(Object.entries(describe(values)).filter(([field]) => !NOT_IDENTITY.includes(field))) as unknown as DuplicateCheck;
}

export function createBody(values: ItemValues, start: StartValues, confirmed: readonly string[]): ItemCreate {
  return {
    ...describe(values),
    collection: {
      owned_quantity: Number(start.owned_quantity),
      preorder_quantity: Number(start.preorder_quantity),
      is_wishlist: start.is_wishlist,
      ...(values.notes.trim() === "" ? {} : { notes: values.notes }),
    },
    ...(confirmed.length === 0 ? {} : { confirmed_duplicate_ids: [...confirmed] }),
  };
}

export function patchBody(before: ItemValues, values: ItemValues, revision: string, confirmed: readonly string[]): ItemPatch {
  const fields = changedFields(before, values);
  return {
    expected_revision: revision,
    ...Object.fromEntries(fields.filter((field) => field !== "notes").flatMap((field) => sentPairs(field, values))),
    ...(fields.includes("notes") ? { collection: { notes: values.notes.trim() === "" ? null : values.notes } } : {}),
    ...(confirmed.length === 0 ? {} : { confirmed_duplicate_ids: [...confirmed] }),
  };
}

/** The fields that a VALIDATION_ERROR or REFERENCE_NOT_FOUND of the server names. */
export function fieldsOf(error: ApiError): (ItemField | StartField)[] {
  const { fields, field } = error.details as { fields?: unknown; field?: unknown };
  const named = [field, ...(Array.isArray(fields) ? (fields as { loc?: unknown }[]).flatMap(({ loc }) => (Array.isArray(loc) ? (loc as unknown[]) : [])) : [])];
  // The end of the period has no control of its own.
  const names = named.map((name) => (name === "vehicle_year_end" ? "vehicle_year" : name));
  return [...new Set(names.filter((name): name is ItemField | StartField => typeof name === "string" && Object.hasOwn(LABELS, name)))];
}
