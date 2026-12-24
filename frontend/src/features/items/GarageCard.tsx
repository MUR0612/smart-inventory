import { Link } from "react-router";
import type { Item } from "../../api/types.ts";
import { CoverImage } from "../../components/CoverImage.tsx";
import { MISSING } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";

interface GarageCardProps {
  item: Item;
  /** Where the name leads: the preview in a list, the details elsewhere. */
  to: Parameters<typeof Link>[0]["to"];
  withBrand?: boolean;
}

export function GarageCard({ item, to, withBrand = false }: GarageCardProps) {
  const { number } = useI18n();
  return (
    <article className="garage-card">
      <CoverImage item={item} />
      <Link to={to} preventScrollReset={!withBrand}>
        {withBrand ? `${item.car_brand.name} ${item.model_name}` : item.model_name}
      </Link>
      {!withBrand && <span className="muted">{item.edition ?? MISSING}</span>}
      <div className="card-foot">
        <span>{item.model_manufacturer.name}</span>
        <strong>×{number(item.collection.owned_quantity)}</strong>
      </div>
    </article>
  );
}
