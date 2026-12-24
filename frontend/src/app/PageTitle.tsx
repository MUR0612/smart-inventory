import { type ReactNode, useEffect } from "react";

/** The one h1 of a page. The shell moves the focus here after navigation. */
export function PageTitle({ title, aside, children }: { title: string; aside?: string | undefined; children?: ReactNode }) {
  useEffect(() => {
    document.title = `${title} — DCMS`;
  }, [title]);
  return (
    <div className="row apart">
      <div className="row">
        <h1 id="page-title" tabIndex={-1}>
          {title}
        </h1>
        {/* Always there, so that a screen reader hears a new number. */}
        <span className="muted" role="status">
          {aside}
        </span>
      </div>
      {children && <div className="row">{children}</div>}
    </div>
  );
}
