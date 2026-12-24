import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router";
import { read } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { Button, Field, SearchField, Select } from "../../components/controls.tsx";
import { type Column, DataTable } from "../../components/DataTable.tsx";
import { EmptyState, ErrorState, LoadingState, Notice, orMissing } from "../../components/feedback.tsx";
import { Pagination } from "../../components/Pagination.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { scaleText } from "../items/facts.tsx";
import { GarageCard } from "../items/GarageCard.tsx";
import { ItemDrawer } from "../items/ItemDrawer.tsx";
import { changeList, formatList, listQuery, type ListSort, type ListState, SORT_KEYS, useListState } from "./listState.ts";

const TYPING_MS = 300;

/** What is typed shows at once; the list follows when the typing stops. */
function Search({ value, onSearch }: { value: string; onSearch: (value: string) => void }) {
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
  return (
    <SearchField
      id="collection-search"
      label={t("list.search")}
      placeholder={t("list.searchHint")}
      value={text}
      onChange={(event) => setText(event.target.value)}
    />
  );
}

function Filters({ state, change, cleared, onClear }: ReturnType<typeof useListState> & { cleared: number; onClear: () => void }) {
  const { t } = useI18n();
  const brands = useRead("brands", (signal) => read("/api/v1/car-brands", { signal }));
  const tuners = useRead("tuners", (signal) => read("/api/v1/tuners", { signal }));
  // `change` knows the address of its own render only: an old one would bring back filters that were cleared since.
  const search = useCallback((q: string) => change({ q }, { replace: true }), [change]);
  const all = { value: "", label: t("list.all") };
  const withChosen = (choices: { value: string; label: string }[], chosen: string) =>
    // A choice that is gone from the list stays visible, so that it can be cleared.
    chosen === "" || choices.some(({ value }) => value === chosen) ? [all, ...choices] : [all, { value: chosen, label: chosen }, ...choices];
  const filtered = state.q !== "" || state.brand !== "" || state.tuner !== "";
  return (
    <div className="section">
      <div className="row toolbar">
        <Search key={cleared} value={state.q} onSearch={search} />
        <Field label={t("list.brand")} inline>
          {(control) => (
            <Select
              {...control}
              value={state.brand}
              choices={withChosen((brands.data?.items ?? []).map(({ id, name }) => ({ value: String(id), label: name })), state.brand)}
              onChange={(brand) => change({ brand })}
            />
          )}
        </Field>
        <Field label={t("list.tuner")} inline>
          {(control) => (
            <Select
              {...control}
              value={state.tuner}
              choices={withChosen((tuners.data?.items ?? []).map(({ name }) => ({ value: name, label: name })), state.tuner)}
              onChange={(tuner) => change({ tuner })}
            />
          )}
        </Field>
        <Button variant="link" disabled={!filtered} onClick={onClear}>
          {t("list.clear")}
        </Button>
        <span className="push" />
        <Field label={t("list.sort")} inline>
          {(control) => (
            <Select
              {...control}
              value={state.sort}
              choices={SORT_KEYS.map((value) => ({ value, label: t(`sort.${value}`) }))}
              onChange={(sort) => change({ sort: sort as ListSort })}
            />
          )}
        </Field>
        <Button onClick={() => change({ direction: state.direction === "asc" ? "desc" : "asc" })}>
          {t(state.direction === "asc" ? "list.ascending" : "list.descending")}
          <span aria-hidden="true">{state.direction === "asc" ? "▲" : "▼"}</span>
        </Button>
      </div>
      {(brands.error ?? tuners.error) && (
        <Notice tone="warning" live>
          <p>{t("list.filterFailed")}</p>
          <Button
            onClick={() => {
              brands.reload();
              tuners.reload();
            }}
          >
            {t("state.retry")}
          </Button>
        </Notice>
      )}
    </div>
  );
}

