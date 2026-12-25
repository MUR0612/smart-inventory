import { read, write } from "../../api/client.ts";
import { toApiError } from "../../api/errors.ts";
import { type CatalogEntry, fetchCatalog, matchKey } from "../../api/reference.ts";

export interface SeedCounts {
  brands: number;
  makers: number;
  skipped: number;
}

/**
 * Adds the car brands and makers of the built-in catalog that are not there yet, through the routes of the catalog
 * page. Nothing is changed or deleted, so it can run again. Every write is sent once; the first one whose outcome is
 * not a clear "stored" or "exists already" stops the run. Tuning brands are never created.
 */
export async function seedCatalog(report: (counts: SeedCounts) => void): Promise<void> {
  const [catalog, brands, makers, countries] = await Promise.all([
    fetchCatalog(),
    read("/api/v1/car-brands", {}),
    read("/api/v1/manufacturers", {}),
    read("/api/v1/countries", {}),
  ]);
  const countryIds = new Map(countries.items.map(({ code, id }) => [code, id]));
  const counts: SeedCounts = { brands: 0, makers: 0, skipped: 0 };
  const add = async (entries: CatalogEntry[], stored: { name: string }[], count: "brands" | "makers", send: (entry: CatalogEntry) => Promise<unknown>) => {
    const known = new Set(stored.map(({ name }) => matchKey(name)));
    for (const entry of entries) {
      const names = [entry.name, ...entry.aliases].map(matchKey);
      if (names.some((name) => known.has(name))) counts.skipped += 1;
      else {
        try {
          await send(entry);
          counts[count] += 1;
        } catch (error) {
          if (toApiError(error).code !== "DUPLICATE_NAME") throw error;
          counts.skipped += 1;
        }
        known.add(matchKey(entry.name));
      }
      report({ ...counts });
    }
  };
  report({ ...counts });
  await add(catalog.car_brands, brands.items, "brands", (entry) =>
    write("post", "/api/v1/car-brands", { body: { name: entry.name, origin_country_id: countryIds.get(entry.country_code ?? "") ?? null } }),
  );
  await add(catalog.manufacturers, makers.items, "makers", (entry) => write("post", "/api/v1/manufacturers", { body: { name: entry.name } }));
}
