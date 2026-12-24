import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";
import type { ExportQuery, ItemQuery } from "../../api/types.ts";
import { PAGE_SIZES, type PageSize } from "../../components/Pagination.tsx";

export const SORT_KEYS = [
  "created_at",
  "updated_at",
  "model_name",
  "brand",
  "manufacturer",
  "vehicle_year",
  "release_year",
  "scale_denominator",
  "owned_quantity",
  "preorder_quantity",
] as const;
export type ListSort = (typeof SORT_KEYS)[number];
export type View = "table" | "garage";
export const CATEGORIES = ["road", "tuned", "race", "police", "emergency", "commercial", "concept", "other"] as const;
export type Category = (typeof CATEGORIES)[number];

/** The three lists of items. Each has its own address, so their conditions never mix (AC-UI-13). */
export const LISTS = {
  collection: { path: "/collection", status: "owned", views: ["table", "garage"] },
  preorders: { path: "/preorders", status: "preorder", views: ["table"] },
  wishlist: { path: "/wishlist", status: "wishlist", views: ["garage", "table"] },
} as const satisfies Record<string, { path: string; status: string; views: readonly View[] }>;
export type ListName = keyof typeof LISTS;

/** What one list shows. It lives in the address, so reload, back and a language switch keep it. "" is no condition. */
export interface ListState {
  q: string;
  brand: string;
  maker: string;
  /** A denominator, or "unknown". */
  scale: string;
  origin: string;
  market: string;
  category: Category | "";
  tag: string;
  /** Alternatives. The quick filter sets one; an address or the panel of all names can hold several. */
  tuner: readonly string[];
  /** Collection only: "all" also lists the records without a model at home. */
  status: "" | "all";
  sort: ListSort;
  direction: "asc" | "desc";
  page: number;
  size: PageSize;
  view: View;
  /** The item in the preview. */
  item: string | null;
}

export type Conditions = Pick<ListState, "q" | "brand" | "maker" | "scale" | "origin" | "market" | "category" | "tag" | "tuner" | "status">;
export const NO_CONDITIONS: Conditions = { q: "", brand: "", maker: "", scale: "", origin: "", market: "", category: "", tag: "", tuner: [], status: "" };

function one<T extends string>(value: string | null, choices: readonly T[], fallback: T): T {
  return choices.find((choice) => choice === value) ?? fallback;
}

const MAX_CATALOG_ID = 4_294_967_295;
const MAX_TUNERS = 100;
const MAX_SCALE = 65_535;

/** As the server counts them: a character outside the basic plane is one, not two. */
const characters = (text: string) => Array.from(text).length;

function whole(value: string | null, most: number): string {
  return value !== null && /^[1-9]\d{0,9}$/.test(value) && Number(value) <= most ? value : "";
}

/** An address can be typed by hand, so anything that the server would refuse becomes the default. */
export function parseList(search: URLSearchParams, list: ListName = "collection"): ListState {
  const page = search.get("page") ?? "";
  const item = search.get("item");
  const id = (name: string) => whole(search.get(name), MAX_CATALOG_ID);
  const tuners = search.getAll("tuner").map((name) => name.trim()).filter((name) => name !== "" && characters(name) <= 100);
  const { views } = LISTS[list];
  return {
    q: Array.from(search.get("q") ?? "").slice(0, 150).join(""),
    brand: id("brand"),
    maker: id("maker"),
    scale: search.get("scale") === "unknown" ? "unknown" : whole(search.get("scale"), MAX_SCALE),
    origin: id("origin"),
    market: id("market"),
    category: one(search.get("category"), ["", ...CATEGORIES], ""),
    tag: id("tag"),
    tuner: [...new Set(tuners)].slice(0, MAX_TUNERS),
    status: list === "collection" ? one(search.get("status"), ["", "all"], "") : "",
    sort: one(search.get("sort"), SORT_KEYS, "created_at"),
    direction: one(search.get("direction"), ["asc", "desc"], "desc"),
    page: /^[1-9]\d{0,5}$/.test(page) ? Number(page) : 1,
    size: one(search.get("size"), PAGE_SIZES, "50"),
    view: one<View>(search.get("view"), views, views[0]),
    item: item !== null && /^[1-9]\d{0,19}$/.test(item) ? item : null,
  };
}

export function formatList(state: ListState, list: ListName = "collection"): URLSearchParams {
  const defaults = parseList(new URLSearchParams(), list);
  const search = new URLSearchParams();
  for (const key of Object.keys(defaults) as (keyof ListState)[]) {
    if (key === "tuner") state.tuner.forEach((name) => search.append("tuner", name));
    else if (state[key] !== null && state[key] !== defaults[key]) search.set(key, String(state[key]));
  }
  return search;
}

const KEEPS_PAGE: readonly (keyof ListState)[] = ["page", "view", "item"];

/** Every change of what is listed goes back to page 1. */
export function changeList(state: ListState, change: Partial<ListState>): ListState {
  const listed = Object.keys(change).some((key) => !KEEPS_PAGE.includes(key as keyof ListState));
  return { ...state, ...(listed ? { page: 1 } : {}), ...change };
}

export function hasConditions(state: ListState): boolean {
  return (Object.keys(NO_CONDITIONS) as (keyof Conditions)[]).some((key) => state[key].length > 0);
}

/** Conditions and order without a page: what the export of a list takes (scope=filtered). */
export function conditionsQuery(state: ListState, list: ListName = "collection"): Omit<ExportQuery, "format" | "scope"> {
  return {
    status: [state.status === "" ? LISTS[list].status : state.status],
    ...(state.q.trim() ? { q: state.q } : {}),
    ...(state.brand ? { car_brand_id: [Number(state.brand)] } : {}),
    ...(state.maker ? { model_manufacturer_id: [Number(state.maker)] } : {}),
    ...(state.scale === "unknown" ? { scale_unknown: true } : state.scale ? { scale_denominator: [Number(state.scale)] } : {}),
    ...(state.origin ? { country_id: [Number(state.origin)] } : {}),
    ...(state.market ? { market_country_id: [Number(state.market)] } : {}),
    ...(state.category ? { vehicle_category: [state.category] } : {}),
    ...(state.tag ? { tag_id: [Number(state.tag)] } : {}),
    ...(state.tuner.length > 0 ? { tuner: [...state.tuner] } : {}),
    sort: state.sort,
    direction: state.direction,
  };
}

export function listQuery(state: ListState, list: ListName = "collection"): ItemQuery {
  return { ...conditionsQuery(state, list), page: state.page, page_size: state.size };
}

export function useListState(list: ListName) {
  const [search, setSearch] = useSearchParams();
  const state = useMemo(() => parseList(search, list), [search, list]);
  const change = useCallback(
    (next: Partial<ListState>, { replace = false } = {}) =>
      setSearch((now) => formatList(changeList(parseList(now, list), next), list), { replace, preventScrollReset: true }),
    [setSearch, list],
  );
  return { list, state, change };
}
export type ListControl = ReturnType<typeof useListState>;
