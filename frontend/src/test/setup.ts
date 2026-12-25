import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import { resetReference } from "../api/reference.ts";

// jsdom does not open native dialogs. Focus, Escape and the backdrop are checked in a real browser (e2e/).
HTMLDialogElement.prototype.showModal = function showModal() {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close = function close() {
  this.removeAttribute("open");
};
window.scrollTo = () => undefined;
// No test may reach a server by accident.
globalThis.fetch = () => Promise.reject(new Error("fetch is not mocked"));

afterEach(() => {
  cleanup();
  localStorage.clear();
  resetReference();
});
