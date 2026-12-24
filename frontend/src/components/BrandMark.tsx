import { useState } from "react";

/**
 * Logos are local files that Frank has cleared for use: src/assets/logos/<name in lower case, spaces as ->.svg
 * There are none yet, so every brand shows the first letters of its name. A logo that cannot be shown does the same.
 */
const LOGOS = import.meta.glob<string>("../assets/logos/*.svg", { eager: true, query: "?url", import: "default" });

function logoOf(name: string): string | undefined {
  return LOGOS[`../assets/logos/${name.toLowerCase().replaceAll(" ", "-")}.svg`];
}

/** "Liberty Walk" gives LW, "Nissan" NI, "日産" 日産. */
export function abbreviation(name: string): string {
  const first = (word: string, count: number) => Array.from(word).slice(0, count).join("");
  const words = name.trim().split(/[\s-]+/u).filter(Boolean);
  const letters = words.length > 1 ? words.slice(0, 3).map((word) => first(word, 1)).join("") : first(words[0] ?? "", 2);
  return letters.toUpperCase();
}

/** Decoration next to the name, which is always shown as text. */
export function BrandMark({ name, logo = logoOf(name) }: { name: string; logo?: string | undefined }) {
  const [broken, setBroken] = useState<string | null>(null);
  const shape = Array.from(name).reduce((sum, letter) => sum + (letter.codePointAt(0) ?? 0), 0) % 3;
  if (logo && broken !== logo) {
    return (
      <span className="mark" aria-hidden="true">
        <img src={logo} alt="" onError={() => setBroken(logo)} />
      </span>
    );
  }
  return (
    <span className={`mark shape-${shape}`} aria-hidden="true">
      {abbreviation(name)}
    </span>
  );
}
