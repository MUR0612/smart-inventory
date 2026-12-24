import { describe, expect, it } from "vitest";
import { ApiError } from "../../api/errors.ts";
import { item } from "../../test/helpers.tsx";
import { changedFields, createBody, EMPTY, fieldsOf, identityOf, type ItemValues, LABELS, LAYERS, patchBody, problemsOf, rebase, startFor, valuesOf } from "./form.ts";

const stored = item("7", {
  revision: "18446744073709551615",
  product_code: "0042",
  race_number: "07",
  tags: [{ id: 5, name: "JDM" }, { id: 6, name: "展示櫃" }],
  collection: { owned_quantity: 2, preorder_quantity: 1, is_wishlist: true, notes: "兩行\n備註" },
});
const before = valuesOf(stored);

describe("editing", () => {
  it("sends only what was changed, so a hidden field is never cleared", () => {
    expect(patchBody(before, { ...before, color: "紅" }, stored.revision, [])).toEqual({ expected_revision: "18446744073709551615", color: "紅" });
    expect(changedFields(before, valuesOf(stored))).toEqual([]);
  });
  it("clears a field only when the user emptied it", () => {
    expect(patchBody(before, { ...before, product_code: " ", notes: "" }, "1", [])).toEqual({ expected_revision: "1", product_code: null, collection: { notes: null } });
  });
  it("does not take another order of the tags for a change", () => {
    expect(changedFields(before, { ...before, tag_ids: [6, 5] })).toEqual([]);
    expect(patchBody(before, { ...before, tag_ids: [6] }, "1", []).tag_ids).toEqual([6]);
  });
  it("keeps what was typed over a newer item, and takes over everything else", () => {
    const newer: ItemValues = { ...before, color: "藍", edition: "新版" };
    const merged = rebase({ ...before, color: "紅" }, before, newer);
    expect(merged).toMatchObject({ color: "紅", edition: "新版" });
    expect(changedFields(newer, merged)).toEqual(["color"]);
  });
});

describe("a new item", () => {
  const typed: ItemValues = { ...EMPTY, car_brand_id: "3", model_name: "GT-R", model_manufacturer_id: "4", scale_denominator: "64", product_code: "0042" };
  it("sends numbers as numbers, codes as text and leaves empty fields out", () => {
    expect(createBody(typed, startFor("collection"), [])).toEqual({
      car_brand_id: 3,
      model_name: "GT-R",
      model_manufacturer_id: 4,
      scale_denominator: 64,
      product_code: "0042",
      is_customized: false,
      tag_ids: [],
      collection: { owned_quantity: 1, preorder_quantity: 0, is_wishlist: false },
    });
  });
  it("starts where it was asked for", () => {
    expect(startFor("preorder")).toEqual({ owned_quantity: "0", preorder_quantity: "1", is_wishlist: false });
    expect(startFor("wishlist")).toEqual({ owned_quantity: "0", preorder_quantity: "0", is_wishlist: true });
  });
  it("looks for the same item by its identity only", () => {
    const body = identityOf({ ...typed, release_year: "2020", vehicle_category: "road", market_country_id: "1", tag_ids: [1], customization_notes: "x", notes: "y" });
    expect(Object.keys(body).sort()).toEqual(["car_brand_id", "is_customized", "model_manufacturer_id", "model_name", "product_code", "scale_denominator"]);
  });
  it("finds what the server would refuse", () => {
    expect(problemsOf(EMPTY, startFor("collection"))).toEqual({ car_brand_id: "form.required", model_name: "form.required", model_manufacturer_id: "form.required" });
    expect(problemsOf({ ...typed, scale_denominator: "0", vehicle_year: "99", release_year: "20.5" }, { owned_quantity: "-1", preorder_quantity: "4294967296", is_wishlist: false })).toEqual({
      scale_denominator: "form.scaleRule",
      vehicle_year: "form.yearRule",
      release_year: "form.yearRule",
      owned_quantity: "form.quantityRule",
      preorder_quantity: "form.quantityRule",
    });
  });
});

it("has every field in exactly one layer, and the product code in the detailed one", () => {
  expect(LAYERS.flat().sort()).toEqual(Object.keys(LABELS).sort());
  expect(LAYERS[1]).toContain("product_code");
});

it("reads the fields that a refusal names, and nothing else", () => {
  const error = new ApiError("VALIDATION_ERROR", 422, "not_committed", { fields: [{ loc: ["body", "model_name"] }, { loc: ["body", "collection", "owned_quantity"] }, { loc: ["body", "<unknown field>"] }, 5] });
  expect(fieldsOf(error)).toEqual(["model_name", "owned_quantity"]);
  expect(fieldsOf(new ApiError("REFERENCE_NOT_FOUND", 404, "not_committed", { field: "car_brand_id" }))).toEqual(["car_brand_id"]);
});
