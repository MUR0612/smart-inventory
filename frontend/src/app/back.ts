import { useCallback } from "react";
import { useLocation, useNavigate } from "react-router";

/**
 * Whether the entry before this one is a page of this application. The key alone does not tell: the first page can have
 * been replaced, and then going back would leave the application. The browser router counts its entries in `idx`.
 */
export function useHasPrevious(): boolean {
  const { key } = useLocation();
  const { idx } = (window.history.state ?? {}) as { idx?: number };
  return key !== "default" && idx !== 0;
}

/** Back in the history, or to `fallback` when this is the first page. */
export function useGoBack(fallback: string): () => void {
  const navigate = useNavigate();
  const previous = useHasPrevious();
  return useCallback(() => void (previous ? navigate(-1) : navigate(fallback, { replace: true })), [navigate, previous, fallback]);
}
