import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Brand, Item } from "../../api/types.ts";
import { item, json, refusal, serve, showApp } from "../../test/helpers.tsx";
import type { Row } from "./importState.ts";
import { reconcile } from "./reconcile.ts";
import { setUnresolved, type Unresolved } from "./unresolved.ts";

const [EARLIER, SINCE, LATER] = ["2026-12-20T06:00:00.000000Z", "2026-12-24T06:00:00.000000Z", "2026-12-24T06:10:00.000000Z"];
const IDENTITY = ["model_name", "generation", "vehicle_variant", "vehicle_year", "tuner", "product_series", "product_code", "scale_denominator", "edition", "color", "livery", "race_number", "is_customized"] as const;
/** An item with nothing but what the rows of these tests give. */
const BLANK = Object.fromEntries([...IDENTITY, "vehicle_year_end", "vehicle_category", "release_year", "customization_notes", "market_country"].map((field) => [field, null]));

/** The collection behind the pages: it can change between any two requests. */
let stored: Map<string, Item>;
let asked: string[];
let brands: Brand[];
const brandNow = (id: number, name: string, created_at: string): Brand => ({ id, name, origin_country_id: null, model_count: 1, created_at, updated_at: created_at });
/** Called before each answer with the number of the request. */
let meanwhile: (request: number, path: string) => Response | undefined;

const put = (id: string, change: Partial<Item>) => stored.set(id, item(id, { ...BLANK, model_name: `Synthetic ${id}`, scale_denominator: 43, is_customized: false, tags: [], car_brand: { id: 1, name: "Mazda", origin_country: null }, model_manufacturer: { id: 1, name: "Kyosho" }, collection: holds(1), created_at: EARLIER, updated_at: EARLIER, ...change }));
const holds = (owned: number, preorder = 0) => ({ owned_quantity: owned, preorder_quantity: preorder, is_wishlist: false, notes: null });

function changed(id: number, from: number, to: number): Row {
  return { row: id + 1, status: "update", model_id: String(id), revision: "1", values: { model_name: `Synthetic ${id}`, owned_quantity: to - from }, changes: { owned_quantity: { from, to } }, matches: [], reasons: [], warnings: [] };
}
function added(row: number, values: Record<string, unknown>): Row {
  return { row, status: "new", model_id: null, revision: null, values: { car_brand: "Mazda", model_manufacturer: "Kyosho", scale_denominator: 43, ...values }, changes: {}, matches: [], reasons: [], warnings: [] };
}
const named = (name: string) => [{ name, status: "existing" as const, id: 1, stored_name: name, matched: "chosen" as const, origin_country_code: null }];
const lost = (rows: Row[], change: Partial<Unresolved> = {}): Unresolved => ({
  file: "a.csv", strategy: "incremental", since: Date.parse(SINCE), rows,
  classifications: { brands: named("Mazda"), manufacturers: named("Kyosho"), tags: [] }, ...change,
});

beforeEach(() => {
  stored = new Map();
  brands = [brandNow(1, "Mazda", EARLIER)];
  meanwhile = () => undefined;
  const answer = (path: string, body: () => unknown) => meanwhile(asked.length, path) ?? json(body());
  const routes: Parameters<typeof serve>[0] = {
    "/api/v1/car-brands": () => json({ items: brands, total: brands.length }),
    "/api/v1/tags": () => json({ items: [{ id: 5, name: "JDM", model_count: 1, created_at: EARLIER, updated_at: EARLIER }], total: 1 }),
    "/api/v1/manufacturers": () => json({ items: [{ id: 1, name: "Kyosho", model_count: 1, created_at: EARLIER, updated_at: EARLIER }], total: 1 }),
    "/api/v1/models/duplicate-check": (_, init) =>
      answer("check", () => {
        const wanted = JSON.parse(init.body as string) as Record<string, unknown>;
        const found = [...stored.values()].find((one) => one.car_brand.id === wanted.car_brand_id && one.model_manufacturer.id === wanted.model_manufacturer_id && IDENTITY.every((field) => one[field] === wanted[field]));
        return { result: found ? "exact" : "new", match_ids: found ? [found.id] : [], matches: found ? [{ id: found.id, revision: found.revision, model_name: found.model_name, reasons: [], differing_fields: [] }] : [] };
      }),
  };
  for (let id = 1; id <= 140; id += 1) {
    routes[`/api/v1/models/${id}`] = () => {
      const early = meanwhile(asked.length, `item ${id}`);
      const found = stored.get(String(id));
      return early ?? (found ? json(found) : refusal(404, "MODEL_NOT_FOUND"));
    };
  }
  asked = serve(routes);
});
afterEach(() => {
  vi.unstubAllGlobals();
  setUnresolved(null);
});

