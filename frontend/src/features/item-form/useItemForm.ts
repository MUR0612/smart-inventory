import { useState } from "react";
import type { ApiError } from "../../api/errors.ts";
import { useI18n } from "../../i18n/i18n.ts";
import { type ItemValues, fieldsOf, problemsOf, type StartValues } from "./form.ts";
import { layersWith, type Problems } from "./ItemFields.tsx";

/** What was typed, what is wrong with it, and which layers are open. */
export function useItemForm(initial: ItemValues, initialStart: StartValues | null, firstOpen: readonly number[] = [0]) {
  const { t, error: explain } = useI18n();
  const [values, setValues] = useState(initial);
  const [start, setStart] = useState(initialStart);
  const [open, setOpen] = useState<readonly number[]>(firstOpen);
  const [checked, setChecked] = useState(false);
  const [refused, setRefused] = useState<Problems>({});
  const [confirmed, setConfirmed] = useState(false);

  const found = problemsOf(values, start);
  const problems: Problems = {
    ...refused,
    ...(checked ? Object.fromEntries(Object.entries(found).map(([field, message]) => [field, t(message)])) : {}),
  };
  const reveal = (wrong: Problems) => setOpen((now) => [...new Set([...now, ...layersWith(wrong)])]);
  const forget = (fields: string[]) => {
    setRefused((now) => Object.fromEntries(Object.entries(now).filter(([field]) => !fields.includes(field))));
    // The comparison with similar items was made for other values.
    setConfirmed(false);
  };
  return {
    values,
    start,
    open,
    setOpen,
    problems,
    confirmed,
    setConfirmed,
    change: (next: Partial<ItemValues>) => {
      setValues((now) => ({ ...now, ...next }));
      forget(Object.keys(next));
    },
    changeStart: (next: Partial<StartValues>) => {
      setStart((now) => now && { ...now, ...next });
      forget(Object.keys(next));
    },
    replace: setValues,
    /** Marks and opens what is wrong; true when the form can be sent. */
    check: (): boolean => {
      setChecked(true);
      reveal(Object.fromEntries(Object.entries(found)));
      return Object.keys(found).length === 0;
    },
    /** Puts a refusal of the server next to its fields. False: it names none. */
    refuse: (error: ApiError): boolean => {
      const wrong = Object.fromEntries(fieldsOf(error).map((field) => [field, explain(error)]));
      setRefused(wrong);
      // The next report can name other items than the one that was agreed to.
      setConfirmed(false);
      reveal(wrong);
      return Object.keys(wrong).length > 0;
    },
    reset: (next: ItemValues, nextStart: StartValues | null) => {
      setValues(next);
      setStart(nextStart);
      setChecked(false);
      setRefused({});
      setConfirmed(false);
      setOpen(firstOpen);
    },
  };
}
export type ItemForm = ReturnType<typeof useItemForm>;