function Results({ items, state, change }: { items: readonly Item[] } & ReturnType<typeof useListState>) {
  const { t, number } = useI18n();
  const preview = (id: string) => ({ search: formatList(changeList(state, { item: id })).toString() });
  if (state.view === "garage") {
    return (
      <ul className="garage">
        {items.map((item) => (
          <li key={item.id}>
            <GarageCard item={item} to={preview(item.id)} />
          </li>
        ))}
      </ul>
    );
  }
  const columns: Column<Item, ListSort>[] = [
    { key: "brand", label: t("field.brand"), sort: "brand", cell: (item) => item.car_brand.name },
    {
      key: "name",
      label: t("field.model_name"),
      width: 22,
      sort: "model_name",
      cell: (item) => (
        <Link to={preview(item.id)} preventScrollReset>
          {item.model_name}
        </Link>
      ),
    },
    { key: "generation", label: t("field.generation"), cell: (item) => orMissing(item.generation) },
    { key: "edition", label: t("field.edition"), width: 16, cell: (item) => orMissing(item.edition) },
    { key: "maker", label: t("field.maker"), sort: "manufacturer", cell: (item) => item.model_manufacturer.name },
    { key: "scale", label: t("field.scale"), width: 8, sort: "scale_denominator", cell: (item) => <span className="number">{scaleText(item)}</span> },
    { key: "livery", label: t("field.livery"), cell: (item) => orMissing(item.livery) },
    {
      key: "owned",
      label: t("field.owned"),
      width: 9,
      align: "right",
      sort: "owned_quantity",
      cell: (item) => <strong className="number">{number(item.collection.owned_quantity)}</strong>,
    },
  ];
  return (
    <DataTable
      label={t("list.tableLabel")}
      wide
      columns={columns}
      rows={items}
      rowKey={(item) => item.id}
      sorted={{ by: state.sort, direction: state.direction }}
      onSort={(sort) => change(sort === state.sort ? { direction: state.direction === "asc" ? "desc" : "asc" } : { sort, direction: "asc" })}
    />
  );
}

function Nothing({ filtered, onClear }: { filtered: boolean; onClear: () => void }) {
  const { t } = useI18n();
  if (filtered) {
    return (
      <EmptyState title={t("state.noMatchTitle")} action={<Button onClick={onClear}>{t("list.clear")}</Button>}>
        {t("state.noMatchText")}
      </EmptyState>
    );
  }
  return <EmptyState title={t("state.noneOwnedTitle")} />;
}

/** A read-only list for now: it carries the shared parts that the workspaces of Batch 04 build on. */
export function CollectionPage() {
  const { t } = useI18n();
  const { density, change: changePreference } = usePreferences();
  const list = useListState();
  const { state, change } = list;
  // A new number starts a new search field: what was typed but not yet searched goes away with the filters.
  const [cleared, setCleared] = useState(0);
  const clear = () => {
    setCleared((count) => count + 1);
    change({ q: "", brand: "", tuner: "" });
  };
  const query = listQuery(state);
  const { data, error, loading, reload } = useRead(JSON.stringify(query), (signal) => read("/api/v1/models", { query, signal }), {
    keepPrevious: true,
  });
  const pages = data?.pagination.total_pages ?? 0;
  const beyond = !loading && data !== undefined && state.page > Math.max(pages, 1);
  useEffect(() => {
    // The page of an old address is gone. The last one is the nearest.
    if (beyond) change({ page: Math.max(pages, 1) }, { replace: true });
  }, [beyond, pages, change]);
  const views: { value: ListState["view"]; label: string }[] = [
    { value: "table", label: t("list.table") },
    { value: "garage", label: t("list.garage") },
  ];
  return (
    <>
      <PageTitle title={t("page.collection")} aside={data && !loading ? t("list.matches", { count: data.pagination.total_items }) : undefined}>
        <div className="row" role="group" aria-label={t("list.view")}>
          {views.map(({ value, label }) => (
            <Button key={value} aria-pressed={state.view === value} onClick={() => change({ view: value })}>
              {label}
            </Button>
          ))}
        </div>
        <Button onClick={() => changePreference({ density: density === "standard" ? "compact" : "standard" })}>
          {t("density.now", { density: t(`density.${density}`) })}
        </Button>
      </PageTitle>
      <Filters {...list} cleared={cleared} onClear={clear} />
      <div className="results stack">
        {loading && !data?.items.length && <LoadingState blocks={2} />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {/* An empty answer to the earlier query says nothing about this one. */}
        {data && !(loading && data.items.length === 0) && (
          <div className={loading ? "stack is-updating" : "stack"} aria-busy={loading}>
            {data.items.length === 0 && !beyond ? (
              <Nothing
                filtered={state.q !== "" || state.brand !== "" || state.tuner !== ""}
                onClear={clear}
              />
            ) : (
              <>
                <Results items={data.items} {...list} />
                <Pagination
                  page={state.page}
                  pages={pages}
                  size={state.size}
                  onPage={(page) => change({ page })}
                  onSize={(size) => change({ size })}
                />
              </>
            )}
          </div>
        )}
      </div>
      {state.item !== null && <ItemDrawer id={state.item} onClose={() => change({ item: null })} />}
    </>
  );
}
