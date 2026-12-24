import { useParams } from "react-router";
import { useGoBack } from "../../app/back.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { BackButton } from "./BackButton.tsx";
import { CoverEditor } from "./CoverEditor.tsx";
import { ModelFacts, StateFacts, VehicleFacts } from "./facts.tsx";
import { ItemActions } from "./ItemActions.tsx";
import { useItem } from "./useItem.ts";

export function ItemPage() {
  const { t } = useI18n();
  const { id = "" } = useParams();
  const leave = useGoBack("/collection");
  const { data, error, loading, reload } = useItem(id);
  const title = data ? `${data.car_brand.name} ${data.model_name}` : t("page.detail");
  return (
    <>
      <PageTitle title={title}>
        <BackButton to="/collection" label={t("item.back")} />
      </PageTitle>
      {loading && !data && <LoadingState blocks={2} />}
      {error?.code === "MODEL_NOT_FOUND" ? <Notice tone="warning">{t("error.MODEL_NOT_FOUND")}</Notice> : error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <>
          <ItemActions item={data} onDeleted={leave} />
          <div className="detail">
            <CoverEditor key={id} item={data} />
            <div className="stack">
              <section className="section">
                <h2>{t("item.state")}</h2>
                <StateFacts item={data} />
              </section>
              <section className="section">
                <h2>{t("item.vehicle")}</h2>
                <VehicleFacts item={data} />
              </section>
              <section className="section">
                <h2>{t("item.model")}</h2>
                <ModelFacts item={data} />
              </section>
            </div>
          </div>
        </>
      )}
    </>
  );
}
