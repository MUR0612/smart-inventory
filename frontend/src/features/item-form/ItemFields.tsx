import { useEffect, useRef, useState } from "react";
import { read } from "../../api/client.ts";
import { type CatalogEntry, entryOf, matchesName, matchKey, useCatalog } from "../../api/reference.ts";
import type { Brand, Country, Entry } from "../../api/types.ts";
import { type ReadState, useRead } from "../../api/useRead.ts";
import { Button, Checkbox, type Choice, Field, Input, Select, TextArea } from "../../components/controls.tsx";
import { type FieldProblem, Notice } from "../../components/feedback.tsx";
import { type I18n, useI18n } from "../../i18n/i18n.ts";
import { EntryDialog, type EntryKind } from "../catalog/EntryDialog.tsx";
import { CarLookup } from "../reference/CarLookup.tsx";
import { CATEGORIES } from "../list/listState.ts";
import { type ItemField, type ItemValues, LABELS, LAYERS, LENGTHS, type StartField, type StartValues } from "./form.ts";

export type FormField = ItemField | StartField;
export type Problems = Partial<Record<FormField, string>>;

const idOf = (field: FormField) => `item-${field}`;

/** For the summary above the form, in the order of the fields. */
export function problemList(problems: Problems, t: I18n["t"]): FieldProblem[] {
  return LAYERS.flat().flatMap((field) => {
    const message = problems[field];
    return message ? [{ id: idOf(field), label: t(LABELS[field]), message }] : [];
  });
}

/** Layers with a problem are opened, or the summary would lead nowhere. */
export function layersWith(problems: Problems): number[] {
  return LAYERS.flatMap((fields, layer) => (fields.some((field) => problems[field]) ? [layer] : []));
}

/** The lists that the form chooses from. They follow every change of the catalog. */
export function useChoices() {
  return {
    brands: useRead("brands", (signal) => read("/api/v1/car-brands", { signal })),
    makers: useRead("manufacturers", (signal) => read("/api/v1/manufacturers", { signal })),
    tags: useRead("tags", (signal) => read("/api/v1/tags", { signal })),
    countries: useRead("countries", (signal) => read("/api/v1/countries", { signal })),
    tuners: useRead("tuners", (signal) => read("/api/v1/tuners", { signal })),
  };
}
export type Choices = ReturnType<typeof useChoices>;

const SCALES = ["12", "18", "24", "43", "64", "72", "87"];

interface ItemFieldsProps {
  values: ItemValues;
  onChange: (change: Partial<ItemValues>) => void;
  /** Quantities and the wishlist, for a new item only. */
  start?: StartValues;
  onStart?: (change: Partial<StartValues>) => void;
  problems: Problems;
  choices: Choices;
  open: readonly number[];
  onOpen: (open: number[]) => void;
  disabled: boolean;
  /** The new target of a customization is customized by definition. */
  customized?: boolean;
}

/** A select that can be narrowed by typing a name or an alias of the catalog. Typing never changes the value; Enter takes the best match. */
function SearchedSelect({ searchLabel, list, choices, onChange, ...control }: Parameters<typeof Select>[0] & { searchLabel: string; list: "car_brands" | "manufacturers" }) {
  const [typed, setTyped] = useState("");
  const entries: CatalogEntry[] | undefined = useCatalog(typed !== "")?.[list];
  const matching = (text: string) => choices.filter(({ value, label }) => value !== "" && matchesName(entries, label, text));
  const found = typed.trim() === "" ? null : matching(typed);
  const best = () => found?.find(({ label }) => matchKey(label) === matchKey(typed)) ?? found?.find(({ label }) => label === entryOf(entries, typed)?.name) ?? found?.[0];
  return (
    <>
      <Input
        type="search"
        aria-label={searchLabel}
        placeholder={searchLabel}
        autoComplete="off"
        disabled={control.disabled}
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          const chosen = best();
          if (chosen) onChange(chosen.value);
        }}
      />
      <Select {...control} choices={found ? choices.filter((one) => one.value === "" || one.value === control.value || found.includes(one)) : choices} onChange={onChange} />
    </>
  );
}

