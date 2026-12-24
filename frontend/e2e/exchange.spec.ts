import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import type { components } from "../src/api/schema.ts";
import type { Item, ItemList } from "../src/api/types.ts";
import { expect, fits, look, test } from "./fixtures.ts";

const API = "/api/v1";
const commitUrl = /\/imports\/sessions\/[^/]+\/commit$/;
const headers = "car_brand,model_manufacturer,model_name,owned_quantity,tags,color,tuner,product_code";
type CommitResult = components["schemas"]["CommitResult"];

function synthetic() {
  const key = randomUUID();
  return { brand: `Synthetic brand ${key}`, maker: `Synthetic maker ${key}`, tag: `Synthetic tag ${key}`, model: `Synthetic model ${key}` };
}

function csv(rows: (string | number)[][]): Buffer {
  return Buffer.from([headers, ...rows.map((row) => row.join(","))].join("\r\n") + "\r\n");
}

function row(entry: ReturnType<typeof synthetic>, quantity: number, color = "", tuner = "", code = "") {
  return [entry.brand, entry.maker, entry.model, quantity, entry.tag, color, tuner, code];
}

const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: true });
const heading = (page: Page, name: string) => page.getByRole("heading", { name, level: 2, exact: true });
const table = (page: Page, name: string) => page.getByRole("region", { name, exact: true });

async function upload(page: Page, buffer: Buffer) {
  await page.getByLabel("Choose file").setInputFiles({ name: "synthetic.csv", mimeType: "text/csv", buffer });
  await button(page, "Upload file").click();
  await button(page, "Next step").click();
  await expect(heading(page, "Column mapping")).toBeFocused();
  await button(page, "Next step").click();
  await expect(heading(page, "Catalog names and duplicates")).toBeFocused();
}

async function names(page: Page, existing: boolean) {
  await button(page, existing ? "Confirm all suggestions" : "Create all missing entries (brand origins unknown)").click();
  await button(page, "Next step").click();
  await expect(heading(page, "Strategy and row preview")).toBeFocused();
}

async function refresh(page: Page) {
  await button(page, "Refresh preview").click();
  await expect(button(page, "Next step")).toBeEnabled();
}

async function select(page: Page) {
  await button(page, "Next step").click();
  await expect(heading(page, "Confirm import")).toBeFocused();
  await expect(button(page, "Import 0 rows")).toBeDisabled();
  await button(page, "Select all eligible rows").click();
  await button(page, /^Import \d+ rows$/).click();
}

async function send(page: Page) {
  await page.getByRole("alertdialog").getByRole("button", { name: /^Import \d+ rows$/ }).click();
}

async function finish(page: Page) {
  await select(page);
  const answer = page.waitForResponse((response) => commitUrl.test(response.url()) && response.request().method() === "POST");
  await send(page);
  const response = await answer;
  expect(response.ok()).toBe(true);
  await expect(heading(page, "Import result")).toBeVisible();
  return (await response.json()) as CommitResult;
}

async function getItem(page: Page, id: string) {
  const response = await page.request.get(`${API}/models/${id}`);
  expect(response.ok()).toBe(true);
  return (await response.json()) as Item;
}

function firstModel(result: CommitResult) {
  const id = result.rows[0]?.model_id;
  if (!id) throw new Error("The import returned no result row");
  return id;
}

async function create(page: Page, buffer: Buffer) {
  await page.goto("/exchange");
  await upload(page, buffer);
  await names(page, false);
  return finish(page);
}

async function download(page: Page, format: "CSV" | "JSON" | "XLSX") {
  await page.getByRole("radio", { name: format, exact: true }).check();
  const file = page.waitForEvent("download");
  await button(page, "Download export").click();
  return readFile(await (await file).path());
}

// The backend has four import slots shared by all browser contexts.
test.describe.configure({ mode: "serial" });
test.beforeEach(async ({ page }) => {
  await look(page, { locale: "en" });
});

