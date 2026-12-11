import { useQuery } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { Link } from 'react-router-dom';

import { listApprovals } from '../../api/approvals';
import { getBrowserSession } from '../../api/browserSession';
import { listLocalWork } from '../../api/localWork';
import { listNotifications } from '../../api/notifications';
import { listSupervisorUpdates } from '../../api/supervisorUpdates';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { notificationWorkflowLink } from '../notifications/workflowLinks';
import { buildMyWorkItems } from './myWork';

const supervisorRoles = new Set(['site_supervisor', 'senior_site_supervisor']);
const visibleLimit = 5;

function denied(error: unknown) {
  return isAxiosError(error) && [401, 403].includes(error.response?.status ?? 0);
}

/**
 * One list of what needs this person next. Each source loads on its own, so a slow or
 * failed source never hides the others; failures are named so the list is never
 * mistaken for "nothing to do".
 */
export function MyWorkPanel({ viewAllTo }: { viewAllTo?: string }) {
  const { user } = useAuth();
  const session = getBrowserSession();
  const scope = [user?.id, user?.role, session?.scope.generation];
  const canApprove = user?.permissions?.includes('reports:approve') ?? false;
  const isSupervisor = supervisorRoles.has(user?.role ?? '');
  const retry = (count: number, error: unknown) => count < 1 && !denied(error);

  const approvals = useQuery({
    queryKey: ['approvals', 'my-work', ...scope],
    // Overdue decisions come first, so an old one is never pushed out by five newer submissions.
    queryFn: async () => {
      const [overdue, newest] = await Promise.all([
        listApprovals({ box: 'inbox', status_group: 'open', overdue: true, limit: 5 }),
        listApprovals({ box: 'inbox', status_group: 'open', limit: 5 })
      ]);
      const seen = new Set<string>();
      const items = [...overdue.items, ...newest.items].filter((item) =>
        seen.has(item.id) ? false : (seen.add(item.id), true));
      return { items, total: newest.total };
    },
    enabled: Boolean(user?.id) && canApprove,
    refetchInterval: 180_000,
    retry
  });
  const returned = useQuery({
    queryKey: ['supervisor-updates', 'my-work', ...scope],
    queryFn: ({ signal }) => listSupervisorUpdates({ status: 'returned', limit: 5 }, signal),
    enabled: Boolean(user?.id) && isSupervisor,
    refetchInterval: 180_000,
    retry
  });
  const alerts = useQuery({
    queryKey: ['notifications', 'my-work', ...scope],
    queryFn: ({ signal }) => listNotifications(10, 0, signal),
    enabled: Boolean(user?.id),
    refetchInterval: 180_000,
    retry
  });
  const local = useQuery({
    queryKey: ['local-work', ...scope],
    queryFn: async () => (session ? (await listLocalWork(session.scope)) ?? [] : []),
    enabled: Boolean(user?.id && session),
    refetchOnWindowFocus: true,
    retry: false
  });

  const sources = [
    { query: approvals, enabled: canApprove, name: 'approvals' },
    { query: returned, enabled: isSupervisor, name: 'returned site updates' },
    { query: alerts, enabled: true, name: 'alerts' },
    { query: local, enabled: Boolean(session), name: 'drafts on this device' }
  ].filter((source) => source.enabled);
  const loading = sources.some((source) => source.query.isPending && source.query.fetchStatus !== 'idle');
  const failed = sources
    .filter((source) => source.query.isError && !denied(source.query.error))
    .map((source) => source.name);

  const items = buildMyWorkItems({
    approvals: approvals.data?.items,
    returnedUpdates: returned.data?.items,
    alerts: (alerts.data?.items ?? []).flatMap((notification) => {
      const link = notificationWorkflowLink(notification);
      return link ? [{ notification, to: link.to }] : [];
    }),
    localWork: local.data,
    now: new Date()
  });
  const shown = items.slice(0, visibleLimit);
  const approvalsBeyond = Math.max(0, (approvals.data?.total ?? 0) - (approvals.data?.items.length ?? 0));

  return (
    <section aria-labelledby="dashboard-my-work" className="rounded-lg border border-theme-border bg-theme-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="dashboard-my-work" className="font-semibold">Action needed</h2>
        {!loading && items.length > 0 && (
          <span className="text-sm tabular-nums text-theme-text-secondary">
            {items.length} {items.length === 1 ? 'item' : 'items'}
          </span>
        )}
      </div>
      {loading && items.length === 0 ? (
        <p className="mt-2 text-sm text-theme-text-secondary" role="status">Checking what needs you…</p>
      ) : shown.length ? (
        <ul className="mt-2 divide-y divide-theme-border">
          {shown.map((item) => (
            <li key={item.id}>
              <Link
                to={item.to}
                className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 py-2 hover:bg-theme-main focus-visible:bg-theme-main"
              >
                <span className="min-w-0">
                  <span className="block break-words font-medium text-theme-link">{item.title}</span>
                  <span className="block text-sm text-theme-text-secondary">{item.detail}</span>
                </span>
                <span className="flex items-center gap-2">
                  {item.badge && <StatusBadge tone={item.tone}>{item.badge}</StatusBadge>}
                  <span aria-hidden="true" className="button-secondary">{item.action}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : failed.length === 0 ? (
        <p className="mt-2 text-sm text-theme-text-secondary">
          Nothing is waiting for you right now.
        </p>
      ) : null}
      {(items.length > visibleLimit || approvalsBeyond > 0) && (
        <p className="mt-2 text-sm text-theme-text-secondary">
          {approvalsBeyond > 0
            ? `${approvalsBeyond} more ${approvalsBeyond === 1 ? 'approval is' : 'approvals are'} in the approvals inbox.`
            : `${items.length - visibleLimit} more ${items.length - visibleLimit === 1 ? 'item' : 'items'} not shown.`}
        </p>
      )}
      {failed.length > 0 && (
        <p className="mt-2 text-sm text-theme-status-error-text" role="alert">
          Could not check {failed.join(' and ')}. The list may be incomplete.{' '}
          <button
            type="button"
            className="min-h-11 underline"
            onClick={() => sources.forEach((source) => {
              if (source.query.isError) void source.query.refetch();
            })}
          >
            Try again
          </button>
        </p>
      )}
      {viewAllTo && (
        <Link className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-theme-link underline"
          to={viewAllTo}>
          View all
        </Link>
      )}
    </section>
  );
}
