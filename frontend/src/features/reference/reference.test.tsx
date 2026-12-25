import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { matchKey, slugOf } from "../../api/reference.ts";
import { CoverImage } from "../../components/CoverImage.tsx";
import { item, json, refusal, serve, show, showApp } from "../../test/helpers.tsx";
import { fillEmpty } from "./fill.ts";

const stamp = "2026-12-22T06:00:00.123456Z";
const brand = (id: number, name: string) => ({ id, name, model_count: 0, origin_country_id: null, created_at: stamp, updated_at: stamp });
const maker = { id: 2, name: "Kyosho", model_count: 0, created_at: stamp, updated_at: stamp };
const entry = (name: string, aliases: string[] = [], country_code: string | null = null) => ({ name, aliases, country_code, slug: slugOf(name) });
const CATALOG = {
  car_brands: [entry("Nissan", ["日産"], "JP"), entry("Mazda", ["マツダ"], "JP"), entry("Ferrari", [], "IT")],
  manufacturers: [entry("Kyosho", ["京商"]), entry("MINI GT")],
  tuners: [entry("HKS")],
};
const lists = {
  "/api/v1/reference/catalog": () => json(CATALOG),
  "/api/v1/reference/photos": () => json({ items: [] }),
  "/api/v1/car-brands": () => json({ items: [brand(1, "Mazda"), brand(3, "Nissan")], total: 2 }),
  "/api/v1/manufacturers": () => json({ items: [maker], total: 1 }),
  "/api/v1/tags": () => json({ items: [], total: 0 }),
  "/api/v1/tuners": () => json({ items: [], total: 0 }),
  "/api/v1/countries": () => json({ items: [{ id: 110, code: "JP", name: "Japan" }], total: 1 }),
};

describe("filling from a candidate", () => {
  const empty = { generation: "", vehicle_variant: "", vehicle_year: "" };
  it("fills empty fields only, with the production period as the vehicle year", () => {
    const candidate = { generation: "R34", variant: "V-Spec", production_start: 1999, production_end: 2002 };
    expect(fillEmpty(empty, candidate)).toEqual({ generation: "R34", vehicle_variant: "V-Spec", vehicle_year: "1999-2002" });
    expect(fillEmpty({ generation: "r34", vehicle_variant: " ", vehicle_year: "" }, candidate)).toEqual({ vehicle_variant: "V-Spec", vehicle_year: "1999-2002" });
    expect(fillEmpty({ generation: "Z34", vehicle_variant: "", vehicle_year: "" }, { generation: "RZ34", variant: null, production_start: 2022 })).toEqual({});
    // Another generation than the typed one: none of its values.
    expect(fillEmpty({ generation: "R32", vehicle_variant: "", vehicle_year: "" }, candidate)).toEqual({});
    expect(fillEmpty({ generation: "BNR34", vehicle_variant: "N1", vehicle_year: "2000" }, candidate)).toEqual({});
    expect(fillEmpty(empty, { generation: "x".repeat(51), variant: null })).toEqual({});
  });
  it.each([
    [2025, null, "2025-"],
    [1984, 1984, "1984"],
    [null, 1989, undefined],
  ])("writes a production from %j to %j as %j", (production_start, production_end, year) => {
    expect(fillEmpty(empty, { generation: null, variant: null, production_start, production_end }).vehicle_year).toBe(year);
  });
});

