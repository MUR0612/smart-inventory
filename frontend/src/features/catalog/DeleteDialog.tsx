import { useState } from "react";
import { read, write } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import type { Entry } from "../../api/types.ts";
import { useWrite } from "../../api/useWrite.ts";
import { Button, Checkbox } from "../../components/controls.tsx";
import { Notice } from "../../components/feedback.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import type { EntryKind } from "./EntryDialog.tsx";

export function DeleteDialog({ kind, entry, onClose }: { kind: EntryKind; entry: Entry; onClose: (gone?: boolean) => void }) {
  const { t } = useI18n();
  const [current, setCurrent] = useState(entry);
  const [understood, setUnderstood] = useState(false);
  const [gone, setGone] = useState(false);
  const [readFailed, setReadFailed] = useState(false);
  const path = { entry_id: String(entry.id) };
  const detailPath = `/api/v1/${kind}/{entry_id}` as const;
  const tag = kind === "tags";
  const { state, run, readAgain } = useWrite(`${kind} ${entry.id}`, async () => {
    try {
      setCurrent(await read(detailPath, { path }));
      setUnderstood(false);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
      setGone(true);
    }
  });
  const pending = state.status === "pending";
  const mustRead = state.status === "must_read";
  const reading = mustRead && state.reading;
  const refused = state.status === "failed" && state.error.code === "REFERENCE_IN_USE";
  const serverCount = refused ? state.error.details.model_count : undefined;
  const count = refused ? serverCount : current.model_count;
  const inUse = !tag && (refused || current.model_count > 0);
  const canConfirm = !gone && !inUse && !mustRead;
  const close = () => onClose(gone);

  const remove = async () => {
    if (!canConfirm || (tag && !understood)) return;
    const deleted = await run(async () => {
      setUnderstood(false);
      const query = { expected_updated_at: current.updated_at, confirm: "true" } as const;
      if (tag) {
        await write("delete", "/api/v1/tags/{entry_id}", { path, query: { ...query, expected_model_count: current.model_count } });
      } else {
        await write("delete", `/api/v1/${kind}/{entry_id}`, { path, query });
      }
      return true;
    });
    if (deleted) setGone(true);
  };

  return (
    <Dialog title={t("catalog.deleteTitle", { name: current.name })} onClose={close} locked={pending || reading}>
      {gone ? (
        <Notice tone="success" live>
          {t("catalog.deleted", { name: current.name })}
        </Notice>
      ) : (
        <>
          {inUse && (
            <Notice tone="warning" live>
              {typeof count === "number" ? t("catalog.inUse", { name: current.name, count }) : t("catalog.inUseUnknownCount", { name: current.name })}
            </Notice>
          )}
          {tag && !mustRead && <p role="status">{t("catalog.tagImpact", { count: current.model_count })}</p>}
          {readFailed && <Notice tone="error" live>{t("catalog.readFailed")}</Notice>}
          {!refused && <WriteNotice state={state} onReadAgain={() => void readAgain().then((ok) => setReadFailed(!ok))} />}
          {canConfirm && tag && (
            <Checkbox label={t("confirm.understood")} checked={understood} onChange={setUnderstood} disabled={pending} />
          )}
          <div className="dialog-actions">
            {canConfirm && (
              <>
                <Button onClick={close} disabled={pending}>{t("cancel")}</Button>
                <Button variant="danger" disabled={tag && !understood} pending={pending} onClick={() => void remove()}>
                  {t("catalog.confirmDelete")}
                </Button>
              </>
            )}
          </div>
        </>
      )}
    </Dialog>
  );
}
