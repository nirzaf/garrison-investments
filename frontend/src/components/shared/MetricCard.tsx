import { Link } from 'react-router-dom';

const toneText = {
  warning: 'text-theme-status-warning-text',
  danger: 'text-theme-status-error-text'
};

export function MetricCard({ label, value, to, tone }: {
  label: string;
  value: number | null | undefined;
  to?: string;
  /** Colours the number when it needs attention; the label still says why. */
  tone?: keyof typeof toneText;
}) {
  const contents = <>
    <p className="text-sm font-medium text-theme-text-secondary">{label}</p>
    <p className={`mt-2 text-xl font-semibold tabular-nums ${tone ? toneText[tone] : ''}`}>{value ?? 'Unavailable'}</p>
  </>;
  const style = 'min-w-0 rounded-lg border border-theme-border bg-theme-card p-4';
  return to
    ? <Link className={`${style} hover:border-theme-border-control focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600`} to={to}>{contents}</Link>
    : <div className={style}>{contents}</div>;
}
