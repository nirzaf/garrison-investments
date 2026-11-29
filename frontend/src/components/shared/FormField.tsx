import { useId, type ReactNode } from 'react';

export function FormField({ label, hint, error, required, children }: {
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: (control: { id: string; 'aria-invalid'?: true; 'aria-describedby'?: string }) => ReactNode;
}) {
  const id = useId();
  const descriptions = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ');
  return <div className="grid gap-1">
    <label htmlFor={id} className="text-sm font-medium text-theme-text-secondary">
      {label}{required && <span aria-hidden="true"> *</span>}
    </label>
    {children({ id, 'aria-invalid': error ? true : undefined, 'aria-describedby': descriptions || undefined })}
    {hint && <p id={`${id}-hint`} className="text-sm text-theme-text-secondary">{hint}</p>}
    {error && <p id={`${id}-error`} role="alert" className="text-sm text-theme-status-error-text">{error}</p>}
  </div>;
}
