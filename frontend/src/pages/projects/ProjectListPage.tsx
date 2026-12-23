import { FilterBar } from '../../components/shared/FilterBar';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { DataTable } from '../../components/shared/DataTable';
import { Button } from '../../components/shared/Button';
import { EmptyState } from '../../components/shared/EmptyState';
import { PageGuide } from '../../components/help/PageGuide';
import { Pagination } from '../../components/shared/Pagination';
import { formatApiError } from '../../api/errors';
import { listProjects } from '../../api/projects';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { ProjectCreateForm } from './ProjectCreateForm';
import { ProjectDetailPanel } from './ProjectDetailPanel';
import { ProjectAssignmentNotice, ProjectInput, ProjectSelect, projectActionClass } from './ProjectFields';
import { projectGuides } from '../../guidance/content/projects';

const pageSize = 25;
const projectIdPattern = /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;

export function ProjectListPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const canManage = user?.permissions?.includes('projects:manage') ?? false;
  const needsAssignment = ['group_project_manager', 'mep_project_manager'].includes(user?.role ?? '');
  const canSetUpFinances = ['managing_director', 'operations_director'].includes(user?.role ?? '');
  const canCreate = canManage && (needsAssignment || canSetUpFinances);
  const [createdNotice, setCreatedNotice] = useState('');
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const [params, setParams] = useSearchParams();
  // `?create=1` reopens the form, so a saved project draft can be resumed from the dashboard.
  const [creating, setCreating] = useState(() => canCreate && params.get('create') === '1');
  useEffect(() => {
    if (params.get('create') === null) return;
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.delete('create');
      return next;
    }, { replace: true });
  }, [params, setParams]);
  const requestedProject = params.get('projectId') ?? '';
  const projectId = projectIdPattern.test(requestedProject) ? requestedProject : '';
  const projectFormOpen = useRef(false);
  const lastProject = useRef('');
  const listRegion = useRef<HTMLElement>(null);

  useEffect(() => {
    if (projectId) {
      lastProject.current = projectId;
    } else if (lastProject.current) {
      const controls = listRegion.current?.querySelectorAll<HTMLButtonElement>('[data-project]');
      const control = Array.from(controls ?? []).find(
        (button) => button.dataset.project === lastProject.current && button.getClientRects().length
      );
      (control ?? listRegion.current)?.focus();
      lastProject.current = '';
    }
  }, [projectId]);

  function setProjectId(id: string) {
    if (id === projectId) return;
    if (projectFormOpen.current && !window.confirm('Close the current project and discard unsaved edits?')) return;
    projectFormOpen.current = false;
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (id) next.set('projectId', id);
      else next.delete('projectId');
      next.delete('view');
      return next;
    });
  }
  const debouncedSearch = useDebouncedSearch(search);
  const list = useQuery({
    queryKey: ['projects', 'page', user?.id, user?.role, status, debouncedSearch, page],
    queryFn: ({ signal }) =>
      listProjects({
        status: status || undefined,
        search: debouncedSearch || undefined,
        offset: page * pageSize,
        limit: pageSize,
        include_own_unassigned: needsAssignment
      }, signal)
  });
  const filtered = Boolean(status || search.trim() || debouncedSearch);
  const emptyRegister = list.isSuccess && list.data.total === 0 && !filtered && page === 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-theme-text-primary">Projects</h1>
        <div className="flex flex-wrap items-center gap-2">
          {canCreate && !creating && !emptyRegister && (
            <button className={projectActionClass} type="button" onClick={() => setCreating(true)}>
              New project
            </button>
          )}
          <PageGuide guide={projectGuides.projects} freshAt={list.dataUpdatedAt} steps={['browse', canCreate && 'create',
            canCreate && needsAssignment && 'awaitAssignment']} />
        </div>
      </div>
      {canCreate && creating && (
        <ProjectCreateForm
          planningOnly={user?.role === 'mep_project_manager'}
          allowFinancialSetup={canSetUpFinances}
          onCancel={() => setCreating(false)}
          onCreated={(project, draftCleared) => {
            setCreating(false);
            if (needsAssignment) {
              setSearch('');
              setStatus('');
              setPage(0);
            }
            setProjectId(needsAssignment ? '' : project.id);
            setCreatedNotice([
              needsAssignment
                ? `Project ${project.code} created. A director must assign your project access.`
                : '',
              draftCleared ? '' : 'Project saved. Its local draft could not be cleared; check the register before retrying.'
            ].filter(Boolean).join(' '));
            void queryClient.invalidateQueries({ queryKey: ['projects'] });
            void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
          }}
        />
      )}
      {createdNotice && <p role="status">{createdNotice}</p>}
      <section ref={listRegion} tabIndex={-1} aria-label="Project register"
        className="overflow-hidden rounded-lg border border-theme-border bg-theme-card">
        <FilterBar label="Project filters">
          <ProjectInput
            label="Search projects"
            type="search"
            maxLength={100}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(0);
            }}
          />
          <ProjectSelect
            label="Project status"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(0);
            }}
          >
            <option value="">All statuses</option>
            <option value="planning">Planning</option>
            <option value="active">Active</option>
            <option value="on_hold">On hold</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </ProjectSelect>
        </FilterBar>
        {list.isPending && (
          <p className="p-4" role="status">
            Loading projects…
          </p>
        )}
        {list.isError && (
          <div className="p-4" role="alert">
            <p>{formatApiError(list.error, 'Unable to load projects.')}</p>
            <button
              className={projectActionClass}
              type="button"
              onClick={() => void list.refetch()}
            >
              Retry
            </button>
          </div>
        )}
        {list.data && !list.isError && (
          <>
            {list.isFetching && (
              <p className="p-4 text-sm" role="status">
                Updating project results…
              </p>
            )}
            {list.data.items.length ? (
              <DataTable label="Projects" rows={list.data.items} rowKey={(project) => project.id}
                columns={[
                  { name: 'Project', cell: (project) => <>
                    {project.assignment_required ? (
                      <p className="font-semibold">{project.name}</p>
                    ) : (
                      <button type="button" data-project={project.id} className="min-h-11 text-left font-semibold text-theme-link hover:underline"
                        onClick={() => setProjectId(project.id)}>{project.name}</button>
                    )}
                    {project.assignment_required && <ProjectAssignmentNotice />}
                    <p className="text-xs text-theme-text-secondary">{project.code}</p>
                  </> },
                  { name: 'Client', cell: (project) => project.client_name || '—' },
                  { name: 'Deadline', cell: (project) => project.target_end_date },
                  { name: 'Progress', numeric: true, cell: (project) => `${project.progress_percentage}%` },
                  { name: 'Status', cell: (project) => project.status.replace(/_/g, ' ') }
                ]}
                mobileCard={(project) => <>
                  {project.assignment_required ? (
                    <p className="break-words font-semibold">{project.name}</p>
                  ) : (
                    <button type="button" data-project={project.id} className="min-h-11 break-words text-left font-semibold text-theme-link hover:underline"
                      onClick={() => setProjectId(project.id)}>{project.name}</button>
                  )}
                  {project.assignment_required && <ProjectAssignmentNotice />}
                  <p className="text-sm text-theme-text-secondary">{project.code} · {project.client_name || '—'}</p>
                  <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                    <dt>Deadline</dt><dd>{project.target_end_date}</dd>
                    <dt>Progress</dt><dd className="tabular-nums">{project.progress_percentage}%</dd>
                    <dt>Status</dt><dd className="capitalize">{project.status.replace(/_/g, ' ')}</dd>
                  </dl>
                </>}
              />
            ) : (
              <EmptyState
                title={emptyRegister ? 'No projects yet' : 'No projects on this page'}
                description={filtered ? 'No projects match these filters.' : emptyRegister
                  ? canCreate ? 'Create a project to enter its details and dates.' : 'Projects available to your account will appear here.'
                  : 'Go back to another page to see your projects.'}
                action={filtered ? (
                  <Button variant="primary" onClick={() => { setSearch(''); setStatus(''); setPage(0); }}>
                    Clear filters
                  </Button>
                ) : emptyRegister && canCreate && !creating ? (
                  <Button variant="primary" onClick={() => setCreating(true)}>New project</Button>
                ) : undefined}
              />
            )}
            <Pagination label="Project pages" offset={page * pageSize} limit={pageSize}
              total={list.data.total} pending={list.isFetching} onOffsetChange={(offset) => setPage(offset / pageSize)} />
          </>
        )}
      </section>
      {requestedProject && !projectId && (
        <p role="alert" className="alert-error rounded-lg p-4">This project link is invalid.</p>
      )}
      {projectId && (
        <ProjectDetailPanel
          key={projectId}
          projectId={projectId}
          onClose={() => setProjectId('')}
          formOpenRef={projectFormOpen}
        />
      )}
    </div>
  );
}
