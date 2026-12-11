type StatusTone = 'neutral' | 'success' | 'warning' | 'danger' | 'info';

type ApprovalStatusInput = {
  status: string;
  step_order?: number | null;
  submission_revision?: number | null;
};

const approvalStatusText: Record<string, { label: string; tone: StatusTone }> = {
  pending: { label: 'Waiting for a decision', tone: 'warning' },
  delegated: { label: 'Passed to another approver', tone: 'warning' },
  escalated: { label: 'Overdue, escalated', tone: 'danger' },
  approved: { label: 'Approved', tone: 'success' },
  rejected: { label: 'Rejected', tone: 'danger' },
  returned: { label: 'Returned for changes', tone: 'warning' },
  cancelled: { label: 'Cancelled', tone: 'neutral' }
};

const materialStepText: Record<number, string> = {
  3: 'Pending Operations approval',
  4: 'Pending MD approval'
};

function sentenceCase(value: string) {
  return value.replace(/_/g, ' ').replace(/^./, (first) => first.toUpperCase());
}

/** A plain label and tone for an approval's status, in place of the raw status string. */
export function approvalStatusLabel(approval: ApprovalStatusInput): { label: string; tone: StatusTone } {
  const open = ['pending', 'delegated'].includes(approval.status);
  const step = approval.step_order == null ? undefined : materialStepText[approval.step_order];
  if (open && approval.submission_revision != null && step) {
    return { label: step, tone: 'warning' };
  }
  return approvalStatusText[approval.status] ?? { label: sentenceCase(approval.status), tone: 'neutral' };
}

const reportStatusText: Record<string, { label: string; tone: StatusTone }> = {
  draft: { label: 'Draft', tone: 'neutral' },
  submitted: { label: 'Waiting for approval', tone: 'warning' },
  approved: { label: 'Approved', tone: 'success' },
  returned: { label: 'Returned for changes', tone: 'warning' },
  rejected: { label: 'Rejected', tone: 'danger' }
};

export function reportStatusLabel(status: string): { label: string; tone: StatusTone } {
  return reportStatusText[status] ?? { label: sentenceCase(status), tone: 'neutral' };
}

/** "Showing 21–40 of 57", or an empty string when there is nothing to show. */
export function pageRangeText(offset: number, shown: number, total: number) {
  if (total <= 0 || shown <= 0) return '';
  const first = Math.min(offset + 1, total);
  const last = Math.min(offset + shown, total);
  return `Showing ${first}–${last} of ${total}`;
}