const run = (unresolved: Unresolved) => reconcile(unresolved, new AbortController().signal);
const conclusion = async (unresolved: Unresolved) => (await run(unresolved)).conclusion;

describe("what the present data says about a lost import", () => {
  it("finds the new item 101 although an earlier item is deleted during the check (B04-13)", async () => {
    for (let id = 1; id <= 100; id += 1) put(String(id), { model_name: `Synthetic ${id}` });
    put("101", { model_name: "New", collection: holds(2), created_at: LATER, updated_at: LATER });
    meanwhile = (request) => {
      if (request > 1) stored.delete("1"); // after the first answer
      return undefined;
    };
    expect(await run(lost([added(2, { model_name: "New", owned_quantity: 2 })]))).toMatchObject({ conclusion: "stored", rows: [{ item: { id: "101" }, finding: "stored" }] });
    // No page of a list decides anything, so none can be shifted.
    expect(asked.filter((one) => /GET \/api\/v1\/models(\?|$)/.test(one))).toEqual([]);
  });

  it("reads each of 130 changed rows by its ID, also while items come and go with the same total", async () => {
    for (let id = 1; id <= 130; id += 1) put(String(id), { revision: "2", collection: holds(5) });
    put("140", {});
    meanwhile = (request) => {
      if (request === 60) {
        stored.delete("140");
        put("139", { updated_at: LATER });
      }
      return undefined;
    };
    const rows = Array.from({ length: 130 }, (_, index) => changed(index + 1, 2, 5));
    expect((await run(lost(rows))).rows.map(({ finding }) => finding)).toEqual(rows.map(() => "stored"));
    for (let id = 1; id <= 130; id += 1) expect(asked).toContain(`GET /api/v1/models/${id}`);
    stored.set("77", item("77", { revision: "3", collection: holds(9) })); // one row was changed again
    expect(await conclusion(lost(rows))).toBe("unclear");
  });

  it("tells items with the same name apart by their complete identity", async () => {
    put("1", { model_name: "Twin", color: "red", collection: holds(1), created_at: LATER, updated_at: LATER });
    const [red, blue] = [added(2, { model_name: "Twin", color: "red", owned_quantity: 1 }), added(3, { model_name: "Twin", color: "blue", owned_quantity: 1 })];
    expect((await run(lost([red, blue]))).rows.map(({ finding }) => finding)).toEqual(["stored", "before"]);
    expect(await conclusion(lost([red, blue]))).toBe("unclear"); // one import stores all rows or none
    expect(await conclusion(lost([red]))).toBe("stored");
  });

  it.each([
    ["numbers", { vehicle_year: 1984, vehicle_year_end: 1989 }],
    ["the text of the cell", { vehicle_year: "1984-1989" }],
  ])("finds a new item whose production period is given as %s", async (_, period) => {
    put("1", { model_name: "New", vehicle_year: 1984, vehicle_year_end: 1989, collection: holds(2), created_at: LATER, updated_at: LATER });
    expect(await conclusion(lost([added(2, { model_name: "New", owned_quantity: 2, ...period })]))).toBe("stored");
    // The end is no part of the identity: another end is the same item, but not what the import would have written.
    put("1", { model_name: "New", vehicle_year: 1984, vehicle_year_end: 0, collection: holds(2), created_at: LATER, updated_at: LATER });
    expect(await conclusion(lost([added(2, { model_name: "New", owned_quantity: 2, ...period })]))).toBe("unclear");
  });

  it.each([
    ["the quantity differs", { collection: holds(3) }],
    ["the release year differs", { release_year: 2020 }],
    ["it has a tag that the import does not give", { tags: [{ id: 5, name: "JDM" }] }],
    ["it was changed after it was added", { revision: "2" }],
    ["it is older than the import", { created_at: EARLIER }],
  ])("does not take an item with the same identity for the import when %s", async (_, change) => {
    put("1", { model_name: "New", collection: holds(2), created_at: LATER, updated_at: LATER, ...change });
    expect(await conclusion(lost([added(2, { model_name: "New", owned_quantity: 2 })]))).toBe("unclear");
  });

  it.each([
    ["changed twice", { revision: "3", collection: holds(5) }],
    ["changed once, but to something else", { revision: "2", collection: holds(4) }],
  ])("cannot say that an item is from the import when it was %s", async (_, change) => {
    put("1", change);
    expect(await conclusion(lost([changed(1, 2, 5)]))).toBe("unclear");
  });

  it("cannot conclude anything from a deleted item", async () => {
    expect(await conclusion(lost([changed(1, 2, 5)]))).toBe("unclear");
  });

  it("never takes missing or unchanged data for an import that was not stored", async () => {
    put("1", {});
    expect(await conclusion(lost([added(2, { model_name: "New", owned_quantity: 2 })]))).toBe("before");
    expect(await conclusion(lost([changed(1, 2, 5)]))).toBe("before"); // the block stays, see below
  });

  it("binds existing names by their ID, also when the entry has another name now", async () => {
    brands = [brandNow(1, "Mazda Motor", EARLIER), brandNow(2, "Mazda", LATER)];
    put("1", { model_name: "New", collection: holds(2), created_at: LATER, tags: [{ id: 5, name: "JDM" }] });
    const row = added(2, { model_name: "New", owned_quantity: 2, tags: ["jdm"] });
    const tagged = lost([row]);
    tagged.classifications.tags = named("JDM").map((one) => ({ ...one, id: 5 }));
    expect(await conclusion(tagged)).toBe("stored");
    put("1", { model_name: "New", collection: holds(2), created_at: LATER, car_brand: { id: 2, name: "Mazda", origin_country: null } });
    expect(await conclusion(tagged)).toBe("before"); // the same name, but another brand
  });

  it("takes a new name only for an entry that the import can have added", async () => {
    const wanted = { status: "new" as const, id: null, stored_name: null, matched: null, origin_country_code: null };
    const run = (name: string) => conclusion(lost([added(2, { car_brand: name, model_name: "New", owned_quantity: 2 })], {
      classifications: { brands: [{ name: "Straße", ...wanted }], manufacturers: named("Kyosho"), tags: [] },
    }));
    const own = { model_name: "New", collection: holds(2), created_at: LATER };
    expect(await run("Straße")).toBe("unclear"); // no such entry
    brands = [brandNow(7, "Straße", LATER)];
    put("1", { ...own, car_brand: { id: 7, name: "Straße", origin_country: null } });
    expect(await run("STRASSE")).toBe("stored"); // one name for the server
    expect(await run("Other")).toBe("unclear");
    brands = [brandNow(7, "Straße", EARLIER)];
    expect(await run("Straße")).toBe("unclear");
    brands = [brandNow(7, "Straße\ufeff", LATER)];
    expect(await run("Straße")).toBe("unclear");
  });

  it.each(["check", "item 1"])("fails instead of guessing when the request for %s fails", async (path) => {
    put("1", { model_name: "New", collection: holds(2), created_at: LATER, updated_at: LATER });
    meanwhile = (_, asking) => (asking === path ? refusal(503, "DATABASE_UNAVAILABLE", { outcome: "not_committed" }) : undefined);
    await expect(run(lost([added(2, { model_name: "New", owned_quantity: 2 })]))).rejects.toMatchObject({ code: "DATABASE_UNAVAILABLE" });
  });
});

