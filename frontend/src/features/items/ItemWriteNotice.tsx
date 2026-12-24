import type { ReactNode } from "react";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import type { ItemWrite } from "./useItemWrite.ts";

interface ItemWriteNoticeProps {
  write: ItemWrite;
  onPreviewAgain?: () => void;
  /** Replaces the plain refusal, for example for duplicates that have their own explanation. */
  refused?: ReactNode;
}

/** The state of a write of one item and, after reading again, what the stored item says about it. */
export function ItemWriteNotice({ write, onPreviewAgain, refused }: ItemWriteNoticeProps) {
  const { t } = useI18n();
  const { state, found } = write;
  // Success is told by a toast, and pending by the button.
  if (state.status === "failed" && refused) return refused;
  if (state.status === "failed" || state.status === "must_read")
    return <WriteNotice state={state} onReadAgain={() => void write.readAgain()} {...(onPreviewAgain ? { onPreviewAgain } : {})} />;
  if (!found) return null;
  return (
    <Notice tone={found.item === "same" ? "info" : "warning"} title={t("found.title")} live>
      <p>{t(found.item === "gone" ? "found.gone" : found.after === "conflict" ? "found.conflict" : `found.${found.item}`)}</p>
    </Notice>
  );
}

/** The last write has probably taken effect: doing it again needs a decision, not just the same button. */
export function mayBeDone({ found }: ItemWrite): boolean {
  return found?.after === "unknown" && found.item === "changed";
}
