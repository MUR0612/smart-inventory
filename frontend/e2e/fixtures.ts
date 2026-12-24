import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test as base } from "@playwright/test";

/**
 * Kaspersky on the owner's computer adds its own script to every HTTP page on its way to the browser. DCMS does not
 * send it: "the page and its files carry the security headers" checks what the server really answers.
 */
const ANTIVIRUS = /^https?:\/\/[a-z]+\.kis\.v2\.scr\.kaspersky-labs\.com\//;

/** Every test fails on a request to another origin, a refused resource (CSP) or an error in the console. */
export const test = base.extend<{ expectedErrors: RegExp[]; watch: undefined }>({
  expectedErrors: [[], { option: true }],
  watch: [
    async ({ page, baseURL, expectedErrors }, use) => {
      const problems: string[] = [];
      page.on("request", (request) => {
        const { protocol, origin } = new URL(request.url());
        if (protocol !== "blob:" && origin !== baseURL && !ANTIVIRUS.test(request.url())) problems.push(`external request: ${request.url()}`);
      });
      page.on("console", (message) => {
        if (message.type() === "error" && !ANTIVIRUS.test(message.location().url) && !expectedErrors.some((known) => known.test(message.text()))) problems.push(message.text());
      });
      page.on("pageerror", (error) => problems.push(String(error)));
      await use(undefined);
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

export const WORKSPACES: [string, string][] = [
  ["/", "收藏總覽"],
  ["/collection", "我的收藏"],
  ["/preorders", "預購管理"],
  ["/wishlist", "願望清單"],
  ["/catalog", "基礎資料"],
  ["/exchange", "匯入與匯出"],
  ["/settings", "系統設定"],
];

export interface Look {
  theme?: "night" | "factory";
  density?: "standard" | "compact";
  locale?: "zh-TW" | "en" | "ja";
}

export async function look(page: Page, preferences: Look): Promise<void> {
  await page.addInitScript((value) => localStorage.setItem("dcms.preferences", value), JSON.stringify(preferences));
}

export async function settled(page: Page): Promise<void> {
  await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
  // Taking a picture leaves an empty style="" on the search field; that is Playwright, not the page.
  await expect(page.locator('#root [style]:not([style=""])'), "inline styles").toHaveCount(0);
  // Pictures that are in view or near it; the others wait for scrolling.
  await page.waitForLoadState("networkidle");
}

export async function shoot(page: Page, name: string, fullPage = false): Promise<void> {
  await settled(page);
  await page.screenshot({ path: `${process.env.DCMS_E2E_EVIDENCE ?? "test-results"}/screenshots/${name}.png`, fullPage });
}

export async function accessible(page: Page): Promise<void> {
  await settled(page);
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.target.join(" ")).join(", ")}`)).toEqual([]);
}

/** The page itself never scrolls sideways; only a wide table does, inside its own frame. */
export async function fits(page: Page): Promise<void> {
  const wider = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(wider, "pixels wider than the window").toBeLessThanOrEqual(0);
}
