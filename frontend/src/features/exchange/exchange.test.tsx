import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { json, page, refusal, serve, showApp } from "../../test/helpers.tsx";
import { setUnresolved } from "./unresolved.ts";
import type { Preview, Request, Result, Row } from "./importState.ts";

const headers = ["car_brand", "model_manufacturer", "model_name", "owned_quantity", "quantity"];
const mapping = { car_brand: 0, model_manufacturer: 1, model_name: 2, owned_quantity: 3 };
function body(init: RequestInit): unknown {
  if (typeof init.body !== "string") throw new Error("Expected a JSON body");
  return JSON.parse(init.body);
}
const getButton = (name: string) => screen.getByRole("button", { name });
const click = (name: string) => fireEvent.click(getButton(name));
const step = (name: string) => screen.findByRole("heading", { name, level: 2 });
const previous = () => click("上一步");
const next = () => click("下一步");
const refresh = () => click("更新預覽");

const brand = { id: 11, name: "Synthetic Make", create: false };
const choices = {
  brands: [brand],
  manufacturers: [{ id: 22, name: "Synthetic Maker" }],
  tags: [{ id: 33, name: "Synthetic Tag" }],
};
const count = { new: 0, update: 0, unchanged: 0, skipped: 0, error: 0, needs_resolution: 0 };

function plan(request: Request, token: string): Preview {
  const brands = [{
    name: brand.name, id: brand.id, origin_country_code: "JP", stored_name: brand.name,
    ...(request.brands?.length ? { status: "existing" as const, matched: "chosen" as const }
      : { status: "suggested" as const, matched: null }),
  }];
  const status = request.rows?.[0]?.action === "skip" ? "skipped" : request.brands?.length ? "new" : "needs_resolution";
  const row: Row = { row: 2, values: { model_name: "Synthetic model" }, model_id: null, revision: null, matches: [],
    status, changes: {}, warnings: [], reasons: status === "needs_resolution" ? [{ code: "UNRESOLVED_NAME" }] : [] };
  return { token, headers, mapping: request.mapping ?? mapping, classifications: { brands, manufacturers: [], tags: [] },
    summary: { ...count, [status]: 1 }, rows: [row], warnings: [] };
}

let nextSid = 0;
const success: Result = {
  created: 1, updated: 0, unchanged: 0, created_entries: { brands: 0, manufacturers: 0, tags: 0 },
  rows: [{ row: 2, result: "new", model_id: "42" }],
};

function start(options: {
  preview?: (request: Request, token: string, number: number) => Response | Promise<Response>;
  commit?: () => Response | Promise<Response>;
  readBack?: () => Response;
  expires?: string;
} = {}) {
  const session_id = `session-${++nextSid}`.padEnd(32, "x");
  const session = {
    session_id, file_type: "csv", expires_at: options.expires ?? new Date(Date.now() + 30 * 60_000).toISOString().replace("Z", "000Z"),
    default_sheet: "CSV", sheets: [{ name: "CSV", first_rows: [headers] }],
  };
  const path = `/api/v1/imports/sessions/${session_id}`;
  const requests: Request[] = [];
  const commits: unknown[] = [];
  const asked = serve({
    "/api/v1/imports/sessions": () => json(session, 201),
    [path]: (_, init) => init.method === "DELETE" ? new Response(null, { status: 204 }) : options.readBack?.() ?? json(session),
    [`${path}/preview`]: (_, init) => {
      const request = body(init) as Request;
      const number = requests.push(request);
      const token = String(number).padStart(64, "0");
      return options.preview?.(request, token, number) ?? json(plan(request, token));
    },
    [`${path}/commit`]: (_, init) => {
      commits.push(body(init));
      return options.commit?.() ?? json(success);
    },
    "/api/v1/car-brands": () => json({ items: choices.brands, total: 1 }),
    "/api/v1/manufacturers": () => json({ items: choices.manufacturers, total: 1 }),
    "/api/v1/tags": () => json({ items: choices.tags, total: 1 }),
    "/api/v1/countries": () => json({ items: [{ id: 1, code: "JP", name: "Japan" }], total: 1 }),
    "/api/v1/models": () => json(page([])),
  });
  const router = showApp("/exchange");
  return { requests, commits, asked, path, router };
}

