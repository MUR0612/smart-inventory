import { readFile } from "node:fs/promises";
import { accessible, expect, fits, look, type Look, settled, shoot, test, WORKSPACES } from "./fixtures.ts";

const LONG = "RX-7 Spirit R Type A 最終生產紀念仕様";

test.describe("shell @core", () => {
  test("seven routes open from the menu, survive a reload and take the focus", async ({ page }) => {
    await page.goto("/");
    for (const [path, title] of [...WORKSPACES.slice(1), ...WORKSPACES.slice(0, 1)]) {
      await page.getByRole("button", { name: "選單" }).click();
      const menu = page.getByRole("dialog", { name: "導覽選單" });
      await menu.getByRole("link", { name: title }).click();
      await expect(menu).toHaveCount(0);
      const heading = page.getByRole("heading", { level: 1, name: title });
      await expect(heading).toBeFocused();
      await expect(page).toHaveTitle(`${title} — DCMS`);
      expect(new URL(page.url()).pathname).toBe(path);
      await page.reload();
      await expect(heading).toBeVisible();
    }
  });
  test("the menu is a keyboard dialog that marks the current page", async ({ page }) => {
    await page.goto("/catalog");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "跳到主要內容" })).toBeFocused();
    await page.keyboard.press("Tab");
    const trigger = page.getByRole("button", { name: "選單" });
    await expect(trigger).toBeFocused();
    await page.keyboard.press("Enter");
    const menu = page.getByRole("dialog", { name: "導覽選單" });
    await expect(menu.getByRole("link", { name: "基礎資料" })).toHaveAttribute("aria-current", "page");
    // The page behind is inert: the focus stays in the menu, or in the browser itself (body).
    for (let step = 0; step < 12; step += 1) {
      await page.keyboard.press("Tab");
      expect(await page.evaluate(() => document.activeElement === document.body || document.activeElement?.closest("dialog") !== null)).toBe(true);
    }
    await page.keyboard.press("Escape");
    await expect(menu).toHaveCount(0);
    await expect(trigger).toBeFocused();
  });
  test("an unknown address says so, and an unknown API path is never a page", async ({ page, request }) => {
    await page.goto("/nope");
    await expect(page.getByRole("heading", { level: 1, name: "找不到頁面" })).toBeVisible();
    const answer = await request.get("/api/v1/nope", { headers: { Accept: "text/html" } });
    expect([answer.status(), answer.headers()["content-type"]]).toEqual([404, "application/json"]);
    expect((await request.get("/assets/nope.js", { headers: { Accept: "text/html" } })).status()).toBe(404);
  });
  test("the page and its files carry the security headers", async ({ request }) => {
    const home = await request.get("/", { headers: { Accept: "text/html" } });
    const html = await home.text();
    expect(home.headers()["content-security-policy"]).toContain("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'");
    expect(home.headers()["cache-control"]).toBe("no-cache");
    expect(html).not.toMatch(/<script(?![^>]*\ssrc=)|<style|\sstyle=|data:|https?:/);
    const script = /src="(\/assets\/[^"]+)"/.exec(html)?.[1] ?? "";
    expect((await request.get(script)).headers()["cache-control"]).toContain("immutable");
  });
});

