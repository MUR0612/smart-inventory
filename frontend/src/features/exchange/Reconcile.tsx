import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { type ApiError, toApiError } from "../../api/errors.ts";
import { useRead } from "../../api/useRead.ts";
import { Button, Checkbox } from "../../components/controls.tsx";
import { Badge, ErrorState, LoadingState, Notice } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { valueText } from "./importState.ts";
import { PagedTable } from "./PreviewRows.tsx";
import { reconcile, type Reconciled, sameEvidence } from "./reconcile.ts";
import { setUnresolved, type Unresolved } from "./unresolved.ts";

const FINDINGS = ["stored", "before", "unclear"] as const;

/**
 * Shows what the collection says about an import without an answer. Nothing can be imported before every row is found as
 * the import would have stored it, the user has confirmed it, and a last reading has found the same items again.
 */
export function Reconcile({ unresolved }: { unresolved: Unresolved }) {
  const { t, number } = useI18n();
  const [checked, setChecked] = useState<Reconciled | null>(null);
  const [finishing, setFinishing] = useState(false);
  const [failed, setFailed] = useState<ApiError | null>(null);
  const [moved, setMoved] = useState(false);
  const { data, error, loading, reload } = useRead(`reconcile ${unresolved.file} ${unresolved.since}`, (signal) => reconcile(unresolved, signal));
  const page = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    page.current = controller;
    return () => controller.abort();
  }, []);
  const clear = data !== undefined && data.conclusion === "stored";
  const agreed = clear && checked === data;
  const again = () => {
    setFailed(null);
    setMoved(false);
    setChecked(null);
    reload();
  };
  const finish = async () => {
    const signal = page.current?.signal;
    if (!agreed || !signal) return;
    setFinishing(true);
    setFailed(null);
    try {
      const last = await reconcile(unresolved, signal);
      if (signal.aborted) return;
      if (sameEvidence(last, data)) {
        setUnresolved(null);
        return;
      }
      setMoved(true);
      setChecked(null);
      reload();
    } catch (reason) {
      if (signal.aborted) return;
      setFailed(toApiError(reason));
      setChecked(null);
    }
    setFinishing(false);
  };
  return (
    <section className="stack">
      <h2>{t("exchange.reconcile")}</h2>
      <Notice tone="warning" live>
        <p>{t("exchange.unknownConsumed")}</p>
        <p>{t("exchange.reconcileText", { name: unresolved.file, strategy: t(`exchange.${unresolved.strategy}`), count: unresolved.rows.length })}</p>
      </Notice>
      {!data && loading && <LoadingState />}
      {error && <ErrorState error={error} onRetry={again} />}
      {failed && <ErrorState error={failed} onRetry={again} />}
      {moved && <Notice tone="warning" live>{t("exchange.reconcileMoved")}</Notice>}
      {data && (
        <>
          <Notice tone={clear ? "info" : "warning"} title={t(`exchange.conclusion.${data.conclusion}`)} live>
            <p>{t(`exchange.next.${data.conclusion}`)}</p>
          </Notice>
          <ul className="row plain">
            {FINDINGS.map((finding) => (
              <li key={finding}>
                <Badge>
                  {t(`exchange.finding.${finding}`)} {number(data.rows.filter((one) => one.finding === finding).length)}
                </Badge>
              </li>
            ))}
          </ul>
          <PagedTable
            label={t("exchange.reconcile")}
            rows={data.rows}
            rowKey={({ row }) => row.row}
            columns={[
              { key: "row", label: t("exchange.row"), width: 8, cell: ({ row }) => row.row },
              { key: "model", label: t("field.model_name"), cell: ({ row, item }) => (item ? <Link to={`/models/${item.id}`}>{item.model_name}</Link> : valueText(row.values.model_name)) },
              { key: "file", label: t("exchange.reconcileFile"), cell: ({ row }) => `${valueText(row.values.owned_quantity)} / ${valueText(row.values.preorder_quantity)}` },
              { key: "now", label: t("exchange.reconcileNow"), cell: ({ item }) => (item ? `${number(item.collection.owned_quantity)} / ${number(item.collection.preorder_quantity)}` : "—") },
              { key: "finding", label: t("exchange.reconcileResult"), cell: ({ finding }) => t(`exchange.finding.${finding}`) },
            ]}
          />
          {clear && <Checkbox label={t("exchange.reconcileChecked")} checked={agreed} disabled={finishing || loading} onChange={(on) => setChecked(on ? data : null)} />}
        </>
      )}
      <div className="row">
        <Button pending={loading && data !== undefined} disabled={finishing} onClick={again}>
          {t("write.readAgain")}
        </Button>
        <Button variant="primary" pending={finishing} disabled={!agreed || loading} onClick={() => void finish()}>
          {t("exchange.reconcileDone")}
        </Button>
      </div>
    </section>
  );
}
