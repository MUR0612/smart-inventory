import { useCallback, useId, useState } from "react";
import { Button, type Choice, Field, Select } from "../../components/controls.tsx";
import { Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { CATEGORIES, type Category, type Conditions, hasConditions, type ListControl, type ListSort, SORT_KEYS } from "./listState.ts";
import { Search } from "./Search.tsx";
import type { Candidates } from "./useCandidates.ts";

const SEVERAL = "\u0000several";
/** The usual ones. A scale that an address names is added. */
const SCALES = ["12", "18", "24", "43", "64", "72", "87"];

/** What each condition is called and what its value means, for the menus and the list of conditions. */
export function useFilterChoices({ brands, makers, tags, countries, tuners }: Candidates) {
  const { t, country, locale } = useI18n();
  const named = (list: { data: { items: { id: number; name: string }[] } | undefined }) => (list.data?.items ?? []).map(({ id, name }) => ({ value: String(id), label: name }));
  const places = (countries.data?.items ?? []).map((one) => ({ value: String(one.id), label: country(one) })).sort((a, b) => a.label.localeCompare(b.label, locale));
  return {
    brand: named(brands),
    maker: named(makers),
    tag: named(tags),
    origin: places,
    market: places,
    category: CATEGORIES.map((value) => ({ value, label: t(`category.${value}`) })),
    scale: [...SCALES.map((value) => ({ value, label: `1:${value}` })), { value: "unknown", label: t("list.scaleUnknown") }],
    tuner: (tuners.data?.items ?? []).map(({ name }) => ({ value: name, label: name })),
  } satisfies Record<string, Choice[]>;
}
type FilterChoices = ReturnType<typeof useFilterChoices>;

const FILTER_LABELS = {
  brand: "field.brand",
  maker: "field.maker",
  scale: "field.scale",
  origin: "field.origin",
  market: "field.market",
  category: "field.category",
  tag: "field.tags",
  tuner: "field.tuner",
} as const;

/** Each condition as a button that removes it. */
function ConditionList({ control: { state, change }, choices }: { control: ListControl; choices: FilterChoices }) {
  const { t } = useI18n();
  const chips: { key: string; text: string; without: Partial<Conditions> }[] = [];
  if (state.q) chips.push({ key: "q", text: `${t("list.searchChip")}：${state.q}`, without: { q: "" } });
  if (state.status) chips.push({ key: "status", text: t("list.statusAll"), without: { status: "" } });
  for (const name of ["brand", "maker", "scale", "origin", "market", "category", "tag"] as const) {
    const value = state[name];
    if (value === "") continue;
    const label = choices[name].find((choice) => choice.value === value)?.label ?? (name === "scale" ? `1:${value}` : value);
    chips.push({ key: name, text: `${t(FILTER_LABELS[name])}：${label}`, without: { [name]: "" } });
  }
  for (const name of state.tuner) chips.push({ key: `tuner ${name}`, text: `${t("field.tuner")}：${name}`, without: { tuner: state.tuner.filter((one) => one !== name) } });
  if (chips.length === 0) return null;
  return (
    <ul className="row plain" aria-label={t("list.conditions")}>
      {chips.map(({ key, text, without }) => (
        <li key={key}>
          <button type="button" className="chip" aria-label={t("list.removeCondition", { condition: text })} onClick={() => change(without)}>
            {text} <span aria-hidden="true">×</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

interface FiltersProps {
  control: ListControl;
  candidates: Candidates;
  /** Grows when the conditions are cleared: a search that was typed but not sent goes away with them. */
  cleared: number;
  onClear: () => void;
}

export function Filters({ control, candidates, cleared, onClear }: FiltersProps) {
  const { t } = useI18n();
  const { list, state, change } = control;
  const choices = useFilterChoices(candidates);
  const [more, setMore] = useState(false);
  const panel = useId();
  // `change` knows the address of its own render only: an old one would bring back filters that were cleared since.
  const search = useCallback((q: string) => change({ q }, { replace: true }), [change]);
  const all = { value: "", label: t("list.all") };
  const withChosen = (name: keyof FilterChoices, chosen: string): Choice[] =>
    // A choice that is gone from the list stays visible, so that it can be cleared.
    chosen === "" || choices[name].some(({ value }) => value === chosen)
      ? [all, ...choices[name]]
      : [all, { value: chosen, label: name === "scale" ? `1:${chosen}` : chosen }, ...choices[name]];
  const menu = (name: Exclude<keyof FilterChoices, "tuner">, label: string) => (
    <Field label={label} inline>
      {(props) => <Select {...props} value={state[name]} choices={withChosen(name, state[name])} onChange={(value) => change({ [name]: value as Category })} />}
    </Field>
  );
  const [oneTuner = ""] = state.tuner;
  const several = state.tuner.length > 1;
  const hidden = [state.maker, state.origin, state.market, state.category, state.tag, state.status].filter((value) => value !== "").length;
  const failed = Object.values(candidates).filter(({ error }) => error);
  return (
    <div className="section">
      <div className="row toolbar">
        <Search key={cleared} id={`${list}-search`} label={t(`list.search.${list}`)} value={state.q} onSearch={search} />
        {menu("brand", t("list.brand"))}
        <Field label={t("list.tuner")} inline>
          {(props) => (
            <Select
              {...props}
              value={several ? SEVERAL : oneTuner}
              choices={several ? [...withChosen("tuner", ""), { value: SEVERAL, label: t("list.several", { count: state.tuner.length }) }] : withChosen("tuner", oneTuner)}
              onChange={(name) => name !== SEVERAL && change({ tuner: name ? [name] : [] })}
            />
          )}
        </Field>
        {menu("scale", t("list.scale"))}
        <Button aria-expanded={more} aria-controls={panel} onClick={() => setMore(!more)}>
          {hidden > 0 ? t("list.moreActive", { count: hidden }) : t("list.more")} <span aria-hidden="true">{more ? "▴" : "▾"}</span>
        </Button>
        <Button variant="link" disabled={!hasConditions(state)} onClick={onClear}>
          {t("list.clear")}
        </Button>
        <span className="push" />
        <Field label={t("list.sort")} inline>
          {(props) => (
            <Select {...props} value={state.sort} choices={SORT_KEYS.map((value) => ({ value, label: t(`sort.${value}`) }))} onChange={(sort) => change({ sort: sort as ListSort })} />
          )}
        </Field>
        <Button onClick={() => change({ direction: state.direction === "asc" ? "desc" : "asc" })}>
          {t(state.direction === "asc" ? "list.ascending" : "list.descending")}
          <span aria-hidden="true">{state.direction === "asc" ? "▲" : "▼"}</span>
        </Button>
      </div>
      <div id={panel} className="row" hidden={!more}>
        {menu("maker", t("field.maker"))}
        {menu("category", t("field.category"))}
        {menu("origin", t("field.origin"))}
        {menu("market", t("field.market"))}
        {menu("tag", t("field.tags"))}
        {list === "collection" && (
          <Field label={t("list.status")} inline>
            {(props) => (
              <Select
                {...props}
                value={state.status}
                choices={[
                  { value: "", label: t("list.statusOwned") },
                  { value: "all", label: t("list.statusAll") },
                ]}
                onChange={(status) => change({ status: status === "all" ? "all" : "" })}
              />
            )}
          </Field>
        )}
      </div>
      <ConditionList control={control} choices={choices} />
      {failed.length > 0 && (
        <Notice tone="warning" live>
          <p>{t("list.filterFailed")}</p>
          <Button onClick={() => failed.forEach((one) => one.reload())}>{t("state.retry")}</Button>
        </Notice>
      )}
    </div>
  );
}
