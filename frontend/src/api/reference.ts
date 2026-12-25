/** /api/v1/reference (docs/contracts/V1_1_SMART_CATALOG.md). Everything here is optional: without it DCMS works as before. */
import { useEffect, useSyncExternalStore } from "react";
import { isRecord } from "./answers.ts";
import { reference } from "./client.ts";
import { ApiError, INVALID_RESPONSE } from "./errors.ts";

export interface CatalogEntry {
  name: string;
  aliases: string[];
  country_code: string | null;
  slug: string;
}
export interface Catalog {
  car_brands: CatalogEntry[];
  manufacturers: CatalogEntry[];
  tuners: CatalogEntry[];
}
export interface Candidate {
  brand: string;
  model_name: string;
  generation: string | null;
  variant: string | null;
  production_start: number | null;
  production_end: number | null;
  source: "local" | "wikidata";
  source_url: string | null;
  wikidata_id: string | null;
}
export interface Photo {
  photo_id: string;
  width: number;
  height: number;
  author: string | null;
  license: string | null;
  source_url: string | null;
}
export interface PhotoSubject {
  brand: string;
  model_name: string;
  generation: string | null;
}
export type ConfirmedPhoto = PhotoSubject & { photo: Photo };
export type Online = "off" | "not_needed" | "used" | "failed";

/** NFKC, trim, collapsed spaces and (as near as the browser can) casefold. */
export function matchKey(text: string | null | undefined): string {
  const plain = (text ?? "").normalize("NFKC").trim().replace(/\s+/gu, " ");
  // Upper case would turn the dotless i into I; casefold, as the server uses it, keeps the two apart.
  return plain.split("\u0131").map((part) => part.toUpperCase().toLowerCase()).join("\u0131");
}

/** "Mine's" gives mine-s, "Citroën" citroen. Empty: the name has no logo. */
export function slugOf(name: string): string {
  return name.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

/** The catalog entry that has this as its name or as an alias. A name counts before an alias. */
export function entryOf(entries: readonly CatalogEntry[] | undefined, name: string): CatalogEntry | undefined {
  const wanted = matchKey(name);
  return entries?.find((entry) => matchKey(entry.name) === wanted) ?? entries?.find((entry) => entry.aliases.some((alias) => matchKey(alias) === wanted));
}

/** Whether the typed text is part of the name or of one of its aliases. */
export function matchesName(entries: readonly CatalogEntry[] | undefined, name: string, typed: string): boolean {
  const wanted = matchKey(typed);
  return [name, ...(entryOf(entries, name)?.aliases ?? [])].some((one) => matchKey(one).includes(wanted));
}

const broken = () => new ApiError(INVALID_RESPONSE, 200, "not_committed");

function list(answer: unknown, field: string, text: string): Record<string, unknown>[] {
  const value = isRecord(answer) ? answer[field] : undefined;
  if (!Array.isArray(value)) throw broken();
  return value.filter((one): one is Record<string, unknown> => isRecord(one) && typeof one[text] === "string");
}

function entries(answer: unknown, field: keyof Catalog): CatalogEntry[] {
  return list(answer, field, "name").map((one) => ({
    ...(one as unknown as CatalogEntry),
    aliases: Array.isArray(one.aliases) ? one.aliases.filter((alias): alias is string => typeof alias === "string") : [],
  }));
}

export async function fetchCatalog(signal?: AbortSignal): Promise<Catalog> {
  const answer = await reference("GET", "/catalog", undefined, signal);
  return { car_brands: entries(answer, "car_brands"), manufacturers: entries(answer, "manufacturers"), tuners: entries(answer, "tuners") };
}

export async function searchVehicles(brand: string, query: string, online: boolean): Promise<{ candidates: Candidate[]; online: Online }> {
  const answer = await reference("POST", "/vehicles/search", { brand, query, online });
  return { candidates: list(answer, "candidates", "model_name") as unknown as Candidate[], online: (answer as { online: Online }).online };
}

export async function previewPhoto(wikidata_id: string, online: boolean): Promise<{ photo: Photo | null; online: Online }> {
  const answer = (await reference("POST", "/photos/preview", { wikidata_id, online })) as { photo?: unknown; online: Online };
  const photo = isRecord(answer.photo) && typeof answer.photo.photo_id === "string" ? (answer.photo as unknown as Photo) : null;
  return { photo, online: answer.online };
}

export const photoUrl = (id: string) => `/api/v1/reference/photos/${encodeURIComponent(id)}`;

export async function confirmPhoto(subject: PhotoSubject, photo_id: string): Promise<void> {
  await reference("PUT", "/photos/confirm", { ...subject, photo_id });
  photos.reload();
}

export async function unconfirmPhoto(subject: PhotoSubject): Promise<void> {
  await reference("POST", "/photos/unconfirm", subject);
  photos.reload();
}

export async function completeRows(rows: (PhotoSubject & { row: number })[], online: boolean): Promise<{ rows: { row: number; candidates: Candidate[] }[]; online: Online }> {
  const answer = await reference("POST", "/complete", { rows, online });
  const found = isRecord(answer) && Array.isArray(answer.rows) ? (answer.rows as { row: number; candidates: Candidate[] }[]) : null;
  if (!found) throw broken();
  return { rows: found, online: (answer as { online: Online }).online };
}

export function photoFor(all: readonly ConfirmedPhoto[] | undefined, brand: string, model: string, generation: string | null): ConfirmedPhoto | undefined {
  return all?.find(
    (one) => matchKey(one.brand) === matchKey(brand) && matchKey(one.model_name) === matchKey(model) && matchKey(one.generation) === matchKey(generation),
  );
}

/** One request for the whole page, however many rows ask. A failure stays quiet: the page works without the answer. */
function shared<T>(load: () => Promise<T>) {
  let data: T | undefined;
  let started = false;
  let latest = 0;
  const watchers = new Set<() => void>();
  const ask = () => {
    started = true;
    const number = ++latest;
    load().then(
      (value) => {
        if (number !== latest) return;
        data = value;
        watchers.forEach((tell) => {
          tell();
        });
      },
      () => undefined,
    );
  };
  const watch = (tell: () => void) => {
    watchers.add(tell);
    return () => watchers.delete(tell);
  };
  return {
    useValue(wanted: boolean): T | undefined {
      const value = useSyncExternalStore(watch, () => data);
      useEffect(() => {
        if (wanted && !started) ask();
      }, [wanted]);
      return wanted ? value : undefined;
    },
    reload: ask,
    reset() {
      data = undefined;
      started = false;
      latest += 1;
    },
  };
}

const catalog = shared(() => fetchCatalog());
const photos = shared(async () => list(await reference("GET", "/photos"), "items", "model_name").filter((one) => isRecord(one.photo)) as unknown as ConfirmedPhoto[]);

export const useCatalog = (wanted = true) => catalog.useValue(wanted);
export const useConfirmedPhotos = (wanted = true) => photos.useValue(wanted);

/** For tests: forget what was read. */
export function resetReference(): void {
  catalog.reset();
  photos.reset();
}
