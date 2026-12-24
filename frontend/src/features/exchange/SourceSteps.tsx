import { useId, useRef, useState } from "react";
import { download, saveFile } from "../../api/client.ts";
import { type ApiError, toApiError } from "../../api/errors.ts";
import { Button, Field, Input, Select } from "../../components/controls.tsx";
import { DataTable } from "../../components/DataTable.tsx";
import { Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { fieldName, fields, type Mapping, required, type Request, sampleRows, type Session, valueText } from "./importState.ts";

export function ExchangeError({ error }: { error: ApiError }) {
  const { t, error: explain } = useI18n();
  const { missing, repeated, headers, rows, field } = error.details;
  return (
    <Notice tone="error" live>
      <p>{explain(error)}</p>
      {error.code === "FILE_TOO_LARGE" && <p>{t("exchange.fileSize")}</p>}
      {error.code === "ROW_LIMIT_EXCEEDED" && <p>{t("exchange.rowLimit")}</p>}
      {error.code === "UNSUPPORTED_FILE_TYPE" && <p>{t("exchange.fileHint")}</p>}
      {error.code === "INVALID_FORMAT" && <p>{t("exchange.badFormat")}</p>}
      {Array.isArray(missing) && <p>{t("exchange.missingFields", { fields: missing.map((name) => fieldName(t, String(name))).join(", ") })}</p>}
      {Array.isArray(repeated) && <p>{t("exchange.repeatedFields", { fields: valueText(repeated) })}</p>}
      {Array.isArray(headers) && <p>{t("exchange.availableHeaders", { fields: valueText(headers) })}</p>}
      {Array.isArray(rows) && <p>{t("exchange.affectedRows", { rows: valueText(rows) })}</p>}
      {typeof field === "string" && <p>{t("exchange.affectedField", { field: fieldName(t, field) })}</p>}
    </Notice>
  );
}

export function SourceStep({ file, session, request, busy, error, setFile, upload, setSource }: {
  file: File | null;
  session: Session | null;
  request: Request;
  busy: boolean;
  error: ApiError | null;
  setFile: (file: File | null) => void;
  upload: () => void;
  setSource: (change: Partial<Request>) => void;
}) {
  const { t, error: explain } = useI18n();
  const [templatePending, setTemplatePending] = useState(false);
  const [templateError, setTemplateError] = useState<ApiError>();
  const saving = useRef(false);
  const chooser = useRef<HTMLInputElement>(null);
  const hint = useId();
  const samples = session ? sampleRows(session, request) : [];
  const fileError = error && ["FILE_TOO_LARGE", "ROW_LIMIT_EXCEEDED", "UNSUPPORTED_FILE_TYPE", "INVALID_FORMAT"].includes(error.code)
    ? explain(error) : undefined;

  async function template() {
    if (saving.current) return;
    saving.current = true;
    setTemplatePending(true);
    setTemplateError(undefined);
    try {
      saveFile(await download("/api/v1/imports/template"));
    } catch (error) {
      setTemplateError(toApiError(error));
    } finally {
      saving.current = false;
      setTemplatePending(false);
    }
  }

  return (
    <div className="stack">
      <div className="stack exchange-file">
        <div className="row">
          <Button pending={templatePending} onClick={() => void template()}>{t("exchange.template")}</Button>
        </div>
        {templateError && <ExchangeError error={templateError} />}
        {!session && <>
          {/* The file control of a browser speaks the language of the browser, so it stays behind a button of DCMS. */}
          <div className="field">
            <div className="row"><Button aria-describedby={hint} disabled={busy} onClick={() => chooser.current?.click()}>{t("exchange.file")}</Button></div>
            <input ref={chooser} type="file" hidden accept=".xlsx,.csv" aria-label={t("exchange.file")} disabled={busy} onChange={(event) => {
              const chosen = event.target.files?.[0];
              if (chosen) setFile(chosen);
              event.target.value = ""; // the same file can be chosen again after it was changed
            }} />
            <span id={hint} className="muted small">{t("exchange.fileHint")}</span>
            {fileError && <span role="alert" className="field-error">⚠ {fileError}</span>}
          </div>
          {file && <p className="muted">{t("exchange.chosenFile", { name: file.name })}</p>}
          <div className="row"><Button disabled={!file} pending={busy} variant="primary" onClick={upload}>{t("exchange.upload")}</Button></div>
        </>}
      </div>
      {session && <>
        <div className="row">
          <Field label={t("exchange.sheet")}>
            {(control) => <Select {...control} value={request.sheet ?? session.default_sheet}
              choices={session.sheets.map(({ name }) => ({ value: name, label: name }))}
              onChange={(sheet) => setSource({ sheet, header_row: 1 })} />}
          </Field>
          <Field label={t("exchange.header")}>
            {(control) => <Input {...control} type="number" min={1} max={100} value={request.header_row}
              onChange={(event) => {
                const header_row = event.target.valueAsNumber;
                if (Number.isInteger(header_row) && header_row >= 1 && header_row <= 100) setSource({ header_row });
              }} />}
          </Field>
        </div>
        {samples.length > 0 && <DataTable wide label={t("exchange.sample")} rows={samples.map((values, index) => ({ values, row: index + 1 }))} rowKey={(entry) => entry.row}
          columns={[
            { key: "row", label: t("exchange.header"), width: 16, cell: ({ row }) => (
              <label className="check">
                <input type="radio" name={`header-${session.session_id}`} checked={row === request.header_row} onChange={() => setSource({ header_row: row })} />
                {t("exchange.rowNumber", { row })}
              </label>
            ) },
            { key: "values", label: t("exchange.values"), cell: ({ values }) => values.join(" · ") },
          ]} />}
      </>}
    </div>
  );
}

export function MappingStep({ headers, mapping, change, suggest, pending, mappingError }: {
  headers: string[];
  mapping: Mapping;
  change: (mapping: Mapping) => void;
  suggest: () => void;
  pending: boolean;
  mappingError: boolean;
}) {
  const { t } = useI18n();
  return (
    <div className="stack">
      <p className="muted">{t("exchange.mapHint")}</p>
      <div className="row"><Button pending={pending} onClick={suggest}>{t("exchange.suggestMapping")}</Button></div>
      <div className="exchange-mapping">
        {Object.entries(fields).map(([field, label]) => {
          const needed = required.includes(field);
          const chosen = mapping[field];
          const used = new Set(Object.entries(mapping).filter(([other]) => other !== field).map(([, index]) => index));
          return (
            <Field key={field} label={t(label)} required={needed}
              error={mappingError && needed && chosen === undefined ? t("exchange.needsColumn") : undefined}>
              {(control) => <Select {...control} value={chosen === undefined ? "" : String(chosen)}
                choices={[{ value: "", label: t("exchange.ignoreColumn") }, ...headers.flatMap((name, index) => used.has(index) ? [] : [{
                  value: String(index),
                  label: name ? t("exchange.columnNamed", { column: index + 1, name }) : t("exchange.column", { column: index + 1 }),
                }])]}
                onChange={(value) => {
                  const next = Object.fromEntries(Object.entries(mapping).filter(([key]) => key !== field));
                  if (value !== "") next[field] = Number(value);
                  change(next);
                }} />}
            </Field>
          );
        })}
      </div>
    </div>
  );
}
