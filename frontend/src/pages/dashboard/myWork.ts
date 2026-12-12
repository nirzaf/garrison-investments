import type { LocalWorkItem } from '../../api/localWork';

export type MyWorkItem = {
  id: string;
  group: 'decide' | 'fix' | 'finish' | 'alert';
  title: string;
  detail: string;
  to: string;
  tone: 'neutral' | 'warning' | 'danger' | 'info';
  badge?: string;
  /** The one thing to do, shown as the row's button text. */
  action: 'Review' | 'Fix' | 'Resume' | 'Open';
  sortKey: string;
};

type ApprovalRow = {
  id: string;
  title: string;
  request_type: string;
  due_at?: string | null;
  submitted_at?: string | null;
};

type ReturnedUpdateRow = { id: string; update_date: string; status: string };

type AlertRow = { id: string; title: string; is_read: boolean; created_at: string };

const requestTypeText: Record<string, string> = {
  material_request: 'Material request',
  daily_report: 'Daily report',
  document: 'Document',
  invoice: 'Invoice',
  provision: 'Account request',
  link_existing: 'Account link request',
  role_change: 'Role change',
  deactivate: 'Account deactivation',
  reactivate: 'Account reactivation'
};

export function requestTypeLabel(requestType: string) {
  return requestTypeText[requestType] ??
    requestType.replace(/_/g, ' ').replace(/^./, (first) => first.toUpperCase());
}

/**
 * Builds the dashboard's personal list from data the user can already see,
 * most pressing first: decisions others wait on, returned work, unfinished drafts, alerts.
 */
export function buildMyWorkItems(input: {
  approvals?: ApprovalRow[];
  returnedUpdates?: ReturnedUpdateRow[];
  alerts?: { notification: AlertRow; to: string }[];
  localWork?: LocalWorkItem[];
  now: Date | null;
}): MyWorkItem[] {
  const items: MyWorkItem[] = [];
  for (const approval of input.approvals ?? []) {
    const due = approval.due_at ? new Date(approval.due_at) : undefined;
    const overdue = Boolean(due && input.now && due.getTime() < input.now.getTime());
    items.push({
      id: `approval:${approval.id}`,
      group: 'decide',
      title: approval.title,
      detail: `${requestTypeLabel(approval.request_type)} waiting for your decision`,
      to: `/approvals?tab=workflow&approvalId=${encodeURIComponent(approval.id)}`,
      tone: overdue ? 'danger' : 'warning',
      badge: overdue ? 'Overdue' : undefined,
      action: 'Review',
      sortKey: `0${overdue ? 0 : 1}${approval.due_at ?? approval.submitted_at ?? ''}`
    });
  }
  for (const update of input.returnedUpdates ?? []) {
    if (update.status !== 'returned') continue;
    items.push({
      id: `site-update:${update.id}`,
      group: 'fix',
      title: `Site update for ${update.update_date}`,
      detail: 'Returned to you. Read the reviewer note and send it again',
      to: `/reports/supervisor-update?updateId=${encodeURIComponent(update.id)}`,
      tone: 'danger',
      badge: 'Returned',
      action: 'Fix',
      sortKey: `1${update.update_date}`
    });
  }
  for (const draft of input.localWork ?? []) {
    items.push({
      id: `local:${draft.id}`,
      group: 'finish',
      title: draft.title,
      detail: draft.detail,
      to: draft.to,
      tone: draft.attention ? 'warning' : 'neutral',
      badge: draft.attention ? 'Needs a look' : 'Draft',
      action: 'Resume',
      sortKey: `2${draft.attention ? 0 : 1}`
    });
  }
  const newestAlerts = [...(input.alerts ?? [])].sort((left, right) =>
    right.notification.created_at.localeCompare(left.notification.created_at));
  for (const [index, alert] of newestAlerts.entries()) {
    if (alert.notification.is_read) continue;
    items.push({
      id: `alert:${alert.notification.id}`,
      group: 'alert',
      title: alert.notification.title,
      detail: 'Unread alert with a next step',
      to: alert.to,
      tone: 'info',
      action: 'Open',
      sortKey: `3${String(index).padStart(4, '0')}`
    });
  }
  return items.sort((left, right) => left.sortKey.localeCompare(right.sortKey));
}
