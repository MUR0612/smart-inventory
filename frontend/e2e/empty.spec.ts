import { expect, shoot, test, WORKSPACES } from "./fixtures.ts";

test("an empty database is shown as empty, not as zeros or a failure", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("尚無收藏")).toBeVisible();
  await expect(page.getByText("收藏總數")).toHaveCount(0);
  await shoot(page, "state-empty-overview");
  await page.goto("/collection");
  await expect(page.getByText("目前沒有持有中的模型")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.goto("/catalog?area=tags");
  await expect(page.getByText("目前沒有資料。")).toBeVisible();
  await page.getByRole("tab", { name: "國家" }).click();
  await expect(page.getByRole("cell", { name: "日本", exact: true })).toBeVisible();
});

test("every workspace opens without data", async ({ page }) => {
  for (const [path, title] of WORKSPACES) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
  }
});
