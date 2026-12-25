import { useState } from "react";
import { Link } from "react-router";
import { Checkbox, Field, Input, Select } from "../../components/controls.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Badge, type Tone } from "../../components/feedback.tsx";
import { Pagination, type PageSize } from "../../components/Pagination.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { periodOf, periodText } from "../item-form/form.ts";
import {
  codeText, fieldName, kindLabels, kinds, type Preview, type Result, type Row, type RowChoice,
  statuses, strategies, type Strategy, valueText,
} from "./importState.ts";

export function PagedTable<T>({ label, rows, columns, rowKey }: {
  label: string;
  rows: readonly T[];
  columns: readonly Column<T>[];
  rowKey: (row: T) => string | number;
}) {
  const { t } = useI18n();
  const [requestedPage, setPage] = useState(1);
  const [size, setSize] = useState<PageSize>("25");
  const pages = Math.ceil(rows.length / Number(size));
  const page = Math.min(requestedPage, Math.max(1, pages));
  const start = (page - 1) * Number(size);
  if (rows.length === 0) return <p role="status">{t("exchange.noRows")}</p>;
  return (
    <>
      <DataTable wide label={label} rows={rows.slice(start, start + Number(size))} rowKey={rowKey} columns={columns} />
      <Pagination page={page} pages={pages} size={size} onPage={setPage} onSize={(size) => { setSize(size); setPage(1); }} />
    </>
  );
}

const tones: Partial<Record<Row["status"], Tone>> = { new: "success", update: "info", error: "error", needs_resolution: "warning" };

export function PreviewSummary({ preview }: { preview: Preview }) {
  const { t } = useI18n();
  return <div className="row" aria-live="polite">{statuses.map((status) => (
    <Badge key={status} {...(tones[status] ? { tone: tones[status] } : {})}>
      {t(`exchange.status.${status}`)} {preview.summary[status]}
    </Badge>
  ))}</div>;
}

function modelLink(id: string, label: string) {
  return <Link to={`/models/${encodeURIComponent(id)}`}>{label}</Link>;
}

export function RowReport({ row }: { row: Row }) {
  const { t } = useI18n();
  const details = [
    ...row.reasons.map((issue) => ({ issue, warning: false })),
    ...row.warnings.map((issue) => ({ issue, warning: true })),
  ];
  return (
    <div className="stack">
      {details.length > 0 && <ul>{details.map(({ issue: { code, field, fields, name, rows }, warning }, index) => (
        <li key={index}>
          {warning && <span className="visually-hidden">{t("tone.warning")} </span>}
          {typeof field === "string" && <strong>{fieldName(t, field)} · </strong>}{codeText(t, String(code))}
          {typeof name === "string" && <> {name}</>}
          {Array.isArray(fields) && <> {t("exchange.differs", { fields: fields.map((value) => fieldName(t, String(value))).join(", ") })}</>}
          {Array.isArray(rows) && <> {t("exchange.affectedRows", { rows: valueText(rows) })}</>}
        </li>
      ))}</ul>}
      {row.model_id && <div>
        {!row.matches.some((match) => match.model_id === row.model_id) && <>{t("exchange.exact")} · </>}
        {modelLink(row.model_id, t("exchange.modelLink", { id: row.model_id }))}
      </div>}
      {row.matches.length > 0 && <ul>{row.matches.map((match) => (
        <li key={match.model_id ?? match.row}>
          {match.model_id ? modelLink(match.model_id, match.model_name) : `${match.model_name} · ${t("exchange.rowNumber", { row: match.row ?? 0 })}`}
          {match.reasons.length > 0 && <div>{match.reasons.map((code) => codeText(t, code)).join(" · ")}</div>}
          {match.differing_fields.length > 0 && <div>{t("exchange.differs", { fields: match.differing_fields.map((field) => fieldName(t, field)).join(", ") })}</div>}
        </li>
      ))}</ul>}
      {!details.length && !row.model_id && !row.matches.length && "—"}
    </div>
  );
}

export function StrategyOptions({ value, change }: { value: Strategy; change: (strategy: Strategy) => void }) {
  const { t } = useI18n();
  return (
    <fieldset className="stack exchange-bare exchange-strategy">
      <legend>{t("exchange.strategy")}</legend>
      {strategies.map((strategy) => (
        <label key={strategy} className="exchange-option">
          <input type="radio" name="exchange-strategy" value={strategy} checked={strategy === value} onChange={() => change(strategy)} />
          <span><strong>{t(`exchange.${strategy}`)}</strong><span className="muted">{t(`exchange.${strategy}Hint`)}</span></span>
        </label>
      ))}
      <p className="muted">{t("exchange.strategyHint")}</p>
    </fieldset>
  );
}

