import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { item, json, refusal, serve } from "../test/helpers.tsx";
import { buildUrl, coverUrl, download, read, write } from "./client.ts";
import { ApiError, failureKind } from "./errors.ts";
import { useWrite } from "./useWrite.ts";

const ITEM = "/api/v1/models/7/wishlist";
const wish = () =>
  write("patch", "/api/v1/models/{model_id}/wishlist", { path: { model_id: "7" }, body: { is_wishlist: true, expected_revision: "3" } });
const failure = async (work: Promise<unknown>): Promise<ApiError> => {
  const error: unknown = await work.then(
    () => null,
    (reason: unknown) => reason,
  );
  expect(error).toBeInstanceOf(ApiError);
  return error as ApiError;
};

describe("addresses", () => {
  it("repeats a list parameter and encodes every name as it is", () => {
    const url = buildUrl("/api/v1/models", { query: { tuner: ["A&B", "50%_+", "チューン"], q: undefined, page: 2, scale_unknown: false } });
    const search = new URL(url, "http://x").searchParams;
    expect(search.getAll("tuner")).toEqual(["A&B", "50%_+", "チューン"]);
    expect([...search.keys()]).toEqual(["tuner", "tuner", "tuner", "page", "scale_unknown"]);
  });
  it("keeps an ID beyond the safe numbers of JavaScript", () => {
    expect(coverUrl("18446744073709551615", "ab")).toBe("/api/v1/models/18446744073709551615/cover?v=ab");
  });
  it("cannot leave its path", () => {
    expect(buildUrl("/api/v1/models/{model_id}", { path: { model_id: "../tags" } })).toBe("/api/v1/models/..%2Ftags");
  });
});

describe("the outcome of a failed request", () => {
  it.each([
    ["a refused write changed nothing", refusal(409, "STALE_DATA_VERSION", { current_revision: "8" }), "not_committed", "conflict"],
    ["the server says unknown", refusal(503, "DATABASE_UNAVAILABLE", { outcome: "unknown" }), "unknown", "unknown"],
    ["the server says not committed", refusal(503, "DATABASE_UNAVAILABLE", { outcome: "not_committed" }), "not_committed", "network"],
    ["the server fails without saying", refusal(500, "INTERNAL_ERROR", { request_id: "test-request" }), "unknown", "unknown"],
    ["an answer that is not from DCMS", new Response("<html>", { status: 502 }), "unknown", "unknown"],
    ["a refusal whose words are lost", new Response("{", { status: 409 }), "unknown", "unknown"],
    ["a refusal that is not from DCMS", json({}, 403), "unknown", "unknown"],
    ["a refusal with an empty code", refusal(409, ""), "unknown", "unknown"],
    ["a promise without a code", json({ error: { message: "x", details: { outcome: "not_committed" } } }, 409), "unknown", "unknown"],
    ["a code that the server does not have", refusal(409, "PROXY_REFUSED"), "unknown", "unknown"],
    ["a code with a status that is not its own", refusal(502, "STALE_DATA_VERSION"), "unknown", "unknown"],
    ["a refusal without details", json({ error: { code: "STALE_DATA_VERSION", message: "x" } }, 409), "unknown", "unknown"],
    ["a refusal without a message", json({ error: { code: "STALE_DATA_VERSION", details: {} } }, 409), "unknown", "unknown"],
    ["a promise with another failure", refusal(500, "INTERNAL_ERROR", { outcome: "not_committed" }), "unknown", "unknown"],
    ["a promise from a gateway", refusal(502, "BAD_GATEWAY", { outcome: "not_committed" }), "unknown", "unknown"],
    ["an unavailable database that says nothing about the write", refusal(503, "DATABASE_UNAVAILABLE"), "unknown", "unknown"],
    ["success without content", json({}), "unknown", "unknown"],
    ["success with something else", json({ ok: true }), "unknown", "unknown"],
    ["an item without a revision", json({ ...item("7"), revision: undefined }), "unknown", "unknown"],
    ["an item with only its first fields", json({ id: "7", revision: "4", model_name: "x", collection: { owned_quantity: 2 } }), "unknown", "unknown"],
    ["an item with a field of another type", json(item("7", { tags: null as never })), "unknown", "unknown"],
    ["a refusal of another route", refusal(409, "IMPORT_SESSION_CONSUMED"), "unknown", "unknown"],
    ["a refusal with an outcome that does not exist", refusal(409, "STALE_DATA_VERSION", { current_revision: "8", outcome: "maybe" }), "unknown", "unknown"],
    ["success with another status", json(item("7"), 202), "unknown", "unknown"],
    ["an empty success for a write that answers with the item", new Response(null, { status: 204 }), "unknown", "unknown"],
    ["success that cannot be read", new Response("{", { status: 200 }), "unknown", "unknown"],
  ])("%s", async (_, response, outcome, kind) => {
    const asked = serve({ [ITEM]: () => response });
    const error = await failure(wish());
    expect([error.outcome, failureKind(error)]).toEqual([outcome, kind]);
    expect(asked).toHaveLength(1);
  });
  it.each([
    ["a malformed timestamp", () => json(item("7", { updated_at: "0" }))],
    ["an impossible date", () => json(item("7", { updated_at: "2026-02-30T06:00:00.123456Z" }))],
    ["a refusal with missing details", () => json({ error: { code: "INSUFFICIENT_PREORDER_QUANTITY", message: "There are not that many preordered." } }, 409)],
    ["a refusal with incomplete details", () => refusal(409, "INSUFFICIENT_PREORDER_QUANTITY")],
    ["a refusal with a badly typed quantity", () => refusal(409, "INSUFFICIENT_PREORDER_QUANTITY", { available: "bad" })],
    ["a refusal with an out-of-range quantity", () => refusal(409, "INSUFFICIENT_PREORDER_QUANTITY", { available: 4_294_967_296 })],
    ["a refusal with an invalid outcome", () => refusal(503, "DATABASE_UNAVAILABLE", { outcome: "maybe" })],
  ] as const)("requires a successful read after %s and never replays the write", async (name, response) => {
    const url = "/api/v1/models/7/receive";
    const asked = serve({ [url]: response });
    const receive = () => write("post", "/api/v1/models/{model_id}/receive", {
      path: { model_id: "7" }, body: { expected_revision: "3", quantity: 2 },
    });
    const readCurrent = vi.fn<() => Promise<unknown>>().mockRejectedValueOnce(new Error("Read failed")).mockResolvedValueOnce(item("7"));
    const { result } = renderHook(() => useWrite(name, readCurrent));
    await act(() => result.current.run(receive));
    expect(result.current.state).toMatchObject({ status: "must_read", error: { code: "INVALID_RESPONSE", outcome: "unknown" } });
    await act(() => result.current.run(receive));
    await act(() => result.current.readAgain());
    expect(result.current.state.status).toBe("must_read");
    await act(() => result.current.run(receive));
    expect(asked).toEqual([`POST ${url}`]);
    await act(() => result.current.readAgain());
    expect(result.current.state.status).toBe("idle");
    expect(readCurrent).toHaveBeenCalledTimes(2);
    expect(asked).toEqual([`POST ${url}`]);
  });
  it("is unknown when the connection breaks during a write, and the write is not sent again", async () => {
    const asked = serve({ [ITEM]: () => Promise.reject(new TypeError("Failed to fetch")) });
    expect((await failure(wish())).outcome).toBe("unknown");
    expect(asked).toEqual([`PATCH ${ITEM}`]);
  });
  it("takes a deletion for done only with its own answer", async () => {
    const remove = () => write("delete", "/api/v1/models/{model_id}", { path: { model_id: "7" }, query: { expected_revision: "3", confirm: "true" } });
    serve({ "/api/v1/models/7": () => json(item("7")) });
    expect((await failure(remove())).outcome).toBe("unknown");
    serve({ "/api/v1/models/7": () => new Response(null, { status: 204 }) });
    await expect(remove()).resolves.toBeUndefined();
  });
  it("is never unknown for a read", async () => {
    serve({ "/api/v1/tags": () => refusal(500, "INTERNAL_ERROR") });
    expect((await failure(read("/api/v1/tags", {}))).outcome).toBe("not_committed");
  });
});

