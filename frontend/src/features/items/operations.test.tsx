import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Item } from "../../api/types.ts";
import { item, json, page, refusal, serve, showApp } from "../../test/helpers.tsx";
import { outcomeOf } from "./ActionDialog.tsx";
import { photoProblem } from "./CoverEditor.tsx";

const catalogs = {
  "/api/v1/car-brands": () => json({ items: [{ id: 1, name: "Mazda", origin_country_id: null, model_count: 1 }], total: 1 }),
  "/api/v1/manufacturers": () => json({ items: [{ id: 1, name: "Kyosho", model_count: 1 }], total: 1 }),
  "/api/v1/tags": () => json({ items: [], total: 0 }),
  "/api/v1/countries": () => json({ items: [], total: 0 }),
  "/api/v1/tuners": () => json({ items: [{ name: "HKS", model_count: 1 }], total: 1 }),
};
const bodies = (spy: ReturnType<typeof vi.fn>) => spy.mock.calls.map(([init]) => JSON.parse((init as RequestInit).body as string) as Record<string, unknown>);
const button = (name: string | RegExp) => screen.getByRole("button", { name });

describe("figures before and after", () => {
  const now = { owned_quantity: 2, preorder_quantity: 3, is_wishlist: true, notes: null };
  const input = { quantity: "2", owned: "5", preorder: "0", keepWish: false };
  it.each([
    ["purchase", 4, 3, false],
    ["preorder", 2, 5, false],
    ["receive", 4, 1, true],
    ["cancel", 2, 1, true],
    ["correct", 5, 0, true],
    ["unwish", 2, 3, false],
  ] as const)("%s", (action, owned, preorder, wish) => {
    expect(outcomeOf(action, now, input)).toEqual({ owned_quantity: owned, preorder_quantity: preorder, is_wishlist: wish });
  });
  it("has no result for an amount that cannot be", () => {
    for (const quantity of ["", "0", "-1", "1.5", "4", "x"]) expect(outcomeOf("receive", now, { ...input, quantity }), quantity).toBeNull();
    expect(outcomeOf("purchase", { ...now, owned_quantity: 4_294_967_295 }, input)).toBeNull();
    expect(outcomeOf("purchase", now, { ...input, keepWish: true })?.is_wishlist).toBe(true);
  });
});

