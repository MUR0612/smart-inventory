import { useId, useState } from "react";
import { write } from "../../api/client.ts";
import { useMounted } from "../../app/mounted.ts";
import type { Item } from "../../api/types.ts";
import { Button, Checkbox, Field, Input } from "../../components/controls.tsx";
import { ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { MAX_QUANTITY } from "../item-form/form.ts";
import { ItemWriteNotice, mayBeDone } from "./ItemWriteNotice.tsx";
import { useItem } from "./useItem.ts";
import { useItemWrite } from "./useItemWrite.ts";

/** The operations on one item (API_SPEC). Merge and customization have pages of their own. */
export type Action = "preorder" | "purchase" | "receive" | "cancel" | "correct" | "wish" | "unwish" | "delete";
type State = Item["collection"];

/** The operations that make sense for an item as it is now. The server checks each of them again. */
export function actionsFor({ collection }: Item): Action[] {
  const some = collection.preorder_quantity > 0;
  return ["purchase", "preorder", ...(some ? (["receive", "cancel"] as const) : []), "correct", collection.is_wishlist ? "unwish" : "wish", "delete"];
}

function wholeNumber(text: string): number | null {
  return /^\d{1,10}$/.test(text.trim()) && Number(text) <= MAX_QUANTITY ? Number(text) : null;
}

interface Entered {
  quantity: string;
  owned: string;
  preorder: string;
  keepWish: boolean;
  understood: boolean;
}

/** The figures after the operation, for the comparison on the screen. null: the input is not usable yet. */
export function outcomeOf(action: Action, now: State, input: Pick<Entered, "quantity" | "owned" | "preorder" | "keepWish">): Omit<State, "notes"> | null {
  const { owned_quantity: owned, preorder_quantity: preorder, is_wishlist: wish } = now;
  const amount = wholeNumber(input.quantity);
  const result = (o: number, p: number, w: boolean) =>
    o <= MAX_QUANTITY && p <= MAX_QUANTITY && o >= 0 && p >= 0 ? { owned_quantity: o, preorder_quantity: p, is_wishlist: w } : null;
  switch (action) {
    case "purchase":
      return amount ? result(owned + amount, preorder, wish && input.keepWish) : null;
    case "preorder":
      return amount ? result(owned, preorder + amount, wish && input.keepWish) : null;
    case "receive":
      return amount ? result(owned + amount, preorder - amount, wish) : null;
    case "cancel":
      return amount ? result(owned, preorder - amount, wish) : null;
    case "correct": {
      const [o, p] = [wholeNumber(input.owned), wholeNumber(input.preorder)];
      return o === null || p === null ? null : result(o, p, wish);
    }
    case "wish":
      return result(owned, preorder, true);
    case "unwish":
      return result(owned, preorder, false);
    case "delete":
      return null;
  }
}

function send(action: Action, item: Item, input: Entered) {
  const path = { model_id: item.id };
  const expected_revision = item.revision;
  const quantity = Number(input.quantity);
  const conversion = { path, body: { expected_revision, quantity, keep_wishlist: input.keepWish } };
  const movement = { path, body: { expected_revision, quantity } };
  switch (action) {
    case "purchase":
      return write("post", "/api/v1/models/{model_id}/purchase", conversion);
    case "preorder":
      return write("post", "/api/v1/models/{model_id}/preorder", conversion);
    case "receive":
      return write("post", "/api/v1/models/{model_id}/receive", movement);
    case "cancel":
      return write("post", "/api/v1/models/{model_id}/cancel-preorder", movement);
    case "correct": {
      const [owned, preorder] = [Number(input.owned), Number(input.preorder)];
      const body = {
        expected_revision,
        ...(owned === item.collection.owned_quantity ? {} : { owned_quantity: owned }),
        ...(preorder === item.collection.preorder_quantity ? {} : { preorder_quantity: preorder }),
      };
      return write("patch", "/api/v1/models/{model_id}/quantities", { path, body });
    }
    case "wish":
    case "unwish":
      return write("patch", "/api/v1/models/{model_id}/wishlist", { path, body: { expected_revision, is_wishlist: action === "wish" } });
    case "delete":
      return write("delete", "/api/v1/models/{model_id}", { path, query: { expected_revision, confirm: "true" } });
  }
}

function Comparison({ now, then }: { now: State; then: Omit<State, "notes"> | null }) {
  const { t, number } = useI18n();
  const rows = [
    ["field.owned", number(now.owned_quantity), then && number(then.owned_quantity)],
    ["field.preorder", number(now.preorder_quantity), then && number(then.preorder_quantity)],
    ["field.wishlist", t(now.is_wishlist ? "yes" : "no"), then && t(then.is_wishlist ? "yes" : "no")],
  ] as const;
  return (
    <table className="table compare">
      <thead>
        <tr>
          <td />
          <th scope="col">{t("action.now")}</th>
          <th scope="col">{t("action.then")}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, before, after]) => (
          <tr key={label}>
            <th scope="row">{t(label)}</th>
            <td>{before}</td>
            <td>{after === null ? "—" : after === before ? after : <strong>{after}</strong>}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface ActionDialogProps {
  id: string;
  action: Action;
  onClose: () => void;
  onDeleted?: () => void;
}

function ActionForm({ item, action, onClose, onDeleted, itemWrite }: ActionDialogProps & { item: Item; itemWrite: ReturnType<typeof useItemWrite> }) {
  const { t } = useI18n();
  const announce = useToast();
  const form = useId();
  const mounted = useMounted();
  const { collection } = item;
  const [typed, setTyped] = useState<Omit<Entered, "owned" | "preorder"> & Partial<Pick<Entered, "owned" | "preorder">>>({
    quantity: action === "receive" || action === "cancel" ? "" : "1",
    keepWish: false,
    understood: false,
  });
  // A figure that was not touched is always the stored one, also after a newer item has been read.
  const input: Entered = { owned: String(collection.owned_quantity), preorder: String(collection.preorder_quantity), ...typed };
  const set = (change: Partial<Entered>) => setTyped((now) => ({ ...now, ...change }));
  const pending = itemWrite.state.status === "pending";
  const blocked = itemWrite.state.status === "must_read";
  const then = outcomeOf(action, collection, input);
  const takes = action === "receive" || action === "cancel";
  const amount = takes || action === "purchase" || action === "preorder";
  const nothing =
    action === "correct"
      ? then !== null && then.owned_quantity === collection.owned_quantity && then.preorder_quantity === collection.preorder_quantity
      : action === "wish"
        ? collection.is_wishlist
        : action === "unwish"
          ? !collection.is_wishlist
          : false;
  const wrong = action !== "delete" && then === null && (amount ? input.quantity !== "" : true);
  const usable = action === "delete" ? input.understood : then !== null && !nothing;
  const submit = async () => {
    const done = await itemWrite.run(item.revision, async () => {
      await send(action, item, input);
      return true;
    });
    if (!done) return;
    announce("success", t(`action.${action}.done`));
    if (!mounted()) return;
    if (action === "delete") onDeleted?.();
    onClose();
  };
  const quantityRule = takes ? t("action.upTo", { count: collection.preorder_quantity }) : t("form.amountRule");
  return (
    <form
      id={form}
      className="stack"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (usable && !pending && !blocked && !mayBeDone(itemWrite)) void submit();
      }}
    >
      <p>{t(`action.${action}.text`)}</p>
      {takes && collection.preorder_quantity === 0 && <Notice tone="info">{t("action.nothingLeft")}</Notice>}
      {amount && (
        <div className="row at-start">
          <Field label={t("action.quantity")} required hint={quantityRule} error={wrong ? quantityRule : undefined}>
            {(control) => (
              <Input {...control} inputMode="numeric" autoComplete="off" maxLength={10} value={input.quantity} disabled={pending} onChange={(event) => set({ quantity: event.target.value })} />
            )}
          </Field>
          {takes && (
            <Button disabled={pending || collection.preorder_quantity === 0} onClick={() => set({ quantity: String(collection.preorder_quantity) })}>
              {t("action.allOf", { count: collection.preorder_quantity })}
            </Button>
          )}
        </div>
      )}
      {action === "correct" && (
        <div className="fields">
          {(["owned", "preorder"] as const).map((field) => (
            <Field key={field} label={t(`field.${field}`)} required error={wholeNumber(input[field]) === null ? t("form.quantityRule") : undefined}>
              {(control) => (
                <Input {...control} inputMode="numeric" autoComplete="off" maxLength={10} value={input[field]} disabled={pending} onChange={(event) => set({ [field]: event.target.value })} />
              )}
            </Field>
          ))}
        </div>
      )}
      {(action === "purchase" || action === "preorder") && collection.is_wishlist && (
        <Checkbox label={t("action.keepWish")} checked={input.keepWish} disabled={pending} onChange={(keepWish) => set({ keepWish })} />
      )}
      {action === "delete" ? (
        <>
          <ul className="plain">
            <li>{t("action.delete.quantities", { owned: collection.owned_quantity, preorder: collection.preorder_quantity })}</li>
            <li>{t("action.delete.details")}</li>
            {item.cover && <li>{t("action.delete.cover")}</li>}
          </ul>
          <Checkbox label={t("confirm.understood")} checked={input.understood} disabled={pending} onChange={(understood) => set({ understood })} />
        </>
      ) : (
        <Comparison now={collection} then={then} />
      )}
      <ItemWriteNotice write={itemWrite} />
      <div className="dialog-actions">
        <Button onClick={onClose} disabled={pending}>
          {t(mayBeDone(itemWrite) ? "close" : "cancel")}
        </Button>
        {mayBeDone(itemWrite) ? (
          <Button onClick={itemWrite.goOn}>{t("found.again")}</Button>
        ) : (
          <Button type="submit" variant={action === "delete" || action === "cancel" || action === "unwish" ? "danger" : "primary"} pending={pending} disabled={!usable || blocked}>
            {t(`action.${action}.confirm`)}
          </Button>
        )}
      </div>
    </form>
  );
}

/** One operation: the figures now and afterwards, the confirmation, and what became of it. */
export function ActionDialog(props: ActionDialogProps) {
  const { id, action, onClose } = props;
  const { t } = useI18n();
  const { data, error, reload } = useItem(id);
  const itemWrite = useItemWrite(id);
  const gone = error?.code === "MODEL_NOT_FOUND";
  const close = () => {
    if (gone && action === "delete") props.onDeleted?.();
    onClose();
  };
  return (
    <Dialog title={t(`action.${action}`)} onClose={close} locked={itemWrite.state.status === "pending"}>
      {data && (
        <p>
          <strong>
            {data.car_brand.name} {data.model_name}
          </strong>
        </p>
      )}
      {!data && !error && <LoadingState />}
      {gone ? <Notice tone="info">{t("found.gone")}</Notice> : error && <ErrorState error={error} onRetry={reload} />}
      {data && <ActionForm {...props} item={data} itemWrite={itemWrite} />}
      {!data && <ItemWriteNotice write={itemWrite} />}
    </Dialog>
  );
}