test("imports a synthetic item with a new brand, manufacturer, and tag at 320px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  const entry = synthetic();
  await page.goto("/exchange");
  await expect(page.locator('[aria-current="step"]')).toHaveText("Choose file");
  await fits(page);
  await upload(page, csv([row(entry, 2)]));
  await fits(page);
  await button(page, "Create all missing entries (brand origins unknown)").click();
  await page.getByLabel(`Brand origin for “${entry.brand}”`).selectOption("JP");
  await button(page, "Next step").click();
  await expect(heading(page, "Strategy and row preview")).toBeFocused();
  await fits(page);
  const result = await finish(page);
  expect(result).toMatchObject({ created: 1, updated: 0, unchanged: 0, created_entries: { brands: 1, manufacturers: 1, tags: 1 } });
  const id = firstModel(result);
  await expect(table(page, "Import result").getByRole("link")).toHaveAttribute("href", `/models/${id}`);
  expect(await getItem(page, id)).toMatchObject({
    car_brand: { name: entry.brand, origin_country: { code: "JP" } }, model_manufacturer: { name: entry.maker },
    model_name: entry.model, tags: [{ name: entry.tag }], collection: { owned_quantity: 2 },
  });
});

test("resolves a potential existing match and skips an in-file duplicate", async ({ page }) => {
  const entry = synthetic();
  const id = firstModel(await create(page, csv([row(entry, 2, "", "", "001")])));
  await button(page, "Import another file").click();
  await upload(page, csv([
    row(entry, 1, "red", "", "001"),
    row(entry, 1, "red", "", "001"),
  ]));
  await names(page, true);
  const preview = table(page, "Strategy and row preview");
  await expect(preview.getByText("Same product code", { exact: false }).first()).toBeVisible();
  await expect(preview.getByText("Differing fields: Color").first()).toBeVisible();
  await expect(preview.getByText("The file has identical rows.").first()).toBeVisible();
  await preview.getByRole("row").filter({ has: page.getByLabel("Decision for row 2") }).getByLabel("Duplicate decision").selectOption(id);
  await page.getByLabel("Decision for row 3").selectOption("skip");
  await refresh(page);
  expect(await finish(page)).toMatchObject({ created: 0, updated: 0, unchanged: 1, rows: [{ row: 2, model_id: id }] });
  expect((await getItem(page, id)).collection.owned_quantity).toBe(2);
});

test("replaces quantities with snapshot and adds quantities with incremental", async ({ page }) => {
  const entry = synthetic();
  const id = firstModel(await create(page, csv([row(entry, 2)])));
  for (const [strategy, expected] of [["Replace quantities", 3], ["Add quantities", 6]] as const) {
    await button(page, "Import another file").click();
    await upload(page, csv([row(entry, 3)]));
    await names(page, true);
    await page.getByRole("radio", { name: new RegExp(strategy) }).check();
    await expect(button(page, "Next step")).toBeDisabled();
    await refresh(page);
    expect(await finish(page)).toMatchObject({ created: 0, updated: 1 });
    expect((await getItem(page, id)).collection.owned_quantity).toBe(expected);
  }
});

