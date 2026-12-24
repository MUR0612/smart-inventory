import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { useI18n } from "../i18n/i18n.ts";
import { Button, Checkbox } from "./controls.tsx";

interface OverlayProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Shown while a write runs: Escape and the close button do nothing. */
  locked?: boolean;
}

/**
 * A native modal dialog: the browser keeps the focus inside, makes the page behind it inert and closes it on Escape.
 * Mounting opens it. When it goes away, the focus returns to where it was.
 */
function Modal({ title, onClose, children, locked = false, className, role }: OverlayProps & { className: string; role?: "alertdialog" }) {
  const { t } = useI18n();
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    const before = document.activeElement;
    if (element && !element.open) element.showModal();
    return () => {
      element?.close();
      if (before instanceof HTMLElement && before.isConnected) before.focus();
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className={className}
      aria-labelledby={titleId}
      {...(role ? { role } : {})}
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onClose();
      }}
      onClose={(event) => {
        // A browser may close it on a second Escape without asking. Keep the page and the screen in step.
        const element = event.currentTarget;
        if (element.open || !element.isConnected) return;
        if (locked) element.showModal();
        else onClose();
      }}
      onClick={(event) => {
        // A click on the dialog itself, not on its content, is one on the backdrop.
        if (event.target === event.currentTarget && !locked && role !== "alertdialog") {
          const box = event.currentTarget.getBoundingClientRect();
          const inside = event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
          if (!inside) onClose();
        }
      }}
    >
      <div className="dialog-body">
        <div className="row apart">
          <h2 id={titleId}>{title}</h2>
          {role !== "alertdialog" && (
            <Button onClick={onClose} disabled={locked}>
              {t("close")}
            </Button>
          )}
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function Dialog(props: OverlayProps) {
  return <Modal {...props} className="dialog" />;
}

export function Drawer({ side = "right", ...props }: OverlayProps & { side?: "left" | "right" }) {
  return <Modal {...props} className={side === "left" ? "drawer from-left" : "drawer"} />;
}

interface ConfirmDialogProps {
  title: string;
  /** What will change, taken from the preview of the server. */
  children: ReactNode;
  confirmLabel: string;
  danger?: boolean;
  /** Ask for a tick before a change that cannot be undone. */
  acknowledge?: boolean;
  pending: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  danger = false,
  acknowledge = false,
  pending,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const { t } = useI18n();
  const [understood, setUnderstood] = useState(false);
  return (
    <Modal title={title} onClose={onCancel} locked={pending} className="dialog" role="alertdialog">
      {children}
      {acknowledge && (
        <Checkbox label={t("confirm.understood")} checked={understood} onChange={setUnderstood} disabled={pending} />
      )}
      <div className="dialog-actions">
        <Button onClick={onCancel} disabled={pending}>
          {t("cancel")}
        </Button>
        <Button variant={danger ? "danger" : "primary"} pending={pending} disabled={acknowledge && !understood} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
