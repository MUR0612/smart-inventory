import { expect, shoot, test } from "./fixtures.ts";

test.use({ expectedErrors: [/503/] });

/** The database container is stopped for this file. */
test("a stopped database is a failure on every page, never an empty collection", async ({ page }) => {
  for (const path of ["/", "/collection", "/catalog"]) {
    await page.goto(path);
    await expect(page.getByRole("alert").filter({ hasText: "資料庫目前無法使用" })).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/尚無收藏|目前沒有持有中的模型|目前沒有資料|符合 0 項/)).toHaveCount(0);
    if (path === "/") await shoot(page, "state-error-database-stopped");
  }
  await page.goto("/settings");
  await expect(page.getByText("未就緒").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("radio", { name: /Factory Racing/ })).toBeEnabled();
});
