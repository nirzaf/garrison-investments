import { StatusBadge } from '../../components/shared/StatusBadge';

/** Marks a daily report that was dated before the day it was written, with the engineer's reason. */
export function LateReportBadge({ lateReason }: { lateReason?: string | null }) {
  return lateReason ? <StatusBadge tone="warning">Late</StatusBadge> : null;
}

export function LateReportReason({ lateReason }: { lateReason?: string | null }) {
  if (!lateReason) return null;
  return (
    <p className="mt-2 text-sm text-theme-status-warning-text">
      <span className="font-medium">Reason for late report:</span> {lateReason}
    </p>
  );
}
