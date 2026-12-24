import { describe, expect, it, vi } from "vitest";
import { DEFAULTS, loadPreferences, savePreferences, STORAGE_KEY } from "./storage.ts";

describe("preferences", () => {
  it.each(["", "{", "null", "[1]", '{"theme":"pink","density":5,"locale":"xx"}'])("uses the defaults for %j", (stored) => {
    localStorage.setItem(STORAGE_KEY, stored);
    expect(loadPreferences()).toEqual(DEFAULTS);
  });
  it("keeps columns, pinned car brands and the quick filter, and drops what is not one of them", () => {
    savePreferences({ ...DEFAULTS, columns: ["brand", "owned"], quickFilter: false, brandPins: [3, 9] });
    expect(loadPreferences()).toEqual({ ...DEFAULTS, columns: ["brand", "owned"], quickFilter: false, brandPins: [3, 9] });
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ columns: ["notes", "owned", 5], brandPins: ["HKS", 3, 3, -1, 1.5, 4, 5, 6, 7, 8, 9, 10, 11] }));
    expect(loadPreferences()).toEqual({ ...DEFAULTS, columns: ["owned"], brandPins: [3, 4, 5, 6, 7, 8, 9, 10] });
  });
  it("keeps settings and nothing else", () => {
    savePreferences({ ...DEFAULTS, theme: "factory", density: "compact", locale: "ja", tuner: "HKS" } as never);
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "")).toEqual({ theme: "factory", density: "compact", locale: "ja" });
    expect(loadPreferences()).toEqual({ ...DEFAULTS, theme: "factory", density: "compact", locale: "ja" });
  });
  it("works without storage", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(loadPreferences()).toEqual(DEFAULTS);
    expect(() => savePreferences(DEFAULTS)).not.toThrow();
  });
});
