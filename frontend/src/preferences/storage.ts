/** The only thing DCMS keeps in the browser: settings of the pages that say nothing about the collection (D20). */
export const THEMES = ["night", "factory"] as const;
export const DENSITIES = ["standard", "compact"] as const;
export const LOCALES = ["zh-TW", "en", "ja"] as const;
/** The columns of the collection table that can be shown or hidden. The name is always there. */
export const COLUMNS = ["brand", "generation", "edition", "maker", "scale", "livery", "color", "tuner", "vehicle_year", "owned", "preorder"] as const;
export type Theme = (typeof THEMES)[number];
export type Density = (typeof DENSITIES)[number];
export type Locale = (typeof LOCALES)[number];
export type ColumnKey = (typeof COLUMNS)[number];

export interface Preferences {
  theme: Theme;
  density: Density;
  locale: Locale;
  columns: readonly ColumnKey[];
  /** Whether the quick brand filter is open. */
  quickFilter: boolean;
  /** IDs of car brands. Names of tuning brands are data of the owner and are never stored (D20). */
  brandPins: readonly number[];
  /** Car data may be looked up on the public sources. Off until the owner says so. */
  onlineLookup: boolean;
}

export const MAX_PINS = 8;
export const DEFAULTS: Preferences = {
  theme: "night",
  density: "standard",
  locale: "zh-TW",
  columns: ["brand", "generation", "edition", "maker", "scale", "livery", "owned"],
  quickFilter: true,
  brandPins: [],
  onlineLookup: false,
};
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
  const { columns, brandPins } = stored;
  const isPin = (id: unknown): id is number => typeof id === "number" && Number.isInteger(id) && id > 0;
  return {
    theme: allowed(stored.theme, THEMES, DEFAULTS.theme),
    density: allowed(stored.density, DENSITIES, DEFAULTS.density),
    locale: allowed(stored.locale, LOCALES, DEFAULTS.locale),
    columns: Array.isArray(columns) ? COLUMNS.filter((column) => columns.includes(column)) : DEFAULTS.columns,
    quickFilter: stored.quickFilter !== false,
    onlineLookup: stored.onlineLookup === true,
    brandPins: Array.isArray(brandPins) ? [...new Set(brandPins.filter(isPin))].slice(0, MAX_PINS) : DEFAULTS.brandPins,
  };
}

export function savePreferences({ theme, density, locale, columns, quickFilter, brandPins, onlineLookup }: Preferences): void {
  // What is at its default is left out.
  const more = {
    ...(columns.join() === DEFAULTS.columns.join() ? {} : { columns }),
    ...(quickFilter ? {} : { quickFilter }),
    ...(brandPins.length === 0 ? {} : { brandPins }),
    ...(onlineLookup ? { onlineLookup } : {}),
  };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ theme, density, locale, ...more }));
  } catch {
    // The choice still holds for this visit.
  }
}
