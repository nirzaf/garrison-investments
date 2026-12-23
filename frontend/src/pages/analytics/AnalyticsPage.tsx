import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react';

import {
  downloadExport,
  getAnalyticsSummary,
  type AnalyticsExport,
  type AnalyticsFilters,
  type AnalyticsSummary
} from '../../api/analytics';
import { labelledAmount, useBusinessPolicy } from '../../api/businessPolicy';
import { getBrowserSession } from '../../api/browserSession';
import { formatApiError, isAccessDenied, normalizeApiError } from '../../api/errors';
import { listProjects } from '../../api/projects';
import { EmptyState } from '../../components/shared/EmptyState';
import { ErrorBoundary } from '../../components/shared/ErrorBoundary';
import { useAuth } from '../../context/useAuth';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { PageGuide } from '../../components/help/PageGuide';
import { recordGuides } from '../../guidance/content/records';

const ProjectProgressChart = lazy(() =>
  import('./AnalyticsCharts').then(({ ProjectProgressChart }) => ({ default: ProjectProgressChart }))
);
const MaterialUsageChart = lazy(() =>
  import('./AnalyticsCharts').then(({ MaterialUsageChart }) => ({ default: MaterialUsageChart }))
);
const chartLoading = <p className="min-h-[300px]" role="status">Loading chart…</p>;

const exportOptions: [AnalyticsExport, string][] = [
  ['project-progress', 'Project XLSX'],
  ['material-usage', 'Material XLSX'],
  ['management-summary', 'Summary PDF']
];

const filterFields = [
  ['date_from', 'Activity from', 'date'],
  ['date_to', 'Activity through', 'date'],
  ['location', 'Project-panel location', 'text'],
  ['department', 'Project scope or material category', 'text']
] as const;

export function AnalyticsPage() {
  const { user } = useAuth();
  const identity = JSON.stringify([
    user?.id, user?.role, user?.permissions, getBrowserSession()?.scope.generation
  ]);
  return <AnalyticsContent key={identity} identity={identity} />;
}