async function upload() {
  const input = await screen.findByLabelText("選擇檔案");
  fireEvent.change(input, { target: { files: [new File(["synthetic"], "test.csv", { type: "text/csv" })] } });
  click("上傳檔案");
  await screen.findByRole("button", { name: "下一步" });
  next();
  await screen.findByRole("combobox", { name: "收藏數量" });
}

async function toNames() {
  await upload();
  await waitFor(() => expect(getButton("下一步")).not.toHaveAttribute("aria-busy", "true"));
  next();
  await step("分類對應與重複檢查");
}

async function toPreview() {
  await toNames();
  click("確認所有建議");
  next();
  await step("策略與逐列預覽");
}

async function toConfirm() {
  await toPreview();
  next();
  await step("確認匯入");
}

function submit() {
  click("選取全部可匯入列");
  click("提交 1 列");
  fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "提交 1 列" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  setUnresolved(null);
});

describe("import workspace", () => {
  it("requires explicit acceptance of suggestions and never sends zero rows", async () => {
    const { requests, commits } = start();
    await toNames();
    expect(screen.getByText(/尚未確認/)).toBeVisible();
    expect(requests[0]?.brands).toBeUndefined();
    next();
    await step("策略與逐列預覽");
    expect(screen.getByText("請確認分類名稱。")).toBeVisible();
    next();
    await step("確認匯入");
    expect(getButton("提交 0 列")).toBeDisabled();
    expect(getButton("選取全部可匯入列")).toBeDisabled();
    expect(commits).toEqual([]);
  });

  it("invalidates mapping, name, strategy and row choices and commits only the latest token", async () => {
    const { requests, commits } = start();
    await toPreview();
    expect(requests.at(-1)?.brands).toEqual(choices.brands);
    expect(screen.getByRole("heading", { name: "策略與逐列預覽" })).toHaveFocus();
    fireEvent.click(screen.getByRole("radio", { name: /累加數量/ }));
    expect(getButton("下一步")).toBeDisabled();
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    expect(requests.at(-1)?.strategy).toBe("incremental");
    fireEvent.change(screen.getByLabelText("第 2 列的處理方式"), { target: { value: "skip" } });
    expect(getButton("下一步")).toBeDisabled();
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    expect(requests.at(-1)?.rows?.[0]?.action).toBe("skip");
    fireEvent.change(screen.getByLabelText("第 2 列的處理方式"), { target: { value: "import" } });
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    previous();
    expect(screen.queryByText(/預覽已過期/)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("「Synthetic Make」的處理方式"), { target: { value: "" } });
    expect(screen.getByText(/預覽已過期/)).toBeVisible();
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    expect(requests.at(-1)?.brands).toEqual([]);
    previous();
    const beforeMapping = requests.length;
    fireEvent.change(screen.getByLabelText("收藏數量"), { target: { value: "4" } });
    next();
    await step("分類對應與重複檢查");
    expect(requests).toHaveLength(beforeMapping + 1);
    expect(requests.at(-1)?.mapping?.owned_quantity).toBe(4);
    expect(requests.at(-1)?.brands).toEqual([]);
    click("確認所有建議");
    next();
    await step("策略與逐列預覽");
    next();
    await step("確認匯入");
    expect(getButton("提交 0 列")).toBeDisabled();
    submit();
    await step("匯入結果");
    expect(commits).toEqual([{ token: String(requests.length).padStart(64, "0"), rows: [2] }]);
    expect(screen.getByRole("link", { name: "品項 #42" })).toHaveAttribute("href", "/models/42");
  });

  it("drops a late preview even when it succeeds", async () => {
    let deliver: (() => void) | undefined;
    const { requests, commits } = start({
      preview: (request, token, number) => number === 3
        ? new Promise((resolve) => { deliver = () => resolve(json(plan(request, token))); })
        : json(plan(request, token)),
    });
    await toPreview();
    fireEvent.click(screen.getByRole("radio", { name: /以檔案數量取代/ }));
    refresh();
    expect(requests).toHaveLength(3);
    fireEvent.click(screen.getByRole("radio", { name: /累加數量/ }));
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    await act(async () => { deliver?.(); await Promise.resolve(); });
    next();
    await step("確認匯入");
    submit();
    await step("匯入結果");
    expect(commits).toEqual([{ token: "4".padStart(64, "0"), rows: [2] }]);
  });

  it("requires a fresh preview and another selection when commit is stale", async () => {
    let attempt = 0;
    const { commits } = start({ commit: () => ++attempt === 1 ? refusal(409, "IMPORT_PREVIEW_STALE") : json(success) });
    await toConfirm();
    submit();
    await step("策略與逐列預覽");
    expect(getButton("下一步")).toBeDisabled();
    refresh();
    await waitFor(() => expect(getButton("下一步")).toBeEnabled());
    next();
    await step("確認匯入");
    expect(getButton("提交 0 列")).toBeDisabled();
    submit();
    await step("匯入結果");
    expect(commits[0]).not.toEqual(commits[1]);
  });

  it.each([["IMPORT_SESSION_EXPIRED", 410], ["IMPORT_SESSION_NOT_FOUND", 404], ["IMPORT_SESSION_CONSUMED", 409]] as const)(
    "asks for a new upload after %s and retains applicable choices", async (code, status) => {
      const { requests, commits } = start({ commit: () => refusal(status, code) });
      await toConfirm();
      submit();
      await step("選擇檔案");
      expect(commits).toHaveLength(1);
      await upload();
      expect(requests.at(-1)?.brands).toEqual(choices.brands);
    },
  );

  it("treats a consumed session after a lost answer as finished or unknown and never sends again", async () => {
    const { commits, asked, path, router } = start({
      commit: () => Promise.reject(new TypeError("lost response")),
      readBack: () => refusal(409, "IMPORT_SESSION_CONSUMED"),
    });
    await toConfirm();
    submit();
    fireEvent.click(await screen.findByRole("button", { name: "讀取目前資料" }));
    await step("核對結果未知的匯入");
    expect(screen.getByText(/請先檢查收藏/)).toBeVisible();
    // Leaving the page and coming back does not get around it.
    await act(() => router.navigate("/settings"));
    expect(window.dispatchEvent(new Event("beforeunload", { cancelable: true }))).toBe(false); // a reload asks first, on any page
    await act(() => router.navigate("/exchange"));
    await step("核對結果未知的匯入");
    expect(screen.queryByLabelText("選擇檔案")).toBeNull();
    // The row does not say which brand it means, so nothing can be concluded and importing stays blocked.
    expect(await screen.findByRole("cell", { name: "無法確認" })).toBeVisible();
    expect(screen.queryByRole("checkbox", { name: "我已核對目前的收藏資料" })).toBeNull();
    expect(getButton("完成核對")).toBeDisabled();
    expect(asked.filter((request) => request === `GET ${path}`)).toHaveLength(1);
    expect(commits).toHaveLength(1);
  });

  it("reads an open session after a 503 unknown outcome and requires another preview", async () => {
    const { commits } = start({ commit: () => refusal(503, "DATABASE_UNAVAILABLE", { outcome: "unknown" }) });
    await toConfirm();
    submit();
    fireEvent.click(await screen.findByRole("button", { name: "讀取目前資料" }));
    await step("策略與逐列預覽");
    expect(getButton("下一步")).toBeDisabled();
    expect(commits).toHaveLength(1);
  });

  it("reconciles an incomplete success response before allowing further work", async () => {
    const { commits } = start({ commit: () => json({ created: 1 }), readBack: () => refusal(409, "IMPORT_SESSION_CONSUMED") });
    await toConfirm();
    submit();
    fireEvent.click(await screen.findByRole("button", { name: "讀取目前資料" }));
    await step("核對結果未知的匯入");
    expect(commits).toHaveLength(1);
  });

  it("expires locally and offers to upload the same in-memory file again", async () => {
    const { requests, commits } = start({ expires: new Date(Date.now() - 1).toISOString().replace("Z", "000Z") });
    fireEvent.change(await screen.findByLabelText("選擇檔案"), {
      target: { files: [new File(["synthetic"], "test.csv", { type: "text/csv" })] },
    });
    click("上傳檔案");
    expect(await screen.findByText(/這次匯入已逾時/)).toBeVisible();
    expect(getButton("上傳檔案")).toBeEnabled();
    expect(requests).toEqual([]);
    expect(commits).toEqual([]);
  });

  it("paginates a 10,000-row preview and filters statuses across all pages", async () => {
    start({
      preview: (request, token) => {
        const preview = plan(request, token);
        const source = preview.rows[0];
        if (!source) throw new Error("Expected a synthetic row");
        const rows = Array.from({ length: 10_000 }, (_, index): Row => ({
          ...source, row: index + 2,
          status: index === 9_999 ? "error" : source.status,
          values: { model_name: `Synthetic row ${index + 2}` },
        }));
        return json({ ...preview, rows, summary: { ...count, [source.status]: 9_999, error: 1 } });
      },
    });
    await toPreview();
    const table = within(screen.getByRole("region", { name: "策略與逐列預覽" }));
    expect(table.getAllByRole("row")).toHaveLength(26);
    expect(table.queryByText("Synthetic row 10001")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("狀態"), { target: { value: "error" } });
    const filtered = within(screen.getByRole("region", { name: "策略與逐列預覽" }));
    expect(filtered.getAllByRole("row")).toHaveLength(2);
    expect(filtered.getByRole("cell", { name: "10001" })).toBeVisible();
  });

  it("asks before leaving and deletes the session when leaving is confirmed", async () => {
    const { asked, path, router } = start();
    await toNames();
    fireEvent.click(screen.getByRole("tab", { name: "匯出資料" }));
    const dialog = screen.getByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "離開" }));
    await waitFor(() => expect(router.state.location.search).toBe("?area=export"));
    expect(asked).toContain(`DELETE ${path}`);
  });
});

