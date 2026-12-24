import type { ReactNode } from "react";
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
  /** On the wishlist: marks the wish and says what is owned or on its way already. */
  wish?: boolean;
  children?: ReactNode;
}

export function GarageCard({ item, to, withBrand = false, wish = false, children }: GarageCardProps) {
  const { t, number } = useI18n();
  const { owned_quantity: owned, preorder_quantity: preorder } = item.collection;
  return (
    <article className="garage-card">
      <CoverImage item={item} />
      <Link to={to} preventScrollReset={!withBrand}>
        {withBrand ? `${item.car_brand.name} ${item.model_name}` : item.model_name}
      </Link>
      {!withBrand && <span className="muted">{item.edition ?? MISSING}</span>}
      <div className="card-foot">
        <span>{item.model_manufacturer.name}</span>
        {wish ? <span className="badge tone-info">☆ {t("wish.badge")}</span> : <strong>×{number(owned)}</strong>}
      </div>
      {wish && (
        <span className="muted small">
          {owned > 0 ? t("wish.owned", { count: owned }) : t("wish.notOwned")}
          {preorder > 0 && `・${t("wish.preorder", { count: preorder })}`}
        </span>
      )}
      {children}
    </article>
  );
}
