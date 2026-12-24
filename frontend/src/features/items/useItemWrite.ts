import { useCallback, useRef, useState } from "react";
import { read } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { ApiError, failureKind } from "../../api/errors.ts";
import { useWrite } from "../../api/useWrite.ts";

/** The revision that the last write of each item was based on, to tell later whether that write took effect. */
const basedOn = new Map<string, string>();

/** What reading again showed after a write whose result was unknown or that met a newer revision. */
export interface Found {
  after: "unknown" | "conflict";
  /** same: nothing has changed since. changed: the item is newer. gone: it does not exist any more. */
  item: "same" | "changed" | "gone";
}

/**
 * Every write that changes one existing item goes through here, so that no two of them overlap. `onRead` gets the
 * current item while the next write is still held back.
 */
export function useItemWrite(id: string, onRead?: (item: Item) => void) {
  const [found, setFound] = useState<Found | null>(null);
  const revision = useRef<string | null>(null);
  const readCurrent = useCallback(async () => {
    try {
      const item = await read("/api/v1/models/{model_id}", { path: { model_id: id } });
      revision.current = item.revision;
      onRead?.(item);
    } catch (error) {
      // A clear answer as well: a deletion or a merge has taken effect.
      if (!(error instanceof ApiError && error.code === "MODEL_NOT_FOUND")) throw error;
      revision.current = null;
    }
  }, [id, onRead]);
  const { state, run: send, readAgain: again, dismiss } = useWrite(`item ${id}`, readCurrent);
  return {
    state,
    found,
    dismiss,
    /** The user has seen what was found and goes on. */
    goOn: useCallback(() => setFound(null), []),
    run: useCallback(
      <T>(based: string, request: () => Promise<T>) => {
        return send(() => {
          setFound(null);
          basedOn.set(id, based);
          return request();
        });
      },
      [id, send],
    ),
    readAgain: useCallback(async () => {
      const after = state.error && failureKind(state.error) === "conflict" ? "conflict" : "unknown";
      if (!(await again())) return false;
      const now = revision.current;
      setFound({ after, item: now === null ? "gone" : now === basedOn.get(id) ? "same" : "changed" });
      return true;
    }, [id, state, again]),
  };
}
export type ItemWrite = ReturnType<typeof useItemWrite>;