test.describe("commit recovery", () => {
  test.use({ expectedErrors: [/409 \(Conflict\)|ERR_FAILED|ERR_ABORTED/] });

  test("requires fresh confirmation after a stored item changes", async ({ page, baseURL }) => {
    if (!baseURL) throw new Error("The disposable stack address is required");
    const entry = synthetic();
    const id = firstModel(await create(page, csv([row(entry, 2)])));
    await button(page, "Import another file").click();
    await upload(page, csv([row(entry, 3)]));
    await names(page, true);
    await page.getByRole("radio", { name: /Add quantities/ }).check();
    await refresh(page);
    await select(page);
    const before = await getItem(page, id);
    const changed = await page.request.patch(`${API}/models/${id}/quantities`, {
      headers: { Origin: baseURL }, data: { expected_revision: before.revision, owned_quantity: 10 },
    });
    expect(changed.ok()).toBe(true);
    const refused = page.waitForResponse((response) => commitUrl.test(response.url()) && response.status() === 409);
    await send(page);
    expect(await (await refused).json()).toMatchObject({ error: { code: "IMPORT_PREVIEW_STALE" } });
    await expect(heading(page, "Strategy and row preview")).toBeVisible();
    await expect(button(page, "Next step")).toBeDisabled();
    await refresh(page);
    expect(await finish(page)).toMatchObject({ updated: 1 });
    expect((await getItem(page, id)).collection.owned_quantity).toBe(13);
  });

  test("checks the consumed session after a lost answer without resending", async ({ page }) => {
    const entry = synthetic();
    const id = firstModel(await create(page, csv([row(entry, 2)])));
    await button(page, "Import another file").click();
    await upload(page, csv([row(entry, 3)]));
    await names(page, true);
    await page.getByRole("radio", { name: /Add quantities/ }).check();
    await refresh(page);
    await select(page);
    let requests = 0;
    await page.route(commitUrl, async (route) => {
      requests += 1;
      const answer = await route.fetch();
      expect(answer.ok()).toBe(true);
      await route.abort();
    });
    await send(page);
    await button(page, "Read current data").click();
    await expect(page.getByText(/Check the collection before importing again/)).toBeVisible();
    await expect(heading(page, "Check the import without an answer")).toBeVisible();
    await expect(page.getByRole("cell", { name: "Matches the import" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "5 / 0" })).toBeVisible();
    await page.screenshot({ path: `${process.env.DCMS_E2E_EVIDENCE ?? "test-results"}/screenshots/import-check-night-en.png` });
    // Neither another tab, nor another page, nor another upload gets around the check.
    const second = await page.context().newPage();
    await second.goto("/exchange");
    await expect(second.getByText(/Another tab has an import without an answer/)).toBeVisible();
    await expect(second.getByLabel("Choose file")).toHaveCount(0);
    await button(page, "Menu").click();
    await page.getByRole("dialog").getByRole("link", { name: "Settings" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
    await page.goBack();
    await expect(heading(page, "Check the import without an answer")).toBeVisible();
    await expect(page.getByLabel("Choose file")).toHaveCount(0);
    await expect(button(page, "Finish the check")).toBeDisabled();
    await page.getByRole("checkbox", { name: "I have checked the present collection data" }).check();
    await button(page, "Finish the check").click();
    await expect(heading(page, "Choose file")).toBeVisible();
    await expect(second.getByLabel("Choose file")).toHaveCount(1);
    await second.close();
    expect((await getItem(page, id)).collection.owned_quantity).toBe(5);
    expect(requests).toBe(1);
  });

  /** The server stores the import, and its answer is lost. Gives back how many imports were sent. */
  async function lose(page: Page, buffer: Buffer) {
    await button(page, "Import another file").click();
    await upload(page, buffer);
    await names(page, true);
    await page.getByRole("radio", { name: /Add quantities/ }).check();
    await refresh(page);
    await select(page);
    const sent = { count: 0 };
    await page.route(commitUrl, async (route) => {
      sent.count += 1;
      expect((await route.fetch()).ok()).toBe(true);
      await route.abort();
    });
    await send(page);
    return sent;
  }

  test("finds a new item beyond the first 100 although another item is deleted during the check (B04-13)", async ({ page, baseURL }) => {
    if (!baseURL) throw new Error("The disposable stack address is required");
    const entry = synthetic();
    const others = Array.from({ length: 100 }, (_, index) => row({ ...entry, model: `${entry.model} ${index + 1}` }, 1));
    const first = await create(page, csv([row(entry, 2, "red"), ...others]));
    expect(first.created).toBe(101);
    const [red, victim] = [firstModel(first), first.rows[1]?.model_id ?? ""];
    // The new item has the name of a stored one and differs only in its colour.
    const sent = await lose(page, csv([row(entry, 3, "red"), row(entry, 4, "blue")]));
    let deleted = 0;
    await page.route("**/models/duplicate-check", async (route) => {
      // Between the reading of the first row and the lookup of the new item.
      if (deleted === 0) {
        deleted = 1;
        const { revision } = await getItem(page, victim);
        const gone = await page.request.delete(`${API}/models/${victim}?expected_revision=${revision}&confirm=true`, { headers: { Origin: baseURL } });
        expect(gone.status()).toBe(204);
      }
      await route.continue();
    });
    await button(page, "Read current data").click();
    await expect(page.getByText("The present data matches this import")).toBeVisible();
    await expect(page.getByRole("cell", { name: "Matches the import" })).toHaveCount(2);
    expect(deleted).toBe(1);
    await page.getByRole("checkbox", { name: "I have checked the present collection data" }).check();
    await button(page, "Finish the check").click();
    await expect(heading(page, "Choose file")).toBeVisible();
    const list = (await (await page.request.get(`${API}/models?q=${encodeURIComponent(entry.model)}&page_size=100&sort=model_name&direction=asc`)).json()) as ItemList;
    const twins = list.items.filter((one) => one.model_name === entry.model).map((one) => [one.color, one.collection.owned_quantity]);
    expect(twins.sort()).toEqual([["blue", 4], ["red", 5]]);
    expect((await getItem(page, red)).collection.owned_quantity).toBe(5);
    expect(sent.count).toBe(1);
  });

  test("keeps importing blocked when the data was changed again and nothing can be concluded", async ({ page, baseURL }) => {
    if (!baseURL) throw new Error("The disposable stack address is required");
    const entry = synthetic();
    const id = firstModel(await create(page, csv([row(entry, 2)])));
    const sent = await lose(page, csv([row(entry, 3)]));
    await expect(button(page, "Read current data")).toBeVisible();
    const now = await getItem(page, id);
    const changed = await page.request.patch(`${API}/models/${id}/quantities`, { headers: { Origin: baseURL }, data: { expected_revision: now.revision, owned_quantity: 9 } });
    expect(changed.ok()).toBe(true);
    await button(page, "Read current data").click();
    await expect(page.getByText("The result of this import cannot be confirmed")).toBeVisible();
    await expect(page.getByText(/do not import this file again/)).toBeVisible();
    await expect(page.getByRole("checkbox", { name: "I have checked the present collection data" })).toHaveCount(0);
    await expect(button(page, "Finish the check")).toBeDisabled();
    await expect(page.getByLabel("Choose file")).toHaveCount(0);
    await page.screenshot({ path: `${process.env.DCMS_E2E_EVIDENCE ?? "test-results"}/screenshots/import-unclear-night-en.png` });
    expect((await getItem(page, id)).collection.owned_quantity).toBe(9);
    expect(sent.count).toBe(1);
  });
});

test("downloads the complete filtered set in all formats and previews a CSV round trip", async ({ page }) => {
  const entry = synthetic();
  const second = { ...entry, model: `${entry.model} Second` };
  const created = await create(page, csv([row(entry, 1, "", "HKS"), row(second, 2, "", "Liberty Walk")]));
  expect(created.created).toBe(2);
  const conditions = new URLSearchParams({ q: entry.model, status: "owned", sort: "model_name", direction: "asc" });
  conditions.append("tuner", "HKS");
  conditions.append("tuner", "Liberty Walk");
  const response = await page.request.get(`${API}/models?${conditions.toString()}&page_size=25`);
  expect(response.ok()).toBe(true);
  const api = (await response.json()) as ItemList;
  expect(api.pagination.total_items).toBe(2);
  conditions.delete("status");
  await page.goto(`/exchange?area=export&list=collection&${conditions.toString()}&page=2&size=100`);
  await expect(page.getByText("2 matching", { exact: true })).toBeVisible();
  await expect(page.getByText("HKS, Liberty Walk", { exact: true })).toBeVisible();

  const json = await download(page, "JSON");
  expect(JSON.parse(json.toString("utf8"))).toMatchObject({
    scope: "filtered", item_count: api.pagination.total_items,
    items: api.items.map((item) => ({
      model_name: item.model_name, tuner: item.tuner, owned_quantity: item.collection.owned_quantity,
    })),
  });
  const portable = await download(page, "CSV");
  const [first, ...body] = portable.toString("utf8").replace(/^\uFEFF/, "").trimEnd().split(/\r?\n/);
  expect(first?.split(",")[0]).toBe("dcms_format");
  expect(body).toHaveLength(api.pagination.total_items);
  expect(body.every((line) => line.startsWith("1,"))).toBe(true);
  const nameIndex = first?.split(",").indexOf("model_name") ?? -1;
  expect(body.map((line) => line.split(",")[nameIndex])).toEqual(api.items.map((item) => item.model_name));
  const xlsx = await download(page, "XLSX");
  expect(xlsx.subarray(0, 2).toString()).toBe("PK");

  await page.getByRole("tab", { name: "Import", exact: true }).click();
  await upload(page, portable);
  await names(page, true);
  const roundTrip = table(page, "Strategy and row preview");
  await expect(roundTrip.getByText("Unchanged", { exact: true })).toHaveCount(2);
  await expect(roundTrip.getByText("Exact match", { exact: false })).toHaveCount(2);
  await button(page, "Cancel import").click();
  await expect(heading(page, "Choose file")).toBeVisible();
});
