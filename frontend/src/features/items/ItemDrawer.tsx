import { Link } from "react-router";
import { detailPath } from "../../app/paths.ts";
import { CoverImage } from "../../components/CoverImage.tsx";
import { ErrorState, LoadingState } from "../../components/feedback.tsx";
import { LanguageSelect } from "../../components/LanguageSelect.tsx";
import { Drawer } from "../../components/overlays.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { StateFacts, SummaryFacts } from "./facts.tsx";
import { ItemActions } from "./ItemActions.tsx";
import { useItem } from "./useItem.ts";

/** The quick preview of every list. It reads the item itself, so it is never older than the list behind it. */
export function ItemDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useI18n();
  const { data, error, loading, reload } = useItem(id);
  return (
    <Drawer title={t("item.preview")} onClose={onClose}>
      {loading && !data && <LoadingState blocks={2} />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <>
          <CoverImage item={data} />
          <SummaryFacts item={data} />
          <StateFacts item={data} />
          <Link className="button primary" to={detailPath(id)}>
            {t("item.fullDetail")}
          </Link>
          <ItemActions item={data} onDeleted={onClose} />
        </>
      )}
      {/* The one in the header cannot be reached while the preview is open. */}
      <LanguageSelect className="language" />
    </Drawer>
  );
}
