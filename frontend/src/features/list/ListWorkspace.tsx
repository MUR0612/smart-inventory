import { type ReactNode, useEffect, useState } from "react";
import { Link } from "react-router";
import { read } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { useRestoredScroll } from "../../app/scroll.ts";
import { Button } from "../../components/controls.tsx";
import { type Column, DataTable } from "../../components/DataTable.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/feedback.tsx";
import { Pagination } from "../../components/Pagination.tsx";
import { type MessageKey, useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { type Action, ActionDialog } from "../items/ActionDialog.tsx";
import { ItemDrawer } from "../items/ItemDrawer.tsx";
import { Filters } from "./Filters.tsx";
import { changeList, formatList, hasConditions, listQuery, LISTS, type ListName, type ListSort, NO_CONDITIONS, useListState, type View } from "./listState.ts";
import { QuickBrands } from "./QuickBrands.tsx";
import { useCandidates } from "./useCandidates.ts";

/** What a workspace adds to a row or a card. */
export interface RowTools {
  /** The address of this list with the preview of an item open. */
  preview: (id: string) => { search: string };
  act: (item: Item, action: Action) => void;
}

interface ListWorkspaceProps {
  list: ListName;
  title: MessageKey;
  empty: { title: MessageKey; text: MessageKey };
  /** Next to the title: what adds something to this list. */
  adding: ReactNode;
  /** More buttons that belong to the table only. */
  tableTools?: ReactNode;
  above?: ReactNode;
  columns: (tools: RowTools) => readonly Column<Item, ListSort>[];
  card?: (item: Item, tools: RowTools) => ReactNode;
}

/**
 * One list of items from the server: conditions, order, page, view and preview are in the address, and every number on
 * the page is the server's. Collection, pre-orders and wishlist differ in what they show, not in how they work.
 */
export function ListWorkspace({ list, title, empty, adding, tableTools, above, columns, card }: ListWorkspaceProps) {
  const { t } = useI18n();
  const { density, change: changePreference } = usePreferences();
  const control = useListState(list);
  const { state, change } = control;
  const candidates = useCandidates();
  const [cleared, setCleared] = useState(0);
  const [action, setAction] = useState<{ id: string; action: Action } | null>(null);
  const clear = () => {
    setCleared((count) => count + 1);
    change(NO_CONDITIONS);
  };
  const query = listQuery(state, list);
  const { data, error, loading, reload } = useRead(JSON.stringify(query), (signal) => read("/api/v1/models", { query, signal }), { keepPrevious: true });
  const pages = data?.pagination.total_pages ?? 0;
  const beyond = !loading && data !== undefined && state.page > Math.max(pages, 1);
  useEffect(() => {
    // The page of an old address is gone. The last one is the nearest.
    if (beyond) change({ page: Math.max(pages, 1) }, { replace: true });
  }, [beyond, pages, change]);
  useRestoredScroll(data !== undefined && !beyond);

  const tools: RowTools = {
    preview: (id) => ({ search: formatList(changeList(state, { item: id }), list).toString() }),
    act: (item, what) => setAction({ id: item.id, action: what }),
  };
  const { views } = LISTS[list];
  const names: Record<View, string> = { table: t("list.table"), garage: t("list.garage") };
  const filtered = hasConditions(state);
  const exported = formatList({ ...state, item: null, page: 1 }, list);
  exported.set("area", "export");
  exported.set("list", list);
  return (
    <>
      <PageTitle title={t(title)} aside={data && !loading ? t("list.matches", { count: data.pagination.total_items }) : undefined}>
        {views.length > 1 && (
          <div className="row" role="group" aria-label={t("list.view")}>
            {views.map((view) => (
              <Button key={view} aria-pressed={state.view === view} onClick={() => change({ view })}>
                {names[view]}
              </Button>
            ))}
          </div>
        )}
        {state.view === "table" && tableTools}
        <Button onClick={() => changePreference({ density: density === "standard" ? "compact" : "standard" })}>{t("density.now", { density: t(`density.${density}`) })}</Button>
        <Link className="button" to={`/exchange?${exported.toString()}`}>
          {t("list.export")}
        </Link>
        {adding}
      </PageTitle>
      {above}
      <Filters control={control} candidates={candidates} cleared={cleared} onClear={clear} />
      {/* Pre-orders have no quick filter (CA-01). */}
      {list !== "preorders" && <QuickBrands control={control} candidates={candidates} />}
      <div className="results stack">
        {loading && !data?.items.length && <LoadingState blocks={2} />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {/* An empty answer to the earlier query says nothing about this one. */}
        {data && !(loading && data.items.length === 0) && (
          <div className={loading ? "stack is-updating" : "stack"} aria-busy={loading}>
            {data.items.length === 0 && !beyond ? (
              filtered ? (
                <EmptyState title={t("state.noMatchTitle")} action={<Button onClick={clear}>{t("list.clear")}</Button>}>
                  {t("state.noMatchText")}
                </EmptyState>
              ) : (
                <EmptyState title={t(empty.title)}>{t(empty.text)}</EmptyState>
              )
            ) : (
              <>
                {state.view === "garage" && card ? (
                  <ul className="garage">
                    {data.items.map((item) => (
                      <li key={item.id}>{card(item, tools)}</li>
                    ))}
                  </ul>
                ) : (
                  <DataTable
                    label={t("list.tableLabel")}
                    wide
                    columns={columns(tools)}
                    rows={data.items}
                    rowKey={(item) => item.id}
                    sorted={{ by: state.sort, direction: state.direction }}
                    onSort={(sort) => change(sort === state.sort ? { direction: state.direction === "asc" ? "desc" : "asc" } : { sort, direction: "asc" })}
                  />
                )}
                <Pagination page={state.page} pages={pages} size={state.size} onPage={(page) => change({ page })} onSize={(size) => change({ size })} />
              </>
            )}
          </div>
        )}
      </div>
      {state.item !== null && <ItemDrawer id={state.item} onClose={() => change({ item: null })} />}
      {action && <ActionDialog {...action} onClose={() => setAction(null)} />}
    </>
  );
}