test.describe("real data @core", () => {
  test("the overview shows what the API says", async ({ page, request }) => {
    const said = (await (await request.get("/api/v1/overview?include_distributions=true")).json()) as {
      owned_quantity_total: number;
      wishlist_item_count: number;
      owned_distribution: { scales: { scale_denominator: number | null; owned_quantity: number }[]; car_brands: unknown[] };
    };
    await page.goto("/");
    const figures = page.locator(".strip > div");
    await expect(figures.nth(0)).toContainText(String(said.owned_quantity_total));
    await expect(figures.nth(3)).toContainText(String(said.wishlist_item_count));
    await expect(page.locator(".recent > li")).toHaveCount(3);
    await page.getByRole("tab", { name: "比例" }).click();
    await expect(page.locator(".bars li")).toHaveText(
      said.owned_distribution.scales.map((entry) => `${entry.scale_denominator === null ? "未知" : `1:${entry.scale_denominator}`}${entry.owned_quantity} 台`),
    );
  });
  test("covers are read with their digest, and an unreadable one gives way to the plate", async ({ page }) => {
    await page.goto("/collection?view=garage&q=Skyline");
    const picture = page.getByRole("img", { name: "Nissan Skyline GT-R 的封面照片" });
    await expect(picture).toHaveAttribute("src", /\/api\/v1\/models\/\d+\/cover\?v=[0-9a-f]{64}$/);
    await expect.poll(() => picture.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(100);
  });
  test("search, brand, tuning brand, sorting and pages are done by the server", async ({ page }) => {
    await page.goto("/collection?size=25");
    const count = page.locator("h1 + [role=status]");
    await expect(page.getByText("第 1 / 2 頁")).toBeVisible();
    await page.getByRole("button", { name: "下一頁" }).click();
    await expect(page.getByText("第 2 / 2 頁")).toBeVisible();
    await page.getByRole("combobox", { name: "改裝品牌" }).selectOption("Liberty Walk");
    await expect(count).toHaveText("符合 3 項");
    await expect(page.getByText("第 1 / 1 頁")).toBeVisible();
    await page.getByRole("combobox", { name: "真車品牌" }).selectOption({ label: "Nissan" });
    await expect(count).toHaveText("符合 2 項");
    await page.getByRole("button", { name: "Garage" }).click();
    await expect(page.locator(".garage-card")).toHaveCount(2);
    await page.reload();
    await expect(page.locator(".garage-card")).toHaveCount(2);
    await page.getByRole("button", { name: "表格" }).click();
    await page.getByRole("button", { name: "清除篩選" }).click();
    await page.getByRole("searchbox").fill("最終生產");
    await expect(count).toHaveText("符合 1 項");
    await page.getByRole("button", { name: "清除篩選" }).click();
    await expect(page.getByRole("searchbox")).toHaveValue("");
    await page.getByRole("table").getByRole("button", { name: "車款名稱" }).click();
    await expect(page.getByRole("columnheader", { name: /車款名稱/ })).toHaveAttribute("aria-sort", "ascending");
    await expect(page.getByRole("row").nth(1)).toContainText("180SX");
  });
  test("the preview returns the focus, and back closes it", async ({ page }) => {
    await page.goto("/collection?size=25&sort=model_name&direction=asc");
    const link = page.getByRole("table").getByRole("link", { name: LONG });
    await link.focus();
    await page.keyboard.press("Enter");
    const preview = page.getByRole("dialog", { name: "快速預覽" });
    await expect(preview.getByText("Kyosho")).toBeVisible();
    await expect(preview.getByText("<b>展示櫃</b> & 備註 ｶﾅ")).toBeVisible(); // stored text is only ever text
    const language = page.getByRole("dialog").getByRole("combobox", { name: /Language/ });
    await language.selectOption("en");
    await expect(page.getByRole("dialog").getByText("Full details")).toBeVisible();
    await language.selectOption("zh-TW");
    await page.keyboard.press("Escape");
    await expect(preview).toHaveCount(0);
    await expect(link).toBeFocused();
    expect(new URL(page.url()).search).toBe("?sort=model_name&direction=asc&size=25");
    await link.click();
    await preview.getByRole("link", { name: "完整詳情" }).click();
    await expect(page.getByRole("heading", { level: 1, name: `Mazda ${LONG}` })).toBeFocused();
    await page.getByRole("button", { name: "返回列表" }).click();
    await expect(preview).toBeVisible();
    await page.goBack();
    await expect(preview).toHaveCount(0);
    await expect(link).toBeVisible();
  });
  test("an item that does not exist is an error, not an empty page", async ({ page }) => {
    await page.goto("/collection?item=999999");
    await expect(page.getByRole("dialog").getByRole("alert")).toContainText("找不到這個模型");
  });
  test.use({ expectedErrors: [/404/] });
});

test("a slower answer to an earlier query does not replace the newer one", async ({ page }) => {
  await page.goto("/collection");
  await settled(page);
  let late = false;
  await page.route(/\/api\/v1\/models\?.*q=Nis/, async (route) => {
    await new Promise((done) => setTimeout(done, 1500));
    late = true;
    await route.continue().catch(() => undefined);
  });
  await page.getByRole("searchbox").fill("Nis");
  await page.waitForRequest(/q=Nis/);
  await page.getByRole("searchbox").fill("Skyline GT-R");
  const count = page.locator("h1 + [role=status]");
  await expect(count).toHaveText("符合 1 項");
  await expect.poll(() => late).toBe(true);
  await page.waitForTimeout(300);
  await expect(count).toHaveText("符合 1 項");
});

test("languages keep the place, the list and the text of the owner", async ({ page }) => {
  await page.goto("/collection?tuner=HKS&view=garage");
  await expect(page.locator(".garage-card")).toHaveCount(1);
  for (const [locale, title] of [["en", "Collection"], ["ja", "コレクション"], ["zh-TW", "我的收藏"]] as const) {
    await page.getByRole("combobox", { name: /Language/ }).selectOption(locale);
    await expect(page.getByRole("heading", { level: 1, name: title, exact: true })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", locale);
    await expect(page.locator(".garage-card")).toHaveCount(1);
    expect(new URL(page.url()).search).toBe("?tuner=HKS&view=garage");
  }
  await page.reload(); // leaving a page is when a router stores positions
  const stored = await page.evaluate(() => [Object.keys(localStorage), Object.keys(sessionStorage), localStorage.getItem("dcms.preferences")]);
  expect(stored[0]).toEqual(["dcms.preferences"]);
  expect(stored[1]).toEqual([]);
  expect(stored[2]).toBe('{"theme":"night","density":"standard","locale":"zh-TW"}');
  expect(JSON.stringify(stored)).not.toContain("HKS");
});

test("preferences come back after a reload and can be reset", async ({ page }) => {
  await page.goto("/settings");
  await page.getByRole("radio", { name: /Factory Racing/ }).check();
  await page.getByRole("radio", { name: "精簡" }).check();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "factory");
  await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
  await expect(page.getByText("符合目前版本")).toBeVisible();
  await page.getByRole("button", { name: "還原預設" }).click();
  await expect(page.getByText("已還原預設值。")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
});

test.describe("failures", () => {
  test.use({ expectedErrors: [/Failed to load resource/] });
  test("loading, no connection and a broken photo each look like what they are", async ({ page }) => {
    let answer = false;
    await page.route("**/api/v1/overview?**", async (route) => {
      if (!answer) await new Promise((done) => setTimeout(done, 1200));
      await route.abort("connectionrefused");
    });
    await page.goto("/");
    await expect(page.getByText("載入中…")).toBeVisible();
    await page.screenshot({ path: `${process.env.DCMS_E2E_EVIDENCE ?? "."}/screenshots/state-loading.png` });
    answer = true;
    await expect(page.getByRole("alert")).toContainText("無法連線到 DCMS");
    await expect(page.locator(".strip")).toHaveCount(0);
    await page.unroute("**/api/v1/overview?**");
    await page.getByRole("button", { name: "重新讀取" }).click();
    await expect(page.locator(".strip")).toBeVisible();

    await page.route("**/cover?v=*", (route) => route.abort());
    await page.goto("/collection?view=garage&q=Skyline GT-R");
    await expect(page.getByText("照片讀取失敗")).toBeVisible();
    await shoot(page, "state-broken-photo");
  });
});

test("a file can be saved under the security policy", async ({ page }) => {
  await page.goto("/settings");
  // The page that exports comes with Batch 04. This does what saveFile() in src/api/client.ts does, in the real page.
  const [saved] = await Promise.all([
    page.waitForEvent("download"),
    page.evaluate(async () => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await (await fetch("/api/v1/imports/template")).blob());
      link.download = "template.xlsx";
      link.click();
    }),
  ]);
  expect((await readFile(await saved.path())).subarray(0, 2).toString()).toBe("PK");
});

