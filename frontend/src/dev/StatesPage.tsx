import { useCallback, useState } from "react";
import { ApiError } from "../api/errors.ts";
import { useWrite } from "../api/useWrite.ts";
import { PageTitle } from "../app/PageTitle.tsx";
import { Button, Checkbox, Field, Input, RadioGroup } from "../components/controls.tsx";
import { EmptyState, ErrorState, ErrorSummary, LoadingState } from "../components/feedback.tsx";
import { ConfirmDialog } from "../components/overlays.tsx";
import { WriteNotice } from "../components/WriteNotice.tsx";
import { useI18n } from "../i18n/i18n.ts";

const RESULTS = {
  success: null,
  validation: new ApiError("VALIDATION_ERROR", 422, "not_committed"),
  conflict: new ApiError("STALE_DATA_VERSION", 409, "not_committed", { current_revision: "8" }),
  confirmation: new ApiError("CONFIRMATION_MISMATCH", 409, "not_committed"),
  unknown: new ApiError("DATABASE_UNAVAILABLE", 503, "unknown"),
};
type Result = keyof typeof RESULTS;

/** Development server only (/dev/states). Simulated results: this page sends nothing and proves nothing about the API. */
export function StatesPage() {
  const { t } = useI18n();
  const [result, setResult] = useState<Result>("success");
  const [asking, setAsking] = useState(false);
  const [name, setName] = useState("");
  const [kept, setKept] = useState(true);
  const { state, run, readAgain, dismiss } = useWrite("sample", useCallback(() => new Promise((done) => setTimeout(done, 600)), []));
  const send = async () => {
    await run(async () => {
      await new Promise((done) => setTimeout(done, 900));
      const error = RESULTS[result];
      if (error) throw error;
    });
    setAsking(false);
  };
  const invalid = name.trim() === "";
  return (
    <>
      <PageTitle title="Shared states (simulated)" />
      <section className="section">
        <RadioGroup
          label="Result of the next write"
          value={result}
          choices={(Object.keys(RESULTS) as Result[]).map((value) => ({ value, label: value }))}
          onChange={setResult}
        />
        <div className="row">
          <Button variant="primary" disabled={state.status === "must_read"} onClick={() => setAsking(true)}>
            {t("confirm")}
          </Button>
          <Button variant="link" onClick={dismiss}>
            {t("close")}
          </Button>
        </div>
        {!asking && <WriteNotice state={state} onReadAgain={() => void readAgain()} onPreviewAgain={dismiss} />}
      </section>
      <section className="section">
        <ErrorSummary problems={invalid ? [{ id: "sample-name", label: t("field.model_name"), message: t("required") }] : []} />
        <Field label={t("field.model_name")} required error={invalid ? t("required") : undefined}>
          {(control) => <Input {...control} id="sample-name" aria-label={t("field.model_name")} value={name} onChange={(event) => setName(event.target.value)} />}
        </Field>
        <Checkbox asSwitch label={t("field.wishlist")} checked={kept} onChange={setKept} />
      </section>
      <section className="section">
        <LoadingState />
        <EmptyState title={t("state.emptyTitle")}>{t("state.emptyText")}</EmptyState>
        <ErrorState error={new ApiError("NETWORK_ERROR", 0, "not_committed")} onRetry={dismiss} />
      </section>
      {asking && (
        <ConfirmDialog
          title={t("confirm")}
          confirmLabel={t("confirm")}
          acknowledge
          pending={state.status === "pending"}
          onConfirm={() => void send()}
          onCancel={() => setAsking(false)}
        >
          <p>1 → 0</p>
        </ConfirmDialog>
      )}
    </>
  );
}
