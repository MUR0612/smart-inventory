import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useBlocker } from "react-router";
import { read, write } from "../../api/client.ts";
import { ApiError, toApiError } from "../../api/errors.ts";
import { useWrite } from "../../api/useWrite.ts";
import { Button, Checkbox } from "../../components/controls.tsx";
import { Notice } from "../../components/feedback.tsx";
import { ConfirmDialog } from "../../components/overlays.tsx";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import {
  carryMapping, codeText, COMMIT, initialRequest, isEnded, moveSource, type Preview, PREVIEW, type Request, type Result,
  type RowChoice, sampleHeaders, selectable, SESSION, type Session, statuses, valueText,
} from "./importState.ts";
import { ImportCompletion } from "./ImportCompletion.tsx";
import { NamesStep } from "./NamesStep.tsx";
import { ImportResult, PagedTable, PreviewRows, PreviewSummary, StrategyOptions } from "./PreviewRows.tsx";
import { Reconcile } from "./Reconcile.tsx";
import { ExchangeError, MappingStep, SourceStep } from "./SourceSteps.tsx";
import { sessionStart, setUnresolved, unresolvedElsewhere, useUnresolved, useUnresolvedElsewhere } from "./unresolved.ts";

const headings = ["exchange.file", "exchange.mapping", "exchange.names", "exchange.previewStep", "exchange.confirmStep"] as const;
type Step = 0 | 1 | 2 | 3 | 4;
type SessionStatus = "open" | "checkCollection";

