import { describe, expect, it } from "vitest";
import { changeList, formatList, listQuery, parseList } from "./listState.ts";

const parse = (search: string) => parseList(new URLSearchParams(search));

describe("list state", () => {
  it("survives the address unchanged", () => {
    const state = parse("q=GT-R&brand=3&tuner=A%26B+%2B&sort=brand&direction=asc&page=4&size=25&view=garage&item=9");
    expect(state.tuner).toBe("A&B +");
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
    for (const change of [{ q: "a" }, { brand: "1" }, { tuner: "HKS" }, { sort: "brand" }, { direction: "asc" }, { size: "25" }] as const)
      expect(changeList(state, change).page).toBe(1);
    for (const change of [{ view: "garage" }, { item: "5" }] as const) expect(changeList(state, change).page).toBe(3);
  });
  it("asks for owned items, 50 on a page", () => {
    expect(listQuery(parse(""))).toEqual({ status: ["owned"], sort: "created_at", direction: "desc", page: 1, page_size: "50" });
    expect(listQuery(parse("tuner=HKS&brand=2"))).toMatchObject({ tuner: ["HKS"], car_brand_id: [2] });
  });
});
