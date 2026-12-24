import { expect, test } from "./fixtures.ts";

/** The development server in front of the same stack. DCMS_E2E_URL is its own address here. */
test("the proxy lets this page through and leaves foreign origins to the server", async ({ request, baseURL }) => {
  const post = (headers: Record<string, string>) => request.post("/api/v1/tags", { headers, data: { name: " " } });
  expect((await request.get("/api/v1/system/health")).status()).toBe(200);
  expect((await post({ Origin: baseURL ?? "", "Sec-Fetch-Site": "same-origin" })).status()).toBe(422); // accepted, then refused as blank
  for (const headers of [
    { Origin: "https://evil.example", "Sec-Fetch-Site": "cross-site" },
    { Origin: "https://evil.example" },
    { Origin: "http://localhost:5173" },
    {},
  ] as Record<string, string>[])
    expect((await post(headers)).status(), JSON.stringify(headers)).toBe(403);
});

test("the shared states of a write lead to one safe next step", async ({ page }) => {
  await page.goto("/dev/states");
  const attempt = async (result: string) => {
    await page.getByRole("radio", { name: result }).check();
    await page.getByRole("button", { name: "確認", exact: true }).click();
    const dialog = page.getByRole("alertdialog");
    const confirm = dialog.getByRole("button", { name: "確認" });
    await expect(confirm).toBeDisabled();
    await dialog.getByRole("checkbox").check();
    await confirm.click();
    await expect(dialog.getByRole("button", { name: "處理中…" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveCount(0);
  };
  await attempt("success");
  await expect(page.getByText("已儲存。")).toBeVisible();
  await attempt("confirmation");
  await expect(page.getByRole("alert").filter({ hasText: "需要重新預覽並確認" }).first()).toBeVisible();
  await attempt("conflict");
  await expect(page.getByText("資料已在其他地方更新")).toBeVisible();
  await expect(page.getByRole("button", { name: "確認", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "讀取目前資料" }).click();
  await expect(page.getByRole("button", { name: "確認", exact: true })).toBeEnabled();
  await attempt("unknown");
  await expect(page.getByText("無法確認是否已儲存")).toBeVisible();
  await page.screenshot({ path: `${process.env.DCMS_E2E_EVIDENCE ?? "."}/screenshots/dev-states-simulated.png`, fullPage: true });
});
