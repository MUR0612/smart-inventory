import { randomUUID } from "node:crypto";
import { deflateSync } from "node:zlib";
import type { Locator, Page, Route } from "@playwright/test";
import type { Item } from "../src/api/types.ts";
import { accessible, expect, fits, look, shoot, test } from "./fixtures.ts";

/** Everything here writes to the real application and MySQL. Each test makes its own items, with names of its own. */
const API = "/api/v1";
const unique = (name: string) => `${name} ${randomUUID().slice(0, 8)}`;
let brands: Record<string, number> = {};
let makers: Record<string, number> = {};

test.beforeEach(async ({ request }) => {
  const ids = async (path: string) => Object.fromEntries(((await (await request.get(`${API}/${path}`)).json()) as { items: { id: number; name: string }[] }).items.map(({ id, name }) => [name, id]));
  [brands, makers] = [await ids("car-brands"), await ids("manufacturers")];
});

function origin(page: Page) {
  return { Origin: process.env.DCMS_E2E_URL ?? new URL(page.url()).origin };
}
async function make(page: Page, name: string, owned = 1, preorder = 0, wish = false, more: object = {}): Promise<Item> {
  const collection = { owned_quantity: owned, preorder_quantity: preorder, is_wishlist: wish };
  const data = { car_brand_id: brands.Toyota, model_manufacturer_id: makers.Spark, model_name: name, scale_denominator: 43, collection, ...more };
  const answer = await page.request.post(`${API}/models`, { headers: origin(page), data });
  expect(answer.status(), await answer.text()).toBe(201);
  return (await answer.json()) as Item;
}
async function stored(page: Page, id: string): Promise<Item | null> {
  const answer = await page.request.get(`${API}/models/${id}`);
  return answer.status() === 404 ? null : ((await answer.json()) as Item);
}
async function named(page: Page, name: string): Promise<Item[]> {
  const answer = await page.request.get(`${API}/models?status=all&q=${encodeURIComponent(name)}`);
  return ((await answer.json()) as { items: Item[] }).items;
}
async function elsewhere(page: Page, item: Item, change: object): Promise<Item> {
  const answer = await page.request.patch(`${API}/models/${item.id}`, { headers: origin(page), data: { expected_revision: item.revision, ...change } });
  expect(answer.status()).toBe(200);
  return (await answer.json()) as Item;
}
const figures = (item: Item | null) => item && [item.collection.owned_quantity, item.collection.preorder_quantity, item.collection.is_wishlist];
const button = (scope: Page | Locator, name: string | RegExp) => scope.getByRole("button", { name, exact: true });
const actions = (page: Page) => page.getByRole("group", { name: "操作" });

/** A plain picture in one colour, made here. */
function picture(red: number): { name: string; mimeType: string; buffer: Buffer } {
  const crc = (data: Buffer) => {
    let value = ~0;
    for (const byte of data) {
      value ^= byte;
      for (let bit = 0; bit < 8; bit += 1) value = (value >>> 1) ^ (value & 1 ? 0xedb88320 : 0);
    }
    return ~value >>> 0;
  };
  const chunk = (kind: string, data: Buffer) => {
    const [size, sum, body] = [Buffer.alloc(4), Buffer.alloc(4), Buffer.concat([Buffer.from(kind), data])];
    size.writeUInt32BE(data.length);
    sum.writeUInt32BE(crc(body));
    return Buffer.concat([size, body, sum]);
  };
  const head = Buffer.from([0, 0, 0, 160, 0, 0, 0, 120, 8, 2, 0, 0, 0]);
  const row = Buffer.concat([Buffer.from([0]), Buffer.concat(Array.from({ length: 160 }, () => Buffer.from([red, 90, 90])))]);
  const rows = Buffer.concat(Array.from({ length: 120 }, () => row));
  return { name: `synthetic-${red}.png`, mimeType: "image/png", buffer: Buffer.concat([Buffer.from("\x89PNG\r\n\x1a\n", "latin1"), chunk("IHDR", head), chunk("IDAT", deflateSync(rows)), chunk("IEND", Buffer.alloc(0))]) };
}

async function fillNew(page: Page, name: string, address = "/collection/new") {
  await page.goto(address);
  await page.getByRole("combobox", { name: /真車品牌/ }).selectOption({ label: "Toyota" });
  await page.getByRole("textbox", { name: /車款名稱/ }).fill(name);
  await page.getByRole("combobox", { name: /模型製造商/ }).selectOption({ label: "Spark" });
}