it("keeps car brand, maker and scale for the next item and focuses the model name", async () => {
  serve({ ...lists, "/api/v1/models": () => json(item("7"), 201) });
  showApp("/collection/new");
  const user = userEvent.setup();
  await screen.findByRole("option", { name: "Mazda" });
  // The alias of the catalog finds the brand.
  await user.type(screen.getByRole("searchbox", { name: "搜尋真車品牌" }), "マツダ");
  const select = () => screen.getByRole("combobox", { name: /^真車品牌/ });
  await screen.findByRole("option", { name: "Mazda" });
  // Typing narrows the list and chooses nothing; Enter chooses.
  expect(select()).toHaveValue("");
  await user.keyboard("{Enter}");
  expect(select()).toHaveValue("1");
  fireEvent.change(screen.getByRole("combobox", { name: /^模型製造商/ }), { target: { value: "2" } });
  fireEvent.change(document.getElementById("item-scale_denominator") as HTMLElement, { target: { value: "64" } });
  fireEvent.change(document.getElementById("item-model_name") as HTMLElement, { target: { value: "RX-7" } });
  await user.click(screen.getByRole("button", { name: "儲存並繼續新增" }));
  await waitFor(() => expect(document.getElementById("item-model_name")).toHaveValue(""));
  await waitFor(() => expect(document.getElementById("item-model_name")).toHaveFocus());
  expect(select()).toHaveValue("1");
  expect(screen.getByRole("combobox", { name: /^模型製造商/ })).toHaveValue("2");
  expect(document.getElementById("item-scale_denominator")).toHaveValue("64");
  expect(screen.getByRole("searchbox", { name: "搜尋真車品牌" })).toHaveValue("");
});

it("looks up car data, keeps typed text, and confirms a reference photo", async () => {
  const sent: unknown[] = [];
  serve({
    ...lists,
    "/api/v1/reference/vehicles/search": (_, init) => {
      sent.push(JSON.parse(init.body as string));
      return json({
        online: "off",
        candidates: [{ brand: "Mazda", model_name: "RX-7", generation: "FD3S", variant: "Spirit R", production_start: 1991, production_end: 2002, source: "local", source_url: null, wikidata_id: "Q1" }],
      });
    },
    "/api/v1/reference/photos/preview": () => json({ online: "off", photo: { photo_id: "p1", width: 640, height: 480, author: "A", license: "CC BY 4.0", source_url: null } }),
    "/api/v1/reference/photos/confirm": (_, init) => {
      sent.push(JSON.parse(init.body as string));
      return new Response(null, { status: 204 });
    },
  });
  showApp("/collection/new");
  const user = userEvent.setup();
  await screen.findByRole("option", { name: "Mazda" });
  await user.selectOptions(screen.getByRole("combobox", { name: /^真車品牌/ }), "1");
  await user.type(document.getElementById("item-model_name") as HTMLElement, "RX-7");
  await user.click(screen.getByRole("button", { name: /^2/ }));
  await user.type(document.getElementById("item-generation") as HTMLElement, "fd3s");
  await user.click(screen.getByRole("button", { name: "查詢車款資料" }));
  // What the button will fill stands next to it.
  expect(await screen.findByText("將補入：車型版本 Spirit R・車輛年份 1991-2002")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "補入空白欄位" }));
  expect(screen.getByText("沒有可補入的欄位")).toBeVisible();
  expect(document.getElementById("item-generation")).toHaveValue("fd3s");
  expect(document.getElementById("item-vehicle_variant")).toHaveValue("Spirit R");
  expect(document.getElementById("item-vehicle_year")).toHaveValue("1991-2002");
  expect(document.getElementById("item-release_year")).toHaveValue("");
  await user.click(screen.getByRole("button", { name: "參考照片" }));
  expect(await screen.findByText(/CC BY 4\.0/)).toBeVisible();
  await user.click(screen.getByRole("button", { name: "用作「Mazda RX-7 fd3s」的參考照片" }));
  await waitFor(() => expect(sent).toHaveLength(2));
  expect(sent).toEqual([
    { brand: "Mazda", query: "RX-7", online: false },
    { brand: "Mazda", model_name: "RX-7", generation: "fd3s", photo_id: "p1" },
  ]);
});

