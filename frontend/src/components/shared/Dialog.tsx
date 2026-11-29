import { useId, useLayoutEffect, useRef, type ReactNode, type RefObject } from 'react';
import { X } from 'lucide-react';
import { Button } from './Button';

type Props = {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  closeLabel?: string;
  closeOnBackdrop?: boolean;
  children: ReactNode;
  busy?: boolean;
  initialFocus?: RefObject<HTMLElement | null>;
  placement?: 'center' | 'left' | 'right';
};

const placementClasses = {
  center: 'm-auto w-[min(calc(100%-2rem),36rem)] rounded-lg',
  left: 'm-0 h-dvh max-h-none w-[min(100vw,320px)]',
  right: 'my-0 ml-auto mr-0 h-dvh max-h-none w-full sm:max-w-xl'
};

export function Dialog({
  open, onClose, title, description, closeLabel, closeOnBackdrop, children, busy, initialFocus, placement = 'center'
}: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  useLayoutEffect(() => {
    const dialog = ref.current;
    if (!open || !dialog) return;
    const opener = document.activeElement;
    if (!dialog.open) dialog.showModal();
    initialFocus?.current?.focus();
    return () => {
      if (dialog.open) dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected && opener.getClientRects().length) {
        opener.focus();
      } else {
        document.querySelector<HTMLElement>('[data-portal-focus]')?.focus();
      }
    };
  }, [open, initialFocus]);

  return (
    <dialog ref={ref} aria-labelledby={titleId} aria-describedby={description ? descriptionId : undefined}
      onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}
      onClick={(event) => { if (closeOnBackdrop && !busy && event.target === event.currentTarget) onClose(); }}
      className={`portal-dialog max-w-full overflow-hidden border border-theme-border bg-theme-card text-theme-text-primary shadow-xl ${placementClasses[placement]}`}>
      {open && (
        <section className="flex max-h-[calc(100dvh-2rem)] flex-col">
          <header className="flex items-center justify-between gap-3 border-b border-theme-border p-4">
            <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
            <Button variant="ghost" className="min-w-11 !px-2" aria-label={closeLabel ?? `Close ${title.toLowerCase()}`}
              disabled={busy} onClick={onClose}><X size={20} aria-hidden="true" /></Button>
          </header>
          <div className="overflow-y-auto p-4">
            {description && <p id={descriptionId} className="mb-4 text-theme-text-secondary">{description}</p>}
            {children}
          </div>
        </section>
      )}
    </dialog>
  );
}
