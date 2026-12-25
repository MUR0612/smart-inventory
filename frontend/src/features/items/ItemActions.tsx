import { useRef, useState } from "react";
import { Link } from "react-router";
import type { Item } from "../../api/types.ts";
import { detailPath } from "../../app/paths.ts";
import { Button } from "../../components/controls.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { type Action, ActionDialog, actionsFor } from "./ActionDialog.tsx";

/**
 * Everything that can be done with one item. The preview shows all of it in one row; the page of the item (`menu`) shows
 * editing and buying first, and the rest behind "more", with deleting last and apart.
 */
export function ItemActions({ item, onDeleted, menu = false }: { item: Item; onDeleted: () => void; menu?: boolean }) {
  const { t } = useI18n();
  const [open, setOpen] = useState<Action | null>(null);
  const more = useRef<HTMLDetailsElement>(null);
  const page = detailPath(item.id);
  const close = () => {
    const details = more.current;
    if (!details?.open) return;
    details.querySelector("summary")?.focus(); // the dialog gives the focus back to where it was
    details.open = false;
  };
  const act = (action: Action) => {
    close();
    setOpen(action);
  };
  const button = (action: Action) => (
    <Button key={action} variant={action === "delete" ? "danger" : "plain"} onClick={() => act(action)}>
      {t(`action.${action}`)}
    </Button>
  );
  const offered = actionsFor(item).filter((action) => action !== "delete" && !(menu && action === "purchase"));
  const others = (
    <>
      {offered.map(button)}
      <Link className="button" to={`${page}/merge`}>
        {t("merge.title")}
      </Link>
      {item.collection.owned_quantity > 0 && (
        <Link className="button" to={`${page}/customize`}>
          {t("customize.title")}
        </Link>
      )}
    </>
  );
  return (
    <>
      <div className="row" role="group" aria-label={t("item.actions")}>
        <Link className={menu ? "button primary" : "button"} to={`${page}/edit`}>
          {t("item.edit")}
        </Link>
        {menu ? (
          <>
            {button("purchase")}
            <details
              className="more"
              ref={more}
              onKeyDown={(event) => event.key === "Escape" && close()}
              onBlur={(event) => {
                const next = event.relatedTarget;
                if (next && !event.currentTarget.contains(next)) event.currentTarget.open = false;
              }}
            >
              <summary className="button">{t("item.more")}</summary>
              <div className="more-list">
                {others}
                <hr />
                {button("delete")}
              </div>
            </details>
          </>
        ) : (
          <>
            {others}
            {button("delete")}
          </>
        )}
      </div>
      {open && <ActionDialog id={item.id} action={open} onClose={() => setOpen(null)} onDeleted={onDeleted} />}
    </>
  );
}
