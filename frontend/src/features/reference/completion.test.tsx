import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { json, serve, show } from "../../test/helpers.tsx";
import { ImportCompletion } from "../exchange/ImportCompletion.tsx";
import { PreviewRows } from "../exchange/PreviewRows.tsx";
import type { Preview, Row } from "../exchange/importState.ts";

const row = (number: number, status: Row["status"], values: Row["values"]): Row =>
  ({ row: number, status, values, model_id: null, revision: null, matches: [], changes: {}, warnings: [], reasons: [] });

it("asks for new rows that lack a generation or a year and sends what the user picked as fill", async () => {
  const asked: unknown[] = [];
  serve({
    "/api/v1/reference/complete": (_, init) => {
      asked.push(JSON.parse(init.body as string));
      return json({ online: "off", rows: [{ row: 2, candidates: [{ brand: "Mazda", model_name: "RX-7", generation: "FD3S", variant: "Spirit R", source: "local" }] }] });
    },
  });
  const values = { car_brand: "Mazda", model_name: "RX-7" };
  const preview = { rows: [row(2, "new", { ...values, vehicle_variant: "Type RS" }), row(3, "new", { ...values, generation: "FC", vehicle_year: 1985 }), row(4, "update", values)],
    // The user mapped the brand of the file to another entry: that one is looked up.
    classifications: { brands: [{ name: "Mazda", stored_name: "Efini" }] } } as unknown as Preview;
  const change = vi.fn();
  show(<ImportCompletion preview={preview} rows={[]} change={change} />);
  await userEvent.click(screen.getByRole("button", { name: "查詢缺少的車款資料" }));
  await userEvent.selectOptions(await screen.findByRole("combobox"), "世代 FD3S");
  expect(asked).toEqual([{ online: false, rows: [{ row: 2, brand: "Efini", model_name: "RX-7", generation: null }] }]);
  // The variant of the file stays.
  expect(change).toHaveBeenCalledWith(expect.objectContaining({ row: 2, fill: { generation: "FD3S" } }));
});

it("completes the vehicle year of a row that has a generation", async () => {
  const asked: unknown[] = [];
  serve({
    "/api/v1/reference/complete": (_, init) => {
      asked.push(JSON.parse(init.body as string));
      return json({ online: "off", rows: [{ row: 2, candidates: [{ brand: "Honda", model_name: "Civic", generation: "FL5", variant: null, production_start: 2025, production_end: null, source: "local" }] }] });
    },
  });
  const values = { car_brand: "Honda", model_name: "Civic", generation: "FL5" };
  // Row 3 lacks nothing.
  const preview = { rows: [row(2, "new", values), row(3, "new", { ...values, vehicle_year: 1984, vehicle_year_end: 1989 })], classifications: { brands: [] } } as unknown as Preview;
  const change = vi.fn();
  show(<ImportCompletion preview={preview} rows={[]} change={change} />);
  await userEvent.click(screen.getByRole("button", { name: "查詢缺少的車款資料" }));
  await userEvent.selectOptions(await screen.findByRole("combobox"), "車輛年份 2025- (Civic・FL5)");
  expect(asked).toEqual([{ online: false, rows: [{ row: 2, brand: "Honda", model_name: "Civic", generation: "FL5" }] }]);
  expect(change).toHaveBeenCalledWith(expect.objectContaining({ row: 2, fill: { vehicle_year: "2025-" } }));
});

it("keeps a chosen vehicle year in the list, so that it can be taken back", async () => {
  const stored = row(2, "unchanged", { car_brand: "Honda", model_name: "Civic", generation: "FL5", vehicle_year: 2025, vehicle_year_end: 0 });
  const preview = { rows: [stored], classifications: { brands: [] } } as unknown as Preview;
  const choice = { row: 2, action: "import" as const, apply_changes: false, create_distinct: false, accept_numeric: false };
  const change = vi.fn();
  show(<ImportCompletion preview={preview} rows={[{ ...choice, fill: { vehicle_year: "2025-" } }]} change={change} />);
  expect(screen.getByRole("combobox")).toHaveDisplayValue("車輛年份 2025-");
  await userEvent.selectOptions(screen.getByRole("combobox"), "不補全");
  expect(change).toHaveBeenCalledWith(choice);
});

it("shows start and end of a period as one value in the preview", () => {
  const update: Row = {
    ...row(2, "update", { model_name: "MR2", vehicle_year: 1984, vehicle_year_end: 1989 }),
    // The start stays: only the end changes.
    changes: { vehicle_year_end: { from: 0, to: 1989 } },
  };
  const preview = { rows: [update], summary: {} } as unknown as Preview;
  show(<PreviewRows preview={preview} strategy="incremental" rows={[]} change={vi.fn()} />);
  expect(screen.getByText("1984- → 1984-1989")).toBeInTheDocument();
  expect(screen.getByText("1984-1989")).toBeInTheDocument();
  expect(screen.queryByText("車輛年份（結束）")).not.toBeInTheDocument();
});
