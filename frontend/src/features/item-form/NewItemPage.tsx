import { useCallback, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { write } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useWrite } from "../../api/useWrite.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { detailPath } from "../../app/paths.ts";
import { Button } from "../../components/controls.tsx";
import { ErrorSummary, Notice } from "../../components/feedback.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { useUnsavedGuard } from "../../components/UnsavedGuard.tsx";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { BackButton } from "../items/BackButton.tsx";
import { PhotoPicker, sendCover } from "../items/CoverEditor.tsx";
import { DuplicateNotice, reportOf } from "./DuplicateNotice.tsx";
import { changedFields, createBody, EMPTY, identityOf, type ItemValues, type NewFor, startFor } from "./form.ts";
import { ItemFields, problemList, useChoices } from "./ItemFields.tsx";
import { PhotoRetry } from "./PhotoRetry.tsx";
import { useItemForm } from "./useItemForm.ts";

/** What was sent last. It outlives the page: with an unknown outcome this is what has to be looked for. */
let lastSent: ItemValues | null = null;
type Lookup = { exists: true; id: string } | { exists: false };
const TITLES = { collection: "form.new", preorder: "form.newPreorder", wishlist: "form.newWish" } as const;
const LISTS = { collection: "/collection", preorder: "/preorders", wishlist: "/wishlist" } as const;

/** Compares with everything that is stored and writes nothing. */
async function lookForLast(): Promise<Lookup> {
  if (!lastSent) return { exists: false };
  const report = await write("post", "/api/v1/models/duplicate-check", { body: identityOf(lastSent) });
  const [id] = report.match_ids;
  return report.result === "exact" && id ? { exists: true, id } : { exists: false };
}