export function ImportWizard() {
  const { t, date } = useI18n();
  const [step, setStep] = useState<Step>(0);
  const [file, setFile] = useState<File | null>(null);
  const [reuseSource, setReuseSource] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [request, setRequest] = useState<Request>(initialRequest);
  const [serverHeaders, setServerHeaders] = useState<string[] | null>(null);
  const [shown, setShown] = useState<{ generation: number; preview: Preview } | null>(null);
  const [fresh, setFresh] = useState(false);
  const [selection, setSelection] = useState<Set<number>>(new Set());
  const [result, setResult] = useState<Result | null>(null);
  const [operation, setOperation] = useState<"upload" | "cancel" | null>(null);
  const working = useRef(false);
  const generation = useRef(0);
  const rememberedHeaders = useRef<string[]>([]);
  const heading = useRef<HTMLHeadingElement>(null);
  const [previewing, setPreviewing] = useState(false);
  const [problem, setProblem] = useState<ApiError | null>(null);
  const [readProblem, setReadProblem] = useState<ApiError | null>(null);
  const [resolution, setResolution] = useState<SessionStatus | null>(null);
  const [confirm, setConfirm] = useState(false);

  const unresolved = useUnresolved();
  const blocked = useUnresolvedElsewhere();
  const sessionId = session?.session_id;
  const preview = shown?.preview;
  const active = !result && (Boolean(session) || Boolean(file) || operation !== null);
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    active && (currentLocation.pathname !== nextLocation.pathname || new URLSearchParams(nextLocation.search).get("area") === "export"),
  );
  useEffect(() => {
    if (!active) return;
    const ask = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [active]);

  const place = result ? "result" : String(step);
  const lastPlace = useRef(place);
  useEffect(() => {
    // Opening the page leaves the focus on its title.
    if (lastPlace.current !== place) heading.current?.focus();
    lastPlace.current = place;
  }, [place]);

  const invalidate = useCallback(() => {
    generation.current += 1;
    setPreviewing(false);
    setFresh(false);
    setSelection(new Set());
    setConfirm(false);
  }, []);

  const dropSession = useCallback((keepFile = false) => {
    invalidate();
    setSession(null);
    setServerHeaders(null);
    setShown(null);
    setReuseSource(keepFile);
    if (!keepFile) {
      setFile(null);
      setRequest((current) => ({ ...current, rows: [] }));
    }
    setStep(0);
  }, [invalidate]);

  function startOver() {
    dropSession();
    setRequest(initialRequest);
    rememberedHeaders.current = [];
    setResult(null);
    setProblem(null);
    setResolution(null);
    setReadProblem(null);
  }

  const commit = useWrite(`import ${sessionId ?? ""}`, async () => {
    if (!sessionId) return;
    setReadProblem(null);
    try {
      const current = await read(SESSION, { path: { session_id: sessionId } });
      if (current.session_id !== sessionId) throw new ApiError("INVALID_RESPONSE", 200, "not_committed");
      invalidate();
      setResolution("open");
      setStep(3);
    } catch (error) {
      const refusal = toApiError(error);
      if (isEnded(refusal)) {
        // Whatever ended the session, the import may be stored. Reconcile takes over.
        dropSession();
        return;
      }
      setReadProblem(refusal);
      throw refusal;
    }
  });

  const writing = commit.state.status === "pending";
  const needsRead = commit.state.status === "must_read";
  useEffect(() => {
    if (!session || writing || needsRead || result) return;
    const timer = window.setTimeout(() => {
      setProblem(new ApiError("IMPORT_SESSION_EXPIRED", 410, "not_committed"));
      dropSession(true);
    }, Math.max(0, Date.parse(session.expires_at) - Date.now()));
    return () => window.clearTimeout(timer);
  }, [session, writing, needsRead, result, dropSession]);

  async function upload() {
    if (!file || working.current) return;
    working.current = true;
    setOperation("upload");
    setProblem(null);
    setResolution(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const uploaded = await write("post", "/api/v1/imports/sessions", { body: form });
      const sheet = uploaded.sheets.find(({ name }) => name === request.sheet);
      const next = {
        ...request, sheet: sheet?.name ?? uploaded.default_sheet,
        header_row: sheet && (sheet.first_rows[request.header_row - 1]?.some(Boolean) || request.header_row > sheet.first_rows.length)
          ? request.header_row : 1,
      };
      const headers = sampleHeaders(uploaded, next);
      if (!reuseSource) {
        setRequest({ ...next, mapping: carryMapping(request.mapping, rememberedHeaders.current, headers) });
        rememberedHeaders.current = headers;
      } else {
        setServerHeaders(rememberedHeaders.current);
      }
      setSession(uploaded);
    } catch (error) {
      setProblem(toApiError(error));
    } finally {
      setOperation(null);
      working.current = false;
    }
  }

  async function cancel(leaving = false) {
    if (working.current || writing) return;
    working.current = true;
    setOperation("cancel");
    try {
      if (sessionId) await write("delete", SESSION, { path: { session_id: sessionId } });
    } catch (error) {
      const refusal = toApiError(error);
      if (!isEnded(refusal)) {
        setProblem(refusal);
        if (leaving && blocker.state === "blocked") blocker.reset();
        return;
      }
    } finally {
      setOperation(null);
      working.current = false;
    }
    startOver();
    if (leaving && blocker.state === "blocked") blocker.proceed();
  }

  function change(next: Partial<Request>, clear = false) {
    invalidate();
    setProblem(null);
    setRequest((current) => {
      const merged = { ...current, ...next };
      // A filled value was looked up under the brand mapping of that moment: another mapping takes it back.
      if (next.brands && merged.rows) merged.rows = merged.rows.map((choice) => Object.fromEntries(Object.entries(choice).filter(([key]) => key !== "fill")) as typeof choice);
      return merged;
    });
    if (clear) {
      setShown(null);
      setServerHeaders(null);
    }
  }

  async function revise(next = request, advance?: Step) {
    if (!sessionId || needsRead || writing || operation) return;
    invalidate();
    const asking = generation.current;
    setPreviewing(true);
    setProblem(null);
    try {
      const preview = await write("post", PREVIEW, { path: { session_id: sessionId }, body: next });
      if (generation.current !== asking) return;
      // A newer request or any edit supersedes this token.
      setShown({ generation: asking, preview });
      setServerHeaders(preview.headers);
      rememberedHeaders.current = preview.headers;
      setFresh(true);
      setResolution(null);
      if (advance !== undefined) setStep(advance);
    } catch (error) {
      if (generation.current !== asking) return;
      const refusal = toApiError(error);
      setProblem(refusal);
      if (Array.isArray(refusal.details.headers)) setServerHeaders(refusal.details.headers.map(String));
      if (isEnded(refusal)) {
        if (refusal.code === "IMPORT_SESSION_CONSUMED") setResolution("checkCollection");
        dropSession(refusal.code !== "IMPORT_SESSION_CONSUMED");
      }
    } finally {
      if (generation.current === asking) setPreviewing(false);
    }
  }

  function nextFromSource() {
    setStep(1);
    void revise();
  }

  function nextFromReview(next: Step) {
    if (fresh && preview) setStep(next);
    else void revise(request, next);
  }

  function setRow(choice: RowChoice) {
    change({ rows: [...(request.rows ?? []).filter(({ row }) => row !== choice.row), choice] });
  }

  async function submit() {
    if (unresolvedElsewhere() || !session || !shown || !fresh || shown.generation !== generation.current || !selection.size) return;
    setProblem(null);
    const ready = new Set(shown.preview.rows.filter(selectable).map(({ row }) => row));
    const rows = [...selection].filter((row) => ready.has(row)).sort((a, b) => a - b);
    if (!rows.length) return;
    const answer = await commit.run(async () => {
      if (Date.parse(session.expires_at) <= Date.now()) {
        const ended = new ApiError("IMPORT_SESSION_EXPIRED", 410, "not_committed");
        setProblem(ended);
        dropSession(true);
        throw ended;
      }
      try {
        const result = await write("post", COMMIT, {
          path: { session_id: session.session_id }, body: { token: shown.preview.token, rows },
        });
        if (!Array.isArray(result.rows) || result.rows.length !== rows.length || !Object.hasOwn(result, "created_entries")) {
          throw new ApiError("INVALID_RESPONSE", 200, "unknown");
        }
        return result;
      } catch (error) {
        const refusal = toApiError(error);
        if (refusal.outcome === "unknown") {
          const sent = new Set(rows);
          setUnresolved({
            file: file?.name ?? "", strategy: request.strategy, since: sessionStart(session.expires_at),
            classifications: shown.preview.classifications,
            rows: shown.preview.rows.filter(({ row }) => sent.has(row)),
          });
          invalidate();
        }
        else if (isEnded(refusal)) {
          setProblem(refusal);
          if (refusal.code === "IMPORT_SESSION_CONSUMED") setResolution("checkCollection");
          dropSession(refusal.code !== "IMPORT_SESSION_CONSUMED");
        } else if (refusal.code === "IMPORT_PREVIEW_STALE" || refusal.code === "STALE_DATA_VERSION") {
          invalidate();
          setProblem(refusal);
          setStep(3);
        }
        throw refusal;
      }
    });
    setConfirm(false);
    if (answer) {
      // One session has one commit: with this answer an earlier one without an answer was not stored.
      setUnresolved(null);
      invalidate();
      setResult(answer);
      setSession(null);
      setFile(null);
      setShown(null);
    }
  }

  const headers = serverHeaders ?? (session ? sampleHeaders(session, request) : []);
  const eligible = step === 4 && preview ? preview.rows.filter(selectable) : [];

  // An earlier import without an answer comes first. While its session is open, that session can still give the answer.
  if (unresolved && !session && !result) return <Reconcile unresolved={unresolved} />;
  if (blocked && !session && !result) return <Notice tone="warning" live>{t("exchange.elsewhere")}</Notice>;
  return (
    <section className="stack">
      <ol className="exchange-steps" aria-label={t("exchange.import")}>
        {headings.map((label, index) => <li key={label} aria-current={step === index ? "step" : undefined}>{t(label)}</li>)}
      </ol>
      {session && file && <div className="row apart">
        <p className="muted">{t("exchange.expires", { name: file.name, date: date(session.expires_at) })}</p>
        {!needsRead && <Button variant="link" disabled={writing || previewing} pending={operation === "cancel"}
          onClick={() => void cancel()}>{t("exchange.cancelImport")}</Button>}
      </div>}
      <h2 ref={heading} tabIndex={-1}>{t(result ? "exchange.result" : headings[step])}</h2>
      {blocked && !result && <Notice tone="warning" live>{t("exchange.elsewhere")}</Notice>}
      {problem && <ExchangeError error={problem} />}
      {readProblem && <ExchangeError error={readProblem} />}
      {resolution && <Notice tone="warning" live>
        {t(resolution === "open" ? "exchange.unknownOpen" : "exchange.unknownConsumed")}
        {resolution === "checkCollection" && <p><Link to="/collection">{t("page.collection")}</Link></p>}
      </Notice>}
      {result ? <>
        <ImportResult result={result} />
        <div className="row"><Button onClick={startOver}>{t("exchange.another")}</Button></div>
      </> : <>
        {step === 0 && <SourceStep file={file} session={session} request={request} busy={operation !== null} error={problem}
          setFile={(file) => {
            setFile(file);
            setReuseSource(false);
            setRequest((current) => ({ ...current, rows: [] }));
            setProblem(null);
          }} upload={() => void upload()}
          setSource={(source) => {
            if (!session) return;
            const next = moveSource(session, { ...request, mapping: request.mapping ?? preview?.mapping ?? null }, source, headers);
            rememberedHeaders.current = sampleHeaders(session, next);
            change(next, true);
          }} />}
        {step === 1 && <MappingStep headers={headers} mapping={request.mapping ?? preview?.mapping ?? {}}
          mappingError={problem?.code === "INVALID_MAPPING"} pending={previewing}
          change={(mapping) => change({ mapping, rows: [] })}
          suggest={() => {
            const next = { ...request, mapping: null, rows: [] };
            change(next, true);
            void revise(next);
          }} />}
        {step === 2 && preview && <NamesStep preview={preview} request={request} change={change} />}
        {step === 3 && <>
          <StrategyOptions value={request.strategy} change={(strategy) => change({ strategy })} />
          {preview && <ImportCompletion preview={preview} rows={request.rows ?? []} change={setRow} />}
          {preview && <PreviewRows preview={preview} strategy={request.strategy} rows={request.rows ?? []} change={setRow} />}
        </>}
        {preview && step >= 1 && step <= 3 && preview.warnings.map((code, index) =>
          <Notice key={index} tone="warning">{codeText(t, code)}</Notice>,
        )}
        {preview && !fresh && step >= 2 && step <= 3 && <Notice tone="warning" live>{t("exchange.outdated")}</Notice>}
        {step === 4 && preview && !needsRead && <>
          <p>{t("exchange.strategy")} · {t(`exchange.${request.strategy}`)}</p>
          <PreviewSummary preview={preview} />
          <p>{t("exchange.selectHint")}</p>
          <div className="row">
            <Button disabled={!fresh || !eligible.length || writing} onClick={() => setSelection(new Set(eligible.map(({ row }) => row)))}>
              {t("exchange.selectAll")}
            </Button>
            <Button disabled={!selection.size || writing} onClick={() => setSelection(new Set())}>{t("exchange.clearSelection")}</Button>
          </div>
          <p role="status">{t("exchange.selected", { count: selection.size })}</p>
          <ul className="row exchange-selected">
            {statuses.slice(0, 3).map((status) => <li key={status}>{t(`exchange.status.${status}`)} {eligible.filter((row) => row.status === status && selection.has(row.row)).length}</li>)}
          </ul>
          <PagedTable label={t("exchange.confirmStep")} rows={eligible} rowKey={(row) => row.row} columns={[
            { key: "select", label: t("exchange.confirmStep"), width: 22, cell: ({ row }) => (
              <Checkbox label={t("exchange.selectRow", { row })} checked={selection.has(row)} disabled={!fresh || writing}
                onChange={(checked) => setSelection((current) => {
                  const next = new Set(current);
                  if (checked) next.add(row);
                  else next.delete(row);
                  return next;
                })} />
            ) },
            { key: "model", label: t("field.model_name"), cell: (row) => valueText(row.values.model_name) },
            { key: "status", label: t("exchange.status"), cell: (row) => t(`exchange.status.${row.status}`) },
          ]} />
        </>}
        {(step === 4 || needsRead) && <WriteNotice state={commit.state} onReadAgain={() => void commit.readAgain()} />}
        {!needsRead && <div className="row">
          {step > 0 && <Button disabled={writing || previewing} onClick={() => setStep((step - 1) as Step)}>{t("exchange.back")}</Button>}
          {step === 0 && session && <Button variant="primary" disabled={operation !== null} onClick={nextFromSource}>{t("exchange.next")}</Button>}
          {step === 1 && <Button variant="primary" pending={previewing} onClick={() => nextFromReview(2)}>{t("exchange.next")}</Button>}
          {step === 2 && <>
            <Button pending={previewing} onClick={() => void revise()}>{t("exchange.preview")}</Button>
            <Button variant="primary" disabled={previewing} onClick={() => nextFromReview(3)}>{t("exchange.next")}</Button>
          </>}
          {step === 3 && <>
            <Button pending={previewing} onClick={() => void revise()}>{t("exchange.preview")}</Button>
            <Button variant="primary" disabled={!fresh || !preview || previewing} onClick={() => setStep(4)}>{t("exchange.next")}</Button>
          </>}
          {step === 4 && <Button variant="primary" pending={writing} disabled={!fresh || !selection.size}
            onClick={() => setConfirm(true)}>{t("exchange.submit", { count: selection.size })}</Button>}
        </div>}
      </>}
      {confirm && <ConfirmDialog title={t("exchange.confirmStep")} pending={writing} confirmLabel={t("exchange.submit", { count: selection.size })}
        onConfirm={() => void submit()} onCancel={() => setConfirm(false)}>
        <p>{t("exchange.atomic")}</p>
        <p>{t("exchange.strategy")} · {t(`exchange.${request.strategy}`)}</p>
        <p>{t("exchange.selected", { count: selection.size })}</p>
      </ConfirmDialog>}
      {blocker.state === "blocked" && <ConfirmDialog title={t("exchange.leaveTitle")} confirmLabel={t("exchange.leave")}
        pending={writing || operation !== null} onConfirm={() => void cancel(true)} onCancel={blocker.reset}>
        <p>{t(needsRead ? "exchange.unknownLeave" : "exchange.leaveText")}</p>
      </ConfirmDialog>}
    </section>
  );
}