test.describe("collection @core", () => {
  test.use({ expectedErrors: [/\b404\b/] }); // a deleted item is read once more while the page changes
  test("adds two items in a row, edits one without touching hidden fields, and deletes it", async ({ page }) => {
    const [first, second] = [unique("新增甲"), unique("新增乙")];
    await fillNew(page, first);
    await button(page, "儲存並繼續新增").click();
    await expect(page.getByText(`已儲存：Toyota ${first}`)).toBeVisible();
    await expect(page.getByRole("textbox", { name: /車款名稱/ })).toHaveValue("");
    await page.getByRole("combobox", { name: /真車品牌/ }).selectOption({ label: "Toyota" });
    await page.getByRole("textbox", { name: /車款名稱/ }).fill(second);
    await page.getByRole("combobox", { name: /模型製造商/ }).selectOption({ label: "Spark" });
    await page.getByRole("button", { name: /詳細規格/ }).click();
    await page.getByRole("textbox", { name: "貨號" }).fill("0042");
    await button(page, "儲存").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${second}` })).toBeVisible();
    const [made] = await named(page, second);
    expect([made?.product_code, figures(made ?? null)]).toEqual(["0042", [1, 0, false]]);
    expect(await named(page, first)).toHaveLength(1);

    await actions(page).getByRole("link", { name: "編輯" }).click();
    await page.getByRole("textbox", { name: /車款名稱/ }).fill(`${second} 改`);
    await button(page, "儲存").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${second} 改`, exact: true })).toBeVisible();
    expect((await named(page, second))[0]).toMatchObject({ product_code: "0042", model_name: `${second} 改` });

    await actions(page).getByText("更多").click();
    await button(actions(page), "刪除品項").click();
    const question = page.getByRole("dialog", { name: "刪除品項" });
    await expect(button(question, "永久刪除")).toBeDisabled();
    await question.getByRole("checkbox").check();
    await button(question, "永久刪除").click();
    await expect(page.getByRole("heading", { level: 1, name: "我的收藏" })).toBeVisible();
    expect(await named(page, second)).toEqual([]);
  });

  test("corrects quantities, and the list behind the preview follows", async ({ page }) => {
    const item = await make(page, unique("修正數量"), 2, 1);
    await page.goto(`/collection?q=${encodeURIComponent(item.model_name)}`);
    const row = page.getByRole("row", { name: new RegExp(item.model_name) });
    await row.getByRole("link").click();
    await button(actions(page), "修正數量").click();
    const dialog = page.getByRole("dialog", { name: "修正數量" });
    await dialog.getByRole("textbox", { name: /收藏數量/ }).fill("7");
    await button(dialog, "儲存修正").click();
    await expect(dialog).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(row.getByRole("cell").last()).toHaveText("7");
    expect(figures(await stored(page, item.id))).toEqual([7, 1, false]);
  });

  test("quick filter, menus, chips and the panel of all brands are one state, kept across views (AC-UI-1)", async ({ page }) => {
    await page.goto("/collection");
    const count = page.locator("h1 + [role=status]");
    const [car, tuning] = [page.getByRole("group", { name: "真車品牌" }), page.getByRole("group", { name: "改裝品牌" })];
    await button(tuning, "Liberty Walk").click();
    await expect(count).toHaveText("符合 3 項");
    await expect(page.getByRole("combobox", { name: "改裝品牌" })).toHaveValue("Liberty Walk");
    await page.getByRole("combobox", { name: "真車品牌" }).selectOption({ label: "Nissan" });
    await expect(count).toHaveText("符合 2 項");
    await expect(button(car, "Nissan")).toHaveAttribute("aria-pressed", "true");
    await button(page, "Garage").click();
    await expect(page.locator(".garage-card")).toHaveCount(2);
    await shoot(page, "collection-quick-filter-night-zh");
    await button(page, "移除條件：真車品牌：Nissan").click();
    await expect(count).toHaveText("符合 3 項");
    await expect(button(car, "全部")).toHaveAttribute("aria-pressed", "true");
    await tuning.getByRole("button", { name: /^全部 \d+ 個$/ }).click();
    const panel = page.getByRole("dialog", { name: "全部改裝品牌" });
    await button(panel, "HKS").click();
    await expect(count).toHaveText("符合 4 項");
    await shoot(page, "collection-all-tuners-night-zh");
    await button(panel, "完成").click();
    const address = new URL(page.url()).searchParams;
    expect(address.getAll("tuner").sort()).toEqual(["HKS", "Liberty Walk"]);
    const link = new URL((await page.getByRole("link", { name: "匯出" }).getAttribute("href")) ?? "", page.url()).searchParams;
    expect(link.getAll("tuner").sort()).toEqual(["HKS", "Liberty Walk"]);
    await page.reload();
    await expect(count).toHaveText("符合 4 項");
    await page.goBack();
    await expect(count).toHaveText("符合 3 項");
  });

  test("coming back to a long list finds the same place", async ({ page }) => {
    await page.goto("/collection?size=25&sort=model_name&direction=asc");
    const link = page.getByRole("table").getByRole("link").nth(20);
    await link.scrollIntoViewIfNeeded();
    const before = await page.evaluate(() => window.scrollY);
    expect(before).toBeGreaterThan(200);
    const name = await link.innerText();
    await link.click();
    await page.getByRole("dialog").getByRole("link", { name: "完整詳情" }).click();
    await expect(page.getByRole("heading", { level: 1, name: new RegExp(name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) })).toBeVisible();
    await button(page, "返回列表").click();
    await expect(page.getByRole("dialog", { name: "快速預覽" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(before - 80);
  });

  test("chosen columns stay after a reload", async ({ page }) => {
    await page.goto("/collection");
    await button(page, "欄位").click();
    await page.getByRole("dialog").getByRole("checkbox", { name: "顏色" }).check();
    await page.keyboard.press("Escape");
    await page.reload();
    await expect(page.getByRole("columnheader", { name: "顏色" })).toBeVisible();
  });
});

test.describe("the page of an item @core", () => {
  for (const [theme, density] of [["night", "standard"], ["factory", "compact"]] as const) {
    test(`shows the figures first, hides empty fields and keeps other actions behind more (${theme})`, async ({ page }) => {
      const item = await make(page, unique("詳情"), 2, 1);
      await look(page, { theme, density });
      await page.goto(`/models/${item.id}`);
      await expect(page.locator(".figures dd")).toHaveText(["2", "1", "否"]);
      await expect(page.getByText("改裝品牌", { exact: true })).toHaveCount(0);
      const toggle = page.getByRole("button", { name: /個空欄位/ });
      await toggle.click();
      await expect(page.getByText("改裝品牌", { exact: true })).toBeVisible();
      await button(page, "隱藏空欄位").click();
      await expect(page.getByText("改裝品牌", { exact: true })).toHaveCount(0);

      await expect(button(actions(page), "刪除品項")).toBeHidden();
      const more = actions(page).locator("summary");
      await more.focus();
      await page.keyboard.press("Enter");
      await expect(button(actions(page), "刪除品項")).toBeVisible();
      await accessible(page);
      await shoot(page, `item-page-more-${theme}-${density}`);
      await page.keyboard.press("Escape");
      await expect(button(actions(page), "刪除品項")).toBeHidden();
      await expect(more).toBeFocused();
      await more.click();
      await button(actions(page), "修正數量").click();
      await page.keyboard.press("Escape");
      await expect(more).toBeFocused();
      for (const width of [390, 320]) {
        await page.setViewportSize({ width, height: 800 });
        await fits(page);
        await more.click();
        await expect(button(actions(page), "刪除品項")).toBeVisible();
        await fits(page); // also with the list open
        await more.click();
      }
    });
  }
});

test.describe("duplicates", () => {
  test.use({ expectedErrors: [/\b409\b/] });
  test("an exact duplicate cannot be saved; a similar item needs a comparison", async ({ page }) => {
    const item = await make(page, unique("重複"), 1, 0, false, { scale_denominator: null });
    await fillNew(page, item.model_name);
    await button(page, "儲存").click();
    await expect(page.getByText("已有完全相同的品項")).toBeVisible();
    await expect(button(page, "儲存")).toBeDisabled();
    await expect(page.getByRole("checkbox", { name: /我已比較/ })).toHaveCount(0);
    await accessible(page);

    await page.getByRole("button", { name: /詳細規格/ }).click();
    await page.getByRole("textbox", { name: "顏色" }).fill("紅");
    await button(page, "儲存").click();
    await expect(page.getByText("疑似重複，請比較")).toBeVisible();
    await shoot(page, "form-potential-duplicate-night-zh", true);
    expect(await named(page, item.model_name)).toHaveLength(1);
    await page.getByRole("checkbox", { name: /我已比較/ }).check();
    await button(page, "儲存").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${item.model_name}` })).toBeVisible();
    expect(await named(page, item.model_name)).toHaveLength(2);
  });
});

test.describe("pre-orders and wishes @core", () => {
  test("part of a pre-order arrives, part is cancelled, and the rest arrives", async ({ page }) => {
    const item = await make(page, unique("預購"), 1, 5);
    await page.goto(`/preorders?q=${encodeURIComponent(item.model_name)}`);
    const row = page.getByRole("row", { name: new RegExp(item.model_name) });
    const act = async (name: string, confirm: string, quantity: string | null) => {
      await row.getByRole("button", { name: `${name}：${item.model_name}` }).click();
      const dialog = page.getByRole("dialog", { name });
      if (quantity) await dialog.getByRole("textbox", { name: /數量/ }).fill(quantity);
      else await dialog.getByRole("button", { name: /^全部/ }).click();
      if (name === "到貨" && quantity) await shoot(page, "preorders-receive-night-zh");
      await button(dialog, confirm).click();
      await expect(dialog).toHaveCount(0);
    };
    await act("到貨", "確認到貨", "2");
    await expect.poll(async () => figures(await stored(page, item.id))).toEqual([3, 3, false]);
    await expect(row.getByRole("cell").nth(6)).toHaveText("3");
    await act("取消預購", "確認取消預購", "1");
    await expect.poll(async () => figures(await stored(page, item.id))).toEqual([3, 2, false]);
    await act("到貨", "確認到貨", null);
    await expect(row).toHaveCount(0); // it is not on its way any more
    expect(figures(await stored(page, item.id))).toEqual([5, 0, false]);
  });
  test("more than what is open cannot be received", async ({ page }) => {
    const item = await make(page, unique("超量"), 0, 2);
    await page.goto(`/preorders?q=${encodeURIComponent(item.model_name)}`);
    await page.getByRole("button", { name: `到貨：${item.model_name}` }).click();
    await page.getByRole("dialog").getByRole("textbox", { name: /數量/ }).fill("3");
    await expect(button(page.getByRole("dialog"), "確認到貨")).toBeDisabled();
  });
  test("a wish is bought and kept, then pre-ordered and given up", async ({ page }) => {
    const item = await make(page, unique("願望"), 0, 0, true);
    await page.goto(`/wishlist?q=${encodeURIComponent(item.model_name)}`);
    const card = page.locator(".garage-card");
    await expect(card).toHaveCount(1);
    await expect(card).toContainText("尚未持有");
    await card.getByRole("button", { name: /^購買並加入收藏/ }).click();
    let dialog = page.getByRole("dialog");
    await dialog.getByRole("checkbox", { name: "保留在願望清單" }).check();
    await button(dialog, "確認加入收藏").click();
    await expect(card).toContainText("已持有 1 台"); // both states at the same time
    await card.getByRole("button", { name: /^建立預購/ }).click();
    dialog = page.getByRole("dialog");
    await button(dialog, "確認預購").click();
    await expect(card).toHaveCount(0);
    expect(figures(await stored(page, item.id))).toEqual([1, 1, false]);
  });
  test("removing a wish keeps the item", async ({ page }) => {
    const item = await make(page, unique("移除願望"), 1, 0, true);
    await page.goto(`/wishlist?view=table&q=${encodeURIComponent(item.model_name)}`);
    await page.getByRole("button", { name: `移除願望：${item.model_name}` }).click();
    await button(page.getByRole("dialog"), "確認移除願望").click();
    await expect(page.getByText("沒有符合條件的結果").or(page.getByText("已移除願望。")).first()).toBeVisible();
    expect(figures(await stored(page, item.id))).toEqual([1, 0, false]);
  });
  test("an existing model and a new one can be pre-ordered", async ({ page }) => {
    const item = await make(page, unique("既有預購"), 1);
    await page.goto("/preorders");
    await button(page, "新增預購").click();
    await page.getByRole("dialog").getByRole("searchbox").fill(item.model_name);
    await page.getByRole("button", { name: `選擇 Toyota ${item.model_name}` }).click();
    await button(page.getByRole("dialog", { name: "建立預購" }), "確認預購").click();
    await expect.poll(async () => figures(await stored(page, item.id))).toEqual([1, 1, false]);
    const name = unique("新預購");
    await fillNew(page, name, "/collection/new?for=preorder");
    await button(page, "儲存").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${name}` })).toBeVisible();
    expect(figures((await named(page, name))[0] ?? null)).toEqual([0, 1, false]);
  });
});

