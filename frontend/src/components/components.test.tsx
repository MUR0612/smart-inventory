import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/errors.ts";
import type { WriteState } from "../api/useWrite.ts";
import { item, show } from "../test/helpers.tsx";
import { abbreviation, BrandMark } from "./BrandMark.tsx";
import { Button, Field, Input } from "./controls.tsx";
import { CoverImage, paintOf } from "./CoverImage.tsx";
import { ErrorSummary } from "./feedback.tsx";
import { ConfirmDialog } from "./overlays.tsx";
import { Tabs } from "./Tabs.tsx";
import { WriteNotice } from "./WriteNotice.tsx";

const failed = (code: string, outcome: "unknown" | "not_committed", status: "failed" | "must_read"): WriteState =>
  status === "failed" ? { status, error: new ApiError(code, 409, outcome) } : { status, error: new ApiError(code, 409, outcome), reading: false };

describe("Button", () => {
  it("does nothing while pending, but keeps the focus", async () => {
    const press = vi.fn();
    show(<Button pending onClick={press}>x</Button>);
    const button = screen.getByRole("button", { name: "處理中…" });
    button.focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.click(button);
    expect(press).not.toHaveBeenCalled();
    expect(button).toHaveFocus();
  });
});

describe("Field", () => {
  it("ties its error to the control", () => {
    show(
      <Field label="車款名稱" required hint="hint" error="不可空白">
        {(control) => <Input {...control} />}
      </Field>,
    );
    const input = screen.getByRole("textbox", { name: /車款名稱/ });
    expect(input).toBeInvalid();
    expect(input).toHaveAccessibleDescription("hint ⚠ 不可空白");
  });
  it("is reached from the summary of errors", async () => {
    show(
      <>
        <ErrorSummary problems={[{ id: "name", label: "車款名稱", message: "必填" }]} />
        <input id="name" />
      </>,
    );
    await userEvent.click(screen.getByRole("link", { name: "車款名稱：必填" }));
    expect(document.getElementById("name")).toHaveFocus();
  });
});

describe("Tabs", () => {
  it("moves with the arrow keys and wraps around", async () => {
    function Sample() {
      const [value, setValue] = useState<"a" | "b" | "c">("a");
      return (
        <Tabs label="t" value={value} onChange={setValue} tabs={[{ value: "a", label: "A" }, { value: "b", label: "B" }, { value: "c", label: "C" }]}>
          panel {value}
        </Tabs>
      );
    }
    render(<Sample />);
    screen.getByRole("tab", { name: "A" }).focus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "C", selected: true })).toHaveFocus();
    await userEvent.keyboard("{Home}{ArrowRight}");
    expect(screen.getByRole("tabpanel", { name: "B" })).toHaveTextContent("panel b");
  });
});

describe("ConfirmDialog", () => {
  it("asks for the tick first and cannot be left while it works", async () => {
    const confirm = vi.fn();
    const cancel = vi.fn();
    const dialog = (pending: boolean) => (
      <ConfirmDialog title="刪除" confirmLabel="刪除" acknowledge pending={pending} onConfirm={confirm} onCancel={cancel}>
        2 → 0
      </ConfirmDialog>
    );
    show(dialog(false));
    await userEvent.click(screen.getByRole("button", { name: "刪除" }));
    expect(confirm).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "刪除" }));
    expect(confirm).toHaveBeenCalledTimes(1);
  });
  it("ignores Escape while a write runs", () => {
    const cancel = vi.fn();
    show(
      <ConfirmDialog title="x" confirmLabel="x" pending onConfirm={vi.fn()} onCancel={cancel}>
        y
      </ConfirmDialog>,
    );
    fireEvent(screen.getByRole("alertdialog"), new Event("cancel", { cancelable: true }));
    expect(cancel).not.toHaveBeenCalled();
  });
});

describe("WriteNotice", () => {
  it.each([
    ["DATABASE_UNAVAILABLE", "unknown", "無法確認是否已儲存"],
    ["STALE_DATA_VERSION", "not_committed", "資料已在其他地方更新"],
  ] as const)("%s offers to read, never to send again", async (code, outcome, title) => {
    const again = vi.fn();
    show(<WriteNotice state={failed(code, outcome, "must_read")} onReadAgain={again} />);
    expect(screen.getByRole("alert")).toHaveTextContent(title);
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual(["讀取目前資料"]);
    await userEvent.click(buttons[0] as HTMLElement);
    expect(again).toHaveBeenCalledTimes(1);
  });
  it("asks for a new preview after a mismatch and explains other refusals", () => {
    const { unmount } = show(
      <WriteNotice state={failed("CONFIRMATION_MISMATCH", "not_committed", "failed")} onReadAgain={vi.fn()} onPreviewAgain={vi.fn()} />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("需要重新預覽並確認");
    unmount();
    show(<WriteNotice state={failed("REFERENCE_IN_USE", "not_committed", "failed")} onReadAgain={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("仍有模型使用這筆資料，不能刪除。");
  });
});

describe("pictures", () => {
  const cover = { digest: "a".repeat(64), width: 1280, height: 960 };
  it("shows the plate when a photo cannot be read, and tries again when the photo changes", async () => {
    const other = "b".repeat(64);
    function Sample() {
      const [digest, setDigest] = useState(cover.digest);
      return (
        <>
          <CoverImage item={item("7", { cover: { ...cover, digest } })} />
          <button onClick={() => setDigest(other)}>change</button>
        </>
      );
    }
    show(<Sample />);
    const picture = screen.getByRole("img", { name: /RX-7 Spirit R Type A 最終生產紀念仕様/ });
    expect(picture).toHaveAttribute("src", `/api/v1/models/7/cover?v=${cover.digest}`);
    fireEvent.error(picture);
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByText(/照片讀取失敗/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "change" }));
    expect(screen.getByRole("img")).toHaveAttribute("src", `/api/v1/models/7/cover?v=${other}`);
  });
  it("says that there is no photo", () => {
    show(<CoverImage item={item("7")} />);
    expect(screen.getByText("尚未設定照片")).toBeVisible();
  });
  it("shows letters without a logo or with a broken one", () => {
    const { container } = render(<BrandMark name="Liberty Walk" logo="/missing.svg" />);
    fireEvent.error(container.querySelector("img") as HTMLElement);
    expect(container).toHaveTextContent("LW");
    expect([abbreviation("Nissan"), abbreviation("日産"), abbreviation("RE Amemiya"), abbreviation("  ")]).toEqual(["NI", "日産", "RA", ""]);
  });
  it("knows the usual words for a colour and leaves the rest silver", () => {
    expect([paintOf("藍"), paintOf("Championship White"), paintOf("mint"), paintOf(null)]).toEqual(["blue", "white", undefined, undefined]);
  });
});
