import { useState } from "react";
import { entryOf, slugOf, useCatalog } from "../api/reference.ts";

export type MarkKind = "car" | "maker" | "tuner";

/**
 * Logos are local files with a confirmed licence: src/assets/logos/<kind>/<slug>.svg or .png (contract V1.1).
 * A name without a file shows its first letters, and so does a logo that cannot be shown.
 */
const LOGOS = import.meta.glob<string>("../assets/logos/{car,maker,tuner}/*.{svg,png}", { eager: true, query: "?url", import: "default" });
const LISTS = { car: "car_brands", maker: "manufacturers", tuner: "tuners" } as const;

function fileOf(kind: MarkKind, slug: string): string | undefined {
  return LOGOS[`../assets/logos/${kind}/${slug}.svg`] ?? LOGOS[`../assets/logos/${kind}/${slug}.png`];
}

/** "Liberty Walk" gives LW, "Nissan" NI, "日産" 日産. */
export function abbreviation(name: string): string {
  const first = (word: string, count: number) => Array.from(word).slice(0, count).join("");
  const words = name.trim().split(/[\s-]+/u).filter(Boolean);
  const letters = words.length > 1 ? words.slice(0, 3).map((word) => first(word, 1)).join("") : first(words[0] ?? "", 2);
  return letters.toUpperCase();
}

/** Decoration next to the name, which is always shown as text. */
export function BrandMark({ name, kind = "car", logo }: { name: string; kind?: MarkKind; logo?: string | undefined }) {
  const [broken, setBroken] = useState<string | null>(null);
  const direct = logo ?? fileOf(kind, slugOf(name));
  // The catalog is only needed for a name that may be an alias.
  const catalog = useCatalog(!direct && Object.keys(LOGOS).some((path) => path.includes(`/${kind}/`)));
  const entry = direct ? undefined : entryOf(catalog?.[LISTS[kind]], name);
  const shown = direct ?? (entry && fileOf(kind, entry.slug));
  const shape = Array.from(name).reduce((sum, letter) => sum + (letter.codePointAt(0) ?? 0), 0) % 3;
  if (shown && broken !== shown) {
    return (
      <span className="mark has-logo" aria-hidden="true">
        <img src={shown} alt="" onError={() => setBroken(shown)} />
      </span>
    );
  }
  return (
    <span className={`mark shape-${shape}`} aria-hidden="true">
      {abbreviation(name)}
    </span>
  );
}
