import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";
import type { ItemQuery } from "../../api/types.ts";
import { PAGE_SIZES, type PageSize } from "../../components/Pagination.tsx";

export const SORT_KEYS = ["created_at", "model_name", "brand", "manufacturer", "scale_denominator", "owned_quantity"] as const;
export type ListSort = (typeof SORT_KEYS)[number];
export type View = "table" | "garage";

/** What one list shows. It lives in the address, so reload, back and a language switch keep it. */
export interface ListState {
  q: string;
  brand: string;
  tuner: string;
  sort: ListSort;
  direction: "asc" | "desc";
  page: number;
  size: PageSize;
  view: View;
  /** The item in the preview. */
  item: string | null;
}

function one<T extends string>(value: string | null, choices: readonly T[], fallback: T): T {
  return choices.find((choice) => choice === value) ?? fallback;
}

const MAX_CATALOG_ID = 4_294_967_295;

/** An address can be typed by hand, so anything that the server would refuse becomes the default. */
export function parseList(search: URLSearchParams): ListState {
  const page = search.get("page") ?? "";
  const brand = search.get("brand") ?? "";
  const item = search.get("item");
  return {
    q: (search.get("q") ?? "").slice(0, 150),
    brand: /^[1-9]\d{0,9}$/.test(brand) && Number(brand) <= MAX_CATALOG_ID ? brand : "",
    tuner: (search.get("tuner") ?? "").trim().slice(0, 100),
    sort: one(search.get("sort"), SORT_KEYS, "created_at"),
    direction: one(search.get("direction"), ["asc", "desc"], "desc"),
    page: /^[1-9]\d{0,5}$/.test(page) ? Number(page) : 1,
    size: one(search.get("size"), PAGE_SIZES, "50"),
    view: one(search.get("view"), ["table", "garage"], "table"),
    item: item !== null && /^[1-9]\d{0,19}$/.test(item) ? item : null,
  };
}

const DEFAULTS = parseList(new URLSearchParams());

export function formatList(state: ListState): URLSearchParams {
  const search = new URLSearchParams();
  for (const key of Object.keys(DEFAULTS) as (keyof ListState)[]) {
    const value = state[key];
    if (value !== null && value !== DEFAULTS[key]) search.set(key, String(value));
  }
  return search;
}

const KEEPS_PAGE: readonly (keyof ListState)[] = ["page", "view", "item"];

/** Every change of what is listed goes back to page 1. */
export function changeList(state: ListState, change: Partial<ListState>): ListState {
  const listed = Object.keys(change).some((key) => !KEEPS_PAGE.includes(key as keyof ListState));
  return { ...state, ...(listed ? { page: 1 } : {}), ...change };
}

export function listQuery(state: ListState): ItemQuery {
  return {
    status: ["owned"],
    ...(state.q.trim() ? { q: state.q } : {}),
    ...(state.brand ? { car_brand_id: [Number(state.brand)] } : {}),
    ...(state.tuner ? { tuner: [state.tuner] } : {}),
    sort: state.sort,
    direction: state.direction,
    page: state.page,
    page_size: state.size,
  };
}

export function useListState() {
  const [search, setSearch] = useSearchParams();
  const state = useMemo(() => parseList(search), [search]);
  const change = useCallback(
    (next: Partial<ListState>, { replace = false } = {}) =>
      setSearch((now) => formatList(changeList(parseList(now), next)), { replace, preventScrollReset: true }),
    [setSearch],
  );
  return { state, change };
}