describe("requests", () => {
  it("sends JSON to its own origin and accepts an empty answer", async () => {
    const send = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(() => Promise.resolve(new Response(null, { status: 204 })));
    vi.stubGlobal("fetch", send);
    const removal = write("delete", "/api/v1/tags/{entry_id}", {
      path: { entry_id: "4" },
      query: { expected_updated_at: "2026-12-22T06:00:00.123456Z", confirm: "true", expected_model_count: 0 },
    });
    await expect(removal).resolves.toBeUndefined();
    const [url, init] = send.mock.calls[0] ?? [];
    expect(url).toMatch(/^\/api\/v1\/tags\/4\?/);
    expect(init).toMatchObject({ method: "DELETE", credentials: "same-origin", redirect: "error" });
  });
  it("sends a picture as its own bytes and type", async () => {
    const send = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(() => Promise.resolve(json(item("7"))));
    vi.stubGlobal("fetch", send);
    const picture = new Blob(["x"], { type: "image/webp" });
    await write("put", "/api/v1/models/{model_id}/cover", { path: { model_id: "7" }, query: { expected_revision: "3" }, body: picture });
    const init = send.mock.calls[0]?.[1];
    expect(init?.body).toBe(picture);
    expect(init?.headers).toMatchObject({ "Content-Type": "image/webp" });
  });
  it("lets the browser set the type of a form", async () => {
    const send = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(() => Promise.resolve(json({
      session_id: "a".repeat(32), file_type: "csv", expires_at: "2026-12-24T06:00:00Z", default_sheet: "", sheets: [{ name: "", first_rows: [] }],
    }, 201)));
    vi.stubGlobal("fetch", send);
    await write("post", "/api/v1/imports/sessions", { body: new FormData() });
    expect(send.mock.calls[0]?.[1].headers).not.toHaveProperty("Content-Type");
  });
  it("passes a cancelled read on as cancelled, not as a failure", async () => {
    const controller = new AbortController();
    vi.stubGlobal("fetch", (_: string, init: RequestInit) => new Promise((_done, fail) => {
      init.signal?.addEventListener("abort", () => fail(init.signal?.reason as Error));
    }));
    const work = read("/api/v1/tags", { signal: controller.signal });
    controller.abort();
    await expect(work).rejects.toMatchObject({ name: "AbortError" });
  });
  it("takes the name of a download from the server", async () => {
    serve({
      "/api/v1/exports": () =>
        new Response("a", { headers: { "Content-Disposition": "attachment; filename=\"x.csv\"; filename*=UTF-8''%E6%94%B6%E8%97%8F.csv" } }),
    });
    expect((await download("/api/v1/exports", { query: { format: "csv" } })).filename).toBe("收藏.csv");
  });
});
