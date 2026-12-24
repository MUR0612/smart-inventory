import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import type { Entry, Item } from "../src/api/types.ts";
import { expect, look, test } from "./fixtures.ts";

const API = "/api/v1";
const idName = () => `Synthetic Catalog ${randomUUID()}`;
const dialog = (page: Page) => page.getByRole("dialog");
const nameField = (page: Page) => dialog(page).getByRole("textbox", { name: /Name/ });
const row = (page: Page, name: string) => page.getByRole("row").filter({ has: page.getByRole("button", { name: `Edit “${name}”`, exact: true }) });

async function add(page: Page, name: string) {
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await nameField(page).fill(name);
  const saved = page.waitForResponse((response) => response.request().method() === "POST" && response.url().includes(API));
  await dialog(page).getByRole("button", { name: "Save", exact: true }).click();
  const response = await saved;
  expect(response.status()).toBe(201);
  await expect(dialog(page)).toBeHidden();
  await expect(row(page, name)).toBeVisible();
  return (await response.json()) as Entry;
}

async function remove(page: Page, name: string) {
  await row(page, name).getByRole("button", { name: `Delete “${name}”` }).click();
  const acknowledgement = dialog(page).getByRole("checkbox");
  if (await acknowledgement.isVisible()) await acknowledgement.check();
  await dialog(page).getByRole("button", { name: "Confirm deletion" }).click();
  await expect(dialog(page).getByText(`Deleted “${name}”.`)).toBeVisible();
  await dialog(page).getByRole("button", { name: "Close", exact: true }).click();
  await expect(row(page, name)).toHaveCount(0);
}

test.beforeEach(async ({ page }) => {
  await look(page, { locale: "en" });
});

for (const area of ["brands", "manufacturers", "tags"] as const) {
  test(`adds, edits and deletes a catalog entry in ${area}`, async ({ page }) => {
    await page.goto(`/catalog?area=${area}`);
    const name = idName();
    await add(page, name);
    await row(page, name).getByRole("button", { name: `Edit “${name}”` }).click();
    const changed = `${name} renamed`;
    await nameField(page).fill(changed);
    await dialog(page).getByRole("button", { name: "Save", exact: true }).click();
    await expect(dialog(page)).toBeHidden();
    await expect(row(page, changed)).toBeVisible();
    await remove(page, changed);
  });
}

test("shows the reference count and prevents deleting the in-use Nissan brand", async ({ page }) => {
  await page.goto("/catalog?area=brands");
  const nissan = row(page, "Nissan");
  const count = (await nissan.getByRole("cell").nth(2).innerText()).trim();
  expect(Number(count)).toBeGreaterThan(0);
  const deleted: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "DELETE") deleted.push(request.url());
  });
  await nissan.getByRole("button", { name: "Delete “Nissan”" }).click();
  await expect(dialog(page).getByText(`“Nissan” cannot be deleted. Items using it: ${count}.`, { exact: false })).toBeVisible();
  await expect(dialog(page).getByRole("button", { name: "Confirm deletion" })).toHaveCount(0);
  await dialog(page).getByRole("button", { name: "Close", exact: true }).click();
  await expect(nissan.getByRole("button", { name: "Delete “Nissan”" })).toBeFocused();
  expect(deleted).toEqual([]);
});

