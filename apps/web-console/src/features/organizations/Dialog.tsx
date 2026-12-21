import { useEffect, useId, useRef, type ReactNode } from "react";

import { Button } from "@eaag/shared-ui";

/**
 * Accessible modal presentation for ACC-01-ORG. Velora does not currently ship
 * Dialog/Sheet/AlertDialog in the installed shared-ui catalogue; this small
 * source-owned shell uses only existing shared-ui controls and semantic tokens
 * and preserves focus, Escape close and modal semantics. See
 * docs/13-development/acc01-org-velora-adoption.md for the gap and verified
 * Owner dependency-installation request.
 */
export function Dialog({
  open,
  title,
  description,
  onClose,
  children,
  footer,
  closeLabel = "Close",
}: {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  closeLabel?: string;
}) {
  const titleId = useId();
  const descriptionId = useId();
  const panel = useRef<HTMLDivElement>(null);
  const previous = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;
    previous.current = document.activeElement instanceof HTMLElement
      ? document.activeElement : null;
    const node = panel.current;
    const focusable = () => node
      ? Array.from(node.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ))
      : [];
    (focusable()[0] ?? node)?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab") return;
      const items = focusable();
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      previous.current?.focus();
    };
  }, [open]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button
        type="button"
        aria-label={closeLabel}
        className="absolute inset-0 h-full w-full cursor-default bg-background/70 backdrop-blur-sm"
        onClick={onClose}
      />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        tabIndex={-1}
        className="org-dialog relative z-10 max-h-[90vh] w-full max-w-2xl overflow-auto border border-border bg-panel text-foreground shadow-xl focus:outline-none"
      >
        <div className="org-dialog-header flex items-start justify-between gap-4">
          <div className="space-y-1">
            <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
            {description ? (
              <p id={descriptionId} className="text-sm text-muted-foreground">{description}</p>
            ) : null}
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>{closeLabel}</Button>
        </div>
        <div className="org-dialog-body space-y-4">{children}</div>
        {footer ? <div className="org-dialog-footer flex flex-wrap justify-end gap-2">{footer}</div> : null}
      </div>
    </div>
  );
}
