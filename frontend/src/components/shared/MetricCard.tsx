import { Link } from 'react-router-dom';

export function MetricCard({ label, value, to }: {
  label: string;
  value: number | null | undefined;
  to?: string;
}) {
  const contents = <>
    <p className="text-sm font-medium text-theme-text-secondary">{label}</p>
    <p className="mt-2 text-xl font-semibold tabular-nums">{value ?? 'Unavailable'}</p>
  </>;
  const style = 'min-w-0 rounded-lg border border-theme-border bg-theme-card p-4';
  return to
    ? <Link className={`${style} hover:border-theme-border-control focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600`} to={to}>{contents}</Link>
    : <div className={style}>{contents}</div>;
}
