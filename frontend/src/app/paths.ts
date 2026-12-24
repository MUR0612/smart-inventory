import type { MessageKey } from "../i18n/i18n.ts";

/** The seven workspaces, in the order of the approved navigation. */
export const WORKSPACES = [
  { path: "/", title: "page.overview", group: "main" },
  { path: "/collection", title: "page.collection", group: "main" },
  { path: "/preorders", title: "page.preorders", group: "main" },
  { path: "/wishlist", title: "page.wishlist", group: "main" },
  { path: "/catalog", title: "page.catalog", group: "manage" },
  { path: "/exchange", title: "page.exchange", group: "manage" },
  { path: "/settings", title: "page.settings", group: "manage" },
] as const satisfies readonly { path: string; title: MessageKey; group: "main" | "manage" }[];

export function detailPath(id: string): string {
  return `/models/${encodeURIComponent(id)}`;
}
