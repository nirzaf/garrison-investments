import { MetricCard } from '../../components/shared/MetricCard';
import { useState } from 'react';
import { useQuery, type UseQueryResult } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { Link } from 'react-router-dom';

import {
  getDashboardSummary,
  getUpcomingAnniversaries,
  getUpcomingBirthdays
} from '../../api/dashboard';
import { listProjects } from '../../api/projects';
import { visibleNavigation } from '../../components/layout/navigation';
import { DataState } from '../../components/shared/DataState';
import { getBrowserSession } from '../../api/browserSession';
import { useAuth } from '../../context/useAuth';
import { EmptyState } from '../../components/shared/EmptyState';
import { ProjectAssignmentNotice } from '../projects/ProjectFields';
import { MyWorkPanel } from './MyWorkPanel';
import { greeting, headlineMetrics, quickCreateActions, siteStatusMetrics } from './dashboardLayout';
import { reportStatusLabel } from '../approvals/approvalLabels';
import { estimatedBusinessClockInstant, useBusinessClock } from '../../businessDate';
import { formatEventTimestamp } from '../../businessDate';
import { ChevronDown } from 'lucide-react';
import { PageGuide } from '../../components/help/PageGuide';
import { guideContent } from '../../guidance/registry';

export function DashboardPage() {
  const { user } = useAuth();
  const scope = [user?.id, user?.role, getBrowserSession()?.scope.generation];
  return <DashboardContent key={JSON.stringify(scope)} />;
}

