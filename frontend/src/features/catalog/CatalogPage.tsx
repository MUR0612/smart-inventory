import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { read } from "../../api/client.ts";
import type { Brand, Country, Entry } from "../../api/types.ts";
import { type ReadState, useRead } from "../../api/useRead.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { BrandMark } from "../../components/BrandMark.tsx";
import { Button, SearchField } from "../../components/controls.tsx";
import { type Column, DataTable } from "../../components/DataTable.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/feedback.tsx";
import { Tabs } from "../../components/Tabs.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { DeleteDialog } from "./DeleteDialog.tsx";
import { EntryDialog, type EntryKind } from "./EntryDialog.tsx";

const AREAS = ["brands", "manufacturers", "tags", "countries"] as const;

type Action = { mode: "add" } | { mode: "edit" | "delete"; entry: Entry | Brand };

function CatalogTable<Row extends { id: number }>({
  list, label, columns, matches, wide,
}: {
  list: ReadState<{ items: Row[] }>;
  label: string;
  columns: Column<Row>[];
  matches: (row: Row) => boolean;
  wide?: boolean;
}) {
  const { t } = useI18n();
  if (list.error) return <ErrorState error={list.error} onRetry={list.reload} />;
  if (!list.data) return <LoadingState blocks={2} />;
  if (list.data.items.length === 0) return <EmptyState title={t("state.noEntries")} />;
  const rows = list.data.items.filter(matches);
  if (rows.length === 0) return <EmptyState title={t("catalog.noMatches")} />;
  return <DataTable label={label} columns={columns} rows={rows} rowKey={(row) => row.id} wide={wide ?? false} />;
}

function matchesName(name: string, filter: string) {
  return name.normalize("NFKC").toLowerCase().includes(filter.trim().normalize("NFKC").toLowerCase());
}

function Entries({ kind }: { kind: EntryKind }) {
  const { t, country, number } = useI18n();
  const announce = useToast();
  const [filter, setFilter] = useState("");
  const [action, setAction] = useState<Action>();
  const focusAdd = useRef(false);
  const toolbar = useRef<HTMLDivElement>(null);
  const list = useRead(kind, (signal) => read(`/api/v1/${kind}`, { signal }));
  const withOrigin = kind === "car-brands";
  const countries = useRead("catalog countries", (signal) =>
    withOrigin ? read("/api/v1/countries", { signal }).then(({ items }) => items) : Promise.resolve([]),
  );

  useEffect(() => {
    if (action || !focusAdd.current) return;
    toolbar.current?.querySelector("button")?.focus();
    focusAdd.current = false;
  }, [action]);

  const columns: Column<Brand | Entry>[] = [{
    key: "name",
    label: t("catalog.name"),
    cell: (row) => <span className="row">{kind !== "tags" && <BrandMark name={row.name} kind={withOrigin ? "car" : "maker"} />}{row.name}</span>,
  }];
  if (withOrigin) {
    columns.push({
      key: "origin",
      label: t("catalog.origin"),
      width: 22,
      cell: (row) => {
        const id = "origin_country_id" in row ? row.origin_country_id : null;
        if (id === null) return t("unknown");
        const found = countries.data?.find((item) => item.id === id);
        return found ? country(found) : t(countries.error ? "state.readFailed" : countries.loading ? "state.loading" : "error.REFERENCE_NOT_FOUND");
      },
    });
  }
  columns.push(
    { key: "used", label: t("catalog.used"), width: 16, align: "right", cell: (row) => number(row.model_count) },
    {
      key: "actions",
      label: t("catalog.actions"),
      width: 22,
      cell: (row) => (
        <div className="row catalog-actions">
          <Button aria-label={t("catalog.editTitle", { name: row.name })} onClick={() => setAction({ mode: "edit", entry: row })}>
            {t("catalog.edit")}
          </Button>
          <Button aria-label={t("catalog.deleteTitle", { name: row.name })} onClick={() => setAction({ mode: "delete", entry: row })}>
            {t("catalog.delete")}
          </Button>
        </div>
      ),
    },
  );
  return (
    <>
      <div className="row apart catalog-toolbar" ref={toolbar}>
        <Button variant="primary" onClick={() => setAction({ mode: "add" })}>{t("catalog.add")}</Button>
        <SearchField label={t("catalog.filter")} placeholder={t("catalog.filter")} value={filter} onChange={(event) => setFilter(event.target.value)} />
      </div>
      {list.data && countries.error && <ErrorState error={countries.error} onRetry={countries.reload} />}
      <CatalogTable<Brand | Entry>
        list={list}
        label={t(kind === "car-brands" ? "catalog.brands" : `catalog.${kind}`)}
        columns={columns}
        matches={(row) => matchesName(row.name, filter)}
        wide
      />
      {action?.mode === "delete" ? (
        <DeleteDialog kind={kind} entry={action.entry} onClose={(gone) => {
          setAction(undefined);
          if (gone) focusAdd.current = true;
        }} />
      ) : action && (
        <EntryDialog
          kind={kind}
          {...(action.mode === "edit" ? { entry: action.entry } : {})}
          onClose={() => setAction(undefined)}
          onSaved={(saved) => {
            announce("success", t("write.success"));
            if (action.mode === "edit" && !matchesName(saved.name, filter)) focusAdd.current = true;
          }}
        />
      )}
    </>
  );
}

function Countries() {
  const { t, country } = useI18n();
  const [filter, setFilter] = useState("");
  const list = useRead("countries", (signal) => read("/api/v1/countries", { signal }));
  const columns: Column<Country>[] = [
    { key: "code", label: t("catalog.code"), width: 28, cell: (row) => row.code },
    { key: "name", label: t("catalog.name"), cell: country },
  ];
  return (
    <>
      <div className="row apart catalog-toolbar">
        <p className="muted">{t("catalog.readOnly")}</p>
        <SearchField label={t("catalog.filter")} placeholder={t("catalog.filter")} value={filter} onChange={(event) => setFilter(event.target.value)} />
      </div>
      <CatalogTable list={list} label={t("catalog.countries")} columns={columns} matches={(row) => matchesName(country(row), filter)} />
    </>
  );
}

export function CatalogPage() {
  const { t } = useI18n();
  const [search, setSearch] = useSearchParams();
  const area = AREAS.find((value) => value === search.get("area")) ?? "brands";
  return (
    <>
      <PageTitle title={t("page.catalog")} />
      <Tabs
        label={t("page.catalog")}
        tabs={AREAS.map((value) => ({ value, label: t(`catalog.${value}`) }))}
        value={area}
        onChange={(next) => setSearch({ area: next }, { replace: true, preventScrollReset: true })}
      >
        {area === "countries" ? <Countries /> : <Entries key={area} kind={area === "brands" ? "car-brands" : area} />}
      </Tabs>
    </>
  );
}
