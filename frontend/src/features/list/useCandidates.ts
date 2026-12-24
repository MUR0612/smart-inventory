import { read } from "../../api/client.ts";
import { useRead } from "../../api/useRead.ts";

/** What the filters offer. Each list fails on its own, and none of them stops the list of items. */
export function useCandidates() {
  return {
    brands: useRead("brands", (signal) => read("/api/v1/car-brands", { signal })),
    tuners: useRead("tuners", (signal) => read("/api/v1/tuners", { signal })),
    makers: useRead("manufacturers", (signal) => read("/api/v1/manufacturers", { signal })),
    tags: useRead("tags", (signal) => read("/api/v1/tags", { signal })),
    countries: useRead("countries", (signal) => read("/api/v1/countries", { signal })),
  };
}
export type Candidates = ReturnType<typeof useCandidates>;
