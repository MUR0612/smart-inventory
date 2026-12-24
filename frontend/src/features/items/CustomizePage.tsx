import { useCallback, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { write } from "../../api/client.ts";
import type { CustomizePreview, Item, NewTargetItem } from "../../api/types.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { detailPath } from "../../app/paths.ts";
import { Button, Field, Input, RadioGroup } from "../../components/controls.tsx";
import { ErrorState, ErrorSummary, LoadingState, Notice } from "../../components/feedback.tsx";
import { ConfirmDialog } from "../../components/overlays.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useUnsavedGuard } from "../../components/UnsavedGuard.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { DuplicateNotice } from "../item-form/DuplicateNotice.tsx";
import { describe, valuesOf } from "../item-form/form.ts";
import { ItemFields, problemList, useChoices } from "../item-form/ItemFields.tsx";
import { useItemForm } from "../item-form/useItemForm.ts";
import { BackButton } from "./BackButton.tsx";
import { ItemPicker } from "./ItemPicker.tsx";
import { ItemWriteNotice, mayBeDone } from "./ItemWriteNotice.tsx";
import { useItem } from "./useItem.ts";
import { useItemWrite } from "./useItemWrite.ts";
import { usePreview } from "./usePreview.ts";

type Target = { target_id: string } | { new_target: NewTargetItem };
type Question = { quantity: number } & Target;

/** Moves units that the owner has modified to a customized item, which exists already or is made here. */
export function CustomizePage() {
  const { t } = useI18n();
  const { id = "" } = useParams();
  const { data, error, reload } = useItem(id);
  return (
    <>
      <PageTitle title={t("customize.title")}>
        <BackButton to={detailPath(id)} label={t("cancel")} />
      </PageTitle>
      {data ? <Customize key={id} source={data} /> : error ? <ErrorState error={error} onRetry={reload} /> : <LoadingState blocks={2} />}
    </>
  );
}

function Customize({ source }: { source: Item }) {
  const { t, number, error: explain } = useI18n();
  const { id } = source;
  const navigate = useNavigate();
  const announce = useToast();
  const itemWrite = useItemWrite(id);
  const choices = useChoices();
  const [quantity, setQuantity] = useState("1");
  const [kind, setKind] = useState<"new" | "existing">("new");
  const [existing, setExisting] = useState<Item | null>(null);
  // The new item starts as a copy of the source without what belongs to that item alone (D25: no cover either).
  const form = useItemForm({ ...valuesOf(source), is_customized: true, notes: "", product_code: "", customization_notes: "" }, null, [0, 1]);
  const [touched, setTouched] = useState(false);
  const [asking, setAsking] = useState(false);
  const preview = usePreview<Question, CustomizePreview>(
    useCallback((body: Question) => write("post", "/api/v1/models/{model_id}/customize/preview", { path: { model_id: id }, body }), [id]),
  );
  const guard = useUnsavedGuard(touched, itemWrite.state.status === "pending");
  const { state } = itemWrite;
  const pending = state.status === "pending";
  const owned = source.collection.owned_quantity;
  const amount = /^\d{1,10}$/.test(quantity.trim()) ? Number(quantity) : 0;
  const enough = amount >= 1 && amount <= owned;
  /** A comparison and a confirmation belong to one preview. */
  const outdate = () => {
    preview.invalidate();
    form.setConfirmed(false);
  };
  const changed = () => {
    setTouched(true);
    outdate();
    itemWrite.dismiss();
  };
  const ask = () => {
    if (!enough) return;
    outdate();
    itemWrite.dismiss();
    if (kind === "existing") {
      if (existing) void preview.run({ quantity: amount, target_id: existing.id });
      return;
    }
    if (!form.check()) return;
    const { values } = form;
    const notes = values.notes.trim() === "" ? {} : { notes: values.notes };
    void preview.run({ quantity: amount, new_target: { ...describe(values), ...notes, is_customized: true } });
  };
  const { result, input } = preview;
  const report = result?.duplicate && result.duplicate.result !== "new" ? result.duplicate : null;
  const ready = result?.confirmation != null && (report === null || (report.result === "potential" && form.confirmed));
  const commit = async () => {
    if (!result?.confirmation || !input) return;
    const { quantity: moved, ...target } = input;
    const confirmed = report?.result === "potential" && form.confirmed ? { confirmed_duplicate_ids: report.match_ids } : {};
    const { confirmation } = result;
    const done = await itemWrite.run(result.source.revision, () =>
      write("post", "/api/v1/models/{model_id}/customize", {
        path: { model_id: id },
        body: {
          quantity: moved,
          confirm: true,
          confirmation,
          expected_revision: result.source.revision,
          ...("new_target" in target
            ? { new_target: { ...target.new_target, ...confirmed } }
            : { target_id: target.target_id, ...(result.target ? { target_expected_revision: result.target.revision } : {}) }),
        },
      }),
    );
    setAsking(false);
    if (!done) {
      outdate(); // whatever the reason was, this confirmation is not sent again
      return;
    }
    announce("success", t("customize.done"));
    guard.allow();
    void navigate(detailPath(done.target.id), { replace: true });
  };
  const readAgain = async () => {
    outdate();
    return itemWrite.readAgain();
  };
  return (
    <div className="stack">
      <p>{t("customize.intro", { name: `${source.car_brand.name} ${source.model_name}`, count: owned })}</p>
      <ItemWriteNotice
        write={{ ...itemWrite, readAgain }}
        onPreviewAgain={ask}
      />
      <section className="section">
        <div className="row at-start">
          <Field label={t("customize.quantity")} required hint={t("customize.upTo", { count: owned })} error={enough ? undefined : t("customize.upTo", { count: owned })}>
            {(control) => (
              <Input
                {...control}
                inputMode="numeric"
                maxLength={10}
                value={quantity}
                disabled={pending}
                onChange={(event) => {
                  setQuantity(event.target.value);
                  changed();
                }}
              />
            )}
          </Field>
          <RadioGroup
            label={t("customize.target")}
            value={kind}
            choices={[
              { value: "new", label: t("customize.new") },
              { value: "existing", label: t("customize.existing") },
            ]}
            onChange={(next) => {
              setKind(next);
              changed();
            }}
          />
        </div>
      </section>
      {kind === "existing" &&
        (existing ? (
          <section className="section">
            <h2>{t("customize.existing")}</h2>
            <div className="row">
              <strong>
                {existing.car_brand.name} {existing.model_name}
              </strong>
              <Button
                disabled={pending}
                onClick={() => {
                  setExisting(null);
                  changed();
                }}
              >
                {t("merge.otherTarget")}
              </Button>
            </div>
          </section>
        ) : (
          <section className="section">
            <h2>{t("customize.pick")}</h2>
            <ItemPicker
              refuse={(item) => (item.id === id ? t("merge.itself") : item.is_customized ? null : t("customize.notCustomized"))}
              onPick={(item) => {
                setExisting(item);
                changed();
              }}
            />
          </section>
        ))}
      {kind === "new" && (
        <>
          <ErrorSummary problems={problemList(form.problems, t)} />
          <ItemFields
            values={form.values}
            onChange={(change) => {
              form.change(change);
              changed();
            }}
            problems={form.problems}
            choices={choices}
            open={form.open}
            onOpen={form.setOpen}
            disabled={pending}
            customized
          />
        </>
      )}
      {preview.error && (
        <Notice tone="error" title={t("preview.failed")} live>
          <p>{explain(preview.error)}</p>
        </Notice>
      )}
      {report && <DuplicateNotice report={report} typed={form.values} choices={choices} confirmed={form.confirmed} onConfirm={form.setConfirmed} />}
      {result && (
        <section className="section" aria-live="polite">
          <h2>{t("customize.effect")}</h2>
          <ul className="plain">
            <li>{t("customize.sourceAfter", { name: result.source.model_name, before: number(result.source.collection.owned_quantity), after: number(result.source_owned_after) })}</li>
            <li>
              {t("customize.targetAfter", {
                name: result.target?.model_name ?? form.values.model_name,
                before: number(result.target?.collection.owned_quantity ?? 0),
                after: number(result.target_owned_after),
              })}
            </li>
            <li>{t(result.target ? "customize.coverKept" : "customize.noCover")}</li>
          </ul>
        </section>
      )}
      <div className="form-bar">
        <Button pending={preview.pending} disabled={pending || result !== null || state.status === "must_read" || !enough || (kind === "existing" && !existing)} onClick={ask}>
          {t("preview.make")}
        </Button>
        {mayBeDone(itemWrite) ? (
          <Button onClick={itemWrite.goOn}>{t("found.again")}</Button>
        ) : (
          <Button variant="primary" disabled={!ready || pending || state.status === "must_read"} onClick={() => setAsking(true)}>
            {t("customize.confirm")}
          </Button>
        )}
      </div>
      {asking && result && (
        <ConfirmDialog title={t("customize.title")} confirmLabel={t("customize.confirm")} pending={pending} onConfirm={() => void commit()} onCancel={() => setAsking(false)}>
          <p>{t("customize.sourceAfter", { name: result.source.model_name, before: number(result.source.collection.owned_quantity), after: number(result.source_owned_after) })}</p>
          <p>
            {t("customize.targetAfter", {
              name: result.target?.model_name ?? form.values.model_name,
              before: number(result.target?.collection.owned_quantity ?? 0),
              after: number(result.target_owned_after),
            })}
          </p>
        </ConfirmDialog>
      )}
      {guard.dialog}
    </div>
  );
}