function TunerNames({ used }: { used: readonly { name: string }[] }) {
  const catalog = useCatalog();
  // The other spellings are the label: a browser also finds an option by it, so "LBWK" finds Liberty Walk.
  const offered = [...(catalog?.tuners ?? []), ...used.map(({ name }) => ({ name, aliases: [] as string[] }))];
  const names = new Map<string, { name: string; aliases: string[] }>();
  for (const one of offered) if (!names.has(matchKey(one.name))) names.set(matchKey(one.name), one);
  return (
    <datalist id="item-tuners">
      {[...names.values()].map(({ name, aliases }) => (
        <option key={name} value={name} {...(aliases.length > 0 ? { label: aliases.join(" / ") } : {})} />
      ))}
    </datalist>
  );
}

/** The one form for an item, in three layers. A closed layer keeps its values; only its controls are away. */
export function ItemFields({ values, onChange, start, onStart, problems, choices, open, onOpen, disabled, customized = false }: ItemFieldsProps) {
  const { t, country, locale } = useI18n();
  const [adding, setAdding] = useState<EntryKind | null>(null);

  // The market follows the country of the chosen car brand, as long as nobody chose another market.
  const originOf = (id: string) => {
    if (id === "") return "";
    const found = choices.brands.data?.items.find((one) => String(one.id) === id);
    return found && String(found.origin_country_id ?? "");
  };
  /** A market that the user chose is never replaced, also when it is the country of the brand. */
  const chosenMarket = useRef(false);
  // Set by a choice of another brand: the market that the new brand may replace. The next item of a series starts
  // with its brand and, when the list of brands was not there yet, without a market.
  const replaceable = useRef<string | null>(start && values.car_brand_id !== "" && values.market_country_id === "" ? "" : null);
  const change = (next: Partial<ItemValues>) => {
    if (next.car_brand_id !== undefined && next.car_brand_id !== values.car_brand_id) {
      replaceable.current = originOf(values.car_brand_id) ?? replaceable.current ?? "";
    }
    onChange(next);
  };
  const origin = originOf(values.car_brand_id);
  useEffect(() => {
    // A brand that was just added is not in the list yet: wait for it.
    if (replaceable.current === null || origin === undefined) return;
    const market = values.market_country_id;
    if (!chosenMarket.current && (market === "" || market === replaceable.current) && market !== origin) onChange({ market_country_id: origin });
    replaceable.current = null;
  });
  const field = (name: FormField, more: { required?: boolean; hint?: string } = {}) => ({ id: idOf(name), label: t(LABELS[name]), error: problems[name], ...more });

  const text = (name: keyof typeof LENGTHS, more: { required?: boolean; hint?: string } = {}) => (
    <Field {...field(name, more)}>
      {(control) => <Input {...control} autoComplete="off" maxLength={LENGTHS[name]} disabled={disabled} value={values[name]} onChange={(event) => onChange({ [name]: event.target.value })} />}
    </Field>
  );
  // The period needs a separator, which a numeric keyboard may not have.
  const year = (name: "vehicle_year" | "release_year") => (
    <Field {...field(name, name === "vehicle_year" ? { hint: t("form.periodHint") } : {})}>
      {(control) => (
        <Input
          {...control}
          {...(name === "release_year" ? { inputMode: "numeric" as const, maxLength: 4 } : {})}
          autoComplete="off"
          disabled={disabled}
          value={values[name]}
          onChange={(event) => onChange({ [name]: event.target.value })}
        />
      )}
    </Field>
  );
  const quantity = (name: "owned_quantity" | "preorder_quantity") =>
    start && (
      <Field {...field(name)}>
        {(control) => (
          <Input {...control} inputMode="numeric" autoComplete="off" maxLength={10} disabled={disabled} value={start[name]} onChange={(event) => onStart?.({ [name]: event.target.value })} />
        )}
      </Field>
    );
  const entry = (name: "car_brand_id" | "model_manufacturer_id", list: ReadState<{ items: (Brand | Entry)[] }>, kind: EntryKind) => {
    const known = (list.data?.items ?? []).map(({ id, name: label }) => ({ value: String(id), label }));
    const chosen = values[name];
    const lost: Choice[] = chosen !== "" && !known.some(({ value }) => value === chosen) ? [{ value: chosen, label: t(list.data ? "form.lost" : "state.loading") }] : [];
    return (
      <div className="stack tight">
        <Field {...field(name, { required: true })}>
          {(control) => (
            <SearchedSelect
              {...control}
              disabled={disabled}
              value={chosen}
              searchLabel={t("form.searchEntry", { name: t(LABELS[name]) })}
              list={name === "car_brand_id" ? "car_brands" : "manufacturers"}
              choices={[{ value: "", label: t("form.choose") }, ...lost, ...known]}
              onChange={(id) => change({ [name]: id })}
            />
          )}
        </Field>
        <div>
          <Button variant="link" disabled={disabled} onClick={() => setAdding(kind)}>
            {t(kind === "car-brands" ? "form.addBrand" : "form.addMaker")}
          </Button>
        </div>
      </div>
    );
  };
  const countries = (choices.countries.data?.items ?? [])
    .map((one: Country) => ({ value: String(one.id), label: country(one) }))
    .sort((a, b) => a.label.localeCompare(b.label, locale));
  const failed = [choices.brands, choices.makers, choices.tags, choices.countries].filter((list) => list.error);

  const layers = [
    <div key="basic" className="fields">
      {entry("car_brand_id", choices.brands, "car-brands")}
      {text("model_name", { required: true })}
      {entry("model_manufacturer_id", choices.makers, "manufacturers")}
      <Field {...field("scale_denominator", { hint: t("form.scaleHint") })}>
        {(control) => (
          <>
            <span className="row nowrap">
              <span aria-hidden="true">1:</span>
              <Input
                {...control}
                inputMode="numeric"
                autoComplete="off"
                list="item-scales"
                maxLength={5}
                disabled={disabled}
                value={values.scale_denominator}
                onChange={(event) => onChange({ scale_denominator: event.target.value })}
              />
            </span>
            <datalist id="item-scales">
              {SCALES.map((scale) => (
                <option key={scale} value={scale} />
              ))}
            </datalist>
          </>
        )}
      </Field>
      {quantity("owned_quantity")}
      {quantity("preorder_quantity")}
      <div className="whole">
        <CarLookup
          brand={choices.brands.data?.items.find(({ id }) => String(id) === values.car_brand_id)?.name ?? ""}
          values={values}
          disabled={disabled}
          onFill={(change) => {
            onChange(change);
            if (!open.includes(1)) onOpen([...open, 1]);
          }}
        />
      </div>
    </div>,
    <div key="details" className="fields">
      {text("generation")}
      {text("vehicle_variant")}
      {year("vehicle_year")}
      {text("edition")}
      {text("color")}
      {text("livery")}
      {text("race_number")}
      {text("product_series")}
      {year("release_year")}
      <Field {...field("tuner", { hint: t("form.tunerHint") })}>
        {(control) => (
          <>
            <Input
              {...control}
              autoComplete="off"
              list="item-tuners"
              maxLength={LENGTHS.tuner}
              disabled={disabled}
              value={values.tuner}
              onChange={(event) => onChange({ tuner: event.target.value })}
            />
            {/* Names in use and of the catalog, as a help only: any text can still be typed (D19). */}
            <TunerNames used={choices.tuners.data?.items ?? []} />
          </>
        )}
      </Field>
      {text("product_code", { hint: t("form.codeHint") })}
      <div className="field">
        <Checkbox
          id={idOf("is_customized")}
          label={t("field.customized")}
          checked={values.is_customized}
          disabled={disabled || customized}
          onChange={(is_customized) => onChange({ is_customized })}
        />
      </div>
      <div className="whole">
        <Field {...field("customization_notes")}>
          {(control) => (
            <TextArea {...control} maxLength={10_000} disabled={disabled} value={values.customization_notes} onChange={(event) => onChange({ customization_notes: event.target.value })} />
          )}
        </Field>
      </div>
    </div>,
    <div key="more" className="fields">
      <Field {...field("vehicle_category")}>
        {(control) => (
          <Select
            {...control}
            disabled={disabled}
            value={values.vehicle_category}
            choices={[{ value: "", label: t("form.notSet") }, ...CATEGORIES.map((value) => ({ value, label: t(`category.${value}`) }))]}
            onChange={(vehicle_category) => onChange({ vehicle_category })}
          />
        )}
      </Field>
      <Field {...field("market_country_id")}>
        {(control) => (
          <Select
            {...control}
            disabled={disabled}
            value={values.market_country_id}
            choices={[
              { value: "", label: t("form.notSet") },
              ...(values.market_country_id !== "" && countries.length === 0 ? [{ value: values.market_country_id, label: t("state.loading") }] : []),
              ...countries,
            ]}
            onChange={(market_country_id) => {
              chosenMarket.current = true;
              onChange({ market_country_id });
            }}
          />
        )}
      </Field>
      {start && (
        <div className="field">
          <Checkbox id={idOf("is_wishlist")} label={t("form.wish")} checked={start.is_wishlist} disabled={disabled} onChange={(is_wishlist) => onStart?.({ is_wishlist })} />
        </div>
      )}
      <fieldset className="whole tag-choice" id={idOf("tag_ids")} tabIndex={-1}>
        <legend>{t("field.tags")}</legend>
        {choices.tags.data?.items.length === 0 && <span className="muted">{t("form.noTags")}</span>}
        {(choices.tags.data?.items ?? []).map((tag) => (
          <Checkbox
            key={tag.id}
            label={tag.name}
            checked={values.tag_ids.includes(tag.id)}
            disabled={disabled}
            onChange={(on) => onChange({ tag_ids: on ? [...values.tag_ids, tag.id] : values.tag_ids.filter((id) => id !== tag.id) })}
          />
        ))}
        <Button variant="link" disabled={disabled} onClick={() => setAdding("tags")}>
          {t("form.addTag")}
        </Button>
        {problems.tag_ids && <span className="field-error">⚠ {problems.tag_ids}</span>}
      </fieldset>
      <div className="whole">
        <Field {...field("notes")}>
          {(control) => <TextArea {...control} maxLength={10_000} disabled={disabled} value={values.notes} onChange={(event) => onChange({ notes: event.target.value })} />}
        </Field>
      </div>
    </div>,
  ];
  return (
    <>
      {failed.length > 0 && (
        <Notice tone="warning" live>
          <p>{t("form.choicesFailed")}</p>
          <Button onClick={() => failed.forEach((list) => list.reload())}>{t("state.retry")}</Button>
        </Notice>
      )}
      {layers.map((content, layer) => {
        const shown = open.includes(layer);
        const title = t((["form.layer1", "form.layer2", "form.layer3"] as const)[layer] ?? "form.layer1");
        return (
          <section key={title} className="section" aria-label={title}>
            <button
              type="button"
              className="button layer"
              aria-expanded={shown}
              onClick={() => onOpen(shown ? open.filter((one) => one !== layer) : [...open, layer])}
            >
              <strong>{title}</strong>
              <span className="muted">{t(shown ? "form.fold" : "form.unfold")}</span>
            </button>
            {shown && content}
          </section>
        );
      })}
      {adding && (
        <EntryDialog
          kind={adding}
          onClose={() => setAdding(null)}
          onSaved={({ id }) => {
            if (adding === "car-brands") change({ car_brand_id: String(id) });
            else if (adding === "manufacturers") onChange({ model_manufacturer_id: String(id) });
            else onChange({ tag_ids: [...values.tag_ids, id] });
          }}
        />
      )}
    </>
  );
}
