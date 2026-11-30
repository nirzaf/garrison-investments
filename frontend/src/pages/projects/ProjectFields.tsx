import {
  useId,
  type InputHTMLAttributes,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes
} from 'react';

const fieldClass = 'form-field';

export const projectActionClass = 'button-secondary text-theme-text-primary';
export const projectSubmitClass = 'form-button';

export function ProjectInput({
  label,
  issue,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string; issue?: string }) {
  const issueId = useId();
  return (
    <div className="space-y-1 text-sm">
      <label className="block space-y-1">
        <span>{label}</span>
        <input className={fieldClass} {...props}
          aria-invalid={issue ? true : props['aria-invalid']}
          aria-describedby={[props['aria-describedby'], issue && issueId].filter(Boolean).join(' ') || undefined} />
      </label>
      {issue && <span id={issueId} className="block text-[var(--status-error-text)]">{issue}</span>}
    </div>
  );
}

export function ProjectSelect({
  label,
  id,
  issue,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; issue?: string }) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  return (
    <div className="space-y-1 text-sm">
      <label className="block" htmlFor={controlId}>
        {label}
      </label>
      <select id={controlId} className={fieldClass} {...props}
        aria-invalid={issue ? true : props['aria-invalid']}
        aria-describedby={[props['aria-describedby'], issue && `${controlId}-issue`].filter(Boolean).join(' ') || undefined} />
      {issue && <p id={`${controlId}-issue`} className="text-[var(--status-error-text)]">{issue}</p>}
    </div>
  );
}

export function ProjectAssignmentNotice({ status }: { status?: string }) {
  return (
    <p className="text-sm text-theme-text-secondary">
      {status && `${status} · `}Awaiting project assignment. A Managing or Operations Director must
      assign you before you can open or edit this project. Contact a director with the project code.
    </p>
  );
}

export function ProjectTextArea({
  label,
  issue,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; issue?: string }) {
  const issueId = useId();
  return (
    <div className="space-y-1 text-sm">
      <label className="block space-y-1">
        <span>{label}</span>
        <textarea className={fieldClass} {...props}
          aria-invalid={issue ? true : props['aria-invalid']}
          aria-describedby={[props['aria-describedby'], issue && issueId].filter(Boolean).join(' ') || undefined} />
      </label>
      {issue && <span id={issueId} className="block text-[var(--status-error-text)]">{issue}</span>}
    </div>
  );
}