it("shows the own cover before a reference photo, and a reference photo before the plate", async () => {
  const photo = { photo_id: "p9", width: 640, height: 480, author: "A", license: "CC0", source_url: null };
  const asked = serve({
    "/api/v1/reference/photos": () => json({ items: [{ brand: "MAZDA", model_name: " rx-7  Spirit R Type A 最終生產紀念仕様", generation: "fd3s", photo }] }),
  });
  show(
    <>
      <CoverImage item={item("1", { cover: { digest: "a".repeat(64), width: 10, height: 10 } })} />
      <CoverImage item={item("2")} />
      <CoverImage item={item("3", { generation: "FC" })} />
    </>,
  );
  expect(await screen.findByRole("img", { name: /參考照片/ })).toHaveAttribute("src", "/api/v1/reference/photos/p9");
  const sources = screen.getAllByRole("img").map((image) => image.getAttribute("src") ?? "");
  expect(sources).toHaveLength(2);
  expect(sources[0]).toContain("/models/1/cover");
  expect(screen.getAllByText("參考照片")).toHaveLength(1);
  expect(screen.getByText("尚未設定照片")).toBeVisible();
  expect(asked).toEqual(["GET /api/v1/reference/photos"]);
});

it("adds only the built-in brands and makers that are missing", async () => {
  const posted: unknown[] = [];
  serve({
    ...lists,
    "/api/v1/system/version": () => json({ app: "x", api: "v1" }),
    "/api/v1/system/health": () => json({ status: "ok", checks: { schema_version: 1 } }),
    // Nissan is stored under its alias.
    "/api/v1/car-brands": (_, init) => {
      if (init.method !== "POST") return json({ items: [brand(3, "日産")], total: 1 });
      const body = JSON.parse(init.body as string) as { name: string };
      posted.push(body);
      return body.name === "Ferrari" ? refusal(409, "DUPLICATE_NAME", { outcome: "not_committed" }) : json(brand(9, body.name), 201);
    },
    "/api/v1/manufacturers": (_, init) => {
      if (init.method !== "POST") return json({ items: [maker], total: 1 });
      posted.push(JSON.parse(init.body as string));
      return json({ ...maker, id: 5, name: "MINI GT" }, 201);
    },
  });
  showApp("/settings");
  await userEvent.click(await screen.findByRole("button", { name: "加入內建車廠與模型製造商" }));
  expect(await screen.findByText("新增車廠 1、模型製造商 1；略過已存在 3")).toBeVisible();
  expect(posted).toEqual([{ name: "Mazda", origin_country_id: 110 }, { name: "Ferrari", origin_country_id: null }, { name: "MINI GT" }]);
});

it("keeps the dotless i apart from i when names are matched, as the server does", () => {
  expect(matchKey("PıNE")).toBe(matchKey("pıne"));
  expect(matchKey("PıNE")).not.toBe(matchKey("PINE"));
});

it("fills the market with the country of the chosen brand, and keeps a market that the user chose", async () => {
  serve({
    ...lists,
    "/api/v1/car-brands": () => json({ items: [{ ...brand(1, "Honda"), origin_country_id: 110 }, { ...brand(3, "Ferrari"), origin_country_id: 107 }, brand(4, "Unknown")], total: 3 }),
    "/api/v1/countries": () => json({ items: [{ id: 110, code: "JP", name: "Japan" }, { id: 107, code: "IT", name: "Italy" }, { id: 1, code: "US", name: "United States" }], total: 3 }),
  });
  showApp("/collection/new");
  const user = userEvent.setup();
  await screen.findByRole("option", { name: "Honda" });
  await user.click(screen.getByRole("button", { name: /^3/ }));
  const brands = screen.getByRole("combobox", { name: /^真車品牌/ });
  const market = () => document.getElementById("item-market_country_id") as HTMLSelectElement;
  await user.selectOptions(brands, "1");
  expect(market()).toHaveValue("110");
  await user.selectOptions(brands, "3");
  expect(market()).toHaveValue("107");
  await user.selectOptions(brands, "4");
  expect(market()).toHaveValue("");
  await user.selectOptions(market(), "1");
  await user.selectOptions(brands, "1");
  expect(market()).toHaveValue("1");
  // Chosen by hand, and it happens to be the country of the brand: it stays.
  await user.selectOptions(market(), "110");
  await user.selectOptions(brands, "3");
  expect(market()).toHaveValue("110");
});
