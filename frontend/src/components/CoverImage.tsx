import { useState } from "react";
import { coverUrl } from "../api/client.ts";
import { photoFor, photoUrl, useConfirmedPhotos } from "../api/reference.ts";
import type { Item } from "../api/types.ts";
import { useI18n } from "../i18n/i18n.ts";

/** The colour of the stripe on a plate. The words are what a collector writes; anything else stays silver. */
const PAINTS: readonly [RegExp, string][] = [
  [/銀|silver|シルバー/iu, "silver"],
  [/藍|蓝|blue|ブルー|青/iu, "blue"],
  [/白|white|ホワイト/iu, "white"],
  [/紅|红|red|レッド|赤/iu, "red"],
  [/黑|black|ブラック|黒/iu, "black"],
  [/黃|黄|yellow|イエロー/iu, "yellow"],
];

export function paintOf(color: string | null): string | undefined {
  return color === null ? undefined : PAINTS.find(([word]) => word.test(color))?.[1];
}

function Plate({ item, note }: { item: Item; note: string }) {
  const paint = paintOf(item.color);
  return (
    <div className="plate">
      <span className={paint ? `plate-stripe paint-${paint}` : "plate-stripe"} aria-hidden="true" />
      <div className="plate-top">
        <small>{item.car_brand.name}</small>
        {item.scale_denominator !== null && <span className="plate-scale">1:{item.scale_denominator}</span>}
      </div>
      <div className="plate-name">
        <b>{item.model_name}</b>
        <small>{[item.generation, item.color].filter(Boolean).join("・")}</small>
      </div>
      <div className="plate-foot">
        <small>{note}</small>
      </div>
    </div>
  );
}

/**
 * The one way to show a cover (CA-02). The address carries the digest, the whole car is shown, and the box has its
 * size before the picture is there. Without a picture of the owner a confirmed reference photo is shown and marked
 * as one; without that, or when a picture cannot be read, the plate takes its place.
 */
export function CoverImage({ item }: { item: Item }) {
  const { t } = useI18n();
  const [failed, setFailed] = useState<string | null>(null);
  const { cover } = item;
  const name = `${item.car_brand.name} ${item.model_name}`;
  const confirmed = photoFor(useConfirmedPhotos(!cover), item.car_brand.name, item.model_name, item.generation);
  const reference = !cover && confirmed && failed !== confirmed.photo.photo_id ? confirmed.photo : null;
  return (
    <div className="cover">
      {cover && failed !== cover.digest ? (
        <img
          src={coverUrl(item.id, cover.digest)}
          width={cover.width}
          height={cover.height}
          alt={t("cover.alt", { name })}
          loading="lazy"
          decoding="async"
          onError={() => setFailed(cover.digest)}
        />
      ) : reference ? (
        <>
          <img
            src={photoUrl(reference.photo_id)}
            width={reference.width}
            height={reference.height}
            alt={t("cover.referenceAlt", { name })}
            title={[reference.author, reference.license].filter(Boolean).join("・")}
            loading="lazy"
            decoding="async"
            onError={() => setFailed(reference.photo_id)}
          />
          <span className="reference-tag">{t("reference.tag")}</span>
        </>
      ) : (
        <Plate item={item} note={cover ? `⚠ ${t("cover.failed")}` : t("cover.none")} />
      )}
    </div>
  );
}
