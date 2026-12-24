import { useCallback, useSyncExternalStore } from "react";
import { type ApiError, failureKind, toApiError } from "./errors.ts";
import { refreshReads } from "./refresh.ts";

export type WriteState =
  | { status: "idle"; error: null }
  | { status: "pending"; error: null }
  | { status: "success"; error: null }
  | { status: "failed"; error: ApiError }
  /** The outcome is unknown or the data is newer: read again before the next write. */
  | { status: "must_read"; error: ApiError; reading: boolean };

const IDLE: WriteState = { status: "idle", error: null };

/**
 * By subject, outside of the components: a form that is closed and opened again must not forget that a write is
 * still running or that its outcome is unknown. In memory only; a reload of the page reads everything anew.
 */
const states = new Map<string, WriteState>();
const watchers = new Map<string, Set<() => void>>();

function stateOf(subject: string): WriteState {
  return states.get(subject) ?? IDLE;
}

function forgetWhenUnseen(subject: string): void {
  const { status } = stateOf(subject);
  if (!watchers.has(subject) && status !== "pending" && status !== "must_read") states.delete(subject);
}

function change(subject: string, next: WriteState): void {
  states.set(subject, next);
  watchers.get(subject)?.forEach((tell) => {
    tell();
  });
  forgetWhenUnseen(subject);
}

function watch(subject: string, tell: () => void): () => void {
  const all = watchers.get(subject) ?? new Set();
  watchers.set(subject, all.add(tell));
  return () => {
    all.delete(tell);
    if (all.size === 0) watchers.delete(subject);
    forgetWhenUnseen(subject);
  };
}

/**
 * One write at a time for each subject (what the write changes, such as "item 7"), never repeated by the program.
 * After an unknown outcome or a revision conflict, `run` does nothing until `readAgain` has read the current state.
 * Then the user decides; nothing is sent on its own.
 * After a success, and after reading again, everything that is on the screen is read anew.
 */
export function useWrite(subject: string, readCurrent: () => Promise<unknown>) {
  const state = useSyncExternalStore(
    useCallback((tell: () => void) => watch(subject, tell), [subject]),
    () => stateOf(subject),
  );

  const run = useCallback(
    async <T>(send: () => Promise<T>): Promise<T | undefined> => {
      const { status } = stateOf(subject);
      if (status === "pending" || status === "must_read") return undefined;
      change(subject, { status: "pending", error: null });
      try {
        const answer = await send();
        change(subject, { status: "success", error: null });
        refreshReads();
        return answer;
      } catch (thrown) {
        const error = toApiError(thrown);
        const kind = failureKind(error);
        change(subject, kind === "unknown" || kind === "conflict" ? { status: "must_read", error, reading: false } : { status: "failed", error });
        // Refused because the stored data is not what this page shows.
        if (error.outcome === "not_committed" && (error.status === 404 || error.status === 409) && kind !== "conflict") refreshReads();
        return undefined;
      }
    },
    [subject],
  );

  const readAgain = useCallback(async (): Promise<boolean> => {
    const current = stateOf(subject);
    if (current.status !== "must_read" || current.reading) return false;
    change(subject, { ...current, reading: true });
    try {
      await readCurrent();
      change(subject, IDLE);
      refreshReads();
      return true;
    } catch {
      change(subject, { ...current, reading: false });
      return false;
    }
  }, [subject, readCurrent]);

  /** Close a notice. A state that asks for reading stays. */
  const dismiss = useCallback(() => {
    const { status } = stateOf(subject);
    if (status === "failed" || status === "success") change(subject, IDLE);
  }, [subject]);

  return { state, run, readAgain, dismiss };
}