describe("the block on importing", () => {
  const done = () => screen.getByRole("button", { name: "完成核對" });
  const agree = () => screen.queryByRole("checkbox", { name: "我已核對目前的收藏資料" });
  const open = async (rows: Row[]) => {
    act(() => setUnresolved(lost(rows)));
    showApp("/exchange");
    await screen.findByRole("heading", { name: "核對結果未知的匯入", level: 2 });
  };

  it("opens after a clear finding, the confirmation and a last reading, and sends no import", async () => {
    put("1", { revision: "2", collection: holds(5) });
    await open([changed(1, 2, 5)]);
    expect(await screen.findByText("目前資料與這次匯入的結果相符")).toBeVisible();
    expect(screen.getByText(/請勿再次匯入這個檔案/)).toBeVisible();
    expect(done()).toBeDisabled();
    fireEvent.click(agree() as HTMLElement);
    fireEvent.click(done());
    await screen.findByRole("heading", { name: "選擇檔案", level: 2 });
    expect(asked.filter((one) => one === "GET /api/v1/models/1")).toHaveLength(2);
    expect(asked.filter((one) => one.includes("/imports/"))).toEqual([]);
  });

  it("stays closed while nothing of the import is seen, and finds it when it arrives late", async () => {
    put("1", { collection: holds(2) });
    await open([changed(1, 2, 5)]);
    expect(await screen.findByText(/無法證明它沒有成立/)).toBeVisible();
    expect(agree()).toBeNull();
    expect(done()).toBeDisabled();
    put("1", { revision: "2", collection: holds(5) });
    fireEvent.click(screen.getByRole("button", { name: "讀取目前資料" }));
    expect(await screen.findByText("目前資料與這次匯入的結果相符")).toBeVisible();
  });

  it("stays closed when the confirmed item was replaced, or when the last reading fails", async () => {
    const own = { model_name: "New", collection: holds(2), created_at: LATER };
    put("1", own);
    await open([added(2, { model_name: "New", owned_quantity: 2 })]);
    await screen.findByText("目前資料與這次匯入的結果相符");
    fireEvent.click(agree() as HTMLElement);
    stored.delete("1");
    put("2", own); // the same values, but another item than the user has checked
    fireEvent.click(done());
    expect(await screen.findByText("資料在核對期間有變更，已重新讀取。")).toBeVisible();
    await waitFor(() => expect(agree()).toBeEnabled());
    expect(agree()).not.toBeChecked();
    fireEvent.click(agree() as HTMLElement);
    meanwhile = () => refusal(503, "DATABASE_UNAVAILABLE", { outcome: "not_committed" });
    fireEvent.click(done());
    expect(await screen.findByRole("button", { name: "重新讀取" })).toBeVisible();
    expect(done()).toBeDisabled();
    expect(screen.queryByLabelText("選擇檔案")).toBeNull();
  });

  it("is also in force in another tab, until the question is settled there", async () => {
    const other = new BroadcastChannel("dcms-unresolved-import");
    const heard: unknown[] = [];
    other.onmessage = ({ data }: MessageEvent<unknown>) => heard.push(data);
    showApp("/exchange");
    await screen.findByLabelText("選擇檔案");
    other.postMessage({ tab: "other", open: true });
    expect(await screen.findByText(/另一個分頁有結果未知的匯入/)).toBeVisible();
    expect(screen.queryByLabelText("選擇檔案")).toBeNull();
    other.postMessage({ tab: "other", open: false });
    expect(await screen.findByLabelText("選擇檔案")).toBeInTheDocument();
    act(() => setUnresolved(lost([changed(1, 2, 5)])));
    await waitFor(() => expect(heard).toHaveLength(1));
    other.postMessage({ tab: "third" }); // a new tab asks
    await waitFor(() => expect(heard).toHaveLength(2));
    // Only that a question is open, nothing about the collection.
    expect(heard).toEqual([1, 2].map(() => ({ tab: expect.any(String) as string, open: true })));
    other.close();
  });

  it("stays closed while the finding is unclear or a reading fails", async () => {
    put("1", { revision: "4", collection: holds(9) });
    await open([changed(1, 2, 5)]);
    expect(await screen.findByText("無法確認這次匯入的結果")).toBeVisible();
    expect(agree()).toBeNull();
    expect(done()).toBeDisabled();
    meanwhile = () => refusal(503, "DATABASE_UNAVAILABLE", { outcome: "not_committed" });
    fireEvent.click(screen.getByRole("button", { name: "讀取目前資料" }));
    expect(await screen.findByRole("button", { name: "重新讀取" })).toBeVisible();
    await waitFor(() => expect(done()).toBeDisabled());
    expect(agree()).toBeNull();
    expect(screen.queryByLabelText("選擇檔案")).toBeNull();
  });
});
