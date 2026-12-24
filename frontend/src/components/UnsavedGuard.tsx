import { type ReactNode, useEffect, useRef } from "react";
import { useBlocker } from "react-router";
import { useI18n } from "../i18n/i18n.ts";
import { ConfirmDialog } from "./overlays.tsx";

/**
 * Asks before a page with unsaved input is left. `allow` lets the next navigation pass, after the input was saved.
 * While a write is running the page is held: what follows the write belongs to it.
 * A change of the address that stays on the page, such as the language, never asks.
 */
export function useUnsavedGuard(dirty: boolean, pending = false): { dialog: ReactNode; allow: () => void } {
  const { t } = useI18n();
  const allowed = useRef(false);
  const blocker = useBlocker(({ currentLocation, nextLocation }) => (dirty || pending) && !allowed.current && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (!dirty && !pending) return;
    const ask = (event: BeforeUnloadEvent) => {
      if (!allowed.current) event.preventDefault();
    };
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [dirty, pending]);
  return {
    allow: () => {
      allowed.current = true;
    },
    dialog:
      blocker.state === "blocked" ? (
        <ConfirmDialog title={t("unsaved.title")} confirmLabel={t("unsaved.leave")} danger pending={pending} onConfirm={() => blocker.proceed()} onCancel={() => blocker.reset()}>
          <p>{t("unsaved.text")}</p>
        </ConfirmDialog>
      ) : null,
  };
}
