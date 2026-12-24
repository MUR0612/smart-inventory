import type { ReactNode } from "react";
import type { ApiError } from "../api/errors.ts";
import { type I18n, type MessageKey, useI18n } from "../i18n/i18n.ts";
import { Button } from "./controls.tsx";

export type Tone = "error" | "warning" | "success" | "info";
const SYMBOLS: Record<Tone, string> = { error: "⚠", warning: "!", success: "✓", info: "ⓘ" };

export function Badge({ tone, children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={tone ? `badge tone-${tone}` : "badge"}>
      {tone && <span aria-hidden="true">{SYMBOLS[tone]}</span>}
      {children}
    </span>
  );
}

interface NoticeProps {
  tone: Tone;
  title?: string;
  children?: ReactNode;
  /** Announce it at once. For a problem that appears while the user works. */
  live?: boolean;
}

export function Notice({ tone, title, children, live = false }: NoticeProps) {
  const { t } = useI18n();
  return (
    <div className={`notice tone-${tone}`} {...(live ? { role: tone === "error" || tone === "warning" ? "alert" : "status" } : {})}>
      <span className="symbol" aria-hidden="true">
        {SYMBOLS[tone]}
      </span>
      <div className="notice-body">
        <span className="visually-hidden">{t(`tone.${tone}`)}</span>
        {title && <strong>{title}</strong>}
        {children}
      </div>
    </div>
  );
}

export function LoadingState({ blocks = 1 }: { blocks?: number }) {
  const { t } = useI18n();
  return (
    <div className="stack" aria-busy="true">
      <p role="status">{t("state.loading")}</p>
      {Array.from({ length: blocks }, (_, index) => (
        <div key={index} className={index === 0 ? "skeleton short" : "skeleton"} />
      ))}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="page-state" role="status">
      <p className="state-title">{title}</p>
      {children && <p className="muted">{children}</p>}
      {action}
    </div>
  );
}

/** A failed read. It never shows a number, because a failure is not an empty collection. */
export function ErrorState({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  const { t, error: explain } = useI18n();
  return (
    <div className="page-state">
      <Notice tone="error" title={t("state.readFailed")} live>
        <p>{explain(error)}</p>
        <p className="muted">{t("state.notEmpty")}</p>
        <Button onClick={onRetry}>{t("state.retry")}</Button>
      </Notice>
    </div>
  );
}

export interface FieldProblem {
  /** The id of the control. */
  id: string;
  label: string;
  message: string;
}

/** All invalid fields of a form, above it. Each entry leads to its field. */
export function ErrorSummary({ problems }: { problems: readonly FieldProblem[] }) {
  const { t } = useI18n();
  if (problems.length === 0) return null;
  return (
    <Notice tone="error" title={t("form.errorSummary", { count: problems.length })} live>
      <ul>
        {problems.map(({ id, label, message }) => (
          <li key={id}>
            <a
              href={`#${id}`}
              onClick={(event) => {
                event.preventDefault();
                document.getElementById(id)?.focus();
              }}
            >
              {label}：{message}
            </a>
          </li>
        ))}
      </ul>
    </Notice>
  );
}

/** Which country names, categories and so on are missing is shown the same way everywhere. */
export const MISSING = "—";

export function orMissing(value: string | number | null | undefined): string {
  return value === null || value === undefined || value === "" ? MISSING : String(value);
}

export function categoryName(t: I18n["t"], category: string | null): string {
  const key = `category.${category ?? ""}`;
  return category ? t(key as MessageKey) : MISSING;
}
