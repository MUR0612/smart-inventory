import { useState } from "react";
import {
  type Candidate, confirmPhoto, type Online, type Photo, photoFor, photoUrl, previewPhoto, searchVehicles, unconfirmPhoto, useConfirmedPhotos,
} from "../../api/reference.ts";
import { Button } from "../../components/controls.tsx";
import { Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { type Filled, fillEmpty, otherGeneration, fillText } from "./fill.ts";

interface Props {
  brand: string;
  values: Filled & { model_name: string };
  onFill: (change: Partial<Filled>) => void;
  disabled: boolean;
}

interface Found {
  of: string;
  candidates: Candidate[];
  online: Online;
}

export function SourceLink({ url, children }: { url: string | null; children: string }) {
  return url?.startsWith("https://") ? (
    <a href={url} target="_blank" rel="noreferrer">
      {children}
    </a>
  ) : (
    <span>{children}</span>
  );
}

/** Public data of the car, as a suggestion. It fills empty fields only, and only when asked. */
export function CarLookup({ brand, values, onFill, disabled }: Props) {
  const { t } = useI18n();
  const { onlineLookup } = usePreferences();
  const model = values.model_name.trim();
  const subject = { brand, model_name: model, generation: values.generation.trim() || null };
  const of = `${brand}\n${model}`;
  const [found, setFound] = useState<Found | null>(null);
  const [photo, setPhoto] = useState<{ of: string; photo: Photo | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const confirmed = photoFor(useConfirmedPhotos(brand !== "" && model !== ""), brand, model, subject.generation);
  const shown = found?.of === of ? found : null;
  const photoOf = `${of}\n${subject.generation ?? ""}`;
  const offered = photo?.of === photoOf ? photo : null;
  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    setFailed(false);
    try {
      await work();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  const subjectText = [brand, model, subject.generation].filter(Boolean).join(" ");
  return (
    <div className="stack tight">
      <div>
        <Button
          pending={busy}
          disabled={disabled || brand === "" || model === ""}
          onClick={() =>
            void attempt(async () => {
              setPhoto(null);
              setFound({ of, ...(await searchVehicles(brand, model, onlineLookup)) });
            })
          }
        >
          {t("reference.lookup")}
        </Button>
      </div>
      {failed && <Notice tone="warning" live>{t("reference.failed")}</Notice>}
      {shown && (
        <div role="status" className="stack tight">
          {shown.online === "failed" && <p className="muted">{t("reference.onlineFailed")}</p>}
          {shown.candidates.length === 0 && <p className="muted">{t(shown.online === "off" ? "reference.noneOffline" : "reference.none")}</p>}
          <ul className="stack tight">
            {shown.candidates.map((candidate, index) => {
              const change = fillEmpty(values, candidate);
              return (
                <li key={index} className="row">
                  <span>
                    {[candidate.model_name, candidate.generation, candidate.variant].filter(Boolean).join("・")}
                    {candidate.production_start !== null && (
                      <span className="muted small"> {t("reference.production", { years: `${candidate.production_start}–${candidate.production_end ?? ""}` })}</span>
                    )}
                  </span>
                  <SourceLink url={candidate.source_url}>{t(candidate.source === "wikidata" ? "reference.wikidata" : "reference.local")}</SourceLink>
                  <span className="small">
                    {Object.keys(change).length === 0 ? t(otherGeneration(values, candidate) ? "reference.otherGeneration" : "reference.nothingToFill") : t("reference.willFill", { fields: fillText(t, change) })}
                  </span>
                  <Button disabled={disabled || Object.keys(change).length === 0} onClick={() => onFill(change)}>
                    {t("reference.apply")}
                  </Button>
                  {candidate.wikidata_id && (
                    <Button
                      variant="link"
                      disabled={disabled || busy}
                      onClick={() => {
                        const id = candidate.wikidata_id as string;
                        void attempt(async () => setPhoto({ of: photoOf, photo: (await previewPhoto(id, onlineLookup)).photo }));
                      }}
                    >
                      {t("reference.photo")}
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {offered && !offered.photo && <p className="muted" role="status">{t("reference.noPhoto")}</p>}
      {offered?.photo && (
        <figure className="stack tight reference-photo">
          <img src={photoUrl(offered.photo.photo_id)} alt={t("cover.referenceAlt", { name: subjectText })} />
          <figcaption className="small">
            {t("reference.credit", { author: offered.photo.author ?? "—", license: offered.photo.license ?? "—" })}{" "}
            <SourceLink url={offered.photo.source_url}>{t("reference.source")}</SourceLink>
          </figcaption>
          <div>
            <Button
              disabled={disabled || busy}
              onClick={() => {
                const id = (offered.photo as Photo).photo_id;
                void attempt(async () => {
                  await confirmPhoto(subject, id);
                  setPhoto(null);
                });
              }}
            >
              {t("reference.confirm", { name: subjectText })}
            </Button>
          </div>
        </figure>
      )}
      {confirmed && (
        <div className="row">
          <img className="reference-thumb" src={photoUrl(confirmed.photo.photo_id)} alt={t("cover.referenceAlt", { name: subjectText })} />
          <span className="muted">{t("reference.inUse")}</span>
          <Button variant="link" disabled={disabled || busy} onClick={() => void attempt(() => unconfirmPhoto(subject))}>
            {t("reference.unconfirm")}
          </Button>
        </div>
      )}
    </div>
  );
}
