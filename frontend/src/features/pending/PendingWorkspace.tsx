import { PageTitle } from "../../app/PageTitle.tsx";
import { Notice } from "../../components/feedback.tsx";
import { type MessageKey, useI18n } from "../../i18n/i18n.ts";

/** The route and the frame of a workspace that Batch 04 builds. */
export function PendingWorkspace({ title }: { title: MessageKey }) {
  const { t } = useI18n();
  return (
    <>
      <PageTitle title={t(title)} />
      <Notice tone="info" title={t("pending.title")}>
        <p>{t("pending.text")}</p>
      </Notice>
    </>
  );
}
