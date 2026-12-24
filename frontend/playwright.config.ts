import { defineConfig } from "@playwright/test";

/** Started by scripts/run_frontend_tests.py, which gives the address of a disposable stack with synthetic data. */
const baseURL = process.env.DCMS_E2E_URL;
if (!baseURL) throw new Error("run: python scripts/run_frontend_tests.py");
const evidence = process.env.DCMS_E2E_EVIDENCE ?? "test-results";

export default defineConfig({
  testDir: "e2e",
  outputDir: `${evidence}/failures-${process.env.DCMS_E2E_PHASE ?? "e2e"}`,
  fullyParallel: true,
  forbidOnly: true,
  retries: 0,
  workers: 6,
  timeout: 30_000,
  expect: { timeout: 7_000 },
  reporter: [["list"], ["json", { outputFile: `${evidence}/${process.env.DCMS_E2E_PHASE ?? "e2e"}.json` }]],
  use: { baseURL, locale: "zh-TW", viewport: { width: 1440, height: 900 }, screenshot: "only-on-failure" },
  // The browsers of this computer; nothing is downloaded. Both are Chromium: Firefox and WebKit are not covered.
  projects: [
    { name: "chrome", use: { channel: "chrome" } },
    { name: "edge", use: { channel: "msedge" }, grep: /@core/ },
  ],
});
