import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { STORAGE_KEY } from "../preferences/storage.ts";
import { item, json, page, refusal, serve, showApp } from "../test/helpers.tsx";

const lists = {
  "/api/v1/car-brands": () => json({ items: [], total: 0 }),
  "/api/v1/tuners": () => json({ items: [{ name: "HKS", model_count: 1 }], total: 1 }),
};
const COUNTS = { item_count: 0, owned_quantity_total: 0, preorder_quantity_total: 0, owned_item_count: 0, preorder_item_count: 0, wishlist_item_count: 0 };
const NOTHING = { car_brands: [], manufacturers: [], scales: [], origin_countries: [] };

describe("Overview", () => {
  it("tells an empty database, nothing owned and a failure apart", async () => {
    let answer = json({ ...COUNTS, owned_distribution: NOTHING });
    serve({ "/api/v1/overview": () => answer });
    showApp("/");
    expect(await screen.findByText("尚無收藏")).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "查看我的收藏" }));
    answer = json({ ...COUNTS, item_count: 4, preorder_quantity_total: 2, owned_distribution: NOTHING });
    await userEvent.click(screen.getByRole("link", { name: "DCMS，回收藏總覽" }));
    expect(await screen.findByText("目前沒有持有中的模型")).toBeVisible();
  });
  it("shows no number when reading fails, and reads again only when asked", async () => {
    const asked = serve({ "/api/v1/overview": () => refusal(503, "DATABASE_UNAVAILABLE", { outcome: "not_committed" }) });
    showApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("資料庫目前無法使用");
    expect(screen.queryByText("收藏總數")).toBeNull();
    expect(screen.queryByText("English text of the server")).toBeNull();
    expect(asked).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "重新讀取" }));
    await waitFor(() => expect(asked).toHaveLength(2));
  });
  it("names the groups without a value", async () => {
    serve({
      "/api/v1/models": () => json(page([item("1")])),
      "/api/v1/overview": () =>
        json({
          ...COUNTS,
          item_count: 1,
          owned_item_count: 1,
          owned_quantity_total: 9,
          owned_distribution: { ...NOTHING, scales: [{ scale_denominator: 64, owned_quantity: 2 }, { scale_denominator: null, owned_quantity: 7 }] },
        }),
    });
    showApp("/");
    await userEvent.click(await screen.findByRole("tab", { name: "比例" }));
    const rows = within(screen.getByRole("tabpanel")).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual(["1:642 台", "未知7 台"]);
    const widths = rows.map((row) => Number.parseFloat(row.querySelector(".bar > rect")?.getAttribute("width") ?? ""));
    expect(widths.map(Math.round)).toEqual([22, 78]); // shares of 9
  });
});

describe("Collection", () => {
  it("keeps working when the filter choices cannot be read, and keeps a choice that is gone", async () => {
    serve({ "/api/v1/models": () => json(page([item("1")])) });
    showApp("/collection?tuner=Gone+Works");
    expect(await screen.findByRole("link", { name: /RX-7/ })).toBeVisible();
    expect(await screen.findByText(/部分篩選選項讀取失敗/)).toBeVisible();
    expect(screen.getByRole("combobox", { name: "改裝品牌" })).toHaveValue("Gone Works");
    await userEvent.click(screen.getByRole("button", { name: "清除篩選" }));
    expect(screen.getByRole("combobox", { name: "改裝品牌" })).toHaveValue("");
  });
  it("tells no match from nothing owned", async () => {
    serve({ ...lists, "/api/v1/models": () => json(page([])) });
    const router = showApp("/collection?q=zzz");
    expect(await screen.findByText("沒有符合條件的模型")).toBeVisible();
    await router.navigate("/collection");
    expect(await screen.findByText("目前沒有持有中的模型")).toBeVisible();
  });
  it("searches once when the typing stops, from page 1", async () => {
    const asked = serve({ ...lists, "/api/v1/models": () => json(page([item("1")], 200)) });
    const router = showApp("/collection?page=3");
    await screen.findByText("第 3 / 4 頁");
    await userEvent.type(screen.getByRole("searchbox"), "GT-R");
    await waitFor(() => expect(router.state.location.search).toBe("?q=GT-R"));
    const searches = () => asked.filter((entry) => entry.includes("q="));
    await waitFor(() => expect(searches()).toHaveLength(1));
    expect(searches()[0]).toContain("page=1&");
  });
  it("does not bring back filters that were cleared before the search", async () => {
    serve({ ...lists, "/api/v1/models": () => json(page([item("1")])) });
    const router = showApp("/collection?brand=1&tuner=HKS&view=garage");
    await screen.findAllByText(/最終生產紀念仕様/);
    await userEvent.click(screen.getByRole("button", { name: "清除篩選" }));
    await userEvent.type(screen.getByRole("searchbox"), "RX");
    await waitFor(() => expect(router.state.location.search).toBe("?q=RX&view=garage"));
  });
  it("clears a search that was typed but not yet sent", async () => {
    serve({ ...lists, "/api/v1/models": () => json(page([item("1")])) });
    const router = showApp("/collection?brand=1");
    await screen.findByRole("link", { name: /RX-7/ });
    await userEvent.type(screen.getByRole("searchbox"), "zz");
    await userEvent.click(screen.getByRole("button", { name: "清除篩選" }));
    await new Promise((done) => setTimeout(done, 500));
    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(router.state.location.search).toBe("");
  });
  it("does not call the collection empty while the list without filters loads", async () => {
    serve({ ...lists, "/api/v1/models": (url) => (url.searchParams.has("q") ? json(page([])) : new Promise<Response>(() => undefined)) });
    showApp("/collection?q=zzz");
    await screen.findByText("沒有符合條件的模型");
    await userEvent.click(screen.getAllByRole("button", { name: "清除篩選" })[0] as HTMLElement);
    expect(await screen.findByText("載入中…")).toBeVisible();
    expect(screen.queryByText("目前沒有持有中的模型")).toBeNull();
    expect(screen.queryByText(/符合 0 項/)).toBeNull();
  });
  it("leaves a page that is gone for the last one", async () => {
    serve({ ...lists, "/api/v1/models": (url) => json(page(url.searchParams.get("page") === "9" ? [] : [item("1")], 60)) });
    const router = showApp("/collection?page=9");
    await waitFor(() => expect(router.state.location.search).toBe("?page=2"));
    expect(await screen.findByRole("link", { name: /RX-7/ })).toBeVisible();
  });
});

