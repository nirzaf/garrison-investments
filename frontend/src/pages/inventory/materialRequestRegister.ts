import type { MaterialRequestFilters } from '../../api/inventory';

type Tone = 'neutral' | 'success' | 'warning' | 'danger' | 'info';

const statusText: Record<string, [string, Tone]> = {
  draft: ['Draft', 'neutral'],
  requested: ['Submitted', 'info'],
  pending_engineer: ['Waiting for engineer', 'warning'],
  pending_gpm: ['Waiting for project manager', 'warning'],
  pending_operations: ['Waiting for Operations approval', 'warning'],
  pending_md: ['Waiting for MD approval', 'warning'],
  approved: ['Approved, ready to reserve', 'info'],
  partially_reserved: ['Partly reserved', 'info'],
  reserved: ['Reserved, ready to issue', 'info'],
  partially_issued: ['Partly issued', 'info'],
  issued: ['Issued', 'success'],
  returned: ['Returned for changes', 'danger'],
  rejected: ['Rejected', 'danger'],
  cancelled: ['Cancelled', 'neutral']
};

/** Plain-language label and badge tone for a material request status. */
export function materialStatusLabel(status: string): { label: string; tone: Tone } {
  const known = statusText[status];
  if (known) return { label: known[0], tone: known[1] };
  const words = status.replace(/_/g, ' ').trim();
  return { label: words ? words[0].toUpperCase() + words.slice(1) : 'Unknown', tone: 'neutral' };
}

export const materialStatusChoices = [
  ['open', 'Still in progress'],
  ['closed', 'Finished or stopped'],
  ['returned', 'Returned for changes'],
  ['approved', 'Approved, ready to reserve'],
  ['reserved', 'Reserved, ready to issue'],
  ['draft', 'My drafts']
] as const;

export const materialUrgencyChoices = [
  ['critical', 'Critical'],
  ['urgent', 'Urgent'],
  ['routine', 'Routine']
] as const;

export type RegisterFilterState = {
  search: string;
  status: string;
  urgency: string;
  projectId: string;
  projectLabel: string;
};

export const emptyRegisterFilters: RegisterFilterState = {
  search: '', status: '', urgency: '', projectId: '', projectLabel: ''
};

/** Turn the filter bar's state into API parameters, dropping empty values. */
export function registerFilterParams(filters: RegisterFilterState): MaterialRequestFilters {
  const params: MaterialRequestFilters = {};
  const search = filters.search.trim();
  if (search) params.search = search.slice(0, 100);
  if (filters.status === 'open' || filters.status === 'closed') {
    params.status_group = filters.status;
  } else if (filters.status) {
    params.status = filters.status;
  }
  if (filters.urgency === 'routine' || filters.urgency === 'urgent' ||
    filters.urgency === 'critical') {
    params.urgency = filters.urgency;
  }
  if (filters.projectId) params.project_id = filters.projectId;
  return params;
}

export function activeRegisterFilterCount(filters: RegisterFilterState) {
  return [filters.search.trim(), filters.status, filters.urgency, filters.projectId]
    .filter(Boolean).length;
}

/** A short line that says when the request is needed, or nothing if it was never set. */
export function requiredByText(requiredDate: string | null | undefined, today: string) {
  if (!requiredDate) return undefined;
  const day = requiredDate.slice(0, 10);
  if (day < today) return `Needed by ${day} (date passed)`;
  if (day === today) return 'Needed today';
  return `Needed by ${day}`;
}
