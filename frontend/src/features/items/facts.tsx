import type { ReactNode } from "react";
import type { Item } from "../../api/types.ts";
import { Badge, categoryName, MISSING, orMissing } from "../../components/feedback.tsx";
import { type MessageKey, useI18n } from "../../i18n/i18n.ts";
import { periodText } from "../item-form/form.ts";

type Fact = [MessageKey, ReactNode];

function Facts({ facts, hide }: { facts: Fact[]; hide?: ReadonlySet<MessageKey> | undefined }) {
  const { t } = useI18n();
  return (
    <dl className="facts">
      {facts.filter(([key]) => !hide?.has(key)).map(([key, value]) => (
        <div key={key}>
          <dt>{t(key)}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Tags({ item }: { item: Item }) {
  if (item.tags.length === 0) return MISSING;
  return (
    <span className="row">
      {item.tags.map((tag) => (
        <Badge key={tag.id}>{tag.name}</Badge>
      ))}
    </span>
  );
}

export function scaleText(item: Item): string {
  return item.scale_denominator === null ? MISSING : `1:${item.scale_denominator}`;
}

/** Text that the owner entered is shown as it is stored, in every language. */
export function StateFacts({ item }: { item: Item }) {
  const { t, number } = useI18n();
  const { collection } = item;
  return (
    <Facts
      facts={[
        ["field.owned", number(collection.owned_quantity)],
        ["field.preorder", number(collection.preorder_quantity)],
        ["field.wishlist", t(collection.is_wishlist ? "yes" : "no")],
        ["field.tags", <Tags key="tags" item={item} />],
        ["field.notes", orMissing(collection.notes)],
      ]}
    />
  );
}

export function SummaryFacts({ item }: { item: Item }) {
  return (
    <Facts
      facts={[
        ["field.brand", item.car_brand.name],
        ["field.model_name", item.model_name],
        ["field.generation", orMissing(item.generation)],
        ["field.maker", item.model_manufacturer.name],
        ["field.scale", scaleText(item)],
        ["field.edition", orMissing(item.edition)],
        ["field.color", orMissing(item.color)],
        ["field.livery", orMissing(item.livery)],
      ]}
    />
  );
}

/** The fields of an item that have no stored value, by their label. */
export function emptyFields(item: Item): ReadonlySet<MessageKey> {
  const stored: [MessageKey, unknown][] = [
    ["field.generation", item.generation], ["field.vehicle_variant", item.vehicle_variant], ["field.vehicle_year", item.vehicle_year],
    ["field.market", item.market_country], ["field.category", item.vehicle_category], ["field.series", item.product_series],
    ["field.scale", item.scale_denominator], ["field.edition", item.edition], ["field.release_year", item.release_year],
    ["field.color", item.color], ["field.livery", item.livery], ["field.race_number", item.race_number], ["field.tuner", item.tuner],
    ["field.customization_notes", item.customization_notes], ["field.notes", item.collection.notes], ["field.tags", item.tags.length || null],
  ];
  return new Set(stored.filter(([, value]) => value === null || value === "").map(([key]) => key));
}

/** The three figures that the page of an item shows first. */
export function Figures({ item }: { item: Item }) {
  const { t, number } = useI18n();
  const { collection } = item;
  return (
    <dl className="figures" aria-label={t("item.state")}>
      {([
        ["field.owned", number(collection.owned_quantity)],
        ["field.preorder", number(collection.preorder_quantity)],
        ["field.wishlist", t(collection.is_wishlist ? "yes" : "no")],
      ] as const).map(([key, value]) => (
        <div key={key}>
          <dt>{t(key)}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function TagsAndNotes({ item, hide }: { item: Item; hide?: ReadonlySet<MessageKey> | undefined }) {
  return (
    <Facts
      hide={hide}
      facts={[
        ["field.tags", item.tags.length === 0 ? MISSING : <Tags key="tags" item={item} />],
        ["field.notes", orMissing(item.collection.notes)],
      ]}
    />
  );
}

export function VehicleFacts({ item, hide }: { item: Item; hide?: ReadonlySet<MessageKey> | undefined }) {
  const { t, country } = useI18n();
  const origin = item.car_brand.origin_country;
  return (
    <Facts
      hide={hide}
      facts={[
        ["field.brand", item.car_brand.name],
        ["field.origin", origin ? country(origin) : t("unknown")],
        ["field.model_name", item.model_name],
        ["field.generation", orMissing(item.generation)],
        ["field.vehicle_variant", orMissing(item.vehicle_variant)],
        ["field.vehicle_year", orMissing(periodText(item.vehicle_year, item.vehicle_year_end) || null)],
        ["field.market", item.market_country ? country(item.market_country) : MISSING],
        ["field.category", categoryName(t, item.vehicle_category)],
      ]}
    />
  );
}

/** The product code is only edited in the detailed form of Batch 04 and stays out of daily views (Design Brief). */
export function ModelFacts({ item, hide }: { item: Item; hide?: ReadonlySet<MessageKey> | undefined }) {
  const { t } = useI18n();
  return (
    <Facts
      hide={hide}
      facts={[
        ["field.maker", item.model_manufacturer.name],
        ["field.series", orMissing(item.product_series)],
        ["field.scale", scaleText(item)],
        ["field.edition", orMissing(item.edition)],
        ["field.release_year", orMissing(item.release_year)],
        ["field.color", orMissing(item.color)],
        ["field.livery", orMissing(item.livery)],
        ["field.race_number", orMissing(item.race_number)],
        ["field.customized", t(item.is_customized ? "yes" : "no")],
        ["field.tuner", orMissing(item.tuner)],
        ["field.customization_notes", orMissing(item.customization_notes)],
      ]}
    />
  );
}
