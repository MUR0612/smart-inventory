import { screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { translator } from "../../i18n/i18n.ts";
import { json, serve, showApp } from "../../test/helpers.tsx";

const { t } = translator("zh-TW");

test("shows CLI recovery guidance alongside API system information", async () => {
  const asked = serve({
    "/api/v1/system/version": () => json({ app: "synthetic-version", api: "v1" }),
    "/api/v1/system/health": () => json({ status: "ok", checks: { schema_version: 42 } }),
  });
  showApp("/settings");
  expect(await screen.findByText("synthetic-version")).toBeVisible();
  expect(screen.getByText(/42/)).toBeVisible();
  const section = screen.getByRole("heading", { name: t("settings.backup") }).closest("section");
  if (!section) throw new Error("Expected the backup section");
  const backup = within(section);
  for (const command of [
    "backup --output ../dcms-backups",
    "restore --input ../dcms-backups/<package>.zip --output ../dcms-backups",
    "switch <volume> --confirm",
    "resume",
    "status",
  ]) {
    expect(backup.getByText(`python scripts/dcms_backup.py ${command}`, { exact: false })).toBeVisible();
  }
  expect(backup.getByText(t("settings.backupPackage"))).toBeVisible();
  expect(backup.getByText(t("settings.backupHistory"))).toBeVisible();
  expect(backup.getByText(t("settings.backupReload"))).toBeVisible();
  expect(backup.getAllByRole("button")).toEqual([backup.getByRole("button", { name: t("settings.reloadPage") })]);
  expect(asked.every((request) => request.startsWith("GET "))).toBe(true);
});
