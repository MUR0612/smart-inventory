import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { ApiError } from "../api/errors.ts";
import { type MessageKey, MESSAGES, translator } from "./i18n.ts";

const keys = Object.keys(MESSAGES["zh-TW"]) as MessageKey[];
const holes = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort();

describe("messages", () => {
  it.each(["en", "ja"] as const)("%s has every text, with the same values in it", (locale) => {
    expect(Object.keys(MESSAGES[locale])).toEqual(keys);
    for (const key of keys) {
      expect(MESSAGES[locale][key].trim(), key).not.toBe("");
      expect(holes(MESSAGES[locale][key]), key).toEqual(holes(MESSAGES["zh-TW"][key]));
    }
  });
  it("has the approved names of the workspaces (D14, D22)", () => {
    const names = (["zh-TW", "en", "ja"] as const).map((locale) => [MESSAGES[locale]["page.catalog"], MESSAGES[locale]["page.exchange"]]);
    expect(names).toEqual([
      ["基礎資料", "匯入與匯出"],
      ["Catalog", "Import / Export"],
      ["マスタデータ", "インポート／エクスポート"],
    ]);
  });
  it("explains every error code of the server", () => {
    const source = readFileSync("../backend/app/core/errors.py", "utf-8");
    const codes = [...source.matchAll(/^ {4}([A-Z_]+) = "\1"$/gm)].map((match) => match[1] ?? "");
    expect(codes.length).toBeGreaterThan(30);
    expect(codes.filter((code) => !(`error.${code}` in MESSAGES.en))).toEqual([]);
  });
});

describe("translator", () => {
  it("keeps the code of an error that it does not know", () => {
    expect(translator("en").error(new ApiError("NEW_CODE", 409, "not_committed"))).toContain("NEW_CODE");
  });
  it("uses the singular where a language has one", () => {
    expect([translator("en").unit("model", 1), translator("en").unit("model", 2), translator("ja").unit("model", 1)]).toEqual(["unit", "units", "台"]);
  });
  it("names countries in the language of the page", () => {
    const japan = { code: "JP", name: "Japan" };
    expect((["zh-TW", "en", "ja"] as const).map((locale) => translator(locale).country(japan))).toEqual(["日本", "Japan", "日本"]);
    expect(translator("en").country({ code: "??", name: "Somewhere" })).toBe("Somewhere");
  });
  it("does not read a value as a pattern", () => {
    expect(translator("en").t("theme.switch", { theme: "$& {x}" })).toBe("Switch to $& {x}");
  });
});
