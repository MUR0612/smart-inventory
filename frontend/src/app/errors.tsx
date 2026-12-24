import { Link } from "react-router";
import { Button } from "../components/controls.tsx";
import { Notice } from "../components/feedback.tsx";
import { useI18n } from "../i18n/i18n.ts";
import { PageTitle } from "./PageTitle.tsx";

export function NotFoundPage() {
  const { t } = useI18n();
  return (
    <>
      <PageTitle title={t("page.notFound")} />
      <div className="page-state">
        <p className="muted">{t("notFound.text")}</p>
        <Link className="button" to="/">
          {t("notFound.back")}
        </Link>
      </div>
    </>
  );
}

/** For a mistake in the program. What it was goes to the console of the browser, without data of the collection. */
export function CrashPage() {
  const { t } = useI18n();
  return (
    <main className="main stack">
      <PageTitle title={t("state.crashTitle")} />
      <Notice tone="error" live>
        <p>{t("state.crashText")}</p>
        <Button onClick={() => window.location.reload()}>{t("state.reloadPage")}</Button>
      </Notice>
    </main>
  );
}
