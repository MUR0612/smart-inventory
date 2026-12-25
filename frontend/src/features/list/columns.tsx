import { Link } from "react-router";
import type { Item } from "../../api/types.ts";
import type { Column } from "../../components/DataTable.tsx";
import { orMissing } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import type { ColumnKey } from "../../preferences/storage.ts";
import { scaleText } from "../items/facts.tsx";
import type { ListSort } from "./listState.ts";
import type { RowTools } from "./ListWorkspace.tsx";
import { periodText } from "../item-form/form.ts";

/** Every column of the item tables. Each workspace picks its own. */
export function useItemColumns(): (tools: RowTools) => Record<ColumnKey | "name", Column<Item, ListSort>> {
  const { t, number } = useI18n();
  return ({ preview }) => ({
    brand: { key: "brand", label: t("field.brand"), sort: "brand", cell: (item) => item.car_brand.name },
    name: {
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
    generation: { key: "generation", label: t("field.generation"), cell: (item) => orMissing(item.generation) },
    edition: { key: "edition", label: t("field.edition"), width: 16, cell: (item) => orMissing(item.edition) },
    maker: { key: "maker", label: t("field.maker"), sort: "manufacturer", cell: (item) => item.model_manufacturer.name },
    scale: { key: "scale", label: t("field.scale"), width: 8, sort: "scale_denominator", cell: (item) => <span className="number">{scaleText(item)}</span> },
    livery: { key: "livery", label: t("field.livery"), cell: (item) => orMissing(item.livery) },
    color: { key: "color", label: t("field.color"), cell: (item) => orMissing(item.color) },
    tuner: { key: "tuner", label: t("field.tuner"), cell: (item) => orMissing(item.tuner) },
    vehicle_year: { key: "vehicle_year", label: t("field.vehicle_year"), width: 12, sort: "vehicle_year", cell: (item) => orMissing(periodText(item.vehicle_year, item.vehicle_year_end) || null) },
    owned: {
      key: "owned",
      label: t("field.owned"),
      width: 9,
      align: "right",
      sort: "owned_quantity",
      cell: (item) => <strong className="number">{number(item.collection.owned_quantity)}</strong>,
    },
    preorder: {
      key: "preorder",
      label: t("field.preorder"),
      width: 9,
      align: "right",
      sort: "preorder_quantity",
      cell: (item) => <strong className="number">{number(item.collection.preorder_quantity)}</strong>,
    },
  });
}
