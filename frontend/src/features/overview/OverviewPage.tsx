import { type SubmitEvent, useState } from "react";
import { Link, useNavigate } from "react-router";
import { read } from "../../api/client.ts";
import type { Overview } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { detailPath } from "../../app/paths.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { Button, SearchField } from "../../components/controls.tsx";
import { EmptyState, ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { Tabs } from "../../components/Tabs.tsx";
import { type I18n, useI18n } from "../../i18n/i18n.ts";
import { GarageCard } from "../items/GarageCard.tsx";

type Dimension = "brand" | "maker" | "scale" | "origin";
const DIMENSIONS: readonly Dimension[] = ["brand", "maker", "scale", "origin"];
const SHOWN = 12;

function Statistics({ overview }: { overview: Overview }) {
  const { t, number, unit } = useI18n();
  const figures = [
    { label: "stat.owned", value: overview.owned_quantity_total, word: "model" },
    { label: "stat.ownedItems", value: overview.owned_item_count, word: "item" },
    { label: "stat.preorder", value: overview.preorder_quantity_total, word: "model" },
    { label: "stat.wishlist", value: overview.wishlist_item_count, word: "item" },
  ] as const;
  return (
    <dl className="strip">
      {figures.map(({ label, value, word }) => (
        <div key={label}>
          <dt>{t(label)}</dt>
          <dd>
            <strong>{number(value)}</strong>
            <span className="muted">{unit(word, value)}</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}

type Bar = { key: string; name: string; amount: number };

/** A group without a value is a real group: it is named, never left out. */
function barsOf(distribution: NonNullable<Overview["owned_distribution"]>, dimension: Dimension, { t, country }: I18n): Bar[] {
  switch (dimension) {
    case "brand":
      return distribution.car_brands.map((entry) => ({ key: String(entry.id), name: entry.name, amount: entry.owned_quantity }));
    case "maker":
      return distribution.manufacturers.map((entry) => ({ key: String(entry.id), name: entry.name, amount: entry.owned_quantity }));
    case "scale":
      return distribution.scales.map((entry) => ({
        key: String(entry.scale_denominator),
        name: entry.scale_denominator === null ? t("unknown") : `1:${entry.scale_denominator}`,
        amount: entry.owned_quantity,
      }));
    case "origin":
      return distribution.origin_countries.map((entry) => ({
        key: entry.country?.code ?? "unknown",
        name: entry.country ? country(entry.country) : t("unknown"),
        amount: entry.owned_quantity,
      }));
  }
}

function Distribution({ distribution }: { distribution: NonNullable<Overview["owned_distribution"]> }) {
  const i18n = useI18n();
  const { t, number, unit } = i18n;
  const [dimension, setDimension] = useState<Dimension>("brand");
  const [all, setAll] = useState(false);
  const bars = barsOf(distribution, dimension, i18n);
  // Shares of the whole distribution (Design Brief), also while some groups are hidden.
  const total = Math.max(1, bars.reduce((sum, { amount }) => sum + amount, 0));
  return (
    <section className="section">
      <h2>{t("overview.distribution")}</h2>
      <Tabs
        label={t("overview.distribution")}
        tabs={DIMENSIONS.map((value) => ({ value, label: t(`overview.${value}`) }))}
        value={dimension}
        onChange={(next) => {
          setDimension(next);
          setAll(false);
        }}
      >
        <ul className="bars">
          {(all ? bars : bars.slice(0, SHOWN)).map(({ key, name, amount }) => (
            <li key={key}>
              <span className="name">{name}</span>
              <svg className="bar" aria-hidden="true">
                <rect width={`${((100 * amount) / total).toFixed(2)}%`} height="100%" />
              </svg>
              <span className="amount">
                {number(amount)} {unit("model", amount)}
              </span>
            </li>
          ))}
        </ul>
        {bars.length > SHOWN && (
          <Button variant="link" aria-expanded={all} onClick={() => setAll(!all)}>
            {all ? t("overview.showLess") : t("overview.showAll", { count: bars.length })}
          </Button>
        )}
      </Tabs>
      <p className="muted small">{t("overview.unitNote")}</p>
    </section>
  );
}

/** By the time the record was made (Design Brief). Its own request: without it the numbers still show. */
function Recent() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useRead("recent", (signal) =>
    read("/api/v1/models", { query: { status: ["owned"], sort: "created_at", direction: "desc", page_size: "25" }, signal }),
  );
  return (
    <section className="stack">
      <h2>{t("overview.recent")}</h2>
      {loading && !data && <LoadingState />}
      {error && (
        <Notice tone="error" live>
          <p>{t("overview.recentFailed")}</p>
          <Button onClick={reload}>{t("state.retry")}</Button>
        </Notice>
      )}
      {data && (
        <ul className="recent">
          {data.items.slice(0, 3).map((item) => (
            <li key={item.id}>
              <GarageCard item={item} to={detailPath(item.id)} withBrand />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Leads to the collection with the search in its address. */
function SearchEntry() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const go = (event: SubmitEvent) => {
    event.preventDefault();
    const q = text.trim();
    void navigate(q ? `/collection?${new URLSearchParams({ q }).toString()}` : "/collection");
  };
  return (
    <form role="search" className="row toolbar" onSubmit={go}>
      <SearchField label={t("list.search")} placeholder={t("list.searchHint")} value={text} onChange={(event) => setText(event.target.value)} />
      <Button type="submit">{t("overview.search")}</Button>
    </form>
  );
}

export function OverviewPage() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useRead("overview", (signal) =>
    read("/api/v1/overview", { query: { include_distributions: true }, signal }),
  );
  return (
    <>
      <PageTitle title={t("page.overview")}>
        <Link className="button" to="/collection">
          {t("overview.toCollection")}
        </Link>
        <Link className="button" to="/exchange">
          {t("overview.import")}
        </Link>
        <Link className="button primary" to="/collection/new">
          {t("form.new")}
        </Link>
      </PageTitle>
      <SearchEntry />
      {loading && !data && <LoadingState blocks={2} />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data?.item_count === 0 && <EmptyState title={t("state.emptyTitle")}>{t("state.emptyText")}</EmptyState>}
      {data && data.item_count > 0 && (
        <>
          <Statistics overview={data} />
          {data.owned_item_count === 0 ? (
            <EmptyState title={t("state.noneOwnedTitle")}>{t("state.noneOwnedText", { count: data.item_count })}</EmptyState>
          ) : (
            <>
              <Recent />
              {data.owned_distribution && <Distribution distribution={data.owned_distribution} />}
            </>
          )}
        </>
      )}
    </>
  );
}
