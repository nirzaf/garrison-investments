import type { ReactNode } from 'react';

export function FilterBar({ label, children, summary, actions }: {
  label: string;
  children: ReactNode;
  summary?: string;
  actions?: ReactNode;
}) {
  return <section aria-label={label} className="border-b border-theme-border p-4">
    <div className="grid gap-3 sm:grid-cols-2">{children}</div>
    {summary && <p className="mt-2 text-sm text-theme-text-secondary">{summary}</p>}
    {actions && <div className="mt-3 flex flex-wrap gap-2">{actions}</div>}
  </section>;
}
