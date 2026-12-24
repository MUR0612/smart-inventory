import { useState } from "react";
import { useParams } from "react-router";
import { write } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useGoBack } from "../../app/back.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { detailPath } from "../../app/paths.ts";
import { Button } from "../../components/controls.tsx";
import { ErrorState, ErrorSummary, LoadingState, Notice } from "../../components/feedback.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useUnsavedGuard } from "../../components/UnsavedGuard.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { BackButton } from "../items/BackButton.tsx";
import { ItemWriteNotice, mayBeDone } from "../items/ItemWriteNotice.tsx";
import { useItem } from "../items/useItem.ts";
import { useItemWrite } from "../items/useItemWrite.ts";
import { DuplicateNotice, reportOf } from "./DuplicateNotice.tsx";
import { changedFields, type ItemField, LABELS, patchBody, rebase, valuesOf } from "./form.ts";
import { ItemFields, problemList, useChoices } from "./ItemFields.tsx";
import { useItemForm } from "./useItemForm.ts";

/** The item as it was read is what changes are measured against, until a newer one has been read on purpose. */
export function EditItemPage() {
  const { t } = useI18n();
  const { id = "" } = useParams();
  const { data, error, reload } = useItem(id, { once: true });
  if (data) return <EditForm key={id} first={data} />;
  return (
    <>
      <PageTitle title={t("form.edit")}>
        <BackButton to={detailPath(id)} label={t("cancel")} />
      </PageTitle>
      {error ? <ErrorState error={error} onRetry={reload} /> : <LoadingState blocks={2} />}
    </>
  );
}

function EditForm({ first }: { first: Item }) {
  const { t } = useI18n();
  const announce = useToast();
  const [base, setBase] = useState(first);
  const before = valuesOf(base);
  const form = useItemForm(before, null);
  const choices = useChoices();
  /** Fields that somebody else has changed since this page was opened. */
  const [others, setOthers] = useState<ItemField[]>([]);
  // Takes over the newer item and keeps what was typed, also what is typed while it is read. Saving stays with the user.
  const itemWrite = useItemWrite(first.id, (now) => {
    const newer = valuesOf(now);
    setOthers((known) => [...new Set([...known, ...changedFields(before, newer)])]);
    form.replace((typed) => rebase(typed, before, newer));
    setBase(now);
  });
  const { state } = itemWrite;
  const report = reportOf(state.error);
  const pending = state.status === "pending";
  const changed = changedFields(before, form.values);
  const both = changed.filter((field) => others.includes(field));
  const guard = useUnsavedGuard(changed.length > 0, pending);
  const back = detailPath(first.id);
  const leave = useGoBack(back);

  const save = async () => {
    if (pending || changed.length === 0 || !form.check()) return;
    const confirmed = form.confirmed && report ? report.match_ids : [];
    const { values } = form;
    const saved = await itemWrite.run(base.revision, async () => {
      try {
        return await write("patch", "/api/v1/models/{model_id}", { path: { model_id: base.id }, body: patchBody(before, values, base.revision, confirmed) });
      } catch (error) {
        form.refuse(error as never);
        throw error;
      }
    });
    if (!saved) return;
    announce("success", t("form.saved", { name: `${saved.car_brand.name} ${saved.model_name}` }));
    guard.allow();
    leave();
  };
  const gone = itemWrite.found?.item === "gone";
  return (
    <div className="form-page stack">
      <PageTitle title={t("form.editTitle", { name: `${base.car_brand.name} ${base.model_name}` })} />
      <ErrorSummary problems={problemList(form.problems, t)} />
      {report ? (
        <DuplicateNotice report={report} typed={form.values} choices={choices} confirmed={form.confirmed} onConfirm={form.setConfirmed} />
      ) : (
        <ItemWriteNotice write={itemWrite} />
      )}
      {itemWrite.found && !gone && changed.length === 0 && <Notice tone="success">{t("form.nothingLeft")}</Notice>}
      {both.length > 0 && (
        <Notice tone="warning" title={t("form.bothTitle")}>
          <p>{t("form.bothText")}</p>
          <ul>
            {both.map((field) => (
              <li key={field}>
                {t(LABELS[field])}：{t("form.bothStored")} {field === "tag_ids" ? base.tags.map(({ name }) => name).join("、") || "—" : storedText(base, field)}
              </li>
            ))}
          </ul>
        </Notice>
      )}
      <form
        className="stack"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}
      >
        <ItemFields
          values={form.values}
          onChange={(change) => {
            form.change(change);
            itemWrite.dismiss();
          }}
          problems={form.problems} choices={choices}
          open={form.open}
          onOpen={form.setOpen}
          disabled={pending}
        />
        <p className="muted">{t("form.editNote")}</p>
        <div className="form-bar">
          <BackButton to={back} label={t("cancel")} />
          {mayBeDone(itemWrite) && changed.length > 0 ? (
            <Button onClick={itemWrite.goOn}>{t("found.again")}</Button>
          ) : (
            <Button type="submit" variant="primary" pending={pending} disabled={gone || changed.length === 0 || state.status === "must_read" || (report !== null && !form.confirmed)}>
              {t("form.save")}
            </Button>
          )}
        </div>
      </form>
      {guard.dialog}
    </div>
  );
}

function storedText(item: Item, field: Exclude<ItemField, "tag_ids">): string {
  if (field === "car_brand_id") return item.car_brand.name;
  if (field === "model_manufacturer_id") return item.model_manufacturer.name;
  if (field === "market_country_id") return item.market_country?.name ?? "—";
  const value = valuesOf(item)[field];
  return typeof value === "boolean" ? (value ? "✓" : "✕") : value || "—";
}
