import { type JSX, type SubmitEvent, useState } from "react";
import { createPortal } from "react-dom";
import { read, write } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import type { Brand, Entry } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { useWrite } from "../../api/useWrite.ts";
import { Button, Field, Input, Select } from "../../components/controls.tsx";
import { ErrorState, Notice } from "../../components/feedback.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { useI18n } from "../../i18n/i18n.ts";

export type EntryKind = "car-brands" | "manufacturers" | "tags";

// A reopened create dialog must check the name that was sent even if its draft was discarded.
const attemptedCreates = new Map<EntryKind, string>();
const whitespace = /\p{White_Space}+/gu;

function originOf(entry: Brand | Entry | undefined) {
  return entry && "origin_country_id" in entry ? entry.origin_country_id : null;
}

export function EntryDialog(props: { kind: EntryKind; entry?: Brand | Entry; onClose: () => void; onSaved?: (saved: Brand | Entry) => void }): JSX.Element {
  const { kind, entry, onClose, onSaved } = props;
  const { t, country } = useI18n();
  const [current, setCurrent] = useState(entry);
  const [name, setName] = useState(entry?.name ?? "");
  const [origin, setOrigin] = useState(originOf(entry));
  const [comparison, setComparison] = useState(false);
  const [missing, setMissing] = useState(false);
  const [checked, setChecked] = useState<{ name: string; found: Brand | Entry | undefined }>();
  const [readFailed, setReadFailed] = useState(false);
  const [discard, setDiscard] = useState(false);
  const isBrand = kind === "car-brands";
  const listPath = `/api/v1/${kind}` as const;
  const detailPath = `/api/v1/${kind}/{entry_id}` as const;
  const countries = useRead("catalog dialog countries", (signal) =>
    isBrand ? read("/api/v1/countries", { signal }).then(({ items }) => items) : Promise.resolve([]),
  );
  const storedOrigin = originOf(current);
  const cleanName = name.split(whitespace).filter(Boolean).join(" ");
  const changedName = cleanName !== (current?.name ?? "");
  const changedOrigin = isBrand && origin !== storedOrigin;
  const dirty = name !== (current?.name ?? "") || changedOrigin;
  const storedCountry = countries.data?.find(({ id }) => id === storedOrigin);

  const { state, run, readAgain, dismiss } = useWrite(`${kind} ${entry?.id ?? "new"}`, async () => {
    if (entry) {
      try {
        const saved = await read(detailPath, { path: { entry_id: String(entry.id) } });
        if (!changedName) setName(saved.name);
        if (!changedOrigin) setOrigin(originOf(saved));
        setCurrent(saved);
        setComparison(true);
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
        setMissing(true);
      }
    } else {
      const attempted = attemptedCreates.get(kind) ?? cleanName;
      const { items } = await read(listPath, {});
      setChecked({ name: attempted, found: items.find((item) => item.name === attempted) });
      attemptedCreates.delete(kind);
    }
  });

  const pending = state.status === "pending";
  const reading = state.status === "must_read" && state.reading;
  const duplicate = state.status === "failed" && state.error.code === "DUPLICATE_NAME";
  const badOrigin = state.status === "failed" && state.error.code === "REFERENCE_NOT_FOUND" && state.error.details.field === "origin_country_id";
  const alreadyStored = checked?.found !== undefined && checked.name === cleanName;
  const blocked = pending || state.status === "must_read" || missing || alreadyStored;
  const nameTooLong = /^.{101}/su.test(cleanName);
  const valid = Boolean(cleanName) && !nameTooLong && (!current || changedName || changedOrigin);

  const requestClose = () => {
    if (pending || reading) return;
    if (dirty) setDiscard(true);
    else onClose();
  };

  const save = async (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (blocked || !valid || discard) return;
    const saved = await run(async () => {
      if (!current) {
        attemptedCreates.set(kind, cleanName);
        return isBrand
          ? write("post", "/api/v1/car-brands", { body: { name: cleanName, origin_country_id: origin } })
          : write("post", `/api/v1/${kind}`, { body: { name: cleanName } });
      }
      const body = {
        expected_updated_at: current.updated_at,
        ...(changedName ? { name: cleanName } : {}),
        ...(changedOrigin ? { origin_country_id: origin } : {}),
      };
      return write("patch", detailPath, { path: { entry_id: String(current.id) }, body });
    });
    if (saved) {
      if (!current) attemptedCreates.delete(kind);
      onSaved?.(saved);
      onClose();
    }
  };

  // This dialog can open from inside the item form.
  return createPortal(
    <Dialog title={entry ? t("catalog.editTitle", { name: entry.name }) : t("catalog.add")} onClose={requestClose} locked={pending || reading}>
      <form className="stack" onSubmit={(event) => void save(event)}>
        <Field label={t("catalog.name")} required error={duplicate ? t("error.DUPLICATE_NAME") : nameTooLong ? t("catalog.nameTooLong") : undefined}>
          {(control) => (
            <Input
              {...control}
              value={name}
              readOnly={pending || reading}
              onChange={(event) => {
                setName(event.target.value);
                if (duplicate) dismiss();
              }}
            />
          )}
        </Field>
        {isBrand && (
          <Field label={t("catalog.origin")} error={badOrigin ? t("error.REFERENCE_NOT_FOUND") : undefined}>
            {(control) => (
              <Select
                {...control}
                choices={[
                  { value: "", label: t("unknown") },
                  ...(origin !== null && !countries.data?.some(({ id }) => id === origin)
                    ? [{ value: String(origin), label: countries.error ? t("state.readFailed") : t("state.loading") }]
                    : []),
                  ...(countries.data ?? []).map((item) => ({ value: String(item.id), label: country(item) })),
                ]}
                value={origin === null ? "" : String(origin)}
                disabled={pending || reading}
                onChange={(value) => {
                  setOrigin(value === "" ? null : Number(value));
                  if (badOrigin) dismiss();
                }}
              />
            )}
          </Field>
        )}
        {isBrand && countries.error && <ErrorState error={countries.error} onRetry={countries.reload} />}
        {comparison && current && (
          <div className="catalog-current" role="status">
            <strong>{t("catalog.current")}</strong>
            <dl className="facts">
              <dt>{t("catalog.name")}</dt>
              <dd>{current.name}</dd>
              {isBrand && <>
                <dt>{t("catalog.origin")}</dt>
                <dd>{storedOrigin === null ? t("unknown") : storedCountry ? country(storedCountry) : t(countries.error ? "state.readFailed" : "state.loading")}</dd>
              </>}
            </dl>
          </div>
        )}
        {checked && (
          <Notice tone="info" live>
            {checked.found ? t("catalog.foundName", { name: checked.found.name }) : t("catalog.missingName", { name: checked.name })}
            {checked.found && onSaved && (
              <Button onClick={() => {
                if (!checked.found) return;
                onSaved(checked.found);
                onClose();
              }}>{t("catalog.useExisting")}</Button>
            )}
          </Notice>
        )}
        {missing && <Notice tone="warning" live>{t("catalog.missing")}</Notice>}
        {readFailed && <Notice tone="error" live>{t("catalog.readFailed")}</Notice>}
        {!duplicate && !badOrigin && <WriteNotice state={state} onReadAgain={() => void readAgain().then((ok) => setReadFailed(!ok))} />}
        {discard ? (
          <div className="stack">
            <p role="status">{t("catalog.discardQuestion")}</p>
            <div className="dialog-actions">
              <Button onClick={() => setDiscard(false)}>{t("catalog.keepEditing")}</Button>
              <Button onClick={onClose}>{t("catalog.discard")}</Button>
            </div>
          </div>
        ) : (
          <div className="dialog-actions">
            <Button onClick={requestClose} disabled={pending || reading}>{t("cancel")}</Button>
            <Button type="submit" variant="primary" pending={pending} disabled={blocked || !valid}>{t("catalog.save")}</Button>
          </div>
        )}
      </form>
    </Dialog>,
    document.body,
  );
}
