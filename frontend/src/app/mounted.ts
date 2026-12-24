import { useEffect, useRef } from "react";

/** Whether the component is still on the page, for what follows a write: it must not act on a page that was left. */
export function useMounted(): () => boolean {
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  return () => mounted.current;
}
