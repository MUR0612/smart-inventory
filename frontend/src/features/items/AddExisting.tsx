import { useState } from "react";
import { Link } from "react-router";
import { Button } from "../../components/controls.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { type Action, ActionDialog } from "./ActionDialog.tsx";
import { ItemPicker } from "./ItemPicker.tsx";

/**
 * Adds to the pre-orders or the wishlist: for a model that has a record already, or a new one. Looking first keeps one
 * model from getting two records.
 */
export function AddExisting({ action }: { action: Extract<Action, "preorder" | "wish"> }) {
  const { t } = useI18n();
  const [choosing, setChoosing] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const title = t(action === "preorder" ? "form.newPreorder" : "form.newWish");
  return (
    <>
      <Button variant="primary" aria-haspopup="dialog" onClick={() => setChoosing(true)}>
        {title}
      </Button>
      {choosing && (
        <Dialog title={title} onClose={() => setChoosing(false)}>
          <p>{t("picker.intro")}</p>
          <div>
            <Link className="button" to={`/collection/new?for=${action === "preorder" ? "preorder" : "wishlist"}`}>
              {t("picker.newModel")}
            </Link>
          </div>
          <ItemPicker onPick={(item) => setPicked(item.id)} refuse={(item) => (action === "wish" && item.collection.is_wishlist ? t("picker.wished") : null)} />
          {picked && (
            <ActionDialog
              id={picked}
              action={action}
              onClose={() => setPicked(null)}
            />
          )}
        </Dialog>
      )}
    </>
  );
}
