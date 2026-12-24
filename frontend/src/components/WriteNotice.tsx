import type { WriteState } from "../api/useWrite.ts";
import { failureKind } from "../api/errors.ts";
import { useI18n } from "../i18n/i18n.ts";
import { Button } from "./controls.tsx";
import { Notice } from "./feedback.tsx";

interface WriteNoticeProps {
  state: WriteState;
  onReadAgain: () => void;
  /** Makes a new preview after CONFIRMATION_MISMATCH. */
  onPreviewAgain?: () => void;
}

/** The result of a write in words, and the one step that is safe next. It never offers to send again. */
export function WriteNotice({ state, onReadAgain, onPreviewAgain }: WriteNoticeProps) {
  const { t, error: explain } = useI18n();
  if (state.status === "idle") return null;
  if (state.status === "pending") return <p role="status">{t("write.pending")}</p>;
  if (state.status === "success") {
    return (
      <Notice tone="success" live>
        {t("write.success")}
      </Notice>
    );
  }
  if (state.status === "must_read") {
    const conflict = failureKind(state.error) === "conflict";
    return (
      <Notice tone="warning" title={t(conflict ? "write.conflictTitle" : "write.unknownTitle")} live>
        <p>{t(conflict ? "write.conflictText" : "write.unknownText")}</p>
        <Button pending={state.reading} onClick={onReadAgain}>
          {t("write.readAgain")}
        </Button>
      </Notice>
    );
  }
  const { error } = state;
  if (failureKind(error) === "confirmation") {
    return (
      <Notice tone="warning" title={t("write.confirmationTitle")} live>
        <p>{t("write.confirmationText")}</p>
        {onPreviewAgain && <Button onClick={onPreviewAgain}>{t("write.confirmationTitle")}</Button>}
      </Notice>
    );
  }
  return (
    <Notice tone="error" title={t("write.failedTitle")} live>
      <p>{explain(error)}</p>
    </Notice>
  );
}
