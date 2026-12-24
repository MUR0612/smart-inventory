import { useCallback, useEffect, useRef, useState } from "react";
import { type ApiError, toApiError } from "./errors.ts";

interface Settled<T> {
  request: number;
  key: string;
  data: T | undefined;
  error: ApiError | null;
}

export interface ReadState<T> {
  /** Never data of a failed request: a failure must not look like an empty collection. */
  data: T | undefined;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
}

/**
 * Read once for each key. A new key cancels the request before it, and a late answer of that one is dropped,
 * so an older result never replaces a newer one. With keepPrevious the former data stays while the next loads.
 */
export function useRead<T>(
  key: string,
  load: (signal: AbortSignal) => Promise<T>,
  { keepPrevious = false }: { keepPrevious?: boolean } = {},
): ReadState<T> {
  const [attempt, setAttempt] = useState(0);
  // Every request has its own number: back at an earlier key (A, B, A) the earlier answer is not the current one.
  const [asked, setAsked] = useState({ key, attempt, request: 0 });
  if (asked.key !== key || asked.attempt !== attempt) setAsked({ key, attempt, request: asked.request + 1 });
  const { request } = asked;
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const latest = useRef(load);
  useEffect(() => {
    latest.current = load;
  });
  useEffect(() => {
    const controller = new AbortController();
    latest.current(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setSettled({ request, key, data, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setSettled({ request, key, data: undefined, error: toApiError(error) });
      },
    );
    return () => controller.abort();
  }, [request, key]);
  const reload = useCallback(() => setAttempt((count) => count + 1), []);
  const current = settled?.request === request;
  const usable = settled !== null && (current || keepPrevious || settled.key === key);
  return {
    data: usable ? settled.data : undefined,
    error: current ? settled.error : null,
    loading: !current,
    reload,
  };
}