function RowDecisions({ row, choice, strategy, change }: {
  row: Row;
  choice: RowChoice;
  strategy: Strategy;
  change: (choice: RowChoice) => void;
}) {
  const { t } = useI18n();
  const exact = row.model_id && !row.matches.some((match) => match.model_id === row.model_id);
  const matches = row.matches.flatMap(({ model_id, model_name }) => model_id === null ? [] : [{ model_id, model_name }]);
  const duplicate = Boolean(!exact && row.matches.length) || choice.match_model_id != null || choice.create_distinct;
  const corrections = (["product_code", "race_number"] as const).filter((field) => choice[field] != null ||
    [...row.reasons, ...row.warnings].some((issue) => issue.field === field && ["NUMERIC_CODE", "CONFIRM_NUMERIC_CODE"].includes(String(issue.code))));
  const matchValue = choice.match_model_id ?? (choice.create_distinct ? "distinct" : "");
  return (
    <div className="stack exchange-decisions">
      <Field label={t("exchange.processRow", { row: row.row })}>
        {(control) => <Select {...control} value={choice.action}
          choices={[{ value: "import", label: t("exchange.importRow") }, { value: "skip", label: t("exchange.skipRow") }]}
          onChange={(value) => change({ ...choice, action: value === "skip" ? "skip" : "import" })} />}
      </Field>
      {choice.action !== "skip" && <>
        {strategy === "skip" && (row.model_id || choice.match_model_id || choice.apply_changes) && <Checkbox
          label={t("exchange.applyChanges")} checked={choice.apply_changes} onChange={(apply_changes) => change({ ...choice, apply_changes })} />}
        {duplicate && <Field label={t("exchange.duplicateChoice")}>
          {(control) => <Select {...control} value={matchValue}
            choices={[
              { value: "", label: t("exchange.reviewDuplicate") }, { value: "distinct", label: t("exchange.distinct") },
              ...matches.map(({ model_id, model_name }) => ({
                value: model_id, label: t("exchange.matchItem", { name: model_name, id: model_id }),
              })),
              ...(choice.match_model_id && !matches.some((match) => match.model_id === choice.match_model_id)
                ? [{ value: choice.match_model_id, label: `#${choice.match_model_id}` }] : []),
            ]}
            onChange={(value) => change({
              ...choice, create_distinct: value === "distinct",
              match_model_id: !value || value === "distinct" ? null : value,
            })} />}
        </Field>}
        {(corrections.length > 0 || choice.accept_numeric) && <Checkbox
          label={t("exchange.acceptNumeric")} checked={choice.accept_numeric}
          onChange={(accept_numeric) => change({ ...choice, accept_numeric })} />}
        {corrections.map((field) => <Field key={field} label={t("exchange.retype", { field: fieldName(t, field) })}
          error={choice[field] == null && !choice.accept_numeric &&
            row.reasons.some((reason) => reason.field === field && reason.code === "CONFIRM_NUMERIC_CODE")
            ? codeText(t, "CONFIRM_NUMERIC_CODE") : undefined}>
          {(control) => <Input {...control} value={choice[field] ?? ""} maxLength={field === "race_number" ? 20 : 100}
            onChange={(event) => change({ ...choice, [field]: event.target.value || null })} />}
        </Field>)}
      </>}
    </div>
  );
}

/** Start and end of the production period are shown as one value. */
function joinedValues(values: Row["values"]): [string, unknown][] {
  const { vehicle_year, vehicle_year_end } = periodOf(values);
  if (vehicle_year === null) return Object.entries(values);
  return Object.entries(values)
    .filter(([field]) => field !== "vehicle_year_end")
    .map(([field, value]) => [field, field === "vehicle_year" ? periodText(vehicle_year, vehicle_year_end) : value]);
}

