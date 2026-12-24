import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "./errors.ts";
import { useRead } from "./useRead.ts";
import { useWrite } from "./useWrite.ts";

function deferred<T>() {
  let done!: (value: T) => void;
  let fail!: (reason: unknown) => void;
  const promise = new Promise<T>((resolve, reject) => {
    done = resolve;
    fail = reject;
  });
  return { promise, done, fail };
}

describe("useRead", () => {
  it("drops the late answer of an earlier query and cancels its request", async () => {
    const answers = { a: deferred<string>(), b: deferred<string>() };
    const signals: AbortSignal[] = [];
    const { result, rerender } = renderHook(
      ({ key }: { key: "a" | "b" }) =>
        useRead(key, (signal) => {
          signals.push(signal);
          return answers[key].promise;
        }),
      { initialProps: { key: "a" } },
    );
    rerender({ key: "b" });
    expect(signals.map((signal) => signal.aborted)).toEqual([true, false]);
    await act(async () => {
      answers.b.done("newer");
      await answers.b.promise;
    });
    await act(async () => {
      answers.a.done("older");
      await answers.a.promise;
    });
    expect(result.current).toMatchObject({ data: "newer", loading: false });
  });
  it("shows no data after a failure, also when there was some before", async () => {
    const answers = [() => Promise.resolve("first"), () => Promise.reject(new ApiError("NETWORK_ERROR", 0, "not_committed"))];
    const { result } = renderHook(() => useRead("same", () => answers.shift()?.() ?? Promise.resolve("third"), { keepPrevious: true }));
    await waitFor(() => expect(result.current.data).toBe("first"));
    act(() => result.current.reload());
    expect(result.current).toMatchObject({ data: "first", loading: true });
    await waitFor(() => expect(result.current.error?.code).toBe("NETWORK_ERROR"));
    expect(result.current.data).toBeUndefined();
    act(() => result.current.reload());
    await waitFor(() => expect(result.current).toMatchObject({ data: "third", error: null }));
  });
  it("does not take the first answer for the current one when the key comes back", async () => {
    const answers = [Promise.resolve("first"), new Promise<string>(() => undefined), Promise.resolve("again")];
    const { result, rerender } = renderHook(({ key }) => useRead(key, () => answers.shift() ?? Promise.reject(new Error("too many")), { keepPrevious: true }), {
      initialProps: { key: "a" },
    });
    await waitFor(() => expect(result.current.data).toBe("first"));
    rerender({ key: "b" });
    rerender({ key: "a" });
    expect(result.current).toMatchObject({ data: "first", loading: true });
    await waitFor(() => expect(result.current).toMatchObject({ data: "again", loading: false }));
  });
  it("does not show one item under the key of another", async () => {
    const { result, rerender } = renderHook(({ key }) => useRead(key, () => (key === "7" ? Promise.resolve("seven") : new Promise<string>(() => undefined))), {
      initialProps: { key: "7" },
    });
    await waitFor(() => expect(result.current.data).toBe("seven"));
    rerender({ key: "8" });
    expect(result.current).toMatchObject({ data: undefined, loading: true });
  });
});

describe("useWrite", () => {
  it("sends once however often it is asked", async () => {
    const answer = deferred<string>();
    const send = vi.fn(() => answer.promise);
    const { result } = renderHook(() => useWrite("item 7", () => Promise.resolve()));
    act(() => {
      void result.current.run(send);
      void result.current.run(send);
    });
    expect(send).toHaveBeenCalledTimes(1);
    expect(result.current.state.status).toBe("pending");
    await act(async () => {
      answer.done("ok");
      await answer.promise;
    });
    expect(result.current.state.status).toBe("success");
  });
  it.each([
    ["an unknown outcome", new ApiError("DATABASE_UNAVAILABLE", 503, "unknown")],
    ["a revision conflict", new ApiError("STALE_DATA_VERSION", 409, "not_committed")],
  ])("after %s it sends nothing until the current state has been read", async (_, error) => {
    const readCurrent = vi.fn<() => Promise<void>>().mockRejectedValueOnce(new Error("offline")).mockResolvedValue(undefined);
    const send = vi.fn(() => Promise.reject(error));
    const { result } = renderHook(() => useWrite("item 8", readCurrent));
    await act(() => result.current.run(send));
    expect(result.current.state.status).toBe("must_read");
    act(() => result.current.dismiss());
    await act(() => result.current.run(send));
    expect(send).toHaveBeenCalledTimes(1);
    await act(() => result.current.readAgain());
    expect(result.current.state.status).toBe("must_read"); // reading failed, so it is still unknown
    await act(() => result.current.readAgain());
    expect(result.current.state.status).toBe("idle");
    expect(send).toHaveBeenCalledTimes(1); // reading does not send it again either
  });
  it("remembers a running write and an unknown outcome when the form is closed and opened again", async () => {
    const answer = deferred<string>();
    const send = vi.fn(() => answer.promise);
    const open = () => renderHook(() => useWrite("item 9", () => Promise.resolve()));
    const first = open();
    act(() => void first.result.current.run(send));
    first.unmount();
    const second = open();
    expect(second.result.current.state.status).toBe("pending");
    await act(() => second.result.current.run(send));
    second.unmount();
    answer.fail(new ApiError("NETWORK_ERROR", 0, "unknown"));
    await answer.promise.catch(() => undefined);
    const third = open();
    await waitFor(() => expect(third.result.current.state.status).toBe("must_read"));
    await act(() => third.result.current.run(send));
    expect(send).toHaveBeenCalledTimes(1);
    await act(() => third.result.current.readAgain());
    expect(third.result.current.state.status).toBe("idle");
  });
  it("lets the user correct an input that was refused", async () => {
    const { result } = renderHook(() => useWrite("item 7", () => Promise.resolve()));
    await act(() => result.current.run(() => Promise.reject(new ApiError("VALIDATION_ERROR", 422, "not_committed"))));
    expect(result.current.state.status).toBe("failed");
    await act(() => result.current.run(() => Promise.resolve("ok")));
    expect(result.current.state.status).toBe("success");
  });
});
