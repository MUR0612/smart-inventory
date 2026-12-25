import { useCallback, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { write } from "../../api/client.ts";
import type { Item, MergePreview } from "../../api/types.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { detailPath } from "../../app/paths.ts";
import { Button, Checkbox, Field, Input, RadioGroup, TextArea } from "../../components/controls.tsx";
import { CoverImage } from "../../components/CoverImage.tsx";
import { ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { ConfirmDialog } from "../../components/overlays.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useUnsavedGuard } from "../../components/UnsavedGuard.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { type ItemField, LABELS, MAX_QUANTITY, MAX_TAGS, valuesOf } from "../item-form/form.ts";
import { BackButton } from "./BackButton.tsx";
import { ItemPicker } from "./ItemPicker.tsx";
import { ItemWriteNotice, mayBeDone } from "./ItemWriteNotice.tsx";
import { useItem } from "./useItem.ts";
import { useItemWrite } from "./useItemWrite.ts";
import { usePreview } from "./usePreview.ts";

/** What the user decides about the merged item. The first values are the proposal of the server. */
interface Choice {
  owned: string;
  preorder: string;
  wish: boolean;
  notes: string;
  tags: readonly number[];
  cover: "target" | "source" | null;
}
/**
 * Only what the user has changed. Everything else comes from the newest proposal, so that a preview after a conflict
 * never brings back a value that somebody has replaced meanwhile.
 */
interface Changes extends Partial<Omit<Choice, "tags">> {
  tags?: Readonly<Record<number, boolean>>;
}
interface Question {
  target: string;
  changes: Changes;
}
/** The preview, and exactly the values that its confirmation was given for. */
interface Previewed {
  preview: MergePreview;
  choice: Choice;
}

/** The proposal with the changes of the user on top. */
function applied(preview: MergePreview, { tags = {}, cover, ...changes }: Changes): Choice {
  const proposal = choiceOf(preview);
  return {
    ...proposal,
    ...changes,
    tags: [...proposal.tags.filter((tag) => tags[tag] !== false), ...Object.keys(tags).map(Number).filter((tag) => tags[tag] && !proposal.tags.includes(tag))],
    // There is a choice only while both have a photo.
    cover: preview.cover_conflict && cover ? cover : proposal.cover,
  };
}

const TRIES = 3;

/** Asks for the proposal first, then for the confirmation of the values with the changes. Nothing is written. */
async function previewMerge(id: string, { target, changes }: Question): Promise<Previewed> {
  const ask = (chosen: object) => write("post", "/api/v1/models/{model_id}/merge/preview", { path: { model_id: id }, body: { target_id: target, ...chosen } });
  let proposal = await ask({});
  if (Object.keys(changes).length === 0) return { preview: proposal, choice: choiceOf(proposal) };
  for (let tries = 1; ; tries += 1) {
    const choice = applied(proposal, changes);
    const preview = await ask(valuesFor(choice));
    // Both answers must show the same two items in every field. The revisions alone do not tell a restored database apart.
    if (JSON.stringify([preview.source, preview.target]) === JSON.stringify([proposal.source, proposal.target])) return { preview, choice };
    if (tries === TRIES) return { preview: { ...preview, confirmation: null }, choice };
    proposal = await ask({});
  }
}

const usable = (text: string) => /^\d{1,10}$/.test(text.trim()) && Number(text) <= MAX_QUANTITY;

function valuesFor(choice: Choice) {
  return {
    collection: { owned_quantity: Number(choice.owned), preorder_quantity: Number(choice.preorder), is_wishlist: choice.wish, notes: choice.notes.trim() === "" ? null : choice.notes },
    tag_ids: [...choice.tags],
    ...(choice.cover ? { cover_from: choice.cover } : {}),
  };
}

function choiceOf({ proposed }: MergePreview): Choice {
  return {
    owned: String(proposed.owned_quantity),
    preorder: String(proposed.preorder_quantity),
    wish: proposed.is_wishlist,
    notes: proposed.notes ?? "",
    tags: proposed.tag_ids,
    cover: proposed.cover_from,
  };
}

function Side({ item, role }: { item: Item; role: string }) {
  const { number, t } = useI18n();
  return (
    <section className="stack tight merge-side" aria-label={role}>
      <h2>{role}</h2>
      <CoverImage item={item} />
      <strong>
        {item.car_brand.name} {item.model_name}
      </strong>
      <p className="muted">{t("picker.figures", { owned: number(item.collection.owned_quantity), preorder: number(item.collection.preorder_quantity) })}</p>
    </section>
  );
}

function fieldText(item: Item, field: string): string {
  if (field === "car_brand_id") return item.car_brand.name;
  if (field === "model_manufacturer_id") return item.model_manufacturer.name;
  if (field === "market_country_id") return item.market_country?.name ?? "—";
  const value = valuesOf(item)[field as ItemField];
  return typeof value === "string" && value !== "" ? value : typeof value === "boolean" ? (value ? "✓" : "✕") : "—";
}

/** Moves everything of one item to another one and deletes the first. Every rule is applied by the server's preview. */
export function MergePage() {
  const { t } = useI18n();
  const { id = "" } = useParams();
  const { data: source, error, reload } = useItem(id);
  return (
    <>
      <PageTitle title={t("merge.title")}>
        <BackButton to={detailPath(id)} label={t("cancel")} />
      </PageTitle>
      {!source && !error && <LoadingState blocks={2} />}
      <Merge key={id} id={id} source={source} />
      {error && error.code !== "MODEL_NOT_FOUND" && <ErrorState error={error} onRetry={reload} />}
      {error?.code === "MODEL_NOT_FOUND" && <Notice tone="warning">{t("found.gone")}</Notice>}
    </>
  );
}

function Merge({ id, source }: { id: string; source: Item | undefined }) {
  const { t, error: explain } = useI18n();
  const navigate = useNavigate();
  const announce = useToast();
  const itemWrite = useItemWrite(id);
  const [target, setTarget] = useState<string | null>(null);
  const [changes, setChanges] = useState<Changes>({});
  /** The two items as the last preview showed them; they stay on the page while a new preview is needed. */
  const [last, setLast] = useState<MergePreview | null>(null);
  const [asking, setAsking] = useState(false);
  const preview = usePreview(useCallback((question: Question) => previewMerge(id, question), [id]));
  const pending = itemWrite.state.status === "pending";
  const guard = useUnsavedGuard(target !== null && itemWrite.found?.item !== "gone", pending);
  // While a confirmation is held, the page shows exactly the items and values that it was given for.
  const seen = preview.result?.preview ?? last;
  const choice = preview.result?.choice ?? (last && applied(last, changes));
  const ask = async (to: string, changed: Changes) => {
    itemWrite.dismiss();
    const result = await preview.run({ target: to, changes: changed });
    if (result) setLast(result.preview);
  };
  const set = (change: Changes) => {
    setChanges((now) => ({ ...now, ...change }));
    preview.invalidate();
    itemWrite.dismiss();
  };
  const { state } = itemWrite;
  const commit = async () => {
    const { result } = preview;
    if (!result?.preview.confirmation) return;
    const { confirmation, source: from, target: to } = result.preview;
    const merged = await itemWrite.run(from.revision, () =>
      write("post", "/api/v1/models/{model_id}/merge", {
        path: { model_id: id },
        body: { ...valuesFor(result.choice), confirm: true, confirmation, expected_revision: from.revision, target_id: to.id, target_expected_revision: to.revision },
      }),
    );
    setAsking(false);
    if (!merged) {
      preview.invalidate(); // whatever the reason was, this confirmation is not sent again
      return;
    }
    announce("success", t("merge.done"));
    guard.allow();
    void navigate(detailPath(merged.id), { replace: true });
  };
  const readAgain = async () => {
    preview.invalidate();
    return itemWrite.readAgain();
  };
  const notice = <ItemWriteNotice write={{ ...itemWrite, readAgain }} onPreviewAgain={() => void (target && ask(target, changes))} />;

  if (itemWrite.found?.item === "gone" && target)
    return (
      <Notice tone="warning" title={t("found.title")} live>
        <p>{t("merge.foundGone")}</p>
        <Button onClick={() => (guard.allow(), void navigate(detailPath(target), { replace: true }))}>{t("merge.openTarget")}</Button>
      </Notice>
    );
  if (!source) return notice;
  if (!target)
    return (
      <section className="section">
        <h2>{t("merge.pick")}</h2>
        <p>{t("merge.intro", { name: `${source.car_brand.name} ${source.model_name}` })}</p>
        <ItemPicker
          refuse={(item) => (item.id === id ? t("merge.itself") : null)}
          onPick={(item) => {
            setTarget(item.id);
            void ask(item.id, {});
          }}
        />
      </section>
    );
  const valid = choice !== null && usable(choice.owned) && usable(choice.preorder) && choice.tags.length <= MAX_TAGS;
  const ready = preview.result?.preview.confirmation != null;
  const lostCover = seen?.cover_conflict && choice ? (choice.cover === "source" ? seen.target : seen.source) : null;
  const tags = seen ? [...new Map([...seen.target.tags, ...seen.source.tags].map((tag) => [tag.id, tag])).values()] : [];
  return (
    <div className="stack">
      {notice}
      {preview.pending && !seen && <LoadingState blocks={2} />}
      {preview.error && (
        <Notice tone="error" title={t("preview.failed")} live>
          <p>{explain(preview.error)}</p>
        </Notice>
      )}
      {seen && choice && (
        <>
          <div className="merge-sides">
            <Side item={seen.source} role={t("merge.source")} />
            <Side item={seen.target} role={t("merge.target")} />
          </div>
          {seen.differing_fields.length > 0 && (
            <section className="section">
              <h2>{t("merge.differences")}</h2>
              <p>{t("merge.differencesText")}</p>
              <div className="table-scroll" role="region" aria-label={t("merge.differences")} tabIndex={0}>
                <table className="table compare">
                  <thead>
                    <tr>
                      <th scope="col">{t("duplicate.field")}</th>
                      <th scope="col">{t("merge.source")}</th>
                      <th scope="col">{t("merge.target")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {/* The end of a period is part of the one vehicle year that the table shows. */}
                    {[...new Set(seen.differing_fields.map((field) => (field === "vehicle_year_end" ? "vehicle_year" : field)))].map((field) => (
                      <tr key={field}>
                        <th scope="row">{Object.hasOwn(LABELS, field) ? t(LABELS[field as ItemField]) : field}</th>
                        <td>{fieldText(seen.source, field)}</td>
                        <td>{fieldText(seen.target, field)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          <section className="section">
            <h2>{t("merge.result")}</h2>
            {seen.quantity_overflow && <Notice tone="warning">{t("merge.overflow")}</Notice>}
            {seen.tag_limit_exceeded && <Notice tone="warning">{t("form.tagRule")}</Notice>}
            <div className="fields">
              {(["owned", "preorder"] as const).map((field) => (
                <Field key={field} label={t(`field.${field}`)} required error={usable(choice[field]) ? undefined : t("form.quantityRule")}>
                  {(control) => (
                    <Input {...control} inputMode="numeric" maxLength={20} value={choice[field]} disabled={pending} onChange={(event) => set({ [field]: event.target.value })} />
                  )}
                </Field>
              ))}
              <div className="field">
                <Checkbox label={t("field.wishlist")} checked={choice.wish} disabled={pending} onChange={(wish) => set({ wish })} />
              </div>
              <div className="whole stack tight">
                {(seen.notes_conflict || (changes.notes !== undefined && (seen.source.collection.notes ?? seen.target.collection.notes))) && (
                  <Notice tone="warning" title={t("merge.notesConflict")}>
                    <p>
                      {t("merge.source")}：{seen.source.collection.notes ?? "—"}
                    </p>
                    <p>
                      {t("merge.target")}：{seen.target.collection.notes ?? "—"}
                    </p>
                  </Notice>
                )}
                <Field label={t("field.notes")}>
                  {(control) => <TextArea {...control} maxLength={10_000} value={choice.notes} disabled={pending} onChange={(event) => set({ notes: event.target.value })} />}
                </Field>
              </div>
              {tags.length > 0 && (
                <fieldset className="whole tag-choice">
                  <legend>{t("field.tags")}</legend>
                  {tags.map((tag) => (
                    <Checkbox
                      key={tag.id}
                      label={tag.name}
                      checked={choice.tags.includes(tag.id)}
                      disabled={pending}
                      onChange={(on) => set({ tags: { ...changes.tags, [tag.id]: on } })}
                    />
                  ))}
                </fieldset>
              )}
            </div>
            {seen.cover_conflict && choice.cover && (
              <RadioGroup
                label={t("merge.cover")}
                value={choice.cover}
                choices={[
                  { value: "target", label: t("merge.coverTarget") },
                  { value: "source", label: t("merge.coverSource") },
                ]}
                onChange={(cover) => set({ cover })}
              />
            )}
            {lostCover && <Notice tone="warning">{t("merge.coverLost", { side: t(lostCover === seen.source ? "merge.source" : "merge.target") })}</Notice>}
          </section>
        </>
      )}
      {!ready && !preview.pending && seen && <Notice tone="info">{t(preview.result ? "preview.notPossible" : "preview.outdated")}</Notice>}
      <div className="form-bar">
        <Button
          disabled={pending}
          onClick={() => {
            setTarget(null);
            setChanges({});
            setLast(null);
            preview.invalidate();
            itemWrite.goOn();
          }}
        >
          {t("merge.otherTarget")}
        </Button>
        <Button pending={preview.pending} disabled={pending || state.status === "must_read" || ready || (choice !== null && !valid)} onClick={() => void ask(target, changes)}>
          {t("preview.make")}
        </Button>
        {mayBeDone(itemWrite) ? (
          <Button onClick={itemWrite.goOn}>{t("found.again")}</Button>
        ) : (
          <Button variant="danger" disabled={!ready || pending || state.status === "must_read"} onClick={() => setAsking(true)}>
            {t("merge.confirm")}
          </Button>
        )}
      </div>
      {asking && preview.result && (
        <ConfirmDialog title={t("merge.title")} confirmLabel={t("merge.confirm")} danger acknowledge pending={pending} onConfirm={() => void commit()} onCancel={() => setAsking(false)}>
          <p>{t("merge.warning", { source: preview.result.preview.source.model_name, target: preview.result.preview.target.model_name })}</p>
          {choice && <p>{t("picker.figures", { owned: choice.owned, preorder: choice.preorder })}</p>}
          {lostCover && <p>{t("merge.coverLost", { side: t(choice?.cover === "source" ? "merge.target" : "merge.source") })}</p>}
        </ConfirmDialog>
      )}
      {guard.dialog}
    </div>
  );
}