/** A side of the period that does not change is taken from the values of the row. */
function joinedChanges({ values, changes }: Row): [string, { from?: unknown; to?: unknown }][] {
  const { vehicle_year: start, vehicle_year_end: end, ...others } = changes;
  if (!start && !end) return Object.entries(changes);
  const now = periodOf(values);
  const period = (side: "from" | "to") => {
    const { vehicle_year, vehicle_year_end } = periodOf({
      vehicle_year: start ? start[side] : now.vehicle_year,
      vehicle_year_end: end ? end[side] : now.vehicle_year_end,
    });
    return periodText(vehicle_year, vehicle_year_end);
  };
  return [...Object.entries(others), ["vehicle_year", { from: period("from"), to: period("to") }]];
}

function RowValues({ row }: { row: Row }) {
  const { t } = useI18n();
  return <details>
    <summary>{t("exchange.values")}</summary>
    <dl className="exchange-facts">
      {joinedValues(row.values).map(([field, value]) => <div key={field}><dt>{fieldName(t, field)}</dt><dd>{valueText(value)}</dd></div>)}
    </dl>
  </details>;
}

export function PreviewRows({ preview, strategy, rows, change }: {
  preview: Preview;
  strategy: Strategy;
  rows: RowChoice[];
  change: (choice: RowChoice) => void;
}) {
  const { t } = useI18n();
  const [filter, setFilter] = useState("");
  const choices = new Map(rows.map((choice) => [choice.row, choice]));
  return (
    <div className="stack">
      <PreviewSummary preview={preview} />
      <div className="row"><Field label={t("exchange.status")} inline>
        {(control) => <Select {...control} value={filter} onChange={setFilter}
          choices={[{ value: "", label: t("list.all") }, ...statuses.map((value) => ({ value, label: t(`exchange.status.${value}`) }))]} />}
      </Field></div>
      <PagedTable key={filter} label={t("exchange.previewStep")} rows={filter ? preview.rows.filter((row) => row.status === filter) : preview.rows}
        rowKey={(row) => row.row}
        columns={[
          { key: "row", label: t("exchange.row"), width: 8, cell: (row) => row.row },
          { key: "status", label: t("exchange.status"), width: 9, cell: (row) => (
            <Badge {...(tones[row.status] ? { tone: tones[row.status] } : {})}>{t(`exchange.status.${row.status}`)}</Badge>
          ) },
          { key: "values", label: t("field.model_name"), width: 16, cell: (row) => <>
            <strong>{valueText(row.values.model_name)}</strong><RowValues row={row} />
          </> },
          { key: "report", label: t("exchange.details"), width: 22, cell: (row) => <RowReport row={row} /> },
          { key: "changes", label: t("exchange.changes"), width: 22, cell: (row) => (
            Object.keys(row.changes).length ? <dl className="exchange-facts">
              {joinedChanges(row).map(([field, { from, to }]) => (
                <div key={field}><dt>{fieldName(t, field)}</dt><dd>{valueText(from)} → {valueText(to)}</dd></div>
              ))}
            </dl> : "—"
          ) },
          { key: "decision", label: t("exchange.decision"), cell: (row) => <RowDecisions row={row} strategy={strategy}
            choice={choices.get(row.row) ?? { row: row.row, action: "import", apply_changes: false, create_distinct: false, accept_numeric: false }}
            change={change} /> },
        ]} />
    </div>
  );
}

export function ImportResult({ result }: { result: Result }) {
  const { t, number } = useI18n();
  return <>
    <dl className="exchange-facts">
      <div><dt>{t("exchange.status.new")}</dt><dd>{number(result.created)}</dd></div>
      <div><dt>{t("exchange.status.update")}</dt><dd>{number(result.updated)}</dd></div>
      <div><dt>{t("exchange.status.unchanged")}</dt><dd>{number(result.unchanged)}</dd></div>
    </dl>
    <h3>{t("exchange.createdEntries")}</h3>
    <dl className="exchange-facts">
      {kinds.map((kind) => <div key={kind}><dt>{t(kindLabels[kind])}</dt><dd>{number(result.created_entries[kind])}</dd></div>)}
    </dl>
    <PagedTable label={t("exchange.result")} rows={result.rows} rowKey={(row) => row.row} columns={[
      { key: "row", label: t("exchange.row"), width: 8, cell: (row) => row.row },
      { key: "status", label: t("exchange.status"), width: 22, cell: (row) => t(`exchange.status.${row.result}`) },
      { key: "item", label: t("field.model_name"), cell: (row) => modelLink(row.model_id, t("exchange.modelLink", { id: row.model_id })) },
    ]} />
  </>;
}
