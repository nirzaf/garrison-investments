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
import { preferredNavigation, visibleNavigation } from '../../components/layout/navigation';
import { DataState } from '../../components/shared/DataState';
import { PageHeader } from '../../components/shared/PageHeader';
import { getBrowserSession } from '../../api/browserSession';
import { useAuth } from '../../context/useAuth';
import { EmptyState } from '../../components/shared/EmptyState';
import { ProjectAssignmentNotice } from '../projects/ProjectFields';
import { MyWorkPanel } from './MyWorkPanel';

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
  const approvalDestination = destination('approvals');
  const reportDestination = destination('reports');
  const canApprove = user?.permissions?.includes('reports:approve') ?? false;
  const pendingReportsDestination = approvalDestination && canApprove
    ? `${approvalDestination}?tab=reports` : reportDestination;
  const materialsDestination = destination('materials');
  const siteUpdatesDestination = destination('supervisor-updates');
  const myWorkLinks = [
    approvalDestination && { label: 'Open approvals', to: approvalDestination },
    reportDestination && { label: 'Open reports', to: reportDestination },
    { label: 'Open notifications', to: '/notifications' }
  ].filter((link): link is { label: string; to: string } => Boolean(link));
  const quickActions = preferredNavigation(user?.role ?? '', visible)
    .filter((item) => item.to !== approvalDestination)
    .slice(0, 4);
  const metrics = data && (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
      <MetricCard label="Active projects" value={data.active_projects} to={destination('projects')} />
      <MetricCard label="Pending reports" value={data.pending_reports} to={pendingReportsDestination} />
      <MetricCard label="Approved reports" value={data.approved_reports} to={destination('reports')} />
      <MetricCard label="Pending documents" value={data.pending_documents} to={destination('documents')} />
      <MetricCard label="Unread alerts" value={data.unread_notifications} to="/notifications" />
    </div>
  );

  return (
    <section className="space-y-7">
      <PageHeader title="Operations overview" />
      <div className="grid gap-4 md:grid-cols-2">
        <MyWorkPanel links={myWorkLinks} />
        <section className="rounded-lg border border-theme-border bg-theme-card p-4">
          <h2 className="mb-3 font-semibold">Quick actions</h2>
          <div className="flex flex-wrap gap-2">
            {quickActions.map((item) => <Link className="button-secondary" key={item.id} to={item.to}>
              {item.id === 'reports' ? item.to.endsWith('/daily') ? 'Open daily reports' : 'Open site updates'
                : `Open ${item.label.toLowerCase()}`}
            </Link>)}
          </div>
        </section>
      </div>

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

      <DashboardData query={summary} message="Could not load the operations overview.">
        <div className="space-y-7">
          {metrics}
          {data?.site_operations && (
            <section className="space-y-3">
              <h3 className="font-semibold">Site workflow status</h3>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <MetricCard label="Confirmed site updates" value={data.site_operations.confirmed_progress} />
                <MetricCard label="Site updates awaiting review" value={data.site_operations.progress_awaiting_review}
                  to={siteUpdatesDestination} />
                <MetricCard label="Material requests awaiting review" value={data.site_operations.material_requests_awaiting_review}
                  to={materialsDestination && `${materialsDestination}?view=requests`} />
                <MetricCard label="Registrations awaiting engineer review" value={data.site_operations.registrations_awaiting_review}
                  to={materialsDestination && `${materialsDestination}?view=registrations`} />
                <MetricCard label="Confirmed inventory registrations" value={data.site_operations.confirmed_registrations} />
                <MetricCard label="Confirmed site workers present today" value={data.site_operations.confirmed_present_today} />
              </div>
            </section>
          )}

          {data?.recent_activity.length ? (
            <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
              <h3 className="text-base font-semibold text-theme-text-primary">Recent Activity</h3>
              <div className="mt-3 divide-y divide-theme-border">
                {data.recent_activity.map((item) => (
                  <p className="py-2 text-sm text-theme-text-secondary" key={item}>
                    {item}
                  </p>
                ))}
              </div>
            </section>
          ) : data && !summary.isError && summary.fetchStatus !== 'paused' ? (
            <EmptyState
              description="Operational activity will appear after reports or approvals are created."
              title="No recent activity"
            />
          ) : null}
        </div>
      </DashboardData>

      {showCelebrations && <div className="grid gap-4 lg:grid-cols-2">
        <CelebrationCard
          title="Upcoming birthdays — 7 days"
          query={birthdayQuery}
          offset={birthdayOffset}
          setOffset={setBirthdayOffset}
          renderItem={(person) => (
            <li className="flex justify-between gap-3 py-2" key={`${person.month}-${person.day}-${person.name}`}>
              <span>{person.name}</span>
              <time dateTime={`--${String(person.month).padStart(2, '0')}-${String(person.day).padStart(2, '0')}`}>
                {formatDayMonth(person.month, person.day)}
              </time>
            </li>
          )}
        />
        <CelebrationCard
          title="Work anniversaries — 30 days"
          query={anniversaryQuery}
          offset={anniversaryOffset}
          setOffset={setAnniversaryOffset}
          renderItem={(person) => (
            <li className="flex justify-between gap-3 py-2" key={`${person.month}-${person.day}-${person.name}-${person.completed_years}`}>
              <span>{person.name}</span>
              <span>{formatDayMonth(person.month, person.day)} · {person.completed_years} {person.completed_years === 1 ? 'year' : 'years'}</span>
            </li>
          )}
        />
      </div>}

    </section>
  );
}

function formatDayMonth(month: number, day: number): string {
  return new Intl.DateTimeFormat(undefined, {
    day: 'numeric', month: 'short', timeZone: 'UTC'
  }).format(new Date(Date.UTC(2000, month - 1, day, 12)));
}

type CelebrationCardProps<T> = {
  title: string;
  query: UseQueryResult<{ items: T[]; total: number }>;
  offset: number;
  setOffset: (offset: number) => void;
  renderItem: (item: T) => React.ReactNode;
};

function CelebrationCard<T>({
  title, query, offset, setOffset, renderItem
}: CelebrationCardProps<T>) {
  const pageSize = 25;
  const total = query.data?.total ?? 0;
  return (
    <section aria-label={title} className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
      <h3 className="font-semibold text-theme-text-primary">{title}</h3>
      <DashboardData query={query} message="Could not load this list.">
        {!query.isError && query.fetchStatus !== 'paused' && query.data?.items.length === 0 && (
          <p className="mt-3 text-sm text-theme-text-secondary">No upcoming dates.</p>
        )}
        {query.data && query.data.items.length > 0 && (
          <ul className="mt-2 divide-y divide-theme-border">{query.data.items.map(renderItem)}</ul>
        )}
        {query.data && !query.isError && query.fetchStatus !== 'paused' &&
          (offset > 0 || offset + pageSize < query.data.total) && (
          <nav aria-label={`${title} pages`} className="mt-3 flex items-center justify-between text-sm">
            <button type="button" className="text-brand-600 underline" disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - pageSize))}>Previous</button>
            <span>{Math.min(offset + 1, total)}–{Math.min(offset + pageSize, total)} of {total}</span>
            <button type="button" className="text-brand-600 underline" disabled={offset + pageSize >= total}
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
