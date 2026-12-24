import { useEffect, useState } from "react";
import { useLocation } from "react-router";
import { SearchField } from "../../components/controls.tsx";
import { useI18n } from "../../i18n/i18n.ts";

const TYPING_MS = 300;

/** What is typed shows at once; the list follows when the typing stops. */
export function Search({ id, label, value, onSearch }: { id: string; label: string; value: string; onSearch: (value: string) => void }) {
  const { t } = useI18n();
  const [text, setText] = useState(value);
  const [known, setKnown] = useState(value);
  const { state } = useLocation() as { state: { focusSearch?: boolean } | null };
  if (known !== value) {
    // Changed from outside: the back button, or the filters were cleared.
    setKnown(value);
    setText(value);
  }
  useEffect(() => {
    if (state?.focusSearch) document.getElementById("collection-search")?.focus();
  }, [state]);
  useEffect(() => {
    if (text === value) return;
    const timer = setTimeout(() => {
      setKnown(text);
      onSearch(text);
    }, TYPING_MS);
    return () => clearTimeout(timer);
  }, [text, value, onSearch]);
  return <SearchField id={id} label={label} placeholder={t("list.searchHint")} value={text} onChange={(event) => setText(event.target.value)} />;
}
