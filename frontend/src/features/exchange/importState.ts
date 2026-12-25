import type { components } from "../../api/schema.ts";
import type { ApiError } from "../../api/errors.ts";
import { type I18n, isMessageKey, type MessageKey } from "../../i18n/i18n.ts";

type Schemas = components["schemas"];
export type Session = Schemas["ImportSession"];
/** What completes empty fields of a row (contract V1.1). */
export interface Fill {
  generation?: string;
  vehicle_variant?: string;
  /** The text of a cell: "1984", "1984-1989" or "2025-". */
  vehicle_year?: string;
}
export type Request = Omit<Schemas["PreviewRequest"], "rows"> & { rows?: RowChoice[] };
export type Preview = Schemas["Preview"];
export type Row = Schemas["PreviewRow"];
export type RowChoice = Schemas["RowChoice"] & { fill?: Fill };
export type NameChoice = Schemas["BrandChoice"];
export type Result = Schemas["CommitResult"];
export type Strategy = Request["strategy"];
export type Mapping = NonNullable<Request["mapping"]>;

export const SESSION = "/api/v1/imports/sessions/{session_id}";
export const PREVIEW = "/api/v1/imports/sessions/{session_id}/preview";
export const COMMIT = "/api/v1/imports/sessions/{session_id}/commit";

export const kinds = ["brands", "manufacturers", "tags"] as const;
export type Kind = (typeof kinds)[number];
export const kindLabels = { brands: "field.brand", manufacturers: "field.maker", tags: "field.tags" } as const;
export const statuses = ["new", "update", "unchanged", "skipped", "error", "needs_resolution"] as const;
export const strategies = ["skip", "snapshot", "incremental"] as const;
export const required = ["car_brand", "model_manufacturer", "model_name"];
export const initialRequest: Request = { sheet: null, header_row: 1, mapping: null, strategy: "skip" };

export const fields = {
  car_brand: "field.brand",
  origin_country_code: "field.origin",
  model_manufacturer: "field.maker",
  model_name: "field.model_name",
  generation: "field.generation",
  vehicle_variant: "field.vehicle_variant",
  vehicle_year: "field.vehicle_year",
  market_country_code: "field.market",
  vehicle_category: "field.category",
  tuner: "field.tuner",
  product_series: "field.series",
  product_code: "field.product_code",
  scale_denominator: "field.scale",
  edition: "field.edition",
  release_year: "field.release_year",
  color: "field.color",
  livery: "field.livery",
  race_number: "field.race_number",
  is_customized: "field.customized",
  customization_notes: "field.customization_notes",
  owned_quantity: "field.owned",
  preorder_quantity: "field.preorder",
  is_wishlist: "field.wishlist",
  notes: "field.notes",
  tags: "field.tags",
} satisfies Record<string, MessageKey>;

export function fieldName(t: I18n["t"], field: string): string {
  const aliases: Record<string, MessageKey> = {
    ...fields,
    vehicle_year_end: "field.vehicle_year_end",
    car_brand_id: "field.brand",
    model_manufacturer_id: "field.maker",
    market_country_id: "field.market",
    tag_ids: "field.tags",
    sheet: "exchange.sheet",
    header_row: "exchange.header",
  };
  const key = Object.hasOwn(aliases, field) ? aliases[field] : undefined;
  return key ? t(key) : field;
}

export function codeText(t: I18n["t"], code: string): string {
  const key = [`exchange.code.${code}`, `reason.${code}`, `error.${code}`].find(isMessageKey);
  return key ? t(key) : code;
}

export function isEnded(error: ApiError): boolean {
  return ["IMPORT_SESSION_EXPIRED", "IMPORT_SESSION_NOT_FOUND", "IMPORT_SESSION_CONSUMED"].includes(error.code);
}

export function selectable(row: Row): boolean {
  return row.status === "new" || row.status === "update" || row.status === "unchanged";
}

export function sampleRows(session: Session, request: Request): string[][] {
  return session.sheets.find((sheet) => sheet.name === request.sheet)?.first_rows ?? [];
}

export function sampleHeaders(session: Session, request: Request): string[] {
  const headers = (sampleRows(session, request)[request.header_row - 1] ?? []).map((value) => value.trim());
  while (headers.length > 0 && headers.at(-1) === "") headers.pop();
  return headers;
}

export function carryMapping(mapping: Mapping | null | undefined, previous: string[], next: string[]): Mapping | null {
  if (!mapping) return null;
  const kept: Mapping = {};
  for (const [field, index] of Object.entries(mapping)) {
    const name = previous[index];
    if (!name) continue;
    if (name === next[index]) kept[field] = index;
    else if (previous.indexOf(name) === previous.lastIndexOf(name) && next.includes(name) && next.indexOf(name) === next.lastIndexOf(name)) {
      kept[field] = next.indexOf(name);
    }
  }
  const indexes = Object.values(kept);
  return indexes.length > 0 && new Set(indexes).size === indexes.length ? kept : null;
}

export function moveSource(session: Session, request: Request, change: Partial<Request>, previous: string[]): Request {
  const next = { ...request, ...change, rows: [] };
  return { ...next, mapping: carryMapping(request.mapping, previous, sampleHeaders(session, next)) };
}

export function valueText(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map(valueText).join(", ") || "—";
  return JSON.stringify(value);
}
