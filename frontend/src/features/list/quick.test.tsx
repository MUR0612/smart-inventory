import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { item, json, page, refusal, serve, showApp } from "../../test/helpers.tsx";
import { quickChoices } from "./QuickBrands.tsx";

const all = Array.from({ length: 12 }, (_none, index) => ({ value: String(index), name: `Brand ${index}`, count: index }));

it("shows the pinned brands, or those with the most records, and always the chosen ones", () => {
  expect(quickChoices(all, [], []).map(({ value }) => value)).toEqual(["11", "10", "9", "8", "7", "6", "5", "4"]);
  expect(quickChoices(all, ["2", "gone", "1"], ["0"]).map(({ value }) => value)).toEqual(["2", "1", "0"]);
  expect(quickChoices([], [], ["HKS"])).toEqual([{ value: "HKS", name: "HKS", count: 0 }]); // an address can name it
});

it("keeps quick buttons, menu and chips in step, sends every tuning brand, and stores no tuning brand", async () => {
  const asked = serve({
    "/api/v1/models": () => json(page([item("1")])),
    "/api/v1/car-brands": () => json({ items: [{ id: 1, name: "Mazda", origin_country_id: null, model_count: 3 }], total: 1 }),
    "/api/v1/tuners": () => json({ items: [{ name: "HKS", model_count: 1 }, { name: "RE Amemiya", model_count: 2 }], total: 2 }),
    "/api/v1/manufacturers": () => json({ items: [], total: 0 }),
    "/api/v1/tags": () => json({ items: [], total: 0 }),
    "/api/v1/countries": () => json({ items: [], total: 0 }),
  });
  const router = showApp("/collection?page=3");
  const tuning = await screen.findByRole("group", { name: "改裝品牌" });
  await userEvent.click(await within(tuning).findByRole("button", { name: "HKS" }));
  expect(router.state.location.search).toBe("?tuner=HKS"); // and back on page 1
  await waitFor(() => expect(screen.getByRole("combobox", { name: "改裝品牌" })).toHaveValue("HKS"));
  await userEvent.click(within(tuning).getByRole("button", { name: "全部 2 個" }));
  const panel = screen.getByRole("dialog", { name: "全部改裝品牌" });
  await userEvent.click(within(panel).getByRole("button", { name: "RE Amemiya" }));
  await userEvent.click(within(panel).getByRole("button", { name: "釘選 HKS" }));
  await userEvent.click(within(panel).getByRole("button", { name: "完成" }));
  expect(router.state.location.search).toBe("?tuner=HKS&tuner=RE+Amemiya");
  await waitFor(() => expect(asked.some((one) => /tuner=HKS&tuner=RE(\+|%20)Amemiya/.test(one))).toBe(true));
  await userEvent.click(screen.getByRole("button", { name: "移除條件：改裝品牌：HKS" }));
  expect(within(tuning).getByRole("button", { name: "RE Amemiya" })).toHaveAttribute("aria-pressed", "true");
  expect(within(tuning).getByRole("button", { name: "HKS" })).toHaveAttribute("aria-pressed", "false");
  expect(JSON.stringify(localStorage)).not.toMatch(/HKS|Amemiya/);
});

it("offers no quick filter for pre-orders", async () => {
  serve({ "/api/v1/models": () => json(page([])) });
  showApp("/preorders");
  await screen.findByRole("heading", { level: 1, name: "預購管理" });
  expect(screen.queryByText("快速品牌篩選")).toBeNull();
});

it("does not depend on its candidates: one that is gone can be cleared, and failed lists do not stop the items (AC-UI-11, AC-UI-14)", async () => {
  localStorage.setItem("dcms.preferences", JSON.stringify({ brandPins: [999] }));
  serve({
    "/api/v1/models": () => json(page([item("1")])),
    "/api/v1/car-brands": () => json({ items: [{ id: 1, name: "Mazda", origin_country_id: null, model_count: 3 }], total: 1 }),
    "/api/v1/tuners": () => refusal(503, "DATABASE_UNAVAILABLE", {}),
    "/api/v1/manufacturers": () => json({ items: [], total: 0 }),
    "/api/v1/tags": () => json({ items: [], total: 0 }),
    "/api/v1/countries": () => json({ items: [], total: 0 }),
  });
  const router = showApp("/collection?brand=77&tuner=Gone");
  expect(await screen.findByRole("link", { name: /^RX-7/ })).toBeVisible();
  expect(await screen.findByText(/部分篩選/)).toBeVisible();
  expect(within(screen.getByRole("group", { name: "真車品牌" })).getByRole("button", { name: "Mazda" })).toBeVisible(); // the pin is of another database
  await userEvent.click(screen.getByRole("button", { name: "移除條件：真車品牌：77" }));
  await userEvent.click(screen.getByRole("button", { name: "移除條件：改裝品牌：Gone" }));
  expect(router.state.location.search).toBe("");
});
