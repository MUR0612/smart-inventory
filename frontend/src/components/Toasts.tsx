import { createContext, type ReactNode, useCallback, useContext, useMemo, useRef, useState } from "react";
import { useI18n } from "../i18n/i18n.ts";
import { Button } from "./controls.tsx";
import { Notice, type Tone } from "./feedback.tsx";

interface Toast {
  id: number;
  tone: Tone;
  text: string;
}
type Announce = (tone: Tone, text: string) => void;
const Context = createContext<Announce | null>(null);
const SHOWN_MS = 6000;

/** Short news about something that is done. A problem that needs a decision belongs on the page (WriteNotice). */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(0);
  const remove = useCallback((id: number) => setToasts((all) => all.filter((toast) => toast.id !== id)), []);
  const announce = useCallback<Announce>(
    (tone, text) => {
      next.current += 1;
      const id = next.current;
      setToasts((all) => [...all.slice(-2), { id, tone, text }]);
      if (tone === "success" || tone === "info") setTimeout(() => remove(id), SHOWN_MS);
    },
    [remove],
  );
  const value = useMemo(() => announce, [announce]);
  return (
    <Context value={value}>
      {children}
      <div className="toasts" role="status">
        {toasts.map(({ id, tone, text }) => (
          <Notice key={id} tone={tone}>
            <span>{text}</span>
            <Button variant="link" onClick={() => remove(id)}>
              {t("close")}
            </Button>
          </Notice>
        ))}
      </div>
    </Context>
  );
}

export function useToast(): Announce {
  const announce = useContext(Context);
  if (!announce) throw new Error("ToastProvider is missing");
  return announce;
}