test.describe("merge, customize and photos @core", () => {
  test.use({ expectedErrors: [/\b404\b/] }); // the source of a merge is read once more while the page changes
  test("a photo is added, replaced and removed", async ({ page }) => {
    const item = await make(page, unique("照片"));
    await page.goto(`/models/${item.id}`);
    const image = page.getByRole("img", { name: new RegExp(`${item.model_name} 的封面照片`) });
    const send = async (red: number) => {
      await page.locator("input[type=file]").setInputFiles(picture(red));
      await button(page, "上傳照片").click();
      await expect(button(page, "上傳照片")).toHaveCount(0);
    };
    await send(200);
    await expect(image).toHaveAttribute("src", /cover\?v=[0-9a-f]{64}$/);
    const first = await image.getAttribute("src");
    await send(40);
    await expect(image).not.toHaveAttribute("src", first ?? "");
    await expect.poll(() => image.evaluate((one: HTMLImageElement) => one.naturalWidth)).toBeGreaterThan(50);
    await button(page, "移除照片").click();
    await button(page.getByRole("alertdialog"), "移除照片").click();
    await expect(page.getByText("尚未設定照片")).toBeVisible();
    expect((await stored(page, item.id))?.cover).toBeNull();
    const kept = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
    expect(kept).not.toMatch(/base64|data:image/);
  });
  test("a merge keeps the chosen photo and needs a new preview after the choice", async ({ page }) => {
    const [source, target] = [await make(page, unique("來源"), 2, 1), await make(page, unique("目標"), 1, 0, true)];
    for (const [one, red] of [[source, 220], [target, 30]] as const) {
      const answer = await page.request.put(`${API}/models/${one.id}/cover?expected_revision=${one.revision}`, { headers: { ...origin(page), "Content-Type": "image/png" }, data: picture(red).buffer });
      expect(answer.status(), await answer.text()).toBe(200);
    }
    const photo = (await stored(page, source.id))?.cover;
    await page.goto(`/models/${source.id}/merge`);
    await page.getByRole("searchbox").fill(target.model_name);
    await page.getByRole("button", { name: `選擇 Toyota ${target.model_name}` }).click();
    await expect(button(page, "確認合併")).toBeEnabled();
    await page.getByRole("radio", { name: "來源的照片" }).check();
    await expect(button(page, "確認合併")).toBeDisabled();
    await button(page, "預覽影響").click();
    await expect(button(page, "確認合併")).toBeEnabled();
    await shoot(page, "merge-preview-night-zh", true);
    await accessible(page);
    await button(page, "確認合併").click();
    const question = page.getByRole("alertdialog");
    await question.getByRole("checkbox").check();
    await button(question, "確認合併").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${target.model_name}` })).toBeVisible();
    const merged = await stored(page, target.id);
    expect(figures(merged)).toEqual([3, 1, true]);
    expect(JSON.stringify(merged?.cover)).toContain((JSON.stringify(photo).match(/[0-9a-f]{64}/) ?? ["none"])[0]);
    expect(await stored(page, source.id)).toBeNull();
  });
  test("modified units move to a new customized item, and more of them to the same one", async ({ page }) => {
    const item = await make(page, unique("改裝"), 3);
    await page.goto(`/models/${item.id}/customize`);
    await page.getByRole("textbox", { name: /改裝品牌/ }).or(page.getByRole("combobox", { name: /改裝品牌/ })).fill("RE Amemiya");
    await button(page, "預覽影響").click();
    const same = page.getByRole("checkbox", { name: /我已比較/ });
    await expect(page.getByRole("heading", { name: "轉移的影響" })).toBeVisible();
    if (await same.isVisible()) await same.check();
    await shoot(page, "customize-preview-night-zh", true);
    await button(page, "確認轉移").click();
    await button(page.getByRole("alertdialog"), "確認轉移").click();
    await expect(page.getByText("已轉移到改裝品項。")).toBeVisible();
    const made = (await named(page, item.model_name)).find((one) => one.is_customized);
    expect([figures(await stored(page, item.id)), figures(made ?? null), made?.tuner]).toEqual([[2, 0, false], [1, 0, false], "RE Amemiya"]);
    await page.goto(`/models/${item.id}/customize`);
    await page.getByRole("radio", { name: "既有改裝品項" }).check();
    await page.getByRole("searchbox").fill(item.model_name);
    await page.locator(".picker li").filter({ hasText: item.model_name }).getByRole("button", { disabled: false }).click();
    await button(page, "預覽影響").click();
    await button(page, "確認轉移").click();
    await button(page.getByRole("alertdialog"), "確認轉移").click();
    await expect.poll(async () => figures(await stored(page, made?.id ?? ""))).toEqual([2, 0, false]);
  });
});

test.describe("conflicts with the real server", () => {
  test.use({ expectedErrors: [/\b(409|404)\b/] });
  test("an edit does not overwrite a newer revision", async ({ page }) => {
    const item = await make(page, unique("衝突"), 1, 0, false, { color: "黃" });
    await page.goto(`/models/${item.id}/edit`);
    await page.getByRole("button", { name: /詳細規格/ }).click();
    await page.getByRole("textbox", { name: "顏色" }).fill("紅");
    await elsewhere(page, item, { color: "藍", edition: "他處版本" });
    await button(page, "儲存").click();
    await expect(page.getByText("資料已在其他地方更新")).toBeVisible();
    await expect(button(page, "儲存")).toBeDisabled();
    expect((await stored(page, item.id))?.color).toBe("藍");
    await button(page, "讀取目前資料").click();
    await expect(page.getByText("這些欄位在其他地方也改過")).toBeVisible();
    await expect(page.getByRole("textbox", { name: "顏色" })).toHaveValue("紅");
    await shoot(page, "form-conflict-night-zh", true);
    await button(page, "儲存").click();
    await expect(page.getByRole("heading", { level: 1, name: `Toyota ${item.model_name}`, exact: true })).toBeVisible();
    expect(await stored(page, item.id)).toMatchObject({ color: "紅", edition: "他處版本" });
  });
  test("a merge whose items changed after the preview is refused and previewed again", async ({ page }) => {
    const [source, target] = [await make(page, unique("舊預覽甲"), 2), await make(page, unique("舊預覽乙"), 1)];
    await page.goto(`/models/${source.id}/merge`);
    await page.getByRole("searchbox").fill(target.model_name);
    await page.getByRole("button", { name: `選擇 Toyota ${target.model_name}` }).click();
    await expect(button(page, "確認合併")).toBeEnabled();
    await elsewhere(page, target, { color: "白" });
    await button(page, "確認合併").click();
    await page.getByRole("alertdialog").getByRole("checkbox").check();
    await button(page.getByRole("alertdialog"), "確認合併").click();
    await expect(page.getByText(/資料已在其他地方更新|需要重新預覽並確認/)).toBeVisible();
    expect(figures(await stored(page, source.id))).toEqual([2, 0, false]);
    expect(figures(await stored(page, target.id))).toEqual([1, 0, false]);
    // The old confirmation is gone. With a fresh preview the merge goes through and keeps the change from elsewhere.
    await expect(button(page, "確認合併")).toBeDisabled();
    const read = button(page, "讀取目前資料");
    if (await read.isVisible()) await read.click();
    await button(page, "預覽影響").click();
    await button(page, "確認合併").click();
    await page.getByRole("alertdialog").getByRole("checkbox").check();
    await button(page.getByRole("alertdialog"), "確認合併").click();
    await expect(page).toHaveURL(new RegExp(`/models/${target.id}$`));
    const merged = await stored(page, target.id);
    expect([figures(merged), merged?.color]).toEqual([[3, 0, false], "白"]);
  });
});

/**
 * B03-01 with the real server: the write is stored, and only its answer is damaged on the way back. Whatever is wrong
 * with the answer, nothing is sent again before the current data has been read.
 */
const DAMAGE: [string, (route: Route, answer: Awaited<ReturnType<Route["fetch"]>>) => Promise<void>][] = [
  ["the connection is lost", (route) => route.abort("connectionreset")],
  ["the answer is not JSON", (route) => route.fulfill({ status: 200, contentType: "application/json", body: "{" })],
  ["a proxy answers with a page", (route) => route.fulfill({ status: 502, contentType: "text/html", body: "<h1>Bad gateway</h1>" })],
  ["a refusal has no readable code", (route) => route.fulfill({ status: 409, contentType: "application/json", body: "{}" })],
  ["a gateway promises that nothing was stored", (route) => route.fulfill({ status: 502, json: { error: { code: "BAD_GATEWAY", message: "x", details: { outcome: "not_committed" } } } })],
  ["a refusal has a code that DCMS does not have", (route) => route.fulfill({ status: 409, json: { error: { code: "PROXY_REFUSED", message: "x", details: {} } } })],
  ["the success is not an item", (route) => route.fulfill({ status: 200, json: { ok: true } })],
  ["the item is cut short", (route) => route.fulfill({ status: 200, json: { id: "7", revision: "2", model_name: "x", collection: { owned_quantity: 2 } } })],
  ["the refusal belongs to another route", (route) => route.fulfill({ status: 409, json: { error: { code: "IMPORT_SESSION_CONSUMED", message: "x", details: {} } } })],
  ["the item has a bad timestamp", async (route, answer) => {
    const stored = (await answer.json()) as Item;
    await route.fulfill({ status: 200, json: { ...stored, updated_at: "0" } });
  }],
  ["the purchase refusal has malformed validation details", (route) => route.fulfill({
    status: 422, json: { error: {
      code: "VALIDATION_ERROR", message: "Some values are not valid.",
      details: { fields: [{ loc: ["body", "quantity"], type: "greater_than_equal", limits: { ge: "1" } }] },
    } },
  })],
  ["the success is empty", (route) => route.fulfill({ status: 204 })],
];
test.describe("unknown outcomes with the real server (B03-01)", () => {
  test.use({ expectedErrors: [/Failed to load resource/] });
  for (const [what, damage] of DAMAGE)
    test(`${what} after a purchase was stored`, async ({ page }) => {
      const item = await make(page, unique("未知"), 1);
      let sent = 0;
      await page.route(`**${API}/models/${item.id}/purchase`, async (route) => {
        sent += 1;
        const answer = await route.fetch();
        expect(answer.status()).toBe(200);
        await damage(route, answer);
      });
      await page.goto(`/models/${item.id}`);
      await button(actions(page), "購買並加入收藏").click();
      const dialog = page.getByRole("dialog");
      await button(dialog, "確認加入收藏").click();
      await expect(dialog.getByText("無法確認是否已儲存")).toBeVisible();
      await expect(button(dialog, "確認加入收藏")).toBeDisabled();
      // Closing and opening again does not get around it.
      await button(dialog, "取消").click();
      await button(actions(page), "購買並加入收藏").click();
      await expect(button(dialog, "確認加入收藏")).toBeDisabled();
      await button(dialog, "讀取目前資料").click();
      await expect(dialog.getByText(/很可能已經生效/)).toBeVisible();
      if (what === "the connection is lost") await shoot(page, "unknown-outcome-night-zh");
      expect(sent).toBe(1);
      expect(figures(await stored(page, item.id))).toEqual([2, 0, false]);
    });
  test("a new item that was stored without an answer is found, not created twice", async ({ page }) => {
    const name = unique("未知新增");
    let sent = 0;
    await page.route(`**${API}/models`, async (route) => {
      if (route.request().method() !== "POST") return route.continue();
      sent += 1;
      expect((await route.fetch()).status()).toBe(201);
      return route.abort("connectionreset");
    });
    await fillNew(page, name);
    await button(page, "儲存").click();
    await expect(page.getByText("無法確認是否已儲存")).toBeVisible();
    await button(page, "讀取目前資料").click();
    await expect(page.getByText(/資料庫中已有這個品項/)).toBeVisible();
    expect([sent, (await named(page, name)).length]).toEqual([1, 1]);
  });
  test("a merge that was stored without an answer leads to the target", async ({ page }) => {
    const [source, target] = [await make(page, unique("未知來源"), 2), await make(page, unique("未知目標"), 1)];
    await page.route(`**${API}/models/${source.id}/merge`, async (route) => {
      expect((await route.fetch()).status()).toBe(200);
      await route.abort("connectionreset");
    });
    await page.goto(`/models/${source.id}/merge`);
    await page.getByRole("searchbox").fill(target.model_name);
    await page.getByRole("button", { name: `選擇 Toyota ${target.model_name}` }).click();
    await button(page, "確認合併").click();
    await page.getByRole("alertdialog").getByRole("checkbox").check();
    await button(page.getByRole("alertdialog"), "確認合併").click();
    await button(page, "讀取目前資料").click();
    await expect(page.getByText(/合併很可能已經完成/)).toBeVisible();
    expect(figures(await stored(page, target.id))).toEqual([3, 0, false]);
  });
  test("a photo that was stored without an answer is not sent again (B04-10)", async ({ page }) => {
    const item = await make(page, unique("未知照片"));
    let sent = 0;
    await page.route("**/cover?expected_revision=*", async (route) => {
      sent += 1;
      expect((await route.fetch()).status()).toBe(200);
      await route.abort("connectionreset");
    });
    await page.goto(`/models/${item.id}`);
    await page.locator("input[type=file]").setInputFiles(picture(150));
    await button(page, "上傳照片").click();
    await expect(page.getByText("無法確認是否已儲存")).toBeVisible();
    await button(page, "讀取目前資料").click();
    await expect(page.getByText(/很可能已經生效/)).toBeVisible();
    await expect(page.getByRole("img", { name: new RegExp(`${item.model_name} 的封面照片`) })).toBeVisible();
    expect(sent).toBe(1);
    expect((await stored(page, item.id))?.cover).not.toBeNull();
  });
  test("a photo that fails after the item was saved is tried again alone (AC-01-24)", async ({ page }) => {
    const name = unique("照片重試");
    let created = 0;
    page.on("request", (request) => {
      if (request.method() === "POST" && request.url().endsWith("/models")) created += 1;
    });
    await page.route("**/cover?expected_revision=*", (route) => route.abort("connectionreset"));
    await fillNew(page, name);
    await page.locator("input[type=file]").setInputFiles(picture(120));
    await button(page, "儲存").click();
    await expect(page.getByText("品項已儲存，照片尚未儲存")).toBeVisible();
    await page.unroute("**/cover?expected_revision=*");
    const read = button(page, "讀取目前資料");
    if (await read.isVisible()) await read.click();
    await page.getByRole("button", { name: /^(上傳照片|我已核對，仍要再執行)$/ }).click();
    const upload = button(page, "上傳照片");
    if (await upload.isVisible()) await upload.click().catch(() => undefined);
    await expect(page.getByRole("img", { name: new RegExp(`${name} 的封面照片`) })).toBeVisible();
    expect(created).toBe(1);
    expect((await named(page, name))[0]?.cover).not.toBeNull();
  });
});

test("changing the language keeps what was typed (TC-L10N-004)", async ({ page }) => {
  await fillNew(page, "Eigener Name 自訂");
  for (const [locale, label] of [["en", "Model name"], ["ja", "車種名"], ["zh-TW", "車款名稱"]] as const) {
    await page.getByRole("combobox", { name: /Language/ }).selectOption(locale);
    await expect(page.getByRole("textbox", { name: new RegExp(label) })).toHaveValue("Eigener Name 自訂");
  }
});

test.describe("a broken photo", () => {
  test.use({ expectedErrors: [/Failed to load resource/] });
  test("can be replaced and removed (AC-01-17)", async ({ page }) => {
    const item = await make(page, unique("壞照片"));
    const answer = await page.request.put(`${API}/models/${item.id}/cover?expected_revision=${item.revision}`, { headers: { ...origin(page), "Content-Type": "image/png" }, data: picture(90).buffer });
    expect(answer.status()).toBe(200);
    await page.route("**/cover?v=*", (route) => route.abort());
    await page.goto(`/models/${item.id}`);
    await expect(page.getByText("照片讀取失敗")).toBeVisible();
    await expect(button(page, "更換照片")).toBeEnabled();
    await button(page, "移除照片").click();
    await button(page.getByRole("alertdialog"), "移除照片").click();
    await expect(page.getByText("尚未設定照片")).toBeVisible();
  });
});

test("the overview leads to a search, a new item and the import", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("searchbox").fill("Skyline GT-R");
  await page.keyboard.press("Enter");
  await expect(page.locator("h1 + [role=status]")).toHaveText("符合 1 項");
  await page.goBack();
  await page.getByRole("link", { name: "新增收藏" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "新增收藏" })).toBeVisible();
  await button(page, "取消").click();
  await page.getByRole("link", { name: "匯入資料" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "匯入與匯出" })).toBeVisible();
});

test("the form works with the keyboard and names each problem", async ({ page }) => {
  await page.goto("/collection/new");
  await page.getByRole("textbox", { name: /車款名稱/ }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText("請修正以下 3 個欄位");
  await page.getByRole("alert").getByRole("link", { name: /模型製造商/ }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("combobox", { name: /模型製造商/ })).toBeFocused();
  await accessible(page);
});

for (const [theme, density, locale] of [["night", "standard", "zh-TW"], ["factory", "compact", "ja"], ["factory", "standard", "en"], ["night", "compact", "en"]] as const)
  test(`all new pages fit and are accessible: ${theme}, ${density}, ${locale}`, async ({ page }) => {
    test.setTimeout(90_000);
    const item = await make(page, unique("Long name に長い名前がある車種・とても長い限定版の模型名稱"), 2, 3, true);
    await look(page, { theme, density, locale });
    const query = `q=${encodeURIComponent(item.model_name)}`;
    const pages = { preorders: `/preorders?${query}`, wishlist: `/wishlist?${query}`, "wishlist-table": `/wishlist?view=table&${query}`, form: "/collection/new", edit: `/models/${item.id}/edit`, detail: `/models/${item.id}`, merge: `/models/${item.id}/merge`, customize: `/models/${item.id}/customize` };
    for (const [name, path] of Object.entries(pages)) {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await accessible(page);
      await shoot(page, `${name}-${theme}-${density}-${locale}`);
      for (const width of [1000, 390, 320]) {
        await page.setViewportSize({ width, height: 800 });
        await fits(page);
      }
    }
  });

for (const [name, path] of [["preorders-list-night-zh", "/preorders"], ["wishlist-garage-night-zh", "/wishlist"]] as const)
  test(`picture: ${name}`, async ({ page }) => {
    await page.goto(path);
    await shoot(page, name);
  });