export function NewItemPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const announce = useToast();
  const [search] = useSearchParams();
  const wanted = search.get("for");
  const target: NewFor = wanted === "preorder" || wanted === "wishlist" ? wanted : "collection";
  const form = useItemForm(EMPTY, startFor(target));
  const choices = useChoices();
  const [photo, setPhoto] = useState<File | null>(null);
  const [lookup, setLookup] = useState<Lookup | null>(null);
  /** Saved, but its photo is not. The item is never created again from here. */
  const [unfinished, setUnfinished] = useState<{ item: Item; file: File; another: boolean } | null>(null);
  const [sendingPhoto, setSendingPhoto] = useState(false);
  /** What the form started from: empty, or what was kept for the next item. */
  const [from, setFrom] = useState(EMPTY);
  /** A new round makes the fields anew, so that nothing of the last item stays in them. */
  const [round, setRound] = useState(0);
  const creation = useWrite("item new", useCallback(async () => setLookup(await lookForLast()), []));
  const { state } = creation;
  const report = reportOf(state.error);
  const pending = state.status === "pending" || sendingPhoto;
  const dirty = unfinished === null && (changedFields(from, form.values).length > 0 || photo !== null);
  const guard = useUnsavedGuard(dirty, pending);

  /** The country of a car brand as the form holds it, which is the market that the form proposes. */
  const marketOf = (brand: string) => String(choices.brands.data?.items.find(({ id }) => String(id) === brand)?.origin_country_id ?? "");
  /** For the next item of a series, car brand, maker and scale stay. */
  const startAgain = (keep?: ItemValues) => {
    const next = keep
      ? { ...EMPTY, car_brand_id: keep.car_brand_id, model_manufacturer_id: keep.model_manufacturer_id, scale_denominator: keep.scale_denominator, market_country_id: marketOf(keep.car_brand_id) }
      : EMPTY;
    setFrom(next);
    setRound((now) => now + 1);
    form.reset(next, startFor(target));
    setPhoto(null);
    setLookup(null);
    setUnfinished(null);
    window.scrollTo(0, 0);
    setTimeout(() => document.getElementById(keep ? "item-model_name" : "item-car_brand_id")?.focus(), 0);
  };
  const finish = (item: Item, another: boolean) => {
    announce("success", t("form.saved", { name: `${item.car_brand.name} ${item.model_name}` }));
    if (another) startAgain(form.values);
    else {
      guard.allow();
      void navigate(detailPath(item.id), { replace: true });
    }
  };
  const save = async (another: boolean) => {
    if (pending || state.status === "must_read" || !form.start || !form.check()) return;
    setLookup(null);
    const { values, start } = form;
    const confirmed = form.confirmed && report ? report.match_ids : [];
    const made = await creation.run(async () => {
      lastSent = values;
      try {
        return await write("post", "/api/v1/models", { body: createBody(values, start, confirmed) });
      } catch (error) {
        form.refuse(error as never);
        throw error;
      }
    });
    if (!made) return;
    if (!photo) {
      finish(made, another);
      return;
    }
    setSendingPhoto(true);
    try {
      finish(await sendCover(made, photo), another);
    } catch {
      setUnfinished({ item: made, file: photo, another });
    } finally {
      setSendingPhoto(false);
    }
  };

  if (unfinished) return <PhotoAfterwards {...unfinished} onAgain={() => startAgain(form.values)} />;
  return (
    <div className="form-page stack">
      <PageTitle title={t(TITLES[target])} />
      <ErrorSummary problems={problemList(form.problems, t)} />
      {report ? (
        <DuplicateNotice report={report} typed={form.values} choices={choices} confirmed={form.confirmed} onConfirm={form.setConfirmed} />
      ) : (
        (state.status === "failed" || state.status === "must_read") && <WriteNotice state={state} onReadAgain={() => void creation.readAgain()} />
      )}
      {lookup && state.status === "idle" && (
        <Notice tone={lookup.exists ? "warning" : "info"} title={t("found.title")} live>
          <p>{t(lookup.exists ? "form.foundStored" : "form.foundNothing")}</p>
          {lookup.exists && (
            <div className="row">
              <Link className="button" to={detailPath(lookup.id)} onClick={guard.allow}>
                {t("duplicate.openExisting")}
              </Link>
              <Button onClick={() => startAgain()}>{t("form.startAgain")}</Button>
            </div>
          )}
        </Notice>
      )}
      <form
        className="stack"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void save(false);
        }}
      >
        <ItemFields
          key={round}
          values={form.values}
          onChange={(change) => {
            form.change(change);
            creation.dismiss();
          }}
          {...(form.start ? { start: form.start, onStart: form.changeStart } : {})}
          problems={form.problems}
          choices={choices}
          open={form.open}
          onOpen={form.setOpen}
          disabled={pending}
        />
        <section className="section">
          <h2>{t("form.photo")}</h2>
          <PhotoPicker file={photo} onPick={setPhoto} disabled={pending} label={t("photo.add")} />
        </section>
        <div className="form-bar">
          <BackButton to={LISTS[target]} label={t("cancel")} />
          <Button pending={pending} disabled={state.status === "must_read" || (report !== null && !form.confirmed)} onClick={() => void save(true)}>
            {t("form.saveAnother")}
          </Button>
          <Button type="submit" variant="primary" pending={pending} disabled={state.status === "must_read" || (report !== null && !form.confirmed)}>
            {t("form.save")}
          </Button>
        </div>
      </form>
      {guard.dialog}
    </div>
  );
}

/** AC-01-24: the item exists. Only the photo can be tried again. */
function PhotoAfterwards({ item, file, another, onAgain }: { item: Item; file: File; another: boolean; onAgain: () => void }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const go = () => (another ? onAgain() : void navigate(detailPath(item.id), { replace: true }));
  return (
    <div className="form-page stack">
      <PageTitle title={`${item.car_brand.name} ${item.model_name}`} />
      <Notice tone="warning" title={t("form.photoFailedTitle")} live>
        <p>{t("form.photoFailedText")}</p>
      </Notice>
      <PhotoRetry item={item} file={file} onSaved={go} />
      <div className="form-bar">
        <Button onClick={go}>{t(another ? "form.continueAnother" : "item.fullDetail")}</Button>
      </div>
    </div>
  );
}
