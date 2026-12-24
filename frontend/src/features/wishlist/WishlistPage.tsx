import type { Item } from "../../api/types.ts";
import { Button } from "../../components/controls.tsx";
import type { Column } from "../../components/DataTable.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { AddExisting } from "../items/AddExisting.tsx";
import { GarageCard } from "../items/GarageCard.tsx";
import { useItemColumns } from "../list/columns.tsx";
import type { ListSort } from "../list/listState.ts";
import { ListWorkspace, type RowTools } from "../list/ListWorkspace.tsx";

function Tools({ item, act }: { item: Item; act: RowTools["act"] }) {
  const { t } = useI18n();
  return (
    <span className="row tools">
      {(["purchase", "preorder", "unwish"] as const).map((action) => (
        <Button key={action} aria-label={t("action.named", { action: t(`action.${action}`), name: item.model_name })} onClick={() => act(item, action)}>
          {t(`action.${action}`)}
        </Button>
      ))}
    </span>
  );
}

/** A wish can stand next to owned and pre-ordered units of the same model, so each card says what there is already. */
export function WishlistPage() {
  const { t } = useI18n();
  const all = useItemColumns();
  return (
    <ListWorkspace
      list="wishlist"
      title="page.wishlist"
      empty={{ title: "empty.wishlistTitle", text: "empty.wishlist" }}
      adding={<AddExisting action="wish" />}
      columns={(tools) => {
        const { brand, name, edition, maker, scale, owned, preorder } = all(tools);
        // The buttons need room, and a name of a brand should not be broken.
        const facts: Column<Item, ListSort>[] = [
          brand,
          { ...name, width: 20 },
          { ...edition, width: 12 },
          maker,
          { ...scale, width: 7 },
          { ...owned, width: 8 },
          { ...preorder, width: 8 },
        ];
        return [...facts, { key: "actions", label: t("item.actions"), width: 24, cell: (item) => <Tools item={item} act={tools.act} /> }];
      }}
      card={(item, { preview, act }) => (
        <GarageCard item={item} to={preview(item.id)} wish>
          <Tools item={item} act={act} />
        </GarageCard>
      )}
    />
  );
}
