import { useState } from "react";
import { type Candidate, completeRows, matchKey, type Online } from "../../api/reference.ts";
import { Button, Field, Select } from "../../components/controls.tsx";
import { Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { periodOf, periodText } from "../item-form/form.ts";
import { fillEmpty, fillText } from "../reference/fill.ts";
import type { Fill, Preview, Row, RowChoice } from "./importState.ts";

const MOST = 200;
/** Rows in one request. Online lookups go out at one a second, and a request has to end within the write timeout. */
const BATCH = 50;
const textOf = (value: unknown) => (typeof value === "string" ? value.trim() : "");
const yearOf = (row: Row) => {
  const { vehicle_year, vehicle_year_end } = periodOf(row.values);
  return periodText(vehicle_year, vehicle_year_end);
};

/** What the file itself says: a value that a choice has filled in counts as empty. */
function fileValues(row: Row, fill: Fill | undefined) {
  return {
    generation: fill?.generation ? "" : textOf(row.values.generation),
    vehicle_variant: fill?.vehicle_variant ? "" : textOf(row.values.vehicle_variant),
    vehicle_year: fill?.vehicle_year ? "" : yearOf(row),
  };
}

/** The same text for the same filled values. */
const fillKey = (fill: Fill | undefined) => (fill ? JSON.stringify([fill.generation ?? "", fill.vehicle_variant ?? "", fill.vehicle_year ?? ""]) : "");

/** Optional: suggests generation, version and vehicle year for new rows that miss one. The preview after it gives the token. */
export function ImportCompletion({ preview, rows, change }: { preview: Preview; rows: RowChoice[]; change: (choice: RowChoice) => void }) {
  const { t } = useI18n();
  const { onlineLookup } = usePreferences();
  const [found, setFound] = useState<{ rows: Map<number, Candidate[]>; online: Online } | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const choices = new Map(rows.map((choice) => [choice.row, choice]));
  // Only rows that would become new items: nothing that is stored is completed by the way.
  // A row with a filled value stays listed, also when the value made it match a stored item: it can be taken back.
  const targets = preview.rows.filter((row) => {
    const choice = choices.get(row.row);
    if (choice?.action === "skip") return false;
    if (choice?.fill) return true;
    return (row.status === "new" || row.status === "needs_resolution") && !row.model_id &&
      textOf(row.values.car_brand) !== "" && textOf(row.values.model_name) !== "" &&
      (textOf(row.values.generation) === "" || yearOf(row) === "");
  });
  /** The brand under which the row will be stored: the chosen catalog entry, not the text of the file. */
  const brandOf = (row: Row) => {
    const written = textOf(row.values.car_brand);
    const { brands } = preview.classifications;
    const entry = brands.find(({ name }) => name === written) ?? brands.find(({ name }) => matchKey(name) === matchKey(written));
    return entry?.stored_name ?? written;
  };
  if (targets.length === 0) return null;
  const lookUp = async () => {
    setBusy(true);
    setFailed(false);
    try {
      // A generation of the file narrows the candidates, so that no other generation gives its years.
      const asked = targets.slice(0, MOST).map((row) => ({
        row: row.row, brand: brandOf(row), model_name: textOf(row.values.model_name),
        generation: fileValues(row, choices.get(row.row)?.fill).generation || null,
      }));
      const offers = new Map<number, Candidate[]>();
      let online: Online = "off";
      for (let from = 0; from < asked.length; from += BATCH) {
        const answer = await completeRows(asked.slice(from, from + BATCH), onlineLookup);
        answer.rows.forEach(({ row, candidates }) => offers.set(row, candidates));
        if (online !== "failed") online = answer.online;
        setFound({ rows: new Map(offers), online });
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="section stack tight">
      <h3>{t("completion.title")}</h3>
      <p className="muted">{t("completion.hint", { count: targets.length, most: MOST })}</p>
      <div>
        <Button pending={busy} onClick={() => void lookUp()}>{t("completion.lookUp")}</Button>
      </div>
      {failed && <Notice tone="warning" live>{t("reference.failed")}</Notice>}
      {found?.online === "failed" && <Notice tone="warning" live>{t("reference.onlineFailed")}</Notice>}
      {found && !targets.some((row) => found.rows.get(row.row)?.length) && <p className="muted" role="status">{t("reference.none")}</p>}
      {targets.map((row) => {
        const choice = choices.get(row.row) ?? { row: row.row, action: "import" as const, apply_changes: false, create_distinct: false, accept_numeric: false };
        const { fill, ...plain } = choice;
        const own = fileValues(row, fill);
        const offers = new Map<string, { value: Fill; label: string }>();
        for (const candidate of found?.rows.get(row.row) ?? []) {
          const value: Fill = fillEmpty(own, candidate);
          if (Object.keys(value).length === 0 || offers.has(fillKey(value))) continue;
          // Without a generation among the filled fields, the car of the years has to be named.
          const car = value.generation ? "" : [candidate.model_name, candidate.generation, candidate.variant].filter(Boolean).join("・");
          offers.set(fillKey(value), { value, label: car ? `${fillText(t, value)} (${car})` : fillText(t, value) });
        }
        if (fill && !offers.has(fillKey(fill))) offers.set(fillKey(fill), { value: fill, label: fillText(t, fill) });
        if (offers.size === 0) return null;
        return (
          <Field key={row.row} label={[`${t("exchange.rowNumber", { row: row.row })} · ${textOf(row.values.car_brand)} ${textOf(row.values.model_name)}`, own.generation].filter(Boolean).join(" ")}>
            {(control) => (
              <Select
                {...control}
                value={fillKey(fill)}
                choices={[
                  { value: "", label: t("completion.keep") },
                  ...[...offers].map(([value, { label }]) => ({ value, label })),
                ]}
                onChange={(value) => {
                  const next = offers.get(value)?.value;
                  change(next ? { ...plain, fill: next } : plain);
                }}
              />
            )}
          </Field>
        );
      })}
    </section>
  );
}
