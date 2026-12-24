import { Link, useLocation, useNavigate, useParams } from "react-router";
import { PageTitle } from "../../app/PageTitle.tsx";
import { Button } from "../../components/controls.tsx";
import { CoverImage } from "../../components/CoverImage.tsx";
import { ErrorState, LoadingState } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { ModelFacts, StateFacts, VehicleFacts } from "./facts.tsx";
import { useItem } from "./ItemDrawer.tsx";

export function ItemPage() {
  const { t } = useI18n();
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { key } = useLocation();
  const { data, error, loading, reload } = useItem(id);
  const title = data ? `${data.car_brand.name} ${data.model_name}` : t("page.detail");
  return (
    <>
      <PageTitle title={title}>
        {key === "default" ? (
          <Link className="button" to="/collection">
            {t("item.back")}
          </Link>
        ) : (
          // Back in the history, so that the list keeps its page, filters and position.
          <Button onClick={() => void navigate(-1)}>{t("item.back")}</Button>
        )}
      </PageTitle>
      {loading && !data && <LoadingState blocks={2} />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <div className="detail">
          <CoverImage item={data} />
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
      )}
    </>
  );
}
