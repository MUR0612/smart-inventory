import { describe, expect, it } from "vitest";
import { changeList, conditionsQuery, formatList, hasConditions, listQuery, NO_CONDITIONS, parseList } from "./listState.ts";

const parse = (search: string) => parseList(new URLSearchParams(search));

describe("list state", () => {
  it("survives the address unchanged", () => {
    const state = parse("q=GT-R&brand=3&tuner=A%26B+%2B&sort=brand&direction=asc&page=4&size=25&view=garage&item=9");
    expect(state.tuner).toEqual(["A&B +"]);
    expect(parseList(formatList(state))).toEqual(state);
    expect(formatList(parse("")).toString()).toBe("");
  });
  it("replaces what the server would refuse", () => {
    expect(parse(`brand=x&page=0&size=7&sort=drop&direction=up&view=map&item=../1&tuner=${"%20".repeat(3)}`)).toEqual(parse(""));
  });
  it("keeps every ID that a brand can have", () => {
    expect(parse("brand=4294967295").brand).toBe("4294967295");
    expect(parse("brand=4294967296").brand).toBe("");
  });
  it("goes back to page 1 only when the listed items change", () => {
    const state = parse("page=3");
    for (const change of [{ q: "a" }, { brand: "1" }, { tuner: ["HKS"] }, { scale: "64" }, { status: "all" }, { sort: "brand" }, { direction: "asc" }, { size: "25" }] as const)
      expect(changeList(state, change).page).toBe(1);
    for (const change of [{ view: "garage" }, { item: "5" }] as const) expect(changeList(state, change).page).toBe(3);
  });
  it("asks for owned items, 50 on a page", () => {
    expect(listQuery(parse(""))).toEqual({ status: ["owned"], sort: "created_at", direction: "desc", page: 1, page_size: "50" });
    expect(listQuery(parse("tuner=HKS&brand=2"))).toMatchObject({ tuner: ["HKS"], car_brand_id: [2] });
  });
  it("keeps several tuning brands as repeated parameters, in the address and for the server", () => {
    // The server counts characters, not the two halves of one outside the basic plane.
    const rare = "\u{29E3D}".repeat(51);
    expect(parse(`tuner=${encodeURIComponent(rare)}`).tuner).toEqual([rare]);
    expect(parse(`tuner=${"a".repeat(101)}&q=${encodeURIComponent("\u{29E3D}".repeat(151))}`)).toMatchObject({ tuner: [], q: "\u{29E3D}".repeat(150) });
    const state = parse("tuner=HKS&tuner=Liberty+Walk&tuner=HKS&tuner=+");
    expect(state.tuner).toEqual(["HKS", "Liberty Walk"]);
    expect(formatList(state).toString()).toBe("tuner=HKS&tuner=Liberty+Walk");
    expect(listQuery(state).tuner).toEqual(["HKS", "Liberty Walk"]);
  });
  it("exports what is listed, without a page", () => {
    const state = parse("q=GT&maker=3&scale=unknown&origin=4&market=5&category=race&tag=6&tuner=HKS&page=7&size=25&sort=brand&direction=asc");
    const { page, page_size, ...listed } = listQuery(state);
    expect([page, page_size]).toEqual([7, "25"]);
    expect(conditionsQuery(state)).toEqual(listed);
    expect(listed).toEqual({
      status: ["owned"], q: "GT", model_manufacturer_id: [3], scale_unknown: true, country_id: [4], market_country_id: [5],
      vehicle_category: ["race"], tag_id: [6], tuner: ["HKS"], sort: "brand", direction: "asc",
    });
  });
  it("keeps the three lists apart (AC-UI-13)", () => {
    const wish = parseList(new URLSearchParams("status=all"), "wishlist");
    expect([wish.view, wish.status, wish.size]).toEqual(["garage", "", "50"]);
    expect(listQuery(wish, "wishlist").status).toEqual(["wishlist"]);
    expect(formatList({ ...wish, view: "table" }, "wishlist").toString()).toBe("view=table");
    expect(parseList(new URLSearchParams("view=garage"), "preorders").view).toBe("table");
    expect(listQuery(parse("status=all")).status).toEqual(["all"]);
  });
  it("knows when there is something to clear", () => {
    expect(hasConditions(parse("page=2&view=garage&sort=brand"))).toBe(false);
    for (const one of ["q=a", "brand=1", "tuner=x", "scale=64", "status=all"]) expect(hasConditions(parse(one)), one).toBe(true);
    expect(hasConditions(changeList(parse("q=a&tuner=x&tag=1"), NO_CONDITIONS))).toBe(false);
  });
});
