import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";
import type { Item } from "../api/types.ts";
import { routes } from "../app/routes.tsx";
import { ToastProvider } from "../components/Toasts.tsx";
import { PreferencesProvider } from "../preferences/PreferencesProvider.tsx";

export function show(ui: ReactNode) {
  return render(
    <PreferencesProvider>
      <ToastProvider>{ui}</ToastProvider>
    </PreferencesProvider>,
  );
}

export function showApp(address: string) {
  const router = createMemoryRouter(routes, { initialEntries: [address] });
  show(<RouterProvider router={router} />);
  return router;
}

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

export function refusal(status: number, code: string, details: object = {}): Response {
  return json({ error: { code, message: "English text of the server", details } }, status);
}

type Answer = (url: URL, init: RequestInit) => Response | Promise<Response>;

/** Answers by path. Gives back the addresses that were asked, in order. */
export function serve(answers: Record<string, Answer>): string[] {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (address: string, init: RequestInit) => {
    asked.push(`${init.method ?? "GET"} ${address}`);
    const url = new URL(address, "http://127.0.0.1:8080");
    const answer = answers[url.pathname];
    return answer ? Promise.resolve(answer(url, init)) : Promise.reject(new TypeError(`no answer for ${url.pathname}`));
  });
  return asked;
}

export function item(id: string, change: Partial<Item> = {}): Item {
  return {
    id,
    revision: "1",
    car_brand: { id: 1, name: "Mazda", origin_country: { id: 110, code: "JP", name: "Japan" } },
    model_manufacturer: { id: 1, name: "Kyosho" },
    model_name: "RX-7 Spirit R Type A 最終生產紀念仕様",
    generation: "FD3S",
    vehicle_variant: null,
    vehicle_year: null,
    vehicle_year_end: null,
    market_country: null,
    vehicle_category: "road",
    product_series: null,
    product_code: null,
    scale_denominator: 43,
    edition: null,
    release_year: null,
    color: "黃",
    livery: null,
    race_number: null,
    is_customized: false,
    tuner: null,
    customization_notes: null,
    collection: { owned_quantity: 2, preorder_quantity: 0, is_wishlist: false, notes: null },
    tags: [],
    cover: null,
    created_at: "2026-12-22T06:00:00.123456Z",
    updated_at: "2026-12-22T06:00:00.123456Z",
    ...change,
  };
}

export function page(items: Item[], total = items.length, size = 50) {
  return {
    items,
    pagination: { page: 1, page_size: size, total_items: total, total_pages: Math.ceil(total / size) },
  };
}
