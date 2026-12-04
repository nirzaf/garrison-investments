import { Button } from './Button';

export function Pagination({ offset, limit, total, pending, onOffsetChange, label }: {
  offset: number;
  limit: number;
  total: number;
  pending?: boolean;
  onOffsetChange: (offset: number) => void;
  label: string;
}) {
  const start = total === 0 ? 0 : Math.min(offset + 1, total);
  return <nav aria-label={label} className="flex flex-wrap items-center justify-between gap-2 border-t border-theme-border p-3 text-sm">
    <span role="status" aria-busy={pending || undefined} className="tabular-nums">{start}–{Math.min(offset + limit, total)} of {total}</span>
    <div className="flex flex-wrap gap-2">
      <Button disabled={pending || offset === 0} onClick={() => onOffsetChange(Math.max(0, offset - limit))}>Previous page</Button>
      <Button disabled={pending || offset + limit >= total} onClick={() => onOffsetChange(offset + limit)}>Next page</Button>
    </div>
  </nav>;
}
