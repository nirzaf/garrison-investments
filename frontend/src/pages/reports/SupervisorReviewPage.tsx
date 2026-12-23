import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useId, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { formatApiError } from '../../api/errors';
import { listReportProjectOptions } from '../../api/projects';
import {
  listSupervisorUpdates,
  resolveSupervisorReviewProject,
  reviewSupervisorUpdate,
  type SupervisorUpdateRecord
} from '../../api/supervisorUpdates';
import { useAuth } from '../../context/useAuth';
import { PageGuide } from '../../components/help/PageGuide';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { SupervisorUpdateDetails } from './SupervisorEvidence';
import { guideContent } from '../../guidance/registry';

const pageSize = 20;

export function SupervisorReviewPage() {
  const { user } = useAuth();
  const projectInputId = useId();
  const statusInputId = useId();
  const isQs = user?.role === 'quantity_surveyor';
  const resolveLink = isQs || user?.role === 'group_project_manager';
  const [params] = useSearchParams();
  const updateId = params.get('updateId') || undefined;
  const [project, setProject] = useState<{ id: string; name: string }>();
  const [search, setSearch] = useState('');
  const [supervisor, setSupervisor] = useState('');
  const [reportingDate, setReportingDate] = useState('');
  const term = useDebouncedSearch(search);
  const supervisorTerm = useDebouncedSearch(supervisor);
  const [status, setStatus] = useState(isQs ? 'pending_qs' : '');
  const [offset, setOffset] = useState(0);
  const linked = Boolean(updateId && resolveLink);
  const linkedProject = useQuery({
    queryKey: ['supervisor-review-project', user?.id, updateId],
    queryFn: async ({ signal }) => (await resolveSupervisorReviewProject(updateId!, signal)) ?? null,
    enabled: linked
  });
  const selected = linked && linkedProject.isSuccess ? linkedProject.data : linked ? null : project;
  const projectId = selected?.id ?? '';
  const projects = useQuery({
    queryKey: ['supervisor-review-projects', user?.id, term],
    queryFn: ({ signal }) => listReportProjectOptions({ search: term || undefined, limit: 30 }, signal),
    enabled: !updateId
  });
  const options = projects.isSuccess ? projects.data.items : [];
  const selectedOutsideResults = selected && !options.some((option) => option.id === selected.id);
  const canList = (!isQs && !linked) || Boolean(projectId);
  const filters = updateId ? {} : {
    status: status || undefined,
    reporting_date: reportingDate || undefined,
    supervisor_search: supervisorTerm || undefined
  };
  const updates = useQuery({
    queryKey: ['supervisor-review', user?.id, projectId, updateId, filters, updateId ? 0 : offset],
    queryFn: ({ signal }) => listSupervisorUpdates({
      ...filters,
      project_id: projectId || undefined,
      limit: pageSize,
      offset: updateId ? 0 : offset,
      review_only: isQs,
      update_id: updateId
    }, signal),
    enabled: canList
  });
  const count = useQuery({
    queryKey: ['supervisor-review', user?.id, projectId, 'pending-count'],
    queryFn: ({ signal }) => listSupervisorUpdates({
      project_id: projectId, status: 'pending_qs', limit: 1, review_only: true
    }, signal),
    enabled: isQs && Boolean(projectId) && !updateId && (
      status !== 'pending_qs' || Boolean(reportingDate || supervisorTerm)
    )
  });
  const visible = canList && updates.isSuccess && !updates.isPlaceholderData ? updates.data : undefined;
  const pendingCount = isQs && !updateId && visible
    ? (count.isEnabled ? (count.isSuccess ? count.data.total : undefined) : visible.total)
    : undefined;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold text-theme-text-primary">{isQs ? 'Site Progress Verification' : 'Supervisor site updates'}</h1>
        <PageGuide guide={guideContent.supervisorReview} reserve authorized={Boolean(visible)} freshAt={updates.dataUpdatedAt} steps={['read',
          !updates.isFetching && visible?.items.some((update) => update.allowed_actions?.includes('review_qs')) && 'qs',
          !updates.isFetching && visible?.items.some((update) => update.allowed_actions?.includes('review_engineer')) && 'engineer'
        ]} />
      </div>
      {updateId && (
        <Link className="text-brand-600 underline" to="/reports/supervisor-update" onClick={() => {
          if (selected) setProject(selected);
          setStatus(isQs ? 'pending_qs' : '');
          setSupervisor('');
          setReportingDate('');
          setOffset(0);
        }}>{isQs ? 'Back to project verification' : 'All updates'}</Link>
      )}
      {linked && selected && <p>Project · {selected.name}</p>}
      {linked && linkedProject.isPending && <p role="status">Checking project access…</p>}
      {linked && (linkedProject.isError || (linkedProject.isSuccess && !selected)) &&
        <p role="alert">This submission is unavailable.</p>}
      {!updateId && (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm">
            Search projects
            <input
              className="form-field"
              value={search}
              maxLength={100}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <div>
            <label htmlFor={projectInputId} className="block text-sm">Project</label>
            <select
              id={projectInputId}
              className="form-field"
              value={projectId}
              onChange={(event) => {
                setProject(
                  options.find((option) => option.id === event.target.value) ??
                    (event.target.value === projectId ? project : undefined)
                );
                setOffset(0);
              }}
            >
              <option value="">{isQs ? 'Choose a project' : 'All accessible projects'}</option>
              {selectedOutsideResults && <option value={selected.id}>{selected.name}</option>}
              {options.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor={statusInputId} className="block text-sm">Status</label>
            <select
              id={statusInputId}
              className="form-field"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
                setOffset(0);
              }}
            >
              <option value="">All visible statuses</option>
              <option value="pending_qs">Pending QS verification</option>
              <option value="pending_engineer">Pending final confirmation</option>
              <option value="verified">Confirmed</option>
              <option value="rejected">Rejected</option>
              <option value="returned">Returned for correction</option>
              <option value="submitted">Legacy submission awaiting correction</option>
            </select>
          </div>
          <label className="block text-sm">
            Reporting date
            <input className="form-field" type="date" value={reportingDate} onChange={(event) => {
              setReportingDate(event.target.value);
              setOffset(0);
            }} />
          </label>
          <label className="block text-sm">
            Supervisor name
            <input className="form-field" value={supervisor} maxLength={100} onChange={(event) => {
              setSupervisor(event.target.value);
              setOffset(0);
            }} />
          </label>
        </div>
      )}
      {!updateId && projects.isPending && <p role="status">Loading projects…</p>}
      {!updateId && projects.isSuccess && !options.length && <p>No matching projects.</p>}
      {!updateId && projects.isError && <p role="alert">Unable to load projects.</p>}
      {isQs && !updateId && !projectId && <p>Choose a project to view eligible submissions.</p>}
      {pendingCount !== undefined && <p role="status">Pending QS verification: {pendingCount}</p>}
      {canList && updates.isPending && <p role="status">Loading site updates…</p>}
      {canList && updates.isError && (
        <p role="alert">{formatApiError(updates.error, 'Unable to load site updates.')}</p>
      )}
      {visible?.items.length === 0 && <p>No matching updates.</p>}
      {visible?.items.map((update) => (
        <SupervisorUpdateDetails key={update.id} update={update} initiallyOpen={Boolean(updateId)}>
          {update.submission_revision != null &&
            update.allowed_actions?.some(
              (action) => action === 'review_qs' || action === 'review_engineer'
            ) && <ProgressReviewActions key={update.revision} update={update} refreshing={updates.isFetching} />}
        </SupervisorUpdateDetails>
      ))}
      {!updateId && visible && (offset > 0 || visible.total > pageSize) && (
        <div className="flex flex-wrap gap-4 text-sm" aria-label="Site updates pagination">
          <button
            className="form-button"
            disabled={offset === 0}
            type="button"
            onClick={() => setOffset(offset - pageSize)}
          >
            Previous
          </button>
          <button
            className="form-button"
            disabled={offset + pageSize >= visible.total}
            type="button"
            onClick={() => setOffset(offset + pageSize)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}

function ProgressReviewActions({ update, refreshing }: {
  update: SupervisorUpdateRecord;
  refreshing: boolean;
}) {
  const [comments, setComments] = useState('');
  const queryClient = useQueryClient();
  const stage = update.allowed_actions?.includes('review_qs') ? 'qs' : 'engineer';
  const confirmation = update.gpm_confirmation ? 'Group Project Manager' : 'Site Engineer';
  const approvalLabel = stage === 'qs'
    ? (update.gpm_confirmation ? 'Verify & Forward to Group Project Manager' : 'Verify quantities and area')
    : (update.gpm_confirmation ? 'Confirm site progress' : 'Confirm technical progress');
  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ['supervisor-review'] });
    void queryClient.invalidateQueries({ queryKey: ['site-progress-submissions', update.id] });
  }
  const decision = useMutation({
    mutationFn: (value: 'approved' | 'returned' | 'rejected') =>
      reviewSupervisorUpdate(update.id, {
        expected_submission_revision: update.submission_revision!,
        stage,
        decision: value,
        comments
      }),
    onSuccess: refresh
  });
  return (
    <div className="space-y-2 border-t border-theme-border pt-3">
      <label className="block">
        {stage === 'qs' ? 'QS verification comments' : `${confirmation} confirmation comments`}
        <textarea className="form-field" maxLength={2000} value={comments}
          onChange={(event) => setComments(event.target.value)} />
      </label>
      <div className="flex flex-wrap gap-2">
        {([
          ['approved', approvalLabel],
          ['returned', 'Return for Correction'],
          ['rejected', 'Reject Submission']
        ] as const).map(([value, label]) => (
          <button key={value} type="button" className="form-button"
            disabled={decision.isPending || refreshing || (value !== 'approved' && !comments.trim())}
            onClick={() => decision.mutate(value)}>{label}</button>
        ))}
      </div>
      {decision.isError && (
        <div role="alert">
          {formatApiError(decision.error, 'Unable to record the decision.')}
          <button type="button" className="ml-2 underline" onClick={refresh}>Reload update</button>
        </div>
      )}
    </div>
  );
}
