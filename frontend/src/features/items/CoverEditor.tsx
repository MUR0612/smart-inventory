import { useRef, useState } from "react";
import { write } from "../../api/client.ts";
import type { ApiError } from "../../api/errors.ts";
import type { Item } from "../../api/types.ts";
import { Button } from "../../components/controls.tsx";
import { CoverImage } from "../../components/CoverImage.tsx";
import { Notice } from "../../components/feedback.tsx";
import { ConfirmDialog } from "../../components/overlays.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { type I18n, type MessageKey, useI18n } from "../../i18n/i18n.ts";
import { ItemWriteNotice, mayBeDone } from "./ItemWriteNotice.tsx";
import { useItemWrite } from "./useItemWrite.ts";

export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;
const MAX_BYTES = 20 * 1024 * 1024;

/** What can be seen before sending. The server looks at the content and decides. */
export function photoProblem(file: File): MessageKey | null {
  if (/\.hei[cf]$/i.test(file.name) || /^image\/hei[cf]/.test(file.type)) return "photo.heic";
  if (!PHOTO_TYPES.some((type) => type === file.type)) return "photo.type";
  return file.size > MAX_BYTES ? "photo.size" : null;
}

function refusalText({ t, error: explain }: I18n, error: ApiError): string {
  if (error.code === "UNSUPPORTED_FILE_TYPE") return t("photo.type");
  if (error.code === "FILE_TOO_LARGE" || error.code === "PAYLOAD_TOO_LARGE") return t("photo.size");
  if (error.code === "INVALID_IMAGE") {
    const { reason } = error.details;
    if (reason === "unreadable" || reason === "too_many_pixels" || reason === "animated") return t(`photo.${reason}`);
  }
  return explain(error);
}

interface PhotoPickerProps {
  file: File | null;
  onPick: (file: File | null) => void;
  disabled?: boolean;
  /** Names the button: add, replace or another one. */
  label: string;
}

/** Chooses a file and says what is wrong with it. It sends nothing. */
export function PhotoPicker({ file, onPick, disabled = false, label }: PhotoPickerProps) {
  const { t, number } = useI18n();
  const input = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState<MessageKey | null>(null);
  return (
    <div className="stack tight">
      <div className="row">
        <Button disabled={disabled} onClick={() => input.current?.click()}>
          {label}
        </Button>
        {file && (
          <>
            <span className="file-name">
              {file.name} ({number(Math.ceil(file.size / 1024))} KB)
            </span>
            <Button variant="link" disabled={disabled} onClick={() => onPick(null)}>
              {t("photo.discard")}
            </Button>
          </>
        )}
      </div>
      <input
        ref={input}
        type="file"
        hidden
        aria-label={label}
        accept={PHOTO_TYPES.join(",")}
        onChange={(event) => {
          const chosen = event.target.files?.[0];
          event.target.value = ""; // the same file can be chosen again
          if (!chosen) return;
          const wrong = photoProblem(chosen);
          setProblem(wrong);
          onPick(wrong ? null : chosen);
        }}
      />
      {problem && (
        <Notice tone="error" live>
          <p>{t(problem)}</p>
        </Notice>
      )}
      <p className="muted small">{t("photo.rules")}</p>
    </div>
  );
}

export function sendCover(item: Item, file: File): Promise<Item> {
  return write("put", "/api/v1/models/{model_id}/cover", { path: { model_id: item.id }, query: { expected_revision: item.revision }, body: file });
}

interface CoverEditorProps {
  item: Item;
  /** A photo that was chosen before the item existed and still has to be sent. */
  waiting?: File | null;
  onSaved?: () => void;
}

/** The photo of one item: add, replace, remove. The item itself is saved already, whatever happens here. */
export function CoverEditor({ item, waiting = null, onSaved }: CoverEditorProps) {
  const i18n = useI18n();
  const { t } = i18n;
  const announce = useToast();
  const itemWrite = useItemWrite(item.id);
  const [file, setFile] = useState<File | null>(waiting);
  const [removing, setRemoving] = useState(false);
  const { state } = itemWrite;
  const pending = state.status === "pending";
  const upload = async () => {
    if (!file) return;
    if (!(await itemWrite.run(item.revision, () => sendCover(item, file)))) return;
    setFile(null);
    announce("success", t("photo.saved"));
    onSaved?.();
  };
  const remove = async () => {
    const done = await itemWrite.run(item.revision, () =>
      write("delete", "/api/v1/models/{model_id}/cover", { path: { model_id: item.id }, query: { expected_revision: item.revision, confirm: "true" } }),
    );
    setRemoving(false);
    if (done) announce("success", t("photo.removed"));
  };
  const refused = state.status === "failed" && (
    <Notice tone="error" title={t("photo.failedTitle")} live>
      <p>{refusalText(i18n, state.error)}</p>
      <p>{t(item.cover ? "photo.unchanged" : "photo.stillNone")}</p>
    </Notice>
  );
  return (
    <div className="stack tight">
      <CoverImage item={item} />
      <PhotoPicker
        file={file}
        onPick={(next) => {
          setFile(next);
          itemWrite.dismiss();
        }}
        disabled={pending}
        label={t(item.cover ? "photo.replace" : "photo.add")}
      />
      {!removing && <ItemWriteNotice write={itemWrite} refused={refused} />}
      <div className="row">
        {file &&
          (mayBeDone(itemWrite) ? (
            <Button onClick={itemWrite.goOn}>{t("found.again")}</Button>
          ) : (
            <Button variant="primary" pending={pending} disabled={state.status === "must_read"} onClick={() => void upload()}>
              {t("photo.upload")}
            </Button>
          ))}
        {item.cover && !file && (
          <Button variant="danger" disabled={pending || state.status === "must_read"} onClick={() => setRemoving(true)}>
            {t("photo.remove")}
          </Button>
        )}
      </div>
      {removing && (
        <ConfirmDialog title={t("photo.remove")} confirmLabel={t("photo.remove")} danger pending={pending} onConfirm={() => void remove()} onCancel={() => setRemoving(false)}>
          <p>{t("photo.removeText")}</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
