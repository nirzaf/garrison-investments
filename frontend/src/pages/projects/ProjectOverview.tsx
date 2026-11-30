import type { ProjectDetail } from '../../api/projects';
import { projectActionClass } from './ProjectFields';
import { ProjectEditor } from './ProjectEditor';

export function ProjectOverview({
  project,
  canEdit,
  canViewFinancial,
  canEditFinancial,
  refresh,
  editing,
  setEditing
}: {
  project: ProjectDetail;
  canEdit: boolean;
  canViewFinancial: boolean;
  canEditFinancial: boolean;
  refresh: () => void;
  editing: boolean;
  setEditing: (editing: boolean) => void;
}) {
  const details = [
    ['Client', project.client_name],
    ['Contract', project.contract_number],
    ['Location', project.location],
    ['Start date', project.start_date],
    ['Target end date', project.target_end_date],
    ['Actual end date', project.actual_end_date],
    ...(canViewFinancial ? [['Budget', project.budget_amount] as const] : []),
    ['Status', project.status.replace(/_/g, ' ')],
    ['Progress', `${project.progress_percentage}%`]
  ];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold">Saved project details</h4>
        {canEdit && !editing && (
          <button className={projectActionClass} type="button" onClick={() => setEditing(true)}>
            Edit project
          </button>
        )}
      </div>
      <dl className="grid gap-3 text-sm sm:grid-cols-3">
        {details.map(([label, value]) => (
          <div key={label}>
            <dt className="font-medium">{label}</dt>
            <dd>{value || '—'}</dd>
          </div>
        ))}
        <div className="sm:col-span-3">
          <dt className="font-medium">Scope of work</dt>
          <dd>{project.scope_of_work}</dd>
        </div>
        {project.description && (
          <div className="sm:col-span-3">
            <dt className="font-medium">Description</dt>
            <dd>{project.description}</dd>
          </div>
        )}
      </dl>
      {editing && (
        <ProjectEditor
          project={project}
          canSave={canEdit}
          canEditFinancial={canEditFinancial}
          onClose={() => setEditing(false)}
          refresh={refresh}
        />
      )}
      <div>
        <h4 className="font-semibold">Milestones</h4>
        {project.milestones.length ? (
          <ul className="mt-1 space-y-1 text-sm">
            {project.milestones.map((item) => (
              <li key={item.id}>
                {item.name} · {item.planned_start_date || 'No planned start'} to{' '}
                {item.planned_end_date || 'no planned end'}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm">No milestones.</p>
        )}
      </div>
    </div>
  );
}
