import { useI18n } from "../i18n/i18n.ts";
import { usePreferences } from "../preferences/PreferencesProvider.tsx";
import type { Locale } from "../preferences/storage.ts";
import { Select } from "./controls.tsx";

/** Each language is written in itself, so that it can be found from any other. */
const LANGUAGES: { value: Locale; label: string }[] = [
  { value: "zh-TW", label: "繁體中文" },
  { value: "en", label: "English" },
  { value: "ja", label: "日本語" },
];

export function LanguageSelect({ id, className }: { id?: string; className?: string }) {
  const { t } = useI18n();
  const { locale, change } = usePreferences();
  return (
    <Select
      {...(id ? { id } : { "aria-label": `${t("language")} / Language` })}
      {...(className ? { className } : {})}
      value={locale}
      choices={LANGUAGES}
      onChange={(value) => change({ locale: value as Locale })}
    />
  );
}