describe("an arrival", () => {
  const waiting = (revision: string, owned: number, preorder: number) =>
    item("1", { revision, collection: { owned_quantity: owned, preorder_quantity: preorder, is_wishlist: false, notes: null } });

  async function open(first: Item, receive: () => Response | Promise<Response>) {
    let stored = first;
    const send = vi.fn<(init: RequestInit) => Response | Promise<Response>>(() => receive());
    serve({
      ...catalogs,
      "/api/v1/overview": () => json({ item_count: 1, preorder_item_count: 1, preorder_quantity_total: 3 }),
      "/api/v1/models": () => json(page([stored])),
      "/api/v1/models/1": () => json(stored),
      "/api/v1/models/1/receive": (_, init) => send(init),
    });
    showApp("/preorders");
    await userEvent.click(await screen.findByRole("button", { name: /^到貨：/ }));
    await screen.findByRole("button", { name: "確認到貨" });
    return { send, store: (next: Item) => (stored = next) };
  }

  it("shows the effect, sends once and reads the list again", async () => {
    let done: (answer: Response) => void = () => undefined;
    const { send, store } = await open(waiting("4", 1, 3), () => new Promise<Response>((resolve) => (done = resolve)));
    expect(button("確認到貨")).toBeDisabled();
    await userEvent.type(screen.getByRole("textbox", { name: /數量/ }), "2");
    const rows = within(screen.getByRole("dialog")).getAllByRole("row").map((row) => row.textContent);
    expect(rows.slice(1, 3)).toEqual(["收藏數量13", "預購數量31"]);
    await userEvent.click(button("確認到貨"));
    await userEvent.click(button("處理中…"));
    expect(bodies(send)).toEqual([{ expected_revision: "4", quantity: 2 }]);
    store(waiting("5", 3, 1));
    done(json(waiting("5", 3, 1)));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(await screen.findByText("已完成到貨。")).toBeVisible();
    await waitFor(() => expect(screen.getByRole("row", { name: /RX-7/ })).toHaveTextContent(/×?3\D*1/));
  });

  it("after an unknown result it reads first, and does not offer the same button when the item has moved on", async () => {
    const { send, store } = await open(waiting("4", 1, 3), () => Promise.reject(new TypeError("connection lost")));
    await userEvent.click(button("全部（3）"));
    store(waiting("5", 4, 0)); // it was stored, only the answer was lost
    await userEvent.click(button("確認到貨"));
    expect(await screen.findByText("無法確認是否已儲存")).toBeVisible();
    expect(button("確認到貨")).toBeDisabled();
    await userEvent.click(button("讀取目前資料"));
    expect(await screen.findByText(/很可能已經生效/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "確認到貨" })).toBeNull();
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("after a conflict it keeps the amount and uses the newer revision only when the user confirms again", async () => {
    let refuse = true;
    const { send, store } = await open(waiting("4", 1, 3), () => (refuse ? refusal(409, "STALE_DATA_VERSION", { current_revision: "6" }) : json(waiting("7", 3, 0))));
    await userEvent.type(screen.getByRole("textbox", { name: /數量/ }), "2");
    store(waiting("6", 1, 2));
    await userEvent.click(button("確認到貨"));
    await userEvent.click(await screen.findByRole("button", { name: "讀取目前資料" }));
    expect(await screen.findByText(/您輸入的內容仍保留/)).toBeVisible();
    expect(screen.getByRole("textbox", { name: /數量/ })).toHaveValue("2");
    expect(send).toHaveBeenCalledTimes(1);
    refuse = false;
    await waitFor(() => expect(button("確認到貨")).toBeEnabled());
    await userEvent.click(button("確認到貨"));
    await waitFor(() => expect(bodies(send)[1]).toEqual({ expected_revision: "6", quantity: 2 }));
  });
});

describe("a correction", () => {
  it("after a conflict it corrects only what was typed, and leaves the other count as it is now (B04-02)", async () => {
    const of = (revision: string, owned: number, preorder: number) => item("1", { revision, collection: { owned_quantity: owned, preorder_quantity: preorder, is_wishlist: false, notes: null } });
    let stored = of("4", 2, 3);
    const send = vi.fn<(init: RequestInit) => Response>(() => refusal(409, "STALE_DATA_VERSION", { current_revision: "5" }));
    serve({ ...catalogs, "/api/v1/models/1": () => json(stored), "/api/v1/models/1/quantities": (_, init) => send(init) });
    showApp("/models/1");
    await userEvent.click(await screen.findByRole("button", { name: "修正數量" }));
    const owned = await screen.findByRole("textbox", { name: /收藏數量/ });
    await userEvent.clear(owned);
    await userEvent.type(owned, "5");
    stored = of("5", 2, 9);
    await userEvent.click(button("儲存修正"));
    await userEvent.click(await within(screen.getByRole("dialog")).findByRole("button", { name: "讀取目前資料" }));
    await waitFor(() => expect(screen.getByRole("textbox", { name: /預購數量/ })).toHaveValue("9"));
    expect(screen.getByRole("textbox", { name: /收藏數量/ })).toHaveValue("5");
    send.mockImplementation(() => json(of("6", 5, 9)));
    await waitFor(() => expect(button("儲存修正")).toBeEnabled());
    await userEvent.click(button("儲存修正"));
    await waitFor(() => expect(bodies(send)[1]).toEqual({ expected_revision: "5", owned_quantity: 5 }));
  });
});

describe("a customization", () => {
  it("needs another comparison for another preview, and drops a refused confirmation (B04-03, B04-07)", async () => {
    const source = item("1", { revision: "3" });
    const duplicate = { result: "potential", match_ids: ["9"], matches: [{ id: "9", revision: "1", model_name: "RX-7", reasons: ["COMPATIBLE_DETAILS"], differing_fields: ["color"] }] };
    const preview = vi.fn(() => json({ source, target: null, duplicate, source_owned_after: 1, target_owned_after: 1, confirmation: "a".repeat(64) }));
    const send = vi.fn(() => refusal(409, "CONFIRMATION_MISMATCH"));
    serve({ ...catalogs, "/api/v1/models/1": () => json(source), "/api/v1/models/9": () => json(item("9")), "/api/v1/models/1/customize/preview": preview, "/api/v1/models/1/customize": send });
    showApp("/models/1/customize");
    const agree = { name: /我已比較/ };
    await userEvent.click(await screen.findByRole("button", { name: "預覽影響" }));
    await userEvent.click(await screen.findByRole("checkbox", agree));
    expect(button("確認轉移")).toBeEnabled();
    const amount = screen.getByRole("textbox", { name: /轉移數量/ });
    await userEvent.clear(amount);
    await userEvent.type(amount, "2");
    await userEvent.click(button("預覽影響"));
    expect(await screen.findByRole("checkbox", agree)).not.toBeChecked();
    expect(button("確認轉移")).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", agree));
    await userEvent.click(button("確認轉移"));
    await userEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "確認轉移" }));
    await waitFor(() => expect(send).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(button("確認轉移")).toBeDisabled();
    expect(screen.getByRole("textbox", { name: /轉移數量/ })).toHaveValue("2");
  });
});

