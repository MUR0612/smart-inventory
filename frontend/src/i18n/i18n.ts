import { useMemo } from "react";
import type { ApiError } from "../api/errors.ts";
import { catalogMessages } from "../features/catalog/messages.ts";
import { exchangeMessages } from "../features/exchange/messages.ts";
import { settingsMessages } from "../features/settings/messages.ts";
import { usePreferences } from "../preferences/PreferencesProvider.tsx";
import type { Locale } from "../preferences/storage.ts";
import en from "./en.json";
import ja from "./ja.json";
import zhTW from "./zh-TW.json";

/** Texts of one workspace stay next to it; the others are in the three files of this directory. */
const added = {
  "zh-TW": { ...catalogMessages["zh-TW"], ...exchangeMessages["zh-TW"], ...settingsMessages["zh-TW"] },
  en: { ...catalogMessages.en, ...exchangeMessages.en, ...settingsMessages.en },
  ja: { ...catalogMessages.ja, ...exchangeMessages.ja, ...settingsMessages.ja },
};
export type MessageKey = keyof typeof zhTW | keyof (typeof added)["zh-TW"];
type Values = Record<string, string | number>;
/** The compiler refuses a language in which a text is missing. */
export const MESSAGES: Record<Locale, Record<MessageKey, string>> = {
  "zh-TW": { ...zhTW, ...added["zh-TW"] },
  en: { ...en, ...added.en },
  ja: { ...ja, ...added.ja },
};

export function isMessageKey(key: string): key is MessageKey {
  return Object.hasOwn(MESSAGES["zh-TW"], key);
}

export function translator(locale: Locale) {
  const messages = MESSAGES[locale];
  const numbers = new Intl.NumberFormat(locale);
  const plural = new Intl.PluralRules(locale);
  const regions = new Intl.DisplayNames(locale, { type: "region" });
  const dates = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });

  const t = (key: MessageKey, values: Values = {}): string =>
    messages[key].replace(/\{(\w+)\}/g, (whole, name: string) => {
      const value = values[name];
      return value === undefined ? whole : typeof value === "number" ? numbers.format(value) : value;
    });
  return {
    t,
    number: (value: number) => numbers.format(value),
    /** The word for a unit, next to a number that is shown on its own. */
    unit: (name: "model" | "item", count: number) =>
      t(plural.select(count) === "one" ? `unit.${name}.one` : `unit.${name}.other`),
    date: (value: string) => dates.format(new Date(value)),
    /** The country list is part of the program, so its names follow the language. */
    country: (country: { code: string; name: string }): string => {
      try {
        const name = regions.of(country.code);
        return name && name !== country.code ? name : country.name;
      } catch {
        return country.name;
      }
    },
    /** Stable codes decide the text; the English message of the server is never shown. */
    error: (error: ApiError): string => {
      const key = `error.${error.code}`;
      return isMessageKey(key) ? t(key) : t("error.unexpected", { code: error.code });
    },
  };
}

export function useI18n() {
  const { locale } = usePreferences();
  return useMemo(() => ({ locale, ...translator(locale) }), [locale]);
}
export type I18n = ReturnType<typeof useI18n>;