for (const width of [320, 390, 768, 1280, 1920]) {
  test(`nothing is wider than a window of ${width} pixels, in any language`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const locale of ["zh-TW", "en", "ja"] as const) {
      for (const path of ["/", "/collection", "/collection?view=garage", "/catalog", "/settings", "/exchange"]) {
        await page.goto(path);
        await page.getByRole("combobox", { name: /Language/ }).first().selectOption(locale);
        await settled(page);
        await fits(page);
      }
    }
  });
}

for (const density of ["standard", "compact"] as const) {
  test(`long names stay inside a garage card, clear of the stripe (${density})`, async ({ page }) => {
    await look(page, { density });
    for (const width of [320, 1000, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/collection?view=garage&size=100");
      await expect(page.locator(".garage-card").first()).toBeVisible();
      const overlaps = await page.locator(".plate").evaluateAll((plates) =>
        plates.flatMap((plate) => {
          const box = (part: string) => (plate.querySelector(part) as HTMLElement).getBoundingClientRect();
          const [name, stripe, foot, top] = [box(".plate-name b"), box(".plate-stripe"), box(".plate-foot"), box(".plate-top")];
          const range = document.createRange();
          range.selectNodeContents(plate.querySelector(".plate-name b") as HTMLElement);
          const right = Math.min(name.right, Math.max(...Array.from(range.getClientRects(), (line) => line.right)));
          const wrong = right > stripe.left || name.bottom > foot.top || name.top < top.bottom - 1;
          return wrong ? [plate.textContent] : [];
        }),
      );
      expect(overlaps, `window of ${width}`).toEqual([]);
    }
  });
}

for (const theme of ["night", "factory"] as const) {
  test(`automatic accessibility rules, ${theme}`, async ({ page }) => {
    test.setTimeout(60_000);
    await look(page, { theme });
    for (const path of ["/", "/collection", "/collection?view=garage", "/collection?q=nothing-like-this", "/catalog", "/exchange", "/settings", "/nope"]) {
      await page.goto(path);
      await accessible(page);
    }
    await page.getByRole("button", { name: "選單" }).click();
    await accessible(page);
    await page.goto("/collection?q=Skyline GT-R");
    await page.getByRole("table").getByRole("link").first().click();
    await expect(page.getByRole("dialog").getByText("Tarmac Works").or(page.getByRole("dialog").getByText("Mini GT")).first()).toBeVisible();
    await accessible(page);
  });
}

const LOOKS: [string, string, Look, boolean?][] = [
  ["overview-night-zh", "/", {}, true],
  ["overview-factory-en", "/", { theme: "factory", locale: "en" }, true],
  ["overview-night-ja", "/", { locale: "ja" }, true],
  ["collection-table-night-standard-zh", "/collection?size=25", {}],
  ["collection-table-factory-compact-ja", "/collection?size=25", { theme: "factory", density: "compact", locale: "ja" }],
  ["collection-garage-night-zh", "/collection?view=garage&size=25", {}, true],
  ["collection-garage-factory-compact-en", "/collection?view=garage&size=25", { theme: "factory", density: "compact", locale: "en" }],
  ["catalog-night-zh", "/catalog", {}],
  ["settings-night-zh", "/settings", {}],
  ["settings-factory-en", "/settings", { theme: "factory", locale: "en" }],
  ["pending-factory-ja", "/exchange", { theme: "factory", locale: "ja" }],
];
for (const [name, path, preferences, full] of LOOKS) {
  test(`picture: ${name}`, async ({ page }) => {
    await look(page, preferences);
    await page.goto(path);
    await shoot(page, name, full);
  });
}

test("pictures: menu, preview, details and a narrow window", async ({ page }) => {
  await page.goto("/collection?view=garage&q=Skyline GT-R");
  await page.getByRole("button", { name: "選單" }).click();
  await shoot(page, "navigation-night-zh");
  await page.keyboard.press("Escape");
  await page.locator(".garage-card a").first().click();
  await expect(page.getByRole("dialog").getByRole("img")).toBeVisible();
  await shoot(page, "preview-night-zh");
  await page.getByRole("link", { name: "完整詳情" }).click();
  await shoot(page, "detail-night-zh", true);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/collection?view=garage");
  await shoot(page, "narrow-garage-night-zh");
});
