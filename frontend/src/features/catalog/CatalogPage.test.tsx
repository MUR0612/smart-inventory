import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { Brand } from "../../api/types.ts";
import { translator } from "../../i18n/i18n.ts";
import { json, refusal, serve, show, showApp } from "../../test/helpers.tsx";

import { EntryDialog } from "./EntryDialog.tsx";

const { t } = translator("zh-TW");
const REVISION = "2026-12-22T06:00:00.123456Z";
const LATEST = "2026-12-22T06:00:00.123457Z";
const brand: Brand = { id: 7, name: "Synthetic Brand", created_at: REVISION, updated_at: REVISION, origin_country_id: 5, model_count: 0 };
const tag = { id: 17, name: "Synthetic Tag", created_at: REVISION, updated_at: REVISION, model_count: 2 };
const japan = { id: 5, code: "JP", name: "Japan" };
const countries = [japan];
const list = (items: object[]) => json({ items, total: items.length });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const dialog = () => within(screen.getByRole("dialog"));
const nameInput = () => dialog().getByRole("textbox", { name: new RegExp(t("catalog.name")) });
const enterName = (value: string) => fireEvent.change(nameInput(), { target: { value } });
const rowAction = async (action: "editTitle" | "deleteTitle", name: string) =>
  fireEvent.click(await screen.findByRole("button", { name: t(`catalog.${action}`, { name }) }));

test("creates a brand with unknown origin and filters the refreshed complete list", async () => {
  let rows = [brand];
  const body = vi.fn();
  const added = { ...brand, id: 8, name: "Another Synthetic", origin_country_id: null };
  const asked = serve({
    "/api/v1/countries": () => list(countries),
    "/api/v1/car-brands": (_url, init) => {
      if (init.method !== "POST") return list(rows);
      body(JSON.parse(typeof init.body === "string" ? init.body : "{}"));
      rows = [...rows, added];
      return json(added, 201);
    },
  });
  showApp("/catalog?area=brands");
  click(t("catalog.add"));
  enterName(`  ${added.name}  `);
  click(t("catalog.save"));
  await screen.findByText(added.name);
  expect(body).toHaveBeenCalledExactlyOnceWith({ name: added.name, origin_country_id: null });
  fireEvent.change(screen.getByRole("searchbox", { name: t("catalog.filter") }), { target: { value: "aNoThEr" } });
  expect(screen.getByText(added.name)).toBeVisible();
  expect(screen.queryByText(brand.name)).not.toBeInTheDocument();
  expect(asked.filter((request) => request.includes("car-brands?"))).toEqual([]);
});

test("PATCH sends only the changed field, including explicit null when clearing origin", async () => {
  let entry = brand;
  const body = vi.fn();
  serve({
    "/api/v1/countries": () => list(countries),
    "/api/v1/car-brands": () => list([entry]),
    "/api/v1/car-brands/7": (_url, init) => {
      body(JSON.parse(typeof init.body === "string" ? init.body : "{}"));
      entry = { ...entry, origin_country_id: null, updated_at: LATEST };
      return json(entry);
    },
  });
  showApp("/catalog");
  await rowAction("editTitle", brand.name);
  const origin = dialog().getByRole("combobox", { name: t("catalog.origin") });
  await waitFor(() => expect(origin).toHaveDisplayValue(translator("zh-TW").country(japan)));
  fireEvent.change(origin, { target: { value: "" } });
  click(t("catalog.save"));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(body).toHaveBeenCalledExactlyOnceWith({ origin_country_id: null, expected_updated_at: REVISION });
});

