import { useEffect, useLayoutEffect, useRef } from "react";
import { NavigationType, useLocation, useNavigationType } from "react-router";

/**
 * Where each entry of the history was scrolled to. In memory only. The browser restores the position itself, but a
 * list is not there yet at that moment, so the list does it again when its rows are on the page.
 */
const positions = new Map<string, number>();

/** Once, in the shell. */
export function useScrollMemory(): void {
  const { key, pathname } = useLocation();
  const how = useNavigationType();
  const shown = useRef({ key, pathname });
  // Before the browser reports the scrolling that a shorter new page causes: that belongs to the new entry.
  useLayoutEffect(() => {
    if (shown.current.key !== key && shown.current.pathname === pathname && how !== NavigationType.Pop) positions.set(key, window.scrollY);
    shown.current = { key, pathname };
  }, [key, pathname, how]);
  useEffect(() => {
    const remember = () => positions.set(shown.current.key, window.scrollY);
    window.addEventListener("scroll", remember, { passive: true });
    return () => window.removeEventListener("scroll", remember);
  }, []);
}

/** For a page whose content arrives later. */
export function useRestoredScroll(ready: boolean): void {
  const { key } = useLocation();
  const how = useNavigationType();
  // Taken on the first render: an empty page scrolls to the top before the rows are there.
  const wanted = useRef(how === NavigationType.Pop ? positions.get(key) : undefined);
  useLayoutEffect(() => {
    if (!ready || wanted.current === undefined) return;
    window.scrollTo(0, wanted.current);
    wanted.current = undefined;
  }, [ready]);
}