describe("a new item", () => {
  async function fill(create: (init: RequestInit) => Response | Promise<Response>, more: Parameters<typeof serve>[0] = {}) {
    const send = vi.fn(create);
    serve({ ...catalogs, "/api/v1/models": (_, init) => (init.method === "POST" ? send(init) : json(page([]))), "/api/v1/models/9": () => json(item("9")), ...more });
    const router = showApp("/collection/new");
    await userEvent.selectOptions(await screen.findByRole("combobox", { name: /真車品牌/ }), await screen.findByRole("option", { name: "Mazda" }));
    await userEvent.type(screen.getByRole("textbox", { name: /車款名稱/ }), "RX-7");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: /模型製造商/ }), await screen.findByRole("option", { name: "Kyosho" }));
    return { send, router };
  }
  const similar = { result: "potential", match_ids: ["9"], matches: [{ id: "9", revision: "1", model_name: "RX-7", reasons: ["COMPATIBLE_DETAILS"], differing_fields: ["color"] }] };
  const exact = { result: "exact", match_ids: ["9"], matches: [{ id: "9", revision: "1", model_name: "RX-7", reasons: [], differing_fields: [] }] };

  it("names what is missing and sends nothing", async () => {
    const asked = serve({ ...catalogs });
    showApp("/collection/new");
    await userEvent.click(await screen.findByRole("button", { name: "儲存" }));
    expect(screen.getByRole("alert")).toHaveTextContent("請修正以下 3 個欄位");
    await userEvent.click(screen.getByRole("link", { name: /車款名稱/ }));
    expect(screen.getByRole("textbox", { name: /車款名稱/ })).toHaveFocus();
    expect(asked.filter((one) => one.startsWith("POST"))).toEqual([]);
  });
  it("saves, empties the form and stays for the next one", async () => {
    const { send, router } = await fill(() => json(item("9"), 201));
    await userEvent.click(button("儲存並繼續新增"));
    await waitFor(() => expect(screen.getByRole("textbox", { name: /車款名稱/ })).toHaveValue(""));
    expect(send).toHaveBeenCalledTimes(1);
    expect(router.state.location.pathname).toBe("/collection/new");
  });
  it("cannot get past an exact duplicate", async () => {
    await fill(() => refusal(409, "DUPLICATE_MODEL", exact));
    await userEvent.click(button("儲存"));
    expect(await screen.findByText("已有完全相同的品項")).toBeVisible();
    expect(screen.queryByRole("checkbox", { name: /我已比較/ })).toBeNull();
    expect(button("儲存")).toBeDisabled();
    expect(screen.getByRole("textbox", { name: /車款名稱/ })).toHaveValue("RX-7");
  });
  it("needs a comparison before similar items are accepted, and a new one after a change", async () => {
    let answer = refusal(409, "POTENTIAL_DUPLICATE", similar);
    const { send } = await fill(() => answer);
    await userEvent.click(button("儲存"));
    await userEvent.click(await screen.findByRole("checkbox", { name: /我已比較/ }));
    await userEvent.type(screen.getByRole("textbox", { name: /車款名稱/ }), "!");
    expect(screen.queryByRole("checkbox", { name: /我已比較/ })).toBeNull(); // it was made for the former name
    answer = refusal(409, "POTENTIAL_DUPLICATE", similar);
    await userEvent.click(button("儲存"));
    expect(await screen.findByRole("checkbox", { name: /我已比較/ })).not.toBeChecked();
    expect(button("儲存")).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", { name: /我已比較/ }));
    answer = json(item("9"), 201);
    await userEvent.click(button("儲存"));
    await waitFor(() => expect(send).toHaveBeenCalledTimes(3));
    expect(bodies(send).map((body) => body.confirmed_duplicate_ids)).toEqual([undefined, undefined, ["9"]]);
  });
  it("looks for the item after an unknown result instead of creating it again", async () => {
    const check = vi.fn(() => json(exact));
    const { send } = await fill(() => Promise.reject(new TypeError("connection lost")), { "/api/v1/models/duplicate-check": check });
    await userEvent.click(button("儲存"));
    await screen.findByText("無法確認是否已儲存");
    expect(button("儲存")).toBeDisabled();
    await userEvent.click(button("讀取目前資料"));
    expect(await screen.findByText(/資料庫中已有這個品項/)).toBeVisible();
    expect(send).toHaveBeenCalledTimes(1);
  });
  it("tries only the photo again when the item is saved and its photo is not (AC-01-24)", async () => {
    let refuse = true;
    const put = vi.fn(() => (refuse ? refusal(422, "INVALID_IMAGE", { reason: "unreadable" }) : json(item("9", { revision: "2" }))));
    const { send, router } = await fill(() => json(item("9"), 201), { "/api/v1/models/9/cover": put });
    await userEvent.upload(document.querySelector("input[type=file]") as HTMLInputElement, new File(["x"], "car.png", { type: "image/png" }));
    await userEvent.click(button("儲存"));
    expect(await screen.findByText("品項已儲存，照片尚未儲存")).toBeVisible();
    refuse = false;
    await userEvent.click(await screen.findByRole("button", { name: "上傳照片" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/models/9"));
    expect([send.mock.calls.length, put.mock.calls.length]).toEqual([1, 2]);
  });
  it("offers the tuning brands in use, takes any other, and works without the list (AC-UI-9)", async () => {
    let fail = false;
    const more = { "/api/v1/tuners": () => (fail ? refusal(503, "DATABASE_UNAVAILABLE", {}) : json({ items: [{ name: "HKS", model_count: 1 }], total: 1 })) };
    fail = true;
    const { send } = await fill(() => json(item("9"), 201), more);
    await userEvent.click(screen.getByRole("button", { name: /詳細規格/ }));
    await userEvent.type(screen.getByRole("combobox", { name: "改裝品牌" }), "Own Garage");
    await userEvent.click(button("儲存"));
    await waitFor(() => expect(bodies(send)[0]).toMatchObject({ tuner: "Own Garage" }));
  });
  it("holds the page while it is being saved (B04-08)", async () => {
    let done: (answer: Response) => void = () => undefined;
    const { router } = await fill(() => new Promise<Response>((resolve) => (done = resolve)));
    await userEvent.click(button("儲存"));
    void router.navigate("/collection");
    expect(await screen.findByRole("alertdialog")).toBeVisible();
    expect(router.state.location.pathname).toBe("/collection/new");
    done(json(item("9"), 201));
    await waitFor(() => expect(router.state.location.pathname).toBe("/models/9"));
  });
  it("asks before unsaved input is left", async () => {
    const { router } = await fill(() => json(item("9"), 201));
    void router.navigate("/collection");
    const question = await screen.findByRole("alertdialog", { name: "尚有未儲存的內容" });
    await userEvent.click(within(question).getByRole("button", { name: "取消" }));
    expect(router.state.location.pathname).toBe("/collection/new");
    expect(screen.getByRole("textbox", { name: /車款名稱/ })).toHaveValue("RX-7");
  });
});

describe("editing", () => {
  it("keeps the input over a conflict, shows what both changed, and saves only on a second decision", async () => {
    let stored = item("1", { revision: "4", color: "黃", edition: null, product_code: "0042" });
    const send = vi.fn<(init: RequestInit) => Response>(() => refusal(409, "STALE_DATA_VERSION", { current_revision: "5" }));
    serve({ ...catalogs, "/api/v1/models/1": (_, init) => (init.method === "PATCH" ? send(init) : json(stored)) });
    showApp("/models/1/edit");
    await userEvent.click(await screen.findByRole("button", { name: /詳細規格/ }));
    const color = screen.getByRole("textbox", { name: "顏色" });
    await userEvent.clear(color);
    await userEvent.type(color, "紅");
    stored = item("1", { revision: "5", color: "藍", edition: "新版", product_code: "0042" });
    await userEvent.click(button("儲存"));
    await userEvent.click(await screen.findByRole("button", { name: "讀取目前資料" }));
    expect(await screen.findByText("這些欄位在其他地方也改過")).toBeVisible();
    expect(screen.getByText(/顏色：目前值 藍/)).toBeVisible();
    expect(screen.getByRole("textbox", { name: "顏色" })).toHaveValue("紅");
    expect(screen.getByRole("textbox", { name: "模型版本" })).toHaveValue("新版");
    send.mockImplementation(() => json(stored));
    await userEvent.click(button("儲存"));
    await waitFor(() => expect(bodies(send)).toEqual([{ expected_revision: "4", color: "紅" }, { expected_revision: "5", color: "紅" }]));
  });
});

describe("editing during a slow read", () => {
  it("keeps what is typed while the newer item is read, and holds the save until it is there (B04-06)", async () => {
    const first = item("1", { revision: "4", color: "黃", edition: null });
    const newer = item("1", { revision: "5", color: "藍", edition: null });
    let deliver: ((answer: Response) => void) | undefined;
    let slow = false;
    const send = vi.fn<(init: RequestInit) => Response>(() => refusal(409, "STALE_DATA_VERSION", { current_revision: "5" }));
    serve({
      ...catalogs,
      "/api/v1/models/1": (_, init) => (init.method === "PATCH" ? send(init) : slow ? new Promise<Response>((resolve) => (deliver = resolve)) : json(first)),
    });
    showApp("/models/1/edit");
    await userEvent.click(await screen.findByRole("button", { name: /詳細規格/ }));
    await userEvent.type(screen.getByRole("textbox", { name: "模型版本" }), "限");
    await userEvent.click(button("儲存"));
    const again = await screen.findByRole("button", { name: "讀取目前資料" });
    slow = true;
    await userEvent.click(again);
    await userEvent.type(screen.getByRole("textbox", { name: "模型版本" }), "定");
    expect(button("儲存")).toBeDisabled();
    await waitFor(() => expect(deliver).toBeDefined());
    deliver?.(json(newer));
    await waitFor(() => expect(button("儲存")).toBeEnabled());
    expect(screen.getByRole("textbox", { name: "模型版本" })).toHaveValue("限定");
    expect(screen.getByRole("textbox", { name: "顏色" })).toHaveValue("藍");
    send.mockImplementation(() => json(newer));
    await userEvent.click(button("儲存"));
    await waitFor(() => expect(bodies(send)[1]).toEqual({ expected_revision: "5", edition: "限定" }));
  });
});

describe("merging", () => {
  const [source, target] = [item("1", { revision: "3" }), item("2", { revision: "8", model_name: "RX-7 目標" })];
  const answer = (confirmation: string) => ({
    source,
    target,
    proposed: { owned_quantity: 4, preorder_quantity: 0, is_wishlist: false, notes: null, tag_ids: [], cover_from: "target" },
    quantity_overflow: false,
    tag_limit_exceeded: false,
    notes_conflict: false,
    cover_conflict: true,
    differing_fields: ["model_name"],
    confirmation,
  });
  it("needs a new preview after the cover choice changes, and never sends the old confirmation", async () => {
    const preview = vi.fn<(init: RequestInit) => Response>((init) => json(answer((typeof init.body === "string" && init.body.includes("cover_from") ? "b" : "a").repeat(64))));
    const merge = vi.fn<(init: RequestInit) => Response>(() => json(target));
    serve({
      ...catalogs,
      "/api/v1/models": () => json(page([source, target])),
      "/api/v1/models/1": () => json(source),
      "/api/v1/models/2": () => json(target),
      "/api/v1/models/1/merge/preview": (_, init) => preview(init),
      "/api/v1/models/1/merge": (_, init) => merge(init),
    });
    showApp("/models/1/merge");
    await userEvent.click(await screen.findByRole("button", { name: "選擇 Mazda RX-7 目標" }));
    await waitFor(() => expect(button("確認合併")).toBeEnabled());
    await userEvent.click(screen.getByRole("radio", { name: "來源的照片" }));
    expect(button("確認合併")).toBeDisabled();
    expect(screen.getByText(/請重新預覽後才能確認/)).toBeVisible();
    await userEvent.click(button("預覽影響"));
    await waitFor(() => expect(button("確認合併")).toBeEnabled());
    await userEvent.click(button("確認合併"));
    const question = screen.getByRole("alertdialog");
    await userEvent.click(within(question).getByRole("checkbox"));
    await userEvent.click(within(question).getByRole("button", { name: "確認合併" }));
    await waitFor(() => expect(merge).toHaveBeenCalledTimes(1));
    const chosen = { collection: { owned_quantity: 4, preorder_quantity: 0, is_wishlist: false, notes: null }, tag_ids: [], cover_from: "source" };
    // Every preview starts from the proposal of the moment.
    expect(bodies(preview)).toEqual([{ target_id: "2" }, { target_id: "2" }, { target_id: "2", ...chosen }]);
    expect(bodies(merge)).toEqual([{ ...chosen, target_id: "2", confirm: true, confirmation: "b".repeat(64), expected_revision: "3", target_expected_revision: "8" }]);
  });
  it("does not mix two databases with the same revisions in one confirmation (B04-11)", async () => {
    let asked = 0;
    const note = () => (asked === 2 ? "還原前" : "還原後"); // the database is switched after the second question
    const preview = vi.fn<(init: RequestInit) => Response>(() => {
      asked += 1;
      const now = { ...target, collection: { ...target.collection, notes: note() } };
      return json({ ...answer("a".repeat(64)), target: now, proposed: { ...answer("").proposed, notes: note() } });
    });
    const merge = vi.fn<(init: RequestInit) => Response>(() => json(target));
    serve({
      ...catalogs,
      "/api/v1/models": () => json(page([source, target])),
      "/api/v1/models/1": () => json(source),
      "/api/v1/models/2": () => json(target),
      "/api/v1/models/1/merge/preview": (_, init) => preview(init),
      "/api/v1/models/1/merge": (_, init) => merge(init),
    });
    showApp("/models/1/merge");
    await userEvent.click(await screen.findByRole("button", { name: "選擇 Mazda RX-7 目標" }));
    await waitFor(() => expect(button("確認合併")).toBeEnabled());
    await userEvent.click(screen.getByRole("radio", { name: "來源的照片" }));
    await userEvent.click(button("預覽影響"));
    await waitFor(() => expect(button("確認合併")).toBeEnabled());
    expect(asked).toBe(5); // asked again, because the two answers did not show the same items
    expect(screen.getByRole("textbox", { name: /備註/ })).toHaveValue("還原後");
    await userEvent.click(button("確認合併"));
    const question = screen.getByRole("alertdialog");
    await userEvent.click(within(question).getByRole("checkbox"));
    await userEvent.click(within(question).getByRole("button", { name: "確認合併" }));
    await waitFor(() => expect(bodies(merge)[0]).toMatchObject({ collection: { notes: "還原後" }, cover_from: "source" }));
  });
  it("after a conflict it takes every value that was not touched from the newest proposal (B04-04, B04-07)", async () => {
    const now = { notes: "舊備註", owned: 4, revision: "8" };
    const state = () => ({
      ...answer("a".repeat(64)),
      cover_conflict: false,
      target: { ...target, revision: now.revision },
      proposed: { owned_quantity: now.owned, preorder_quantity: 0, is_wishlist: false, notes: now.notes, tag_ids: [], cover_from: null },
    });
    const preview = vi.fn<(init: RequestInit) => Response>(() => json(state()));
    const merge = vi.fn<(init: RequestInit) => Response>(() => refusal(409, "CONFIRMATION_MISMATCH"));
    serve({
      ...catalogs,
      "/api/v1/models": () => json(page([source, target])),
      "/api/v1/models/1": () => json(source),
      "/api/v1/models/2": () => json(target),
      "/api/v1/models/1/merge/preview": (_, init) => preview(init),
      "/api/v1/models/1/merge": (_, init) => merge(init),
    });
    showApp("/models/1/merge");
    await userEvent.click(await screen.findByRole("button", { name: "選擇 Mazda RX-7 目標" }));
    await waitFor(() => expect(button("確認合併")).toBeEnabled());
    const preorder = screen.getByRole("textbox", { name: /預購數量/ });
    await userEvent.clear(preorder);
    await userEvent.type(preorder, "6");
    await userEvent.click(button("預覽影響"));
    const confirm = async () => {
      await waitFor(() => expect(button("確認合併")).toBeEnabled());
      await userEvent.click(button("確認合併"));
      const question = screen.getByRole("alertdialog");
      await userEvent.click(within(question).getByRole("checkbox"));
      await userEvent.click(within(question).getByRole("button", { name: "確認合併" }));
    };
    await confirm();
    await waitFor(() => expect(merge).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(button("確認合併")).toBeDisabled(); // the refused confirmation is gone
    Object.assign(now, { notes: "新備註", owned: 7, revision: "9" });
    merge.mockImplementation(() => json({ ...target, revision: "10" }));
    await userEvent.click(button("預覽影響"));
    await confirm();
    await waitFor(() => expect(merge).toHaveBeenCalledTimes(2));
    expect(bodies(merge)[1]).toMatchObject({ target_expected_revision: "9", collection: { owned_quantity: 7, preorder_quantity: 6, notes: "新備註" } });
  });
});

it("explains a photo that cannot be used before it is sent", () => {
  expect(photoProblem(new File(["x"], "IMG.HEIC", { type: "" }))).toBe("photo.heic");
  expect(photoProblem(new File(["x"], "a.svg", { type: "image/svg+xml" }))).toBe("photo.type");
  expect(photoProblem(new File([new Uint8Array(20 * 1024 * 1024 + 1)], "a.png", { type: "image/png" }))).toBe("photo.size");
  expect(photoProblem(new File(["x"], "a.webp", { type: "image/webp" }))).toBeNull();
});
