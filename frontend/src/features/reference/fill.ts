import type { I18n } from "../../i18n/i18n.ts";
import { matchKey } from "../../api/reference.ts";
import { LENGTHS, periodText } from "../item-form/form.ts";

export interface Filled {
  generation: string;
  vehicle_variant: string;
  vehicle_year: string;
}

interface Offered {
  generation: string | null;
  variant: string | null;
  production_start?: number | null;
  production_end?: number | null;
}

const isYear = (year: unknown): year is number => typeof year === "number" && Number.isInteger(year) && year >= 1000 && year <= 9999;

/** The production period of a candidate, nothing without a start. No end: the car is still in production. */
function production({ production_start: start, production_end: end }: Offered): string {
  if (!isYear(start)) return "";
  if (end === null || end === undefined) return periodText(start, 0);
  return periodText(start, isYear(end) && end > start ? end : null);
}

/**
 * Another generation than the typed one: its years are not the years of this car. Codes must be the same, because
 * a code inside another may be a different car ("Z34" and "RZ34").
 */
export function otherGeneration(values: Filled, candidate: Offered): boolean {
  const typed = matchKey(values.generation);
  return typed !== "" && !!candidate.generation && matchKey(candidate.generation) !== typed;
}

/**
 * What a candidate may put into the form: empty fields only, never over typed text. The release year is the one of the
 * diecast model and is never taken from car data.
 */
export function fillEmpty(values: Filled, candidate: Offered): Partial<Filled> {
  const change: Partial<Filled> = {};
  const take = (field: keyof Filled, text: string | null, most: number) => {
    if (values[field].trim() === "" && text?.trim() && text.length <= most) change[field] = text;
  };
  if (otherGeneration(values, candidate)) return change;
  take("generation", candidate.generation, LENGTHS.generation);
  take("vehicle_variant", candidate.variant, LENGTHS.vehicle_variant);
  take("vehicle_year", production(candidate), 9);
  return change;
}

/** What will be filled, with the names of the fields. */
export function fillText(t: I18n["t"], change: Partial<Filled>): string {
  return (["generation", "vehicle_variant", "vehicle_year"] as const)
    .flatMap((field) => (change[field] ? [`${t(`field.${field}`)} ${change[field]}`] : []))
    .join("・");
}
