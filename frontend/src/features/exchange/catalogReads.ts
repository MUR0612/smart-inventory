import { read } from "../../api/client.ts";
import { useRead } from "../../api/useRead.ts";

export function useCatalogNames() {
  return {
    brands: useRead("exchange:brands", (signal) => read("/api/v1/car-brands", { signal })),
    manufacturers: useRead("exchange:manufacturers", (signal) => read("/api/v1/manufacturers", { signal })),
    tags: useRead("exchange:tags", (signal) => read("/api/v1/tags", { signal })),
    countries: useRead("exchange:countries", (signal) => read("/api/v1/countries", { signal })),
  };
}