function AnalyticsContent({ identity }: { identity: string }) {
  const { user } = useAuth();
  const canFilterProject = user?.permissions?.includes('projects:read') ?? false;
  const canViewInventory = user?.permissions?.includes('inventory:view') ?? false;
  const canViewFinancial = user?.permissions?.includes('financial:view') ?? false;
  const companyAnalytics = user?.permissions?.includes('dashboard:company') ?? false;
  const policy = useBusinessPolicy();
  const [lastSuccessful, setLastSuccessful] = useState<{
    data: AnalyticsSummary;
    filters: AnalyticsFilters;
    projectName: string;
  } | null>(null);
  const [draft, setDraft] = useState<AnalyticsFilters>({});
  const [filters, setFilters] = useState<AnalyticsFilters>({});
  const [projectSearch, setProjectSearch] = useState('');
  const [selectedProjectName, setSelectedProjectName] = useState('');
  const [appliedProjectName, setAppliedProjectName] = useState('');
  const [dateError, setDateError] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const exporting = useRef(new Set<AnalyticsExport>());
  const exportController = useRef<AbortController>(null);
  useEffect(() => {
    const controller = new AbortController();
    exportController.current = controller;
    return () => controller.abort();
  }, []);
  const [pending, setPending] = useState<AnalyticsExport[]>([]);
  const search = useDebouncedSearch(projectSearch);
  const projects = useQuery({
    queryKey: ['analytics-projects', identity, search],
    queryFn: ({ signal }) => listProjects({ search: search || undefined }, signal),
    enabled: canFilterProject
  });
  const summary = useQuery({
    queryKey: ['analytics-summary', identity, filters],
    queryFn: ({ signal }) => getAnalyticsSummary(filters, signal)
  });

  const accessDenied = isAccessDenied(summary.error ?? summary.failureReason);
  const projectFilterDenied = accessDenied || isAccessDenied(projects.error ?? projects.failureReason);
  const projectOptions = projectFilterDenied ? [] : projects.data?.items ?? [];
  const summaryError = normalizeApiError(summary.error, 'Unable to load analytics.');
  const previous = lastSuccessful;
  if (accessDenied && lastSuccessful) {
    setLastSuccessful(null);
  } else if (
    summary.isSuccess &&
    (previous?.data !== summary.data || previous.filters !== filters)
  ) {
    setLastSuccessful({
      data: summary.data,
      filters,
      projectName: appliedProjectName
    });
  }
  const displayed = accessDenied ? undefined : (summary.data ?? previous?.data);
  const showingPrevious = displayed !== undefined && (summary.isPending || summary.isError);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (draft.date_from && draft.date_to && draft.date_from > draft.date_to) {
      setDateError('Choose an end date on or after the start date.');
      return;
    }
    setDateError(null);
    const projectId = canFilterProject && !projectFilterDenied ? draft.project_id || undefined : undefined;
    if (projectFilterDenied) {
      setDraft({ ...draft, project_id: undefined });
      setSelectedProjectName('');
      if (canFilterProject) void projects.refetch();
    }
    setAppliedProjectName(projectId ? selectedProjectName : '');
    setFilters({
      project_id: projectId,
      date_from: draft.date_from || undefined,
      date_to: draft.date_to || undefined,
      location: draft.location?.trim() || undefined,
      department: draft.department?.trim() || undefined
    });
  }

  async function exportData(path: AnalyticsExport) {
    const signal = exportController.current?.signal;
    if (!summary.isSuccess || accessDenied || !signal || signal.aborted ||
        exporting.current.has(path) || (path === 'material-usage' && !canViewInventory)) return;
    exporting.current.add(path);
    setPending([...exporting.current]);
    setExportError(null);
    try {
      await downloadExport(path, filters, signal);
    } catch (cause) {
      if (!signal.aborted) setExportError(formatApiError(cause, 'Unable to download the export.'));
    } finally {
      exporting.current.delete(path);
      if (!signal.aborted) setPending([...exporting.current]);
    }
  }

  const progressData =
    displayed?.projects.map((project) => ({
      name: project.project_name,
      Progress: Number(project.progress_percentage)
    })) ?? [];

  const materialData =
    displayed?.material_usage.map((item) => ({
      name: item.item_name,
      Issued: Number(item.issued_quantity),
      Consumed: Number(item.consumed_quantity)
    })) ?? [];

  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-brand-600">Management</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h1 className="text-2xl font-semibold text-theme-text-primary">Analytics And Exports</h1>
            <PageGuide guide={recordGuides.analytics} steps={['filter', 'dates', 'export']} />
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {exportOptions.filter(([path]) => path !== 'material-usage' || canViewInventory).map(([path, label]) => (
            <button
              className="button-secondary gap-2"
              disabled={pending.includes(path) || !summary.isSuccess || accessDenied}
              key={path}
              onClick={() => void exportData(path)}
              type="button"
            >
              <Download className="h-4 w-4" />
              {pending.includes(path) ? 'Downloading…' : label}
            </button>
          ))}
          <PdfRecordActions
            label="Project PDF" preview={false}
            authorized={summary.isSuccess && !accessDenied}
            path="/export/project-progress.pdf" params={filters}
            sourceIdentity={`${identity}:${JSON.stringify(filters)}`}
          />
        </div>
      </div>

      <form
        className="space-y-3 rounded-lg border border-theme-border bg-theme-card p-4"
        onSubmit={applyFilters}
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {canFilterProject && <>
          <label className="text-sm">
            Search projects
            <input
              className="form-field"
              value={projectSearch}
              onChange={(event) => setProjectSearch(event.target.value)}
            />
          </label>
          <label className="text-sm">
            Project
            <select
              className="form-field"
              disabled={projectFilterDenied}
              value={projectFilterDenied ? '' : draft.project_id ?? ''}
              onChange={(event) => {
                const project = projectOptions.find((item) => item.id === event.target.value);
                setSelectedProjectName(project?.name ?? '');
                setDraft({ ...draft, project_id: event.target.value });
              }}
            >
              <option value="">All accessible projects</option>
              {!projectFilterDenied && draft.project_id &&
                !projectOptions.some((item) => item.id === draft.project_id) && (
                  <option value={draft.project_id}>{selectedProjectName}</option>
                )}
              {projectOptions.map((item) => (
                <option value={item.id} key={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          </>}
          {filterFields.map(([field, label, type]) => (
            <label className="text-sm" key={field}>
              {label}
              <input
                className="form-field"
                type={type}
                maxLength={100}
                value={draft[field] ?? ''}
                onChange={(event) => setDraft({ ...draft, [field]: event.target.value })}
              />
            </label>
          ))}
        </div>
        {canFilterProject && projects.isPending && <p role="status">Loading projects…</p>}
        {canFilterProject && projects.isError && <p role="alert">Unable to load projects.</p>}
        {!canFilterProject && companyAnalytics && (
          <p className="text-sm">Company analytics are available; the project register is not included in your role.</p>
        )}
        {dateError && <p role="alert">{dateError}</p>}
        <div className="flex gap-3">
          <button className="form-button" type="submit">
            Apply filters
          </button>
          <button
            className="form-button"
            type="button"
            onClick={() => {
              setDraft({});
              setFilters({});
              setAppliedProjectName('');
              setSelectedProjectName('');
              setDateError(null);
              setProjectSearch('');
              if (canFilterProject && projectFilterDenied) void projects.refetch();
            }}
          >
            Clear
          </button>
        </div>
        <p className="text-sm text-theme-text-muted">
          Activity dates apply to reports and material movements. Progress, invoiced and paid totals
          are cumulative. Project-panel location applies to the project chart and project export.
        </p>
      </form>
      {exportError && (
        <p role="alert" className="alert-error px-3 py-2">
          {exportError}
        </p>
      )}
      {showingPrevious && previous && (
        <p role="status">
          {summary.isFetching ? 'Refreshing analytics. ' : ''}
          Showing the last successful results for{' '}
          {[
            previous.projectName || 'all accessible projects',
            previous.filters.date_from && `from ${previous.filters.date_from}`,
            previous.filters.date_to && `through ${previous.filters.date_to}`,
            previous.filters.location && `location ${previous.filters.location}`,
            previous.filters.department && `scope or category ${previous.filters.department}`
          ]
            .filter(Boolean)
            .join(' · ')}
          .
        </p>
      )}
      {summary.isFetching && !showingPrevious && summary.data && (
        <p role="status">Refreshing analytics.</p>
      )}
      {summary.isError && (
        <div className="alert-error px-3 py-2" role="alert">
          <p>{summaryError.message}</p>
          {summaryError.resolution && <p>{summaryError.resolution}</p>}
          {!accessDenied && (
            <button className="mt-2 underline" type="button" onClick={() => void summary.refetch()}>
              Retry
            </button>
          )}
        </div>
      )}
      {displayed ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-theme-border bg-theme-card p-4">
            <h2 className="text-base font-semibold text-theme-text-primary">Project progress</h2>
            {progressData.length > 0 ? (
              <div className="mt-4">
                <ErrorBoundary>
                  <Suspense fallback={chartLoading}>
                    <ProjectProgressChart data={progressData} />
                  </Suspense>
                </ErrorBoundary>
                <div className="mt-2 space-y-2">
                  {displayed.projects.map((project) => (
                    <p className="text-xs text-theme-text-muted [overflow-wrap:anywhere]" key={project.project_id}>
                      {project.project_name}: {project.report_count} reports
                      {canViewFinancial && project.invoice_total != null &&
                        `, ${labelledAmount(project.invoice_total, policy.data?.business_currency)} invoiced`}
                    </p>
                  ))}
                </div>
              </div>
            ) : (
              <EmptyState
                title="No project data"
                description="There are no accessible projects for these filters. The project export will be empty."
              />
            )}
          </div>

          {canViewInventory && <div className="rounded-lg border border-theme-border bg-theme-card p-4">
            <h2 className="text-base font-semibold text-theme-text-primary">Material usage</h2>
            {materialData.length > 0 ? (
              <div className="mt-4">
                <ErrorBoundary>
                  <Suspense fallback={chartLoading}>
                    <MaterialUsageChart data={materialData} />
                  </Suspense>
                </ErrorBoundary>
              </div>
            ) : (
              <EmptyState
                title="No material usage"
                description="There are no accessible inventory movements for these filters. The material export will be empty."
              />
            )}
          </div>}
        </div>
      ) : summary.isPending ? (
        <EmptyState title="Loading analytics" description="Management summaries are loading." />
      ) : null}
    </section>
  );
}
