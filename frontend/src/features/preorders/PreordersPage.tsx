import { read } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { Button } from "../../components/controls.tsx";
import type { Column } from "../../components/DataTable.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { AddExisting } from "../items/AddExisting.tsx";
import { useItemColumns } from "../list/columns.tsx";
import type { ListSort } from "../list/listState.ts";
import { ListWorkspace } from "../list/ListWorkspace.tsx";

/** All open pre-orders, whatever the filters below say. Without an answer there are no numbers, and the list still works. */
function Totals() {
  const { t, number, unit } = useI18n();
  const { data } = useRead("overview counts", (signal) => read("/api/v1/overview", { signal }));
  if (!data) return null;
  return (
    <dl className="strip">
      <div>
        <dt>{t("preorders.open")}</dt>
        <dd>
          <strong>{number(data.preorder_item_count)}</strong>
          <span className="muted">{unit("item", data.preorder_item_count)}</span>
        </dd>
      </div>
      <div>
        <dt>{t("stat.preorder")}</dt>
        <dd>
          <strong>{number(data.preorder_quantity_total)}</strong>
          <span className="muted">{unit("model", data.preorder_quantity_total)}</span>
        </dd>
      </div>
    </dl>
  );
}

/** Only what is still on its way. A pre-order that has arrived or was cancelled leaves the list; there is no history. */
export function PreordersPage() {
  const { t } = useI18n();
  const all = useItemColumns();
  return (
    <ListWorkspace
      list="preorders"
      title="page.preorders"
      empty={{ title: "empty.preordersTitle", text: "empty.preorders" }}
      adding={<AddExisting action="preorder" />}
      above={<Totals />}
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
        return [
          ...facts,
          {
            key: "actions",
            label: t("item.actions"),
            width: 22,
            cell: (item) => (
              <span className="row tools">
                <Button aria-label={t("action.named", { action: t("action.receive"), name: item.model_name })} onClick={() => tools.act(item, "receive")}>
                  {t("action.receive")}
                </Button>
                <Button aria-label={t("action.named", { action: t("action.cancel"), name: item.model_name })} onClick={() => tools.act(item, "cancel")}>
                  {t("action.cancel")}
                </Button>
              </span>
            ),
          },
        ];
      }}
    />
  );
}
