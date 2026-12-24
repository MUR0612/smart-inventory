import type { ApiError } from "../../api/errors.ts";
import type { DuplicateReport, Item } from "../../api/types.ts";
import { detailPath } from "../../app/paths.ts";
import { Checkbox } from "../../components/controls.tsx";
import { Notice, orMissing } from "../../components/feedback.tsx";
import { type I18n, isMessageKey, useI18n } from "../../i18n/i18n.ts";
import { useItem } from "../items/useItem.ts";
import { type ItemField, type ItemValues, LABELS, valuesOf } from "./form.ts";
import type { Choices } from "./ItemFields.tsx";

/** The report in the details of DUPLICATE_MODEL and POTENTIAL_DUPLICATE. */
export function reportOf(error: ApiError | null): DuplicateReport | null {
  if (error?.code !== "DUPLICATE_MODEL" && error?.code !== "POTENTIAL_DUPLICATE") return null;
  const { result, match_ids, matches } = error.details as Partial<DuplicateReport>;
  return (result === "exact" || result === "potential") && Array.isArray(match_ids) && Array.isArray(matches) ? { result, match_ids, matches } : null;
}

function shown(field: ItemField, values: ItemValues, { t }: I18n, names: (field: ItemField, id: string) => string): string {
  if (field === "is_customized") return t(values.is_customized ? "yes" : "no");
  if (field === "tag_ids") return "";
  if (field === "car_brand_id" || field === "model_manufacturer_id") return names(field, values[field]);
  return orMissing(values[field]);
}

function Match({ match, typed, choices }: { match: DuplicateReport["matches"][number]; typed: ItemValues; choices: Choices }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { data } = useItem(match.id);
  const names = (item: Item | undefined) => (field: ItemField, id: string) => {
    if (item) return field === "car_brand_id" ? item.car_brand.name : item.model_manufacturer.name;
    const list = field === "car_brand_id" ? choices.brands.data : choices.makers.data;
    return list?.items.find((entry) => String(entry.id) === id)?.name ?? "—";
  };
  const fields = ["model_name", ...match.differing_fields.filter((field) => field !== "model_name")].filter((field): field is ItemField => Object.hasOwn(LABELS, field));
  return (
    <li className="stack tight">
      <div className="row apart">
        <span className="muted">{match.reasons.map((reason) => (isMessageKey(`reason.${reason}`) ? t(`reason.${reason}`) : reason)).join("・")}</span>
        <a href={detailPath(match.id)} target="_blank" rel="noreferrer">
          {t("duplicate.open", { name: match.model_name })}
        </a>
      </div>
      <div className="table-scroll" role="region" aria-label={match.model_name} tabIndex={0}>
        <table className="table compare">
          <thead>
            <tr>
              <th scope="col">{t("duplicate.field")}</th>
              <th scope="col">{t("duplicate.typed")}</th>
              <th scope="col">{t("duplicate.stored")}</th>
            </tr>
          </thead>
          <tbody>
            {fields.map((field) => (
              <tr key={field}>
                <th scope="row">{t(LABELS[field])}</th>
                <td>{shown(field, typed, i18n, names(undefined))}</td>
                <td>{data ? shown(field, valuesOf(data), i18n, names(data)) : "…"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </li>
  );
}

interface DuplicateNoticeProps {
  report: DuplicateReport;
  typed: ItemValues;
  choices: Choices;
  confirmed: boolean;
  onConfirm: (confirmed: boolean) => void;
}

/** An exact duplicate can never be confirmed. Similar items can, after they were compared. */
export function DuplicateNotice({ report, typed, choices, confirmed, onConfirm }: DuplicateNoticeProps) {
  const { t } = useI18n();
  if (report.result === "exact") {
    const [id] = report.match_ids;
    return (
      <Notice tone="error" title={t("duplicate.exactTitle")} live>
        <p>{t("duplicate.exactText")}</p>
        {id && (
          <a href={detailPath(id)} target="_blank" rel="noreferrer">
            {t("duplicate.openExisting")}
          </a>
        )}
      </Notice>
    );
  }
  return (
    <Notice tone="warning" title={t("duplicate.potentialTitle")} live>
      <p>{t("duplicate.potentialText", { count: report.match_ids.length })}</p>
      <ul className="plain stack">
        {report.matches.map((match) => (
          <Match key={match.id} match={match} typed={typed} choices={choices} />
        ))}
      </ul>
      {report.match_ids.length > report.matches.length && <p>{t("duplicate.more", { count: report.match_ids.length - report.matches.length })}</p>}
      <Checkbox label={t("duplicate.confirm")} checked={confirmed} onChange={onConfirm} />
    </Notice>
  );
}
