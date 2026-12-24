import { useEffect, useRef, useState } from "react";
import { download, read, saveFile } from "../../api/client.ts";
import { type ApiError, toApiError } from "../../api/errors.ts";
import type { ExportQuery, ItemQuery } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { Button, RadioGroup } from "../../components/controls.tsx";
import { ErrorState, Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { conditionsQuery, LISTS, type ListName, parseList } from "../list/listState.ts";
import { useCatalogNames } from "./catalogReads.ts";

type Format = NonNullable<ExportQuery["format"]>;
const formats = ["xlsx", "csv", "json"] as const;

function ListExport({ list, search }: { list: ListName; search: URLSearchParams }) {
  const { t } = useI18n();
  const state = parseList(search, list);
  const catalog = useCatalogNames();
  const find = (items: readonly { id: number; name: string }[] | undefined, id: string) =>
    items?.find((item) => item.id === Number(id))?.name ?? `#${id}`;
  const conditions = [
    [t("exchange.listStatus"), t(state.status === "all" ? "list.all" : list === "collection" ? "field.owned" : list === "wishlist" ? "field.wishlist" : "field.preorder")],
    [t("list.search"), state.q.trim() ? state.q : ""],
    [t("field.brand"), state.brand && find(catalog.brands.data?.items, state.brand)],
    [t("field.maker"), state.maker && find(catalog.manufacturers.data?.items, state.maker)],
    [t("field.tags"), state.tag && find(catalog.tags.data?.items, state.tag)],
    [t("field.origin"), state.origin && find(catalog.countries.data?.items, state.origin)],
    [t("field.market"), state.market && find(catalog.countries.data?.items, state.market)],
    [t("field.scale"), state.scale === "unknown" ? t("unknown") : state.scale && `1:${state.scale}`],
    [t("field.category"), state.category && t(`category.${state.category}`)],
    [t("field.tuner"), state.tuner.join(", ")],
  ];
  return (
    <section className="stack">
      <h3>{t("exchange.conditions", { name: t(`page.${list}`) })}</h3>
      <dl className="exchange-facts">
        {conditions.filter(([, value]) => value).map(([label, value]) => (
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>
      {Object.values(catalog).filter((state) => state.error).length > 0 &&
        <Notice tone="warning">{t("list.filterFailed")}</Notice>}
      <p className="muted">{t("exchange.allMatches")}</p>
    </section>
  );
}

function ExportCount({ query, filtered }: { query: ItemQuery; filtered: boolean }) {
  const { t } = useI18n();
  const count = useRead(`exchange:count:${JSON.stringify(query)}`, (signal) => read("/api/v1/models", { signal, query }));
  if (count.loading) return <p role="status">{t("state.loading")}</p>;
  if (count.error) return <ErrorState error={count.error} onRetry={count.reload} />;
  if (!count.data) return null;
  return <p role="status">{t(filtered ? "list.matches" : "exchange.total", { count: count.data.pagination.total_items })}</p>;
}

export function ExportPanel({ search }: { search: URLSearchParams }) {
  const { t, error: explain } = useI18n();
  const source = search.get("list");
  const list = source && Object.hasOwn(LISTS, source) ? source as ListName : null;
  const [scope, setScope] = useState<"all" | "filtered">(list ? "filtered" : "all");
  const [format, setFormat] = useState<Format>("xlsx");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError>();
  const [finished, setFinished] = useState<{ limited: boolean }>();
  const active = useRef<AbortController | null>(null);
  const conditions = list ? conditionsQuery(parseList(search, list), list) : undefined;
  useEffect(() => () => active.current?.abort(), []);

  async function save() {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setPending(true);
    setError(undefined);
    setFinished(undefined);
    try {
      const file = await download("/api/v1/exports", {
        query: { format, scope, ...(scope === "filtered" ? conditions : {}) },
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      saveFile(file);
      setFinished({ limited: file.headers.get("X-DCMS-Reimportable") === "false" });
    } catch (error) {
      if (!controller.signal.aborted) setError(toApiError(error));
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return (
    <section className="stack exchange-export">
      <fieldset className="exchange-bare" disabled={pending}>
        <RadioGroup label={t("exchange.format")} value={format} onChange={setFormat}
          choices={formats.map((value) => ({ value, label: value.toUpperCase() }))} />
        {format === "json" && <p className="muted">{t("exchange.jsonOnly")}</p>}
        <RadioGroup label={t("exchange.scope")} value={scope} onChange={setScope}
          choices={[
            { value: "all", label: t("exchange.allItems") },
            ...(list ? [{ value: "filtered" as const, label: t("exchange.filtered") }] : []),
          ]} />
      </fieldset>
      {scope === "all" && <ExportCount query={{ page_size: "25" }} filtered={false} />}
      {list ? <>
        <ListExport list={list} search={search} />
        <ExportCount query={{ ...conditions, page_size: "25" }} filtered />
      </> : <p className="muted">{t("exchange.filterHint")}</p>}
      <div className="row"><Button variant="primary" pending={pending} onClick={() => void save()}>{t("exchange.download")}</Button></div>
      {finished && <Notice tone="success" live>{t("exchange.downloaded")}</Notice>}
      {finished?.limited && <Notice tone="warning" live>{t("exchange.limitWarning")}</Notice>}
      {error && <Notice tone="error" live>{explain(error)}</Notice>}
      <Notice tone="info">{t("exchange.covers")}</Notice>
    </section>
  );
}