test("associates duplicate-name refusal with the field and asks before discarding the input", async () => {
  serve({
    "/api/v1/manufacturers": (_url, init) => init.method === "POST" ? refusal(409, "DUPLICATE_NAME") : list([]),
  });
  showApp("/catalog?area=manufacturers");
  click(t("catalog.add"));
  enterName("Synthetic Maker");
  click(t("catalog.save"));
  await screen.findByText(t("error.DUPLICATE_NAME"), { exact: false });
  expect(nameInput()).toHaveAttribute("aria-invalid", "true");
  expect(nameInput()).toHaveAccessibleDescription(new RegExp(t("error.DUPLICATE_NAME")));
  click(t("cancel"));
  expect(dialog().getByText(t("catalog.discardQuestion"))).toBeVisible();
  click(t("catalog.keepEditing"));
  expect(nameInput()).toHaveValue("Synthetic Maker");
  click(t("cancel"));
  click(t("catalog.discard"));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

test("blocks deletion when a brand already appears in use", async () => {
  const used = { ...brand, model_count: 7 };
  const asked = serve({ "/api/v1/car-brands": () => list([used]), "/api/v1/countries": () => list(countries) });
  showApp("/catalog");
  await rowAction("deleteTitle", used.name);
  expect(dialog().getByText(t("catalog.inUse", { name: used.name, count: 7 }))).toBeVisible();
  expect(dialog().queryByRole("button", { name: t("catalog.confirmDelete") })).not.toBeInTheDocument();
  expect(asked.some((request) => request.startsWith("DELETE"))).toBe(false);
});

test("shows the server reference count when a manufacturer gains a reference before deletion", async () => {
  const maker = { ...brand, name: "Synthetic Maker" };
  const query = vi.fn();
  serve({
    "/api/v1/manufacturers": () => list([maker]),
    "/api/v1/manufacturers/7": (url) => {
      query(Object.fromEntries(url.searchParams));
      return refusal(409, "REFERENCE_IN_USE", { model_count: 4 });
    },
  });
  showApp("/catalog?area=manufacturers");
  await rowAction("deleteTitle", maker.name);
  click(t("catalog.confirmDelete"));
  expect(await dialog().findByText(t("catalog.inUse", { name: maker.name, count: 4 }))).toBeVisible();
  expect(query).toHaveBeenCalledExactlyOnceWith({ confirm: "true", expected_updated_at: REVISION });
});

test("re-reads tag impact and requires a new acknowledgement when the linked count changes", async () => {
  let rows = [tag];
  const query = vi.fn();
  serve({
    "/api/v1/tags": () => list(rows),
    "/api/v1/tags/17": (url, init) => {
      if (init.method === "GET") return json({ ...tag, model_count: 3 });
      const params = Object.fromEntries(url.searchParams);
      query(params);
      if (params.expected_model_count === "2") return refusal(409, "STALE_DATA_VERSION", { current_model_count: 3, current_updated_at: REVISION });
      rows = [];
      return new Response(null, { status: 204 });
    },
  });
  showApp("/catalog?area=tags");
  await rowAction("deleteTitle", tag.name);
  expect(dialog().getByText(t("catalog.tagImpact", { count: 2 }))).toBeVisible();
  const confirm = () => dialog().getByRole("button", { name: t("catalog.confirmDelete") });
  const acknowledge = () => dialog().getByRole("checkbox", { name: t("confirm.understood") });
  expect(confirm()).toBeDisabled();
  fireEvent.click(acknowledge());
  fireEvent.click(confirm());
  await dialog().findByText(t("write.conflictTitle"));
  expect(query).toHaveBeenCalledTimes(1);
  click(t("write.readAgain"));
  expect(await dialog().findByText(t("catalog.tagImpact", { count: 3 }))).toBeVisible();
  expect(acknowledge()).not.toBeChecked();
  expect(confirm()).toBeDisabled();
  fireEvent.click(acknowledge());
  fireEvent.click(confirm());
  expect(await dialog().findByText(t("catalog.deleted", { name: tag.name }))).toBeVisible();
  const params = { confirm: "true", expected_updated_at: REVISION };
  expect(query.mock.calls).toEqual([[{ ...params, expected_model_count: "2" }], [{ ...params, expected_model_count: "3" }]]);
});

test("a revision conflict keeps typed input and patches against the freshly read revision", async () => {
  const current = { ...brand, name: "Server name", updated_at: LATEST, origin_country_id: null };
  const body = vi.fn();
  const asked = serve({
    "/api/v1/countries": () => list(countries),
    "/api/v1/car-brands": () => list([brand]),
    "/api/v1/car-brands/7": (_url, init) => {
      if (init.method === "GET") return json(current);
      const params = JSON.parse(typeof init.body === "string" ? init.body : "{}") as { name: string; expected_updated_at: string };
      body(params);
      return params.expected_updated_at === REVISION
        ? refusal(409, "STALE_DATA_VERSION", { current_updated_at: LATEST })
        : json({ ...current, name: params.name });
    },
  });
  showApp("/catalog");
  await rowAction("editTitle", brand.name);
  enterName("My draft");
  click(t("catalog.save"));
  await dialog().findByText(t("write.conflictTitle"));
  expect(dialog().getByRole("button", { name: t("catalog.save") })).toBeDisabled();
  expect(asked).not.toContain("GET /api/v1/car-brands/7");
  click(t("write.readAgain"));
  expect(await dialog().findByText(current.name)).toBeVisible();
  expect(nameInput()).toHaveValue("My draft");
  expect(body).toHaveBeenCalledTimes(1);
  click(t("catalog.save"));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(body.mock.calls).toEqual([
    [{ name: "My draft", expected_updated_at: REVISION }],
    [{ name: "My draft", expected_updated_at: LATEST }],
  ]);
});

test("a lost create response is resolved by reading the list, without repeating the POST", async () => {
  let rows: object[] = [];
  const created = { ...tag, name: "Lost Response Tag", model_count: 0 };
  const asked = serve({
    "/api/v1/tags": (_url, init) => {
      if (init.method === "GET") return list(rows);
      rows = [created];
      return Promise.reject(new Error("lost response"));
    },
  });
  showApp("/catalog?area=tags");
  click(t("catalog.add"));
  const draft = "Lost   Response Tag";
  enterName(draft);
  click(t("catalog.save"));
  await dialog().findByText(t("write.unknownTitle"));
  expect(dialog().getByRole("button", { name: t("catalog.save") })).toBeDisabled();
  click(t("write.readAgain"));
  expect(await dialog().findByText(t("catalog.foundName", { name: created.name }))).toBeVisible();
  expect(nameInput()).toHaveValue(draft);
  expect(dialog().getByRole("button", { name: t("catalog.save") })).toBeDisabled();
  expect(asked.filter((request) => request.startsWith("POST"))).toEqual(["POST /api/v1/tags"]);
});

test("a 404 after a lost delete response confirms the entry is gone", async () => {
  let exists = true;
  const asked = serve({
    "/api/v1/manufacturers": () => list(exists ? [brand] : []),
    "/api/v1/manufacturers/7": (_url, init) => {
      if (init.method === "GET") return refusal(404, "REFERENCE_NOT_FOUND");
      exists = false;
      return Promise.reject(new Error("lost response"));
    },
  });
  showApp("/catalog?area=manufacturers");
  await rowAction("deleteTitle", brand.name);
  click(t("catalog.confirmDelete"));
  await dialog().findByText(t("write.unknownTitle"));
  click(t("write.readAgain"));
  expect(await dialog().findByText(t("catalog.deleted", { name: brand.name }))).toBeVisible();
  expect(asked.filter((request) => request.startsWith("DELETE"))).toHaveLength(1);
});

test("two submits while a create is pending send a single request", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => { finish = resolve; });
  const asked = serve({ "/api/v1/tags": (_url, init) => init.method === "POST" ? pending : list([]) });
  showApp("/catalog?area=tags");
  click(t("catalog.add"));
  enterName("Synthetic Pending Tag");
  const form = nameInput().closest("form");
  if (!form) throw new Error("Expected the entry form");
  fireEvent.submit(form);
  fireEvent.submit(form);
  expect(asked.filter((request) => request.startsWith("POST"))).toEqual(["POST /api/v1/tags"]);
  finish(json({ ...tag, name: "Synthetic Pending Tag" }, 201));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
});

test("the reusable entry dialog saves without submitting the enclosing item form", async () => {
  const saved = { ...tag, name: "Item Form Tag" };
  serve({ "/api/v1/tags": () => json(saved, 201) });
  const outerSubmit = vi.fn();
  const onSaved = vi.fn();
  show(
    <form onSubmit={outerSubmit}>
      <EntryDialog kind="tags" onClose={vi.fn()} onSaved={onSaved} />
    </form>,
  );
  enterName(saved.name);
  click(t("catalog.save"));
  await waitFor(() => expect(onSaved).toHaveBeenCalledExactlyOnceWith(saved));
  expect(outerSubmit).not.toHaveBeenCalled();
});
