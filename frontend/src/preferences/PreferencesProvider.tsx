import { createContext, type ReactNode, useCallback, useContext, useLayoutEffect, useMemo, useState } from "react";
import { DEFAULTS, loadPreferences, type Preferences, savePreferences } from "./storage.ts";

interface PreferencesValue extends Preferences {
  change: (next: Partial<Preferences>) => void;
  reset: () => void;
}

const Context = createContext<PreferencesValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState(loadPreferences);
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = preferences.theme;
    root.dataset.density = preferences.density;
    root.lang = preferences.locale;
    savePreferences(preferences);
  }, [preferences]);
  const change = useCallback((next: Partial<Preferences>) => setPreferences((now) => ({ ...now, ...next })), []);
  const reset = useCallback(() => setPreferences(DEFAULTS), []);
  const value = useMemo(() => ({ ...preferences, change, reset }), [preferences, change, reset]);
  return <Context value={value}>{children}</Context>;
}

export function usePreferences(): PreferencesValue {
  const value = useContext(Context);
  if (!value) throw new Error("PreferencesProvider is missing");
  return value;
}