test("deleting a linked tag keeps the item and previews the impact before confirmation", async ({ page, baseURL }) => {
  if (!baseURL) throw new Error("Expected a disposable test stack URL");
  const headers = { Origin: baseURL };
  await page.goto("/catalog?area=tags");
  const name = idName();
  const tag = await add(page, name);
  const seed = await page.request.get(`${API}/models?page_size=25`);
  expect(seed.ok()).toBe(true);
  const { items } = (await seed.json()) as { items: Pick<Item, "car_brand" | "model_manufacturer">[] };
  const sample = items[0];
  if (!sample) throw new Error("Expected the synthetic seed");
  const created = await page.request.post(`${API}/models`, {
    headers,
    data: { model_name: idName(), car_brand_id: sample.car_brand.id, model_manufacturer_id: sample.model_manufacturer.id, tag_ids: [tag.id] },
  });
  expect(created.status()).toBe(201);
  const item = (await created.json()) as Item;
  await page.reload();
  await row(page, name).getByRole("button", { name: `Delete “${name}”` }).click();
  await expect(dialog(page).getByText("Items that will lose this tag: 1. The items and their quantities will stay.")).toBeVisible();
  const confirm = dialog(page).getByRole("button", { name: "Confirm deletion" });
  await expect(confirm).toBeDisabled();
  await dialog(page).getByRole("checkbox").check();
  await confirm.click();
  await expect(dialog(page).getByText(`Deleted “${name}”.`)).toBeVisible();
  const stillThere = await page.request.get(`${API}/models/${item.id}`);
  expect(stillThere.ok()).toBe(true);
  const current = (await stillThere.json()) as Item;
  expect(current.tags).toEqual([]);
  expect(current.collection).toEqual(item.collection);
});

test.describe("conflict", () => {
  test.use({ expectedErrors: [/\b409\b/] });
  test("reconciles an actual revision conflict without losing the draft", async ({ page }) => {
    await page.goto("/catalog?area=tags");
    const name = idName();
    const entry = await add(page, name);
    await row(page, name).getByRole("button", { name: `Edit “${name}”` }).click();
    const draft = `${name} draft`;
    await nameField(page).fill(draft);
    const external = `${name} elsewhere`;
    const updated = await page.request.patch(`${API}/tags/${entry.id}`, {
      headers: { Origin: new URL(page.url()).origin },
      data: { expected_updated_at: entry.updated_at, name: external },
    });
    expect(updated.ok()).toBe(true);
    const save = dialog(page).getByRole("button", { name: "Save", exact: true });
    const conflict = page.waitForResponse((response) => response.request().method() === "PATCH" && response.url().endsWith(`${API}/tags/${entry.id}`));
    await save.click();
    const refused = await conflict;
    expect(refused.status()).toBe(409);
    expect(await refused.json()).toMatchObject({ error: { code: "STALE_DATA_VERSION" } });
    await expect(save).toBeDisabled();
    await dialog(page).getByRole("button", { name: "Read current data" }).click();
    await expect(dialog(page).getByText(external, { exact: true })).toBeVisible();
    await expect(nameField(page)).toHaveValue(draft);
    await save.click();
    await expect(dialog(page)).toBeHidden();
    await expect(row(page, draft)).toBeVisible();
    await remove(page, draft);
  });
});

test.describe("lost write response", () => {
  test.use({ expectedErrors: [/net::ERR_FAILED/] });
  test("finds an entry stored before the create response was lost", async ({ page }) => {
    const name = idName();
    let posts = 0;
    await page.route(`**${API}/tags`, async (route) => {
      if (route.request().method() !== "POST") {
        await route.continue();
        return;
      }
      posts += 1;
      const stored = await route.fetch();
      expect(stored.status()).toBe(201);
      await route.abort();
    });
    await page.goto("/catalog?area=tags");
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await nameField(page).fill(name);
    const save = dialog(page).getByRole("button", { name: "Save", exact: true });
    await save.click();
    await expect(dialog(page).getByText("It is not known whether the change was saved", { exact: true })).toBeVisible();
    await expect(save).toBeDisabled();
    await dialog(page).getByRole("button", { name: "Read current data" }).click();
    await expect(dialog(page).getByText(`The list contains “${name}”.`)).toBeVisible();
    await expect(nameField(page)).toHaveValue(name);
    await expect(save).toBeDisabled();
    expect(posts).toBe(1);
    await dialog(page).getByRole("button", { name: "Use this entry" }).click();
    await remove(page, name);
  });
});
