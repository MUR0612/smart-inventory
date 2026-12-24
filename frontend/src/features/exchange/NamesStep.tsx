import { Button, Field, Select } from "../../components/controls.tsx";
import { ErrorState } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { useCatalogNames } from "./catalogReads.ts";
import { kindLabels, kinds, type Kind, type NameChoice, type Preview, type Request, valueText } from "./importState.ts";
import { PagedTable, RowReport } from "./PreviewRows.tsx";

export function NamesStep({ preview, request, change }: {
  preview: Preview;
  request: Request;
  change: (change: Partial<Request>) => void;
}) {
  const { t } = useI18n();
  const catalog = useCatalogNames();
  const entries = kinds.flatMap((kind) => preview.classifications[kind].map((entry) => ({ kind, ...entry })));
  const choices = Object.fromEntries(kinds.map((kind) => {
    const visible = new Set(preview.classifications[kind].map(({ name }) => name));
    const current = request[kind]?.filter(({ name }) => visible.has(name));
    return [kind, new Map(current?.map((entry) => [entry.name, entry]))];
  })) as Record<Kind, Map<string, NameChoice>>;

  function setChoice(kind: Kind, name: string, value: NameChoice | null) {
    const changed = new Map(choices[kind]);
    if (value) changed.set(name, value);
    else changed.delete(name);
    change({ [kind]: [...changed.values()] });
  }

  const suggested = entries.filter((entry) => entry.status === "suggested" && entry.id !== null && !choices[entry.kind].has(entry.name));
  const missing = entries.filter((entry) => entry.status === "unresolved" && !choices[entry.kind].has(entry.name));
  const create = (kind: Kind, name: string): NameChoice => ({
    name, create: true, ...(kind === "brands" ? { origin_country_code: null } : {}),
  });

  function bulk(entries: typeof suggested, make: (entry: (typeof entries)[number]) => NameChoice) {
    const next: Partial<Request> = {};
    for (const kind of kinds) {
      next[kind] = [...choices[kind].values(), ...entries.filter((entry) => entry.kind === kind).map(make)];
    }
    change(next);
  }

  const duplicates = preview.rows.filter((row) => row.model_id || row.matches.length ||
    row.reasons.some(({ code }) => code === "DUPLICATE_IN_FILE"));
  return (
    <div className="stack">
      <p>{t("exchange.namesHint")}</p>
      {Object.entries(catalog).map(([name, { error, reload }]) => error && <ErrorState key={name} error={error} onRetry={reload} />)}
      {entries.length === 0 ? <p>{t("exchange.namesEmpty")}</p> : <>
        <div className="row">
          <Button disabled={suggested.length === 0} onClick={() => bulk(suggested, ({ name, id }) => ({ name, id, create: false }))}>{t("exchange.confirmSuggestions")}</Button>
          <Button disabled={missing.length === 0} onClick={() => bulk(missing, ({ kind, name }) => create(kind, name))}>{t("exchange.createMissing")}</Button>
        </div>
        <PagedTable label={t("exchange.names")} rows={entries} rowKey={({ kind, name }) => `${kind}:${name}`}
          columns={[
            { key: "kind", label: t("exchange.nameType"), width: 16, cell: ({ kind }) => t(kindLabels[kind]) },
            { key: "name", label: t("exchange.sourceName"), width: 22, cell: ({ kind, name, status, stored_name }) => <>
              <strong>{name}</strong>
              {status === "suggested" && stored_name && !choices[kind].has(name) &&
                <div className="muted">{t("exchange.suggested", { name: stored_name })}</div>}
            </> },
            { key: "choice", label: t("exchange.decision"), cell: ({ kind, name, id, stored_name, status }) => {
              const choice = choices[kind].get(name);
              const items = catalog[kind].data?.items ?? [];
              const options = items.map(({ id, name }) => ({ value: String(id), label: t("exchange.existingName", { name }) }));
              if (id !== null && stored_name && !items.some((item) => item.id === id)) {
                options.unshift({ value: String(id), label: t("exchange.existingName", { name: stored_name }) });
              }
              if (choice?.id != null && !options.some((option) => option.value === String(choice.id))) {
                options.push({ value: String(choice.id), label: `#${choice.id}` });
              }
              const value = choice?.create ? "create" : choice?.id == null ? "" : String(choice.id);
              const countries = catalog.countries.data?.items ?? [];
              const origin = choice?.origin_country_code ?? "";
              return <div className="stack">
                <Field label={t("exchange.nameChoice", { name })}>
                  {(control) => <Select {...control} value={value}
                    choices={[{ value: "", label: t("exchange.chooseName") },
                      ...(status !== "suggested" || choice?.create ? [{ value: "create", label: t("exchange.createName") }] : []), ...options]}
                    onChange={(value) => setChoice(kind, name, value === "create" ? create(kind, name) : value ? { name, id: Number(value), create: false } : null)} />}
                </Field>
                {kind === "brands" && choice?.create && <Field label={t("exchange.chooseOrigin", { name })}>
                  {(control) => <Select {...control} value={origin}
                    choices={[{ value: "", label: t("unknown") },
                      ...(origin && !countries.some(({ code }) => code === origin) ? [{ value: origin, label: origin }] : []),
                      ...countries.map(({ code, name }) => ({ value: code, label: name }))]}
                    onChange={(code) => setChoice(kind, name, { ...choice, origin_country_code: code || null })} />}
                </Field>}
              </div>;
            } },
          ]} />
      </>}
      <h3>{t("exchange.duplicateReview")}</h3>
      <p className="muted">{t("exchange.duplicatesHint")}</p>
      {duplicates.length === 0 ? <p>{t("exchange.noDuplicates")}</p> : (
        <PagedTable label={t("exchange.duplicateReview")} rows={duplicates} rowKey={(row) => row.row}
          columns={[
            { key: "row", label: t("exchange.row"), width: 8, cell: (row) => row.row },
            { key: "name", label: t("field.model_name"), width: 22, cell: (row) => valueText(row.values.model_name) },
            { key: "details", label: t("exchange.matches"), cell: (row) => <RowReport row={row} /> },
          ]} />
      )}
    </div>
  );
}
