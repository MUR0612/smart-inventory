import { useEffect, useSyncExternalStore } from "react";
import type { Preview, Row, Strategy } from "./importState.ts";

/** An import that was sent and whose result nobody knows. */
export interface Unresolved {
  file: string;
  strategy: Strategy;
  /** When the server opened the session, in its own time. What the import has added is newer. */
  since: number;
  rows: readonly Row[];
  /** What the names of the file meant when it was sent. */
  classifications: Preview["classifications"];
}

/** How long the server keeps a session (Batch 3 contract §3). */
const SESSION_MS = 30 * 60_000;

export function sessionStart(expiresAt: string): number {
  return Date.parse(expiresAt) - SESSION_MS;
}

/**
 * Outside of the page, so that leaving it or losing the session does not forget the question: an incremental import
 * that is sent a second time adds its quantities a second time. In memory only, because it holds collection data.
 */
let current: Unresolved | null = null;
/** The other tabs that have an open question. They tell each other only that, never what was imported. */
const elsewhere = new Set<string>();
const watchers = new Set<() => void>();
const tell = () => {
  watchers.forEach((watcher) => {
    watcher();
  });
};
const tab = crypto.randomUUID();
const tabs = new BroadcastChannel("dcms-unresolved-import");
const say = (open: boolean) => {
  tabs.postMessage({ tab, open });
};
tabs.onmessage = ({ data }: MessageEvent<{ tab: string; open?: boolean }>) => {
  if (data.open === undefined) {
    if (current) say(true); // a tab that was just opened asks
    return;
  }
  if (data.open) elsewhere.add(data.tab);
  else elsewhere.delete(data.tab);
  tell();
};
tabs.postMessage({ tab });
window.addEventListener("pagehide", () => {
  if (current) say(false);
});
window.addEventListener("pageshow", ({ persisted }) => {
  if (persisted && current) say(true);
});

export function setUnresolved(next: Unresolved | null): void {
  if (Boolean(next) !== Boolean(current)) say(next !== null);
  current = next;
  tell();
}

function watch(watcher: () => void) {
  watchers.add(watcher);
  return () => watchers.delete(watcher);
}

export function useUnresolved(): Unresolved | null {
  return useSyncExternalStore(watch, () => current);
}

export const unresolvedElsewhere = () => elsewhere.size > 0;

export function useUnresolvedElsewhere(): boolean {
  return useSyncExternalStore(watch, unresolvedElsewhere);
}

/** On every page: a reload forgets the open question, so it asks first. */
export function useUnresolvedWarning(): void {
  const open = useUnresolved() !== null;
  useEffect(() => {
    if (!open) return;
    const ask = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [open]);
}
