import type { DashboardSummary } from '../../api/dashboard';

export type DashboardMetric = {
  id: string;
  label: string;
  value: number;
  to?: string;
  tone?: 'warning' | 'danger';
};

export type QuickCreateAction = { id: string; label: string; to: string };

type Destinations = Partial<Record<
  'projects' | 'reports' | 'documents' | 'approvals' | 'materials' | 'supervisorUpdates',
  string
>>;

const supervisorRoles = new Set(['site_supervisor', 'senior_site_supervisor']);
const projectCreatorRoles = new Set([
  'group_project_manager', 'mep_project_manager', 'managing_director', 'operations_director'
]);

/**
 * The three numbers that change what this person does today. Approvers see their own
 * waiting and overdue decisions; everyone else sees the project and report counts they act on.
 * Everything else moves into the collapsed "Site status" section.
 */
export function headlineMetrics(
  data: DashboardSummary,
  destinations: Destinations,
  canApprove: boolean
): { headline: DashboardMetric[]; more: DashboardMetric[] } {
  const inbox = destinations.approvals && `${destinations.approvals}?tab=workflow`;
  const pendingReports: DashboardMetric = {
    id: 'pending-reports',
    label: 'Reports awaiting approval',
    value: data.pending_reports,
    to: canApprove && destinations.approvals
      ? `${destinations.approvals}?tab=reports` : destinations.reports
  };
  const activeProjects: DashboardMetric = {
    id: 'active-projects', label: 'Active projects', value: data.active_projects, to: destinations.projects
  };
  const pendingDocuments: DashboardMetric = {
    id: 'pending-documents', label: 'Documents awaiting approval', value: data.pending_documents,
    to: destinations.documents
  };
  const unread: DashboardMetric = {
    id: 'unread-alerts', label: 'Unread alerts', value: data.unread_notifications,
    to: '/notifications?show=unread'
  };
  if (canApprove && data.approvals_waiting != null) {
    const overdue = data.approvals_overdue ?? 0;
    return {
      headline: [
        { id: 'waiting', label: 'Waiting on you', value: data.approvals_waiting, to: inbox,
          tone: data.approvals_waiting > 0 ? 'warning' : undefined },
        { id: 'overdue', label: 'Overdue', value: overdue, to: inbox && `${inbox}&overdue=true`,
          tone: overdue > 0 ? 'danger' : undefined },
        pendingReports
      ],
      more: [activeProjects, pendingDocuments, unread]
    };
  }
  return { headline: [activeProjects, pendingReports, unread], more: [pendingDocuments] };
}

/** Site workflow counts that need someone, without history-only totals. */
export function siteStatusMetrics(
  site: NonNullable<DashboardSummary['site_operations']>,
  destinations: Destinations
): DashboardMetric[] {
  const materials = destinations.materials;
  return [
    { id: 'updates-review', label: 'Site updates awaiting review', value: site.progress_awaiting_review,
      to: destinations.supervisorUpdates },
    { id: 'requests-review', label: 'Material requests awaiting review',
      value: site.material_requests_awaiting_review, to: materials && `${materials}?view=requests` },
    { id: 'registrations-review', label: 'Registrations awaiting engineer review',
      value: site.registrations_awaiting_review, to: materials && `${materials}?view=registrations` },
    { id: 'present-today', label: 'Site workers confirmed present today', value: site.confirmed_present_today },
    { id: 'confirmed-updates', label: 'Confirmed site updates', value: site.confirmed_progress }
  ];
}

/** Up to four buttons that start a new record this person can create. */
export function quickCreateActions(input: {
  role: string;
  permissions: string[];
  destinations: Destinations;
}): QuickCreateAction[] {
  const { role, permissions, destinations } = input;
  const actions: QuickCreateAction[] = [];
  const supervisor = supervisorRoles.has(role);
  if (supervisor && destinations.reports === '/reports/supervisor-update') {
    actions.push({ id: 'site-update', label: 'New site update', to: destinations.reports });
  }
  if (!supervisor && permissions.includes('reports:submit') && destinations.reports === '/reports/daily') {
    actions.push({ id: 'daily-report', label: 'New daily report', to: destinations.reports });
  }
  const canRequestMaterials =
    (permissions.includes('inventory:manage') && role !== 'administrative_executive') ||
    supervisor || role === 'quantity_surveyor';
  if (canRequestMaterials && destinations.materials) {
    actions.push({ id: 'material-request', label: 'New material request',
      to: `${destinations.materials}?view=requests` });
  }
  if (permissions.includes('projects:manage') && projectCreatorRoles.has(role) && destinations.projects) {
    actions.push({ id: 'project', label: 'New project', to: `${destinations.projects}?create=1` });
  }
  return actions.slice(0, 4);
}

/** "Good morning, Fazrin" by the business hour. */
export function greeting(fullName: string | undefined, now: Date, timeZone: string) {
  const hour = Number(new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit', hourCycle: 'h23', timeZone
  }).format(now));
  const part = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const first = fullName?.trim().split(/\s+/)[0];
  return first ? `${part}, ${first}` : part;
}
