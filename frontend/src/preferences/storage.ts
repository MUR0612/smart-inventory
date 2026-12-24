/** The only thing DCMS keeps in the browser: three settings that say nothing about the collection. */
export const THEMES = ["night", "factory"] as const;
export const DENSITIES = ["standard", "compact"] as const;
export const LOCALES = ["zh-TW", "en", "ja"] as const;
export type Theme = (typeof THEMES)[number];
export type Density = (typeof DENSITIES)[number];
export type Locale = (typeof LOCALES)[number];

export interface Preferences {
  theme: Theme;
  density: Density;
  locale: Locale;
}

export const DEFAULTS: Preferences = { theme: "night", density: "standard", locale: "zh-TW" };
export const STORAGE_KEY = "dcms.preferences";

function allowed<T extends string>(value: unknown, choices: readonly T[], fallback: T): T {
  return choices.find((choice) => choice === value) ?? fallback;
}

export function loadPreferences(): Preferences {
  let stored: Partial<Record<keyof Preferences, unknown>> = {};
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
    if (typeof parsed === "object" && parsed !== null) stored = parsed;
  } catch {
    // Storage is blocked or damaged: the defaults always work.
  }
  return {
    theme: allowed(stored.theme, THEMES, DEFAULTS.theme),
    density: allowed(stored.density, DENSITIES, DEFAULTS.density),
    locale: allowed(stored.locale, LOCALES, DEFAULTS.locale),
  };
}

export function savePreferences({ theme, density, locale }: Preferences): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ theme, density, locale }));
  } catch {
    // The choice still holds for this visit.
  }
}
