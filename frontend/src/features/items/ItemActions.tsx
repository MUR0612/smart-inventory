import { useState } from "react";
import { Link } from "react-router";
import type { Item } from "../../api/types.ts";
import { detailPath } from "../../app/paths.ts";
import { Button } from "../../components/controls.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { type Action, ActionDialog, actionsFor } from "./ActionDialog.tsx";

/** Everything that can be done with one item, in the preview and on the page of the item. */
export function ItemActions({ item, onDeleted }: { item: Item; onDeleted: () => void }) {
  const { t } = useI18n();
  const [open, setOpen] = useState<Action | null>(null);
  const page = detailPath(item.id);
  return (
    <>
      <div className="row" role="group" aria-label={t("item.actions")}>
        <Link className="button" to={`${page}/edit`}>
          {t("item.edit")}
        </Link>
        {actionsFor(item).filter((action) => action !== "delete").map((action) => (
          <Button key={action} onClick={() => setOpen(action)}>
            {t(`action.${action}`)}
          </Button>
        ))}
        <Link className="button" to={`${page}/merge`}>
          {t("merge.title")}
        </Link>
        {item.collection.owned_quantity > 0 && (
          <Link className="button" to={`${page}/customize`}>
            {t("customize.title")}
          </Link>
        )}
        <Button variant="danger" onClick={() => setOpen("delete")}>
          {t("action.delete")}
        </Button>
      </div>
      {open && <ActionDialog id={item.id} action={open} onClose={() => setOpen(null)} onDeleted={onDeleted} />}
    </>
  );
}
