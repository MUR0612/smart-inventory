import { describe, expect, it, vi } from "vitest";
import { DEFAULTS, loadPreferences, savePreferences, STORAGE_KEY } from "./storage.ts";

describe("preferences", () => {
  it.each(["", "{", "null", "[1]", '{"theme":"pink","density":5,"locale":"xx"}'])("uses the defaults for %j", (stored) => {
    localStorage.setItem(STORAGE_KEY, stored);
    expect(loadPreferences()).toEqual(DEFAULTS);
  });
  it("keeps three settings and nothing else", () => {
    savePreferences({ theme: "factory", density: "compact", locale: "ja", tuner: "HKS" } as never);
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "")).toEqual({ theme: "factory", density: "compact", locale: "ja" });
    expect(loadPreferences()).toEqual({ theme: "factory", density: "compact", locale: "ja" });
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