describe("data of the owner", () => {
  // Taken over from the tests of the old page (SEC-03): whatever is stored is shown as text, in every view.
  const evil = '<img src=x onerror="window.__xss=1"><script>window.__xss=1</script>';
  const nasty = item("1", {
    model_name: `${evil} name`,
    edition: evil,
    livery: evil,
    tuner: evil,
    color: evil,
    car_brand: { id: 1, name: evil, origin_country: null },
    model_manufacturer: { id: 1, name: evil },
    collection: { owned_quantity: 1, preorder_quantity: 0, is_wishlist: false, notes: evil },
    tags: [{ id: 1, name: evil }],
  });
  it.each(["/collection", "/collection?view=garage", "/collection?item=1", "/models/1", "/catalog?area=tags"])("is only ever text on %s", async (address) => {
    serve({
      "/api/v1/models": () => json(page([nasty])),
      "/api/v1/models/1": () => json(nasty),
      "/api/v1/car-brands": () => json({ items: [], total: 0 }),
      "/api/v1/tuners": () => json({ items: [{ name: evil, model_count: 1 }], total: 1 }),
      "/api/v1/tags": () => json({ items: [{ id: 1, name: evil, model_count: 1, updated_at: "2026-12-22T06:00:00.123456Z" }], total: 1 }),
    });
    showApp(address);
    expect((await screen.findAllByText((text) => text.includes("<img src=x"))).length).toBeGreaterThan(0);
    expect(document.querySelectorAll("img, script")).toHaveLength(0);
    expect(window).not.toHaveProperty("__xss");
  });
});

describe("Settings and language", () => {
  it("changes the language in place, keeps the address and stores no data of the collection", async () => {
    serve({ ...lists, "/api/v1/models": () => json(page([item("1", { tuner: "HKS" })])) });
    const router = showApp("/collection?tuner=HKS&view=garage");
    await screen.findAllByText(/最終生產紀念仕様/);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: /Language/ }), "ja");
    expect(screen.getByRole("heading", { level: 1, name: "コレクション" })).toBeVisible();
    expect(document.documentElement.lang).toBe("ja");
    expect(router.state.location.search).toBe("?tuner=HKS&view=garage");
    expect(screen.getAllByText("RX-7 Spirit R Type A 最終生產紀念仕様").length).toBeGreaterThan(0);
    expect(Object.keys(localStorage)).toEqual([STORAGE_KEY]);
    expect(localStorage.getItem(STORAGE_KEY)).toBe('{"theme":"night","density":"standard","locale":"ja"}');
  });
  it("reports a database that is not ready", async () => {
    serve({
      "/api/v1/system/version": () => json({ app: "0.1.0", api: "v1" }),
      "/api/v1/system/health": () => refusal(503, "DATABASE_UNAVAILABLE", { checks: { database: "unavailable", schema_version: "unknown" } }),
    });
    showApp("/settings");
    expect(await screen.findAllByText("未就緒")).toHaveLength(2);
    expect(screen.getByText("0.1.0")).toBeVisible();
  });
});

describe("routes", () => {
  it.each(["/nope", "/collection/7"])("%s is a page that says it does not exist", (address) => {
    showApp(address);
    expect(screen.getByRole("heading", { level: 1, name: "找不到頁面" })).toBeVisible();
  });
});
