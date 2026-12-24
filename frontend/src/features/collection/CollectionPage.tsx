import { useState } from "react";
import { Link } from "react-router";
import { Button, Checkbox } from "../../components/controls.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { type MessageKey, useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { type ColumnKey, COLUMNS } from "../../preferences/storage.ts";
import { GarageCard } from "../items/GarageCard.tsx";
import { useItemColumns } from "../list/columns.tsx";
import { ListWorkspace } from "../list/ListWorkspace.tsx";

function ColumnChoice() {
  const { t } = useI18n();
  const { columns, change } = usePreferences();
  const [open, setOpen] = useState(false);
  const label = (column: ColumnKey) => t(`field.${column}` satisfies MessageKey);
  return (
    <>
      <Button aria-haspopup="dialog" onClick={() => setOpen(true)}>
        {t("list.columns")}
      </Button>
      {open && (
        <Dialog title={t("list.columns")} onClose={() => setOpen(false)}>
          <p className="muted">{t("list.columnsNote")}</p>
          <div className="checks">
            {COLUMNS.map((column) => (
              <Checkbox
                key={column}
                label={label(column)}
                checked={columns.includes(column)}
                onChange={(on) => change({ columns: COLUMNS.filter((one) => (one === column ? on : columns.includes(one))) })}
              />
            ))}
          </div>
        </Dialog>
      )}
    </>
  );
}

export function CollectionPage() {
  const { t } = useI18n();
  const { columns } = usePreferences();
  const all = useItemColumns();
  return (
    <ListWorkspace
      list="collection"
      title="page.collection"
      empty={{ title: "state.noneOwnedTitle", text: "empty.collection" }}
      adding={
        <Link className="button primary" to="/collection/new">
          {t("form.new")}
        </Link>
      }
      tableTools={<ColumnChoice />}
      columns={(tools) => {
        const { brand, name, ...others } = all(tools);
        return [...(columns.includes("brand") ? [brand] : []), name, ...COLUMNS.flatMap((column) => (column !== "brand" && columns.includes(column) ? [others[column]] : []))];
      }}
      card={(item, { preview }) => <GarageCard item={item} to={preview(item.id)} />}
    />
  );
}
