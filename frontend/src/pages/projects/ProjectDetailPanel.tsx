import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState, type RefObject } from 'react';
import { useSearchParams } from 'react-router-dom';

import { isAccessDenied, normalizeApiError } from '../../api/errors';
import { getProject } from '../../api/projects';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { PageGuide } from '../../components/help/PageGuide';
import { WorkflowNotice } from '../../components/shared/WorkflowNotice';
import { useAuth } from '../../context/useAuth';
import { ProjectBoq } from './ProjectBoq';
import { projectActionClass } from './ProjectFields';
import { ProjectOverview } from './ProjectOverview';
import { ProjectTeam } from './ProjectTeam';
import { ProjectTimeline } from './ProjectTimeline';
import { projectGuides } from '../../guidance/content/projects';

const views = [
  ['overview', 'Overview'],
  ['boq', 'BOQ'],
  ['team', 'Team'],
  ['timeline', 'Timeline']
] as const;

export function ProjectDetailPanel({
  projectId,
  onClose,
  formOpenRef
}: {
  projectId: string;
  onClose: () => void;
  formOpenRef: RefObject<boolean>;
}) {
  const { user } = useAuth();
  const canViewFinancial = user?.permissions?.includes('financial:view') ?? false;
  const [params, setParams] = useSearchParams();
  const [editing, setEditing] = useState(false);
  const [addingBoqItem, setAddingBoqItem] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const tab = views.find(([key]) => key === params.get('view'))?.[0] ?? 'overview';
  const detail = useQuery({
    queryKey: ['project-detail', projectId, user?.id],
    queryFn: ({ signal }) => getProject(projectId, signal),
    retry: false
  });
  const project = isAccessDenied(detail.error) ? undefined : detail.data;
  const actions = project?.allowed_actions ?? [];
  const canEdit = actions.includes('edit_project');

  useEffect(() => {
    formOpenRef.current = editing || addingBoqItem;
    return () => { formOpenRef.current = false; };
  }, [addingBoqItem, editing, formOpenRef]);
  useEffect(() => { heading.current?.focus(); }, [projectId]);

  return (
    <section
      className="space-y-4 rounded-lg border border-theme-border bg-theme-card p-4"
      aria-label="Project details"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 ref={heading} tabIndex={-1} className="text-lg font-semibold">{project?.name ?? 'Project details'}</h3>
          {project && <p className="text-sm text-theme-text-secondary">{project.code}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button className={projectActionClass} type="button" onClick={onClose}>
            Close details
          </button>
          {project && <PageGuide guide={projectGuides.projectDetails} freshAt={detail.dataUpdatedAt} stage={project.status.replace(/_/g, ' ')}
            steps={[
              tab === 'overview' && 'overview', tab === 'overview' && detail.isSuccess && canEdit && 'edit',
              tab === 'boq' && 'boq', tab === 'boq' && detail.isSuccess && actions.includes('add_boq_item') && 'addBoq',
              tab === 'team' && 'team',
              tab === 'team' && detail.isSuccess && project.allowed_member_actions?.includes('assign') && 'assignTeam',
              tab === 'team' && detail.isSuccess && project.allowed_member_actions?.includes('revoke') && 'revokeTeam',
              tab === 'timeline' && 'overview', tab === 'timeline' && detail.isSuccess && actions.includes('manage_tasks') && 'tasks',
              project.is_read_only && 'finalized'
            ]} />}
        </div>
      </div>
      {detail.isPending && <p role="status">Loading project details…</p>}
      {detail.isError && (
        <ApiErrorNotice error={normalizeApiError(detail.error, 'Unable to load this project.')}
          pending={detail.isFetching} actions={[{ label: 'Retry details', onClick: () => void detail.refetch(), retry: true }]} />
      )}
      {project && (
        <>
          {detail.isFetching && (
            <p role="status" className="text-sm">
              Refreshing project details…
            </p>
          )}
          {detail.isError && <p className="text-sm">Showing the last loaded details.</p>}
          {project.is_read_only && (
            <WorkflowNotice stage={project.status === 'cancelled' ? 'Cancelled' : 'Completed'}
              blockedReason="This project is finalized and cannot be edited. Contact a director if a correction is required." />
          )}
          <nav data-help-avoid="" className="flex flex-wrap gap-2" aria-label="Project detail views">
            {views.map(([key, name]) => (
              <button
                key={name}
                aria-pressed={key === tab}
                type="button"
                className={`${projectActionClass} ${key === tab ? 'border-brand-600 text-brand-600' : ''}`}
                onClick={() => {
                  if (key === tab) return;
                  setParams((current) => {
                    const next = new URLSearchParams(current);
                    next.set('view', key);
                    return next;
                  });
                }}
              >
                {name}
              </button>
            ))}
          </nav>
          <div hidden={tab !== 'overview'}>
            <ProjectOverview
              project={project}
              canEdit={canEdit}
              canViewFinancial={canViewFinancial}
              canEditFinancial={actions.includes('edit_budget')}
              refresh={() => void detail.refetch()}
              editing={editing}
              setEditing={setEditing}
            />
          </div>
          <div hidden={tab !== 'boq'}>
            <PdfRecordActions
              label="BOQ PDF" authorized={tab === 'boq' && detail.isSuccess}
              path={`/projects/${project.id}/boq.pdf`}
              sourceIdentity={`${project.id}:${project.revision}:boq`}
              onDenied={() => void detail.refetch()}
            />
            <ProjectBoq
              project={project}
              canViewFinancial={canViewFinancial}
              canAddBoqItem={actions.includes('add_boq_item')}
              addingBoqItem={addingBoqItem}
              setAddingBoqItem={setAddingBoqItem}
            />
          </div>
          <div hidden={tab !== 'team'}>
            <ProjectTeam
              project={project}
              canEdit={canEdit}
              canReviewHrRequests={actions.includes('review_hr_assignments')}
              active={tab === 'team'}
            />
          </div>
          <ProjectTimeline project={project} canEdit={actions.includes('manage_tasks')}
            active={tab === 'timeline'} canExport={detail.isSuccess} />
        </>
      )}
    </section>
  );
}
