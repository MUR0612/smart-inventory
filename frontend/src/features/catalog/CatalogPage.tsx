import { useSearchParams } from "react-router";
import { read } from "../../api/client.ts";
import type { Brand, Country, Entry } from "../../api/types.ts";
import { type ReadState, useRead } from "../../api/useRead.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { BrandMark } from "../../components/BrandMark.tsx";
import { type Column, DataTable } from "../../components/DataTable.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/feedback.tsx";
import { Tabs } from "../../components/Tabs.tsx";
import { useI18n } from "../../i18n/i18n.ts";

const AREAS = ["brands", "manufacturers", "tags", "countries"] as const;
type Area = (typeof AREAS)[number];

function CatalogTable<Row extends { id: number }>({ list, label, columns }: { list: ReadState<{ items: Row[] }>; label: string; columns: Column<Row>[] }) {
  const { t } = useI18n();
  if (list.error) return <ErrorState error={list.error} onRetry={list.reload} />;
  if (!list.data) return <LoadingState blocks={2} />;
  if (list.data.items.length === 0) return <EmptyState title={t("state.noEntries")} />;
  return <DataTable label={label} columns={columns} rows={list.data.items} rowKey={(row) => row.id} />;
}

/** Name and number of items, the same for makes, manufacturers and tags. */
function useEntryColumns<Row extends Entry>(withMark = false): [Column<Row>, Column<Row>] {
  const { t, number } = useI18n();
  return [
    {
      key: "name",
      label: t("catalog.name"),
      cell: (row) => (
        <span className="row">
          {withMark && <BrandMark name={row.name} />}
          {row.name}
        </span>
      ),
    },
    { key: "used", label: t("catalog.used"), width: 28, align: "right", cell: (row) => number(row.model_count) },
  ];
}

function Brands() {
  const { t, country } = useI18n();
  const brands = useRead("brands", (signal) => read("/api/v1/car-brands", { signal }));
  const countries = useRead("countries", (signal) => read("/api/v1/countries", { signal }));
  const [name, used] = useEntryColumns<Brand>(true);
  const origin = (brand: Brand) => {
    const found = countries.data?.items.find(({ id }) => id === brand.origin_country_id);
    // Not read yet, or not readable, is not the same as unknown.
    if (brand.origin_country_id === null) return t("unknown");
    return found ? country(found) : countries.error ? `⚠ ${t("state.readFailed")}` : t("state.loading");
  };
  return <CatalogTable list={brands} label={t("catalog.brands")} columns={[name, { key: "origin", label: t("catalog.origin"), width: 28, cell: origin }, used]} />;
}

function Manufacturers() {
  const { t } = useI18n();
  const list = useRead("manufacturers", (signal) => read("/api/v1/manufacturers", { signal }));
  return <CatalogTable list={list} label={t("catalog.manufacturers")} columns={useEntryColumns<Entry>()} />;
}

function Tags() {
  const { t } = useI18n();
  const list = useRead("tags", (signal) => read("/api/v1/tags", { signal }));
  return <CatalogTable list={list} label={t("catalog.tags")} columns={useEntryColumns<Entry>()} />;
}

function Countries() {
  const { t, country } = useI18n();
  const list = useRead("countries", (signal) => read("/api/v1/countries", { signal }));
  const columns: Column<Country>[] = [
    { key: "name", label: t("catalog.name"), cell: country },
    { key: "code", label: t("catalog.code"), width: 28, cell: (row) => row.code },
  ];
  return (
    <>
      <p className="muted">{t("catalog.readOnly")}</p>
      <CatalogTable list={list} label={t("catalog.countries")} columns={columns} />
    </>
  );
}

const CONTENT: Record<Area, () => React.JSX.Element> = { brands: Brands, manufacturers: Manufacturers, tags: Tags, countries: Countries };

export function CatalogPage() {
  const { t } = useI18n();
  const [search, setSearch] = useSearchParams();
  const area = AREAS.find((value) => value === search.get("area")) ?? "brands";
  const Content = CONTENT[area];
  return (
    <>
      <PageTitle title={t("page.catalog")} />
      <Tabs
        label={t("page.catalog")}
        tabs={AREAS.map((value) => ({ value, label: t(`catalog.${value}`) }))}
        value={area}
        onChange={(next) => setSearch({ area: next }, { replace: true, preventScrollReset: true })}
      >
        <Content />
      </Tabs>
    </>
  );
}