describe("export workspace", () => {
  it("uses the same filters for the matching count and export, and reports the import limit", async () => {
    const answers: URL[] = [];
    let finishFirst: (() => void) | undefined;
    const createObjectURL = vi.fn(() => "blob:test");
    const anchor = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    vi.stubGlobal("URL", Object.assign(class extends URL {}, { createObjectURL, revokeObjectURL: vi.fn() }));
    const asked = serve({
      "/api/v1/models": () => json(page([], 8, 25)),
      "/api/v1/exports": (url) => {
        answers.push(url);
        if (answers.length === 1) return new Promise((resolve) => {
          finishFirst = () => resolve(new Response("synthetic", { headers: { "X-DCMS-Reimportable": "false" } }));
        });
        return new Response("synthetic", { headers: { "X-DCMS-Reimportable": "false" } });
      },
      "/api/v1/car-brands": () => json({ items: [{ id: 11, name: "Synthetic Make" }], total: 1 }),
      "/api/v1/manufacturers": () => json({ items: [], total: 0 }),
      "/api/v1/tags": () => json({ items: [], total: 0 }),
      "/api/v1/countries": () => json({ items: [], total: 0 }),
    });
    try {
      showApp("/exchange?area=export&list=wishlist&brand=11&tuner=HKS&tuner=Liberty+Walk&page=3&size=100");
      expect(await screen.findByText("符合 8 項")).toBeVisible();
      expect(await screen.findByText("Synthetic Make")).toBeVisible();
      fireEvent.click(screen.getByRole("radio", { name: "CSV" }));
      const control = getButton("下載匯出檔案");
      fireEvent.click(control);
      fireEvent.click(control);
      expect(answers).toHaveLength(1);
      finishFirst?.();
      expect(await screen.findByText(/超過單次匯入上限/)).toBeVisible();
      expect(Object.fromEntries(answers[0]?.searchParams ?? [])).toMatchObject({ scope: "filtered", status: "wishlist", car_brand_id: "11", format: "csv" });
      expect(answers[0]?.searchParams.getAll("tuner")).toEqual(["HKS", "Liberty Walk"]);
      expect(answers[0]?.searchParams.has("page")).toBe(false);
      expect(answers[0]?.searchParams.has("page_size")).toBe(false);
      expect(asked).toContain("GET /api/v1/models?status=wishlist&car_brand_id=11&tuner=HKS&tuner=Liberty+Walk&sort=created_at&direction=desc&page_size=25");
      fireEvent.click(screen.getByRole("radio", { name: "全部資料" }));
      click("下載匯出檔案");
      await waitFor(() => expect(createObjectURL).toHaveBeenCalledTimes(2));
      expect(Object.fromEntries(answers[1]?.searchParams ?? [])).toEqual({ format: "csv", scope: "all" });
    } finally {
      anchor.mockRestore();
    }
  });
});
