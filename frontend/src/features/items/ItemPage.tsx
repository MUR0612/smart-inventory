import { useState } from "react";
import { useParams } from "react-router";
import { useGoBack } from "../../app/back.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { Button } from "../../components/controls.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { BackButton } from "./BackButton.tsx";
import { CoverEditor } from "./CoverEditor.tsx";
import { emptyFields, Figures, ModelFacts, TagsAndNotes, VehicleFacts } from "./facts.tsx";
import { ItemActions } from "./ItemActions.tsx";
import { useItem } from "./useItem.ts";

export function ItemPage() {
  const { t, date } = useI18n();
  const [all, setAll] = useState(false);
  const { id = "" } = useParams();
  const leave = useGoBack("/collection");
  const { data, error, loading, reload } = useItem(id);
  const empty = data && emptyFields(data);
  const hide = !all && empty ? empty : undefined;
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
          <ItemActions item={data} onDeleted={leave} menu />
          <div className="detail">
            <CoverEditor key={id} item={data} />
            <div className="stack">
              <Figures item={data} />
              <div className="detail-columns">
                <section className="section">
                  <h2>{t("item.vehicle")}</h2>
                  <VehicleFacts item={data} hide={hide} />
                </section>
                <section className="section">
                  <h2>{t("item.model")}</h2>
                  <ModelFacts item={data} hide={hide} />
                </section>
              </div>
              {(!hide?.has("field.tags") || !hide.has("field.notes")) && <TagsAndNotes item={data} hide={hide} />}
              <div className="row detail-foot">
                {!!empty?.size && (
                  <Button aria-expanded={all} onClick={() => setAll(!all)}>
                    {all ? t("item.hideEmpty") : t("item.showEmpty", { count: empty.size })}
                  </Button>
                )}
                <span>{`${t("field.created")} ${date(data.created_at)}`}</span>
                <span>{`${t("field.updated")} ${date(data.updated_at)}`}</span>
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}