function DashboardContent() {
  const { user } = useAuth();
  const scope = [user?.id, user?.role, getBrowserSession()?.scope.generation];
  const [birthdayOffset, setBirthdayOffset] = useState(0);
  const [anniversaryOffset, setAnniversaryOffset] = useState(0);
  const birthdayQuery = useQuery({
    queryKey: ['dashboard-celebrations', ...scope, 'birthdays', birthdayOffset],
    queryFn: ({ signal }) => getUpcomingBirthdays(birthdayOffset, 25, signal),
    enabled: Boolean(user?.id),
    refetchOnWindowFocus: true,
    refetchInterval: 300_000,
    retry: (count, error) => count < 1 && !accessDenied(error)
  });
  const anniversaryQuery = useQuery({
    queryKey: ['dashboard-celebrations', ...scope, 'anniversaries', anniversaryOffset],
    queryFn: ({ signal }) => getUpcomingAnniversaries(anniversaryOffset, 25, signal),
    enabled: Boolean(user?.id),
    refetchOnWindowFocus: true,
    refetchInterval: 300_000,
    retry: (count, error) => count < 1 && !accessDenied(error)
  });
  const summary = useQuery({
    queryKey: ['dashboard-summary', ...scope],
    queryFn: ({ signal }) => getDashboardSummary(signal),
    enabled: Boolean(user?.id),
    refetchInterval: 180_000,
    retry: (count, error) => count < 1 && !accessDenied(error)
  });
  const showProjects = Boolean(user?.id && user.permissions?.includes('projects:read')
    && (user.role === 'group_project_manager' || user.role === 'mep_project_manager'));
  const recentProjects = useQuery({
    queryKey: ['projects', 'dashboard', ...scope],
    queryFn: ({ signal }) => listProjects({ include_own_unassigned: true, limit: 5 }, signal),
    enabled: showProjects,
    retry: (count, error) => count < 1 && !accessDenied(error)
  });
  const denied = accessDenied(summary.error);
  const data = denied ? undefined : summary.data;
  // Keep fetched date cards below the first summary layout. Their requests still run in parallel.
  const showCelebrations = summary.isFetched || !summary.isLoading;
  const visible = visibleNavigation(user?.permissions ?? [], user?.role ?? '');
  const destination = (id: string) => visible.find((item) => item.id === id)?.to;
  const destinations = {
    approvals: destination('approvals'),
    reports: destination('reports'),
    projects: destination('projects'),
    documents: destination('documents'),
    materials: destination('materials'),
    supervisorUpdates: destination('supervisor-updates')
  };
  const canApprove = user?.permissions?.includes('reports:approve') ?? false;
  const clock = useBusinessClock();
  const now = estimatedBusinessClockInstant();
  const today = clock && now && new Intl.DateTimeFormat(undefined, {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
    timeZone: clock.business_timezone
  }).format(now);
  const createActions = quickCreateActions({
    role: user?.role ?? '', permissions: user?.permissions ?? [], destinations
  });
  const metrics = data ? headlineMetrics(data, destinations, canApprove) : undefined;
  const siteMetrics = data?.site_operations ? siteStatusMetrics(data.site_operations, destinations) : [];
  const moreMetrics = metrics?.more ?? [];
  const reportLink = (id: string) =>
    destinations.reports === '/reports/daily' ? `/reports/daily?reportId=${encodeURIComponent(id)}` : undefined;

  return (
    <section className="space-y-7">
      <header>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h1 className="text-2xl font-semibold text-theme-text-primary">{now && clock ? greeting(user?.full_name, now, clock.business_timezone) : 'Welcome'}</h1>
          <PageGuide guide={guideContent.dashboard} steps={['act', metrics && 'numbers', createActions.length > 0 && 'create']} />
        </div>
        {today && <p className="mt-1 text-theme-text-secondary">{today}</p>}
      </header>

      <MyWorkPanel now={now} />

      <DashboardData query={summary} message="Could not load the operations overview.">
        {metrics && (
          <section aria-labelledby="dashboard-numbers">
            <h2 id="dashboard-numbers" className="sr-only">Your numbers</h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 max-sm:[&>:last-child:nth-child(odd)]:col-span-2">
              {metrics.headline.map((metric) => (
                <MetricCard key={metric.id} label={metric.label} value={metric.value} to={metric.to}
                  tone={metric.tone} />
              ))}
            </div>
          </section>
        )}
      </DashboardData>

      {createActions.length > 0 && (
        <section aria-labelledby="dashboard-quick-create"
          className="rounded-lg border border-theme-border bg-theme-card p-3 lg:p-4">
          <h2 id="dashboard-quick-create" className="mb-3 font-semibold">Quick create</h2>
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap max-sm:[&>:last-child:nth-child(odd)]:col-span-2">
            {createActions.map((action) => (
              <Link className="button-secondary justify-center text-center" key={action.id} to={action.to}>
                {action.label}
              </Link>
            ))}
          </div>
        </section>
      )}

      {data && (siteMetrics.length > 0 || moreMetrics.length > 0) && (
        <details className="group rounded-lg border border-theme-border bg-theme-card" data-testid="site-status">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 p-4 font-semibold">
            {siteMetrics.length > 0 ? 'Site status' : 'More numbers'}
            <ChevronDown className="size-4 transition-transform group-open:rotate-180 motion-reduce:transition-none"
              aria-hidden="true" />
          </summary>
          <div className="grid gap-4 border-t border-theme-border p-4 sm:grid-cols-2 lg:grid-cols-3">
            {[...siteMetrics, ...moreMetrics].map((metric) => (
              <MetricCard key={metric.id} label={metric.label} value={metric.value} to={metric.to} />
            ))}
          </div>
        </details>
      )}

      {showProjects && (
        <section aria-labelledby="dashboard-recent-projects" className="rounded-lg border border-theme-border bg-theme-card p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="dashboard-recent-projects" className="font-semibold">Recent projects</h2>
            <Link className="button-secondary" to="/projects">View project register</Link>
          </div>
          <DashboardData query={recentProjects} message="Could not load recent projects.">
            {recentProjects.data?.items.length ? (
              <ul className="mt-2 divide-y divide-theme-border">
                {recentProjects.data.items.map((project) => (
                  <li className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2" key={project.id}>
                    {project.assignment_required ? (
                      <span className="break-words font-medium">{project.name}</span>
                    ) : (
                      <Link className="break-words font-medium text-theme-link hover:underline" to={`/projects?projectId=${project.id}`}>
                        {project.name}
                      </Link>
                    )}
                    {project.assignment_required ? (
                      <ProjectAssignmentNotice
                        status={`${project.status.charAt(0).toUpperCase()}${project.status.slice(1).replace(/_/g, ' ')}`}
                      />
                    ) : (
                      <span className="text-sm text-theme-text-secondary">
                        {project.status.replace(/_/g, ' ')}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            ) : <p className="mt-2 text-sm text-theme-text-secondary">No projects to show.</p>}
          </DashboardData>
        </section>
      )}

      {data && (data.recent_activity_items?.length ? (
        <section aria-labelledby="dashboard-recent-activity" className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
          <h2 id="dashboard-recent-activity" className="text-base font-semibold text-theme-text-primary">Recent activity</h2>
          <ul className="mt-3 divide-y divide-theme-border">
            {data.recent_activity_items.map((item) => {
              const to = reportLink(item.entity_id);
              const status = reportStatusLabel(item.status);
              return (
                <li className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2 text-sm" key={item.entity_id}>
                  <span className="min-w-0">
                    {to
                      ? <Link className="font-medium text-theme-link hover:underline" to={to}>{item.label}</Link>
                      : <span className="font-medium">{item.label}</span>}
                    {item.project_name && <span className="text-theme-text-secondary"> · {item.project_name}</span>}
                    <span className="block text-theme-text-secondary">
                      {status.label}
                      {item.actor_name ? ` by ${item.actor_name}` : ''} · {formatEventTimestamp(item.occurred_at)}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      ) : data.recent_activity.length ? (
        <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
          <h2 className="text-base font-semibold text-theme-text-primary">Recent activity</h2>
          <ul className="mt-3 divide-y divide-theme-border">
            {data.recent_activity.map((item) => (
              <li className="py-2 text-sm text-theme-text-secondary" key={item}>{item}</li>
            ))}
          </ul>
        </section>
      ) : !summary.isError && summary.fetchStatus !== 'paused' ? (
        <EmptyState
          description="Operational activity will appear after reports or approvals are created."
          title="No recent activity"
        />
      ) : null)}

      {showCelebrations && (
        <section aria-labelledby="dashboard-coming-up" className="rounded-lg border border-theme-border bg-theme-card p-4 text-sm">
          <h2 id="dashboard-coming-up" className="font-semibold">Coming up</h2>
          <div className="mt-2 grid gap-3 md:grid-cols-2">
            <CelebrationList
              title="Upcoming birthdays — 7 days"
              query={birthdayQuery}
              offset={birthdayOffset}
              setOffset={setBirthdayOffset}
              renderItem={(person) => (
                <li className="flex justify-between gap-3 py-1" key={`${person.month}-${person.day}-${person.name}`}>
                  <span>{person.name}</span>
                  <time dateTime={`--${String(person.month).padStart(2, '0')}-${String(person.day).padStart(2, '0')}`}>
                    {formatDayMonth(person.month, person.day)}
                  </time>
                </li>
              )}
            />
            <CelebrationList
              title="Work anniversaries — 30 days"
              query={anniversaryQuery}
              offset={anniversaryOffset}
              setOffset={setAnniversaryOffset}
              renderItem={(person) => (
                <li className="flex justify-between gap-3 py-1" key={`${person.month}-${person.day}-${person.name}-${person.completed_years}`}>
                  <span>{person.name}</span>
                  <span>{formatDayMonth(person.month, person.day)} · {person.completed_years} {person.completed_years === 1 ? 'year' : 'years'}</span>
                </li>
              )}
            />
          </div>
        </section>
      )}
    </section>
  );
}

function formatDayMonth(month: number, day: number): string {
  return new Intl.DateTimeFormat(undefined, {
    day: 'numeric', month: 'short', timeZone: 'UTC'
  }).format(new Date(Date.UTC(2000, month - 1, day, 12)));
}

type CelebrationListProps<T> = {
  title: string;
  query: UseQueryResult<{ items: T[]; total: number }>;
  offset: number;
  setOffset: (offset: number) => void;
  renderItem: (item: T) => React.ReactNode;
};

function CelebrationList<T>({
  title, query, offset, setOffset, renderItem
}: CelebrationListProps<T>) {
  const pageSize = 25;
  const total = query.data?.total ?? 0;
  return (
    <section aria-label={title}>
      <h3 className="font-medium text-theme-text-secondary">{title}</h3>
      <DashboardData query={query} message="Could not load this list.">
        {!query.isError && query.fetchStatus !== 'paused' && query.data?.items.length === 0 && (
          <p className="mt-1 text-theme-text-muted">No upcoming dates.</p>
        )}
        {query.data && query.data.items.length > 0 && (
          <ul className="mt-1 divide-y divide-theme-border">{query.data.items.map(renderItem)}</ul>
        )}
        {query.data && !query.isError && query.fetchStatus !== 'paused' &&
          (offset > 0 || offset + pageSize < query.data.total) && (
          <nav aria-label={`${title} pages`} className="mt-2 flex items-center justify-between">
            <button type="button" className="min-h-11 text-brand-600 underline" disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - pageSize))}>Previous</button>
            <span>{Math.min(offset + 1, total)}–{Math.min(offset + pageSize, total)} of {total}</span>
            <button type="button" className="min-h-11 text-brand-600 underline" disabled={offset + pageSize >= total}
              onClick={() => setOffset(offset + pageSize)}>Next</button>
          </nav>
        )}
      </DashboardData>
    </section>
  );
}

function accessDenied(error: unknown) {
  return isAxiosError(error) && [401, 403].includes(error.response?.status ?? 0);
}

function DashboardData({ query, message, children }: {
  query: UseQueryResult<unknown>;
  message: string;
  children: React.ReactNode;
}) {
  const retry = () => void query.refetch();
  if (accessDenied(query.error)) return <DataState status="forbidden" />;
  const paused = query.fetchStatus === 'paused';
  if (query.data !== undefined) {
    return query.isError || paused
      ? <DataState status="stale" updatedAt={query.dataUpdatedAt} retry={retry}>{children}</DataState>
      : <DataState status={query.isFetching ? 'refreshing' : 'ready'}>{children}</DataState>;
  }
  if (paused) return <DataState status="offline" />;
  if (query.isError) return <DataState status="error" message={message} retry={retry} />;
  return <DataState status="loading" />;
}
