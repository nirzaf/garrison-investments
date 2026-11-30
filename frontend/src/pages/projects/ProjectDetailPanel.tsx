import { useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { useEffect, useRef, useState, type FormEvent, type RefObject } from 'react';
import { useSearchParams } from 'react-router-dom';

import { formatApiError, normalizeApiError, type NormalizedApiError } from '../../api/errors';
import {
  normalizeProjectCreate,
  projectSetupIssues,
  type BoqDraft,
  type MilestoneDraft
} from '../../api/projectSetup';
import {
  assignProjectMember,
  createProjectBoqItem,
  getProject,
  listProjectMembers,
  revokeProjectMember,
  updateProject,
  type ProjectBoqItemPayload,
  type ProjectDetail,
  type ProjectUpdatePayload
} from '../../api/projects';
import { useAuth } from '../../context/useAuth';
import { Dialog } from '../../components/shared/Dialog';
import {
  ProjectInput,
  ProjectSelect,
  ProjectTextArea,
  projectActionClass,
  projectSubmitClass
} from './ProjectFields';
import { ProjectTimeline } from './ProjectTimeline';
import { ProjectHrAssignments } from './ProjectHrAssignments';
import { ProjectUserPicker } from './ProjectUserPicker';

const views = [
  ['overview', 'Overview'],
  ['boq', 'BOQ'],
  ['team', 'Team'],
  ['timeline', 'Timeline']
] as const;

function accessDenied(error: unknown): boolean {
  return isAxiosError(error) && [401, 403, 404].includes(error.response?.status ?? 0);
}

export function ProjectDetailPanel({
  projectId,
  canManage,
  onClose,
  formOpenRef
}: {
  projectId: string;
  canManage: boolean;
  onClose: () => void;
  formOpenRef: RefObject<boolean>;
}) {
  const { user } = useAuth();
  const canViewFinancial = user?.permissions?.includes('financial:view') ?? false;
  const isBoqDirector =
    user?.role === 'managing_director' || user?.role === 'operations_director';
  const [params, setParams] = useSearchParams();
  const [editing, setEditing] = useState(false);
  const [addingBoqItem, setAddingBoqItem] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const tab = views.find(([key]) => key === params.get('view'))?.[0] ?? 'overview';
  const detail = useQuery({
    queryKey: ['project-detail', projectId, user?.id],
    queryFn: () => getProject(projectId)
  });
  const project = accessDenied(detail.error) ? undefined : detail.data;
  const canEdit = canManage && Boolean(project && !project.is_read_only);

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
        <button className={projectActionClass} type="button" onClick={onClose}>
          Close details
        </button>
      </div>
      {detail.isPending && <p role="status">Loading project details…</p>}
      {detail.isError && (
        <div role="alert">
          <p>{formatApiError(detail.error, 'Unable to load this project.')}</p>
          <button
            type="button"
            className={projectActionClass}
            onClick={() => void detail.refetch()}
          >
            Retry details
          </button>
        </div>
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
            <p className="text-sm text-theme-text-secondary">
              This project is finalized and cannot be edited. Contact a director if a correction is required.
            </p>
          )}
          <nav className="flex flex-wrap gap-2" aria-label="Project detail views">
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
              canAddBoqItem={canEdit && canViewFinancial && isBoqDirector}
              refresh={() => void detail.refetch()}
              editing={editing}
              setEditing={setEditing}
            />
          </div>
          <div hidden={tab !== 'boq'}>
            <ProjectBoq
              project={project}
              canViewFinancial={canViewFinancial}
              canAddBoqItem={canEdit && canViewFinancial && isBoqDirector}
              addingBoqItem={addingBoqItem}
              setAddingBoqItem={setAddingBoqItem}
            />
          </div>
          <div hidden={tab !== 'team'}>
            <ProjectTeam
              project={project}
              canEdit={canEdit}
              canReviewHrRequests={canManage}
              active={tab === 'team'}
            />
          </div>
          <ProjectTimeline project={project} canEdit={canEdit} active={tab === 'timeline'} />
        </>
      )}
    </section>
  );
}

function ProjectOverview({
  project,
  canEdit,
  canViewFinancial,
  canAddBoqItem,
  refresh,
  editing,
  setEditing
}: {
  project: ProjectDetail;
  canEdit: boolean;
  canViewFinancial: boolean;
  canAddBoqItem: boolean;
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
          canEditFinancial={canAddBoqItem}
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

function ProjectBoq({ project, canViewFinancial, canAddBoqItem, addingBoqItem, setAddingBoqItem }: {
  project: ProjectDetail;
  canViewFinancial: boolean;
  canAddBoqItem: boolean;
  addingBoqItem: boolean;
  setAddingBoqItem: (adding: boolean) => void;
}) {
  const milestoneNames = new Map(project.milestones.map((item) => [item.id, item.name]));
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold">Bill of quantities</h4>
        {canAddBoqItem && !addingBoqItem && (
          <button
            className={projectActionClass}
            type="button"
            onClick={() => setAddingBoqItem(true)}
          >
            Add BOQ Item
          </button>
        )}
      </div>
      {addingBoqItem && canAddBoqItem && (
        <ProjectBoqItemForm
          project={project}
          onCancel={() => setAddingBoqItem(false)}
          onCreated={() => setAddingBoqItem(false)}
        />
      )}
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <caption className="mb-2 text-left font-semibold">Bill of quantities</caption>
          <thead className="bg-theme-main">
            <tr>
              {[
                'Code',
                'Description',
                'Milestone',
                'Quantity',
                ...(canViewFinancial ? ['Rate', 'Planned amount'] : [])
              ].map(
                (label) => (
                  <th key={label} scope="col" className="p-2">
                    {label}
                  </th>
                )
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-theme-border">
            {project.boq_items.map((item) => (
              <tr key={item.id}>
                <td className="p-2">{item.item_code}</td>
                <td className="p-2">{item.description}</td>
                <td className="p-2">{milestoneNames.get(item.milestone_id ?? '') ?? '—'}</td>
                <td className="p-2">
                  {item.planned_quantity} {item.unit}
                </td>
                {canViewFinancial && (
                  <>
                    <td className="p-2">{item.unit_rate ?? '—'}</td>
                    <td className="p-2">{item.planned_amount ?? '—'}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        {!project.boq_items.length && (
          <p className="p-2 text-sm">No BOQ items added yet.</p>
        )}
      </div>
    </div>
  );
}

function ProjectBoqItemForm({
  project,
  onCancel,
  onCreated
}: {
  project: ProjectDetail;
  onCancel: () => void;
  onCreated: () => void;
}) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<BoqDraft>({
    rowId: 'new-boq-item',
    milestoneId: '',
    item_code: '',
    description: '',
    discipline: '',
    phase: '',
    unit: 'lot',
    planned_quantity: '1',
    unit_rate: '0'
  });
  const [issues, setIssues] = useState<ReturnType<typeof projectSetupIssues>>([]);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const locked = useRef(false);

  function updateDraft(fields: Partial<BoqDraft>) {
    setDraft((current) => ({ ...current, ...fields }));
    setIssues([]);
    setError('');
  }

  function fieldIssues(field: string) {
    return issues
      .filter(
        (issue) =>
          issue.field === field ||
          issue.field === `boq_items.0.${field}` ||
          issue.field.endsWith(`.${field}`)
      )
      .map((issue, index) => (
        <p key={`${issue.field}-${index}`} className="text-sm text-red-700 dark:text-red-300">
          {issue.message}
        </p>
      ));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    setIssues([]);
    try {
      const milestones: MilestoneDraft[] = project.milestones.map((milestone) => ({
        rowId: milestone.id,
        name: milestone.name,
        discipline: milestone.discipline,
        planned_start_date: milestone.planned_start_date,
        planned_end_date: milestone.planned_end_date,
        sort_order: milestone.sort_order
      }));
      const normalized = normalizeProjectCreate({
        name: project.name,
        scope_of_work: project.scope_of_work,
        target_end_date: project.target_end_date,
        status: project.status,
        start_date: project.start_date,
        location: project.location,
        description: project.description,
        client_name: project.client_name,
        contract_number: project.contract_number,
        budget_amount: project.budget_amount,
        milestones,
        boq_items: [draft]
      });
      const payload: ProjectBoqItemPayload = normalized.boq_items[0];
      await createProjectBoqItem(project.id, payload);
      void queryClient.invalidateQueries({ queryKey: ['project-detail', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
      void queryClient.invalidateQueries({ queryKey: ['finance', 'budget', project.id] });
      onCreated();
    } catch (failure) {
      const fieldIssues = projectSetupIssues(failure);
      setIssues(fieldIssues);
      setError(
        fieldIssues.length
          ? 'Correct the BOQ item fields below and try again.'
          : formatApiError(failure, 'Unable to add this BOQ item.')
      );
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  return (
    <form
      onSubmit={(event) => void submit(event)}
      className="space-y-3 rounded-md border border-theme-border p-3"
      aria-label="Add BOQ item"
    >
      <h5 className="font-semibold">Add BOQ Item</h5>
      {error && (
        <p role="alert" className="alert-error rounded-md p-2 text-sm">
          {error}
        </p>
      )}
      <fieldset disabled={pending} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div>
          <ProjectInput
            label="Item code"
            required
            maxLength={50}
            value={draft.item_code}
            onChange={(event) => updateDraft({ item_code: event.target.value })}
          />
          {fieldIssues('item_code')}
        </div>
        <div className="sm:col-span-2">
          <ProjectTextArea
            label="BOQ description"
            required
            value={draft.description}
            onChange={(event) => updateDraft({ description: event.target.value })}
          />
          {fieldIssues('description')}
        </div>
        <ProjectInput
          label="Discipline"
          maxLength={50}
          value={draft.discipline ?? ''}
          onChange={(event) => updateDraft({ discipline: event.target.value })}
        />
        <ProjectInput
          label="Phase"
          maxLength={100}
          value={draft.phase ?? ''}
          onChange={(event) => updateDraft({ phase: event.target.value })}
        />
        <div>
          <ProjectSelect
            label="Linked milestone"
            value={draft.milestoneId}
            onChange={(event) => updateDraft({ milestoneId: event.target.value })}
          >
            <option value="">No milestone</option>
            {project.milestones.map((milestone) => (
              <option key={milestone.id} value={milestone.id}>
                {milestone.name}
              </option>
            ))}
          </ProjectSelect>
          {fieldIssues('milestone_name')}
        </div>
        <div>
          <ProjectInput
            label="Unit"
            required
            maxLength={20}
            value={draft.unit}
            onChange={(event) => updateDraft({ unit: event.target.value })}
          />
          {fieldIssues('unit')}
        </div>
        <div>
          <ProjectInput
            label="Planned quantity"
            required
            inputMode="decimal"
            value={draft.planned_quantity}
            onChange={(event) => updateDraft({ planned_quantity: event.target.value })}
          />
          {fieldIssues('planned_quantity')}
        </div>
        <div>
          <ProjectInput
            label="Unit rate"
            required
            inputMode="decimal"
            value={draft.unit_rate}
            onChange={(event) => updateDraft({ unit_rate: event.target.value })}
          />
          {fieldIssues('unit_rate')}
        </div>
      </fieldset>
      <div className="flex flex-wrap gap-2">
        <button className={projectSubmitClass} type="submit" disabled={pending}>
          {pending ? 'Adding…' : 'Save BOQ item'}
        </button>
        <button className={projectActionClass} type="button" disabled={pending} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

const editableProjectFields = {
  name: 'Project name',
  client_name: 'Client',
  contract_number: 'Contract number',
  location: 'Location',
  scope_of_work: 'Scope of work',
  description: 'Description',
  start_date: 'Start date',
  target_end_date: 'Target end date',
  actual_end_date: 'Actual end date',
  budget_amount: 'Budget',
  status: 'Status'
} as const;
type ProjectField = keyof typeof editableProjectFields;
const editorFields = Object.keys(editableProjectFields) as ProjectField[];

function ProjectEditor({
  project,
  canSave,
  canEditFinancial,
  onClose,
  refresh
}: {
  project: ProjectDetail;
  canSave: boolean;
  canEditFinancial: boolean;
  onClose: () => void;
  refresh: () => void;
}) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState({
    expected_revision: project.revision,
    name: project.name,
    client_name: project.client_name ?? '',
    contract_number: project.contract_number ?? '',
    location: project.location ?? '',
    scope_of_work: project.scope_of_work,
    description: project.description ?? '',
    start_date: project.start_date ?? '',
    target_end_date: project.target_end_date,
    actual_end_date: project.actual_end_date ?? '',
    budget_amount: project.budget_amount ?? '',
    status: project.status
  });
  const [error, setError] = useState<NormalizedApiError | null>(null);
  const [needsComparison, setNeedsComparison] = useState(false);
  const [reviewReady, setReviewReady] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const [pending, setPending] = useState(false);
  const locked = useRef(false);
  const isStale = draft.expected_revision !== project.revision;
  const differences = editorFields.filter((field) =>
    (field !== 'budget_amount' || canEditFinancial) && draft[field] !== (project[field] ?? '')
  );
  const issueFor = (field: ProjectField) => error?.fieldIssues.find((issue) => issue.field === field)?.message;

  async function refreshComparison() {
    setReviewReady(false);
    try {
      await queryClient.refetchQueries(
        { queryKey: ['project-detail', project.id], type: 'active' }, { throwOnError: true }
      );
      setReviewReady(true);
    } catch {
      // The detail query displays the read failure. The draft stays disabled until it can be compared.
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current || !canSave || isStale || needsComparison) return;
    locked.current = true;
    setPending(true);
    setError(null);
    const payload: ProjectUpdatePayload = {
      expected_revision: draft.expected_revision,
      name: draft.name.trim(),
      scope_of_work: draft.scope_of_work.trim(),
      client_name: draft.client_name.trim() || null,
      contract_number: draft.contract_number.trim() || null,
      location: draft.location.trim() || null,
      description: draft.description.trim() || null,
      start_date: draft.start_date || null,
      target_end_date: draft.target_end_date,
      actual_end_date: draft.actual_end_date || null,
      status: draft.status,
      ...(canEditFinancial ? { budget_amount: draft.budget_amount.trim() || null } : {})
    };
    try {
      await updateProject(project.id, payload);
      void queryClient.invalidateQueries({ queryKey: ['project-detail', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['project-timeline', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['finance', 'budget', project.id] });
      onClose();
    } catch (failure) {
      const problem = normalizeApiError(failure, 'Unable to save project.');
      setError(problem);
      if (problem.code === 'PROJECT_REVISION_CONFLICT' || problem.retryable) {
        setNeedsComparison(true);
        await refreshComparison();
      }
      if (problem.fieldIssues.length) requestAnimationFrame(() => {
        form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      });
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  return (
    <form
      ref={form}
      onSubmit={(event) => void submit(event)}
      className="space-y-3 rounded-md border border-theme-border p-3"
    >
      <h5 className="font-semibold">Edit project</h5>
      {error && (
        <p className="alert-error rounded-md p-2 text-sm" role="alert">
          {error.message} {error.resolution}
        </p>
      )}
      {(isStale || needsComparison) && (
        <section className="space-y-2 text-sm" aria-label="Review changes before retrying">
          <p role="status">Compare the saved project details and your draft before retrying.</p>
          <ul className="space-y-1">
            {differences.map((field) => <li key={field}>
              <strong>{editableProjectFields[field]}</strong> · Saved {project[field] ?? '—'} · Draft {draft[field] || '—'}
            </li>)}
          </ul>
          <button type="button" className={projectActionClass}
            disabled={!canSave || pending || (needsComparison && !reviewReady)}
            onClick={() => {
              setDraft((current) => ({ ...current, expected_revision: project.revision }));
              setNeedsComparison(false);
              setError(null);
            }}>
            Use reviewed draft
          </button>
        </section>
      )}
      <fieldset disabled={pending} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <ProjectInput
          label="Project name"
          issue={issueFor('name')}
          required
          maxLength={200}
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
        />
        <ProjectInput
          label="Client"
          issue={issueFor('client_name')}
          maxLength={200}
          value={draft.client_name}
          onChange={(e) => setDraft({ ...draft, client_name: e.target.value })}
        />
        <ProjectInput
          label="Contract number"
          issue={issueFor('contract_number')}
          maxLength={50}
          value={draft.contract_number}
          onChange={(e) => setDraft({ ...draft, contract_number: e.target.value })}
        />
        <ProjectInput
          label="Location"
          issue={issueFor('location')}
          value={draft.location}
          onChange={(e) => setDraft({ ...draft, location: e.target.value })}
        />
        <ProjectInput
          label="Start date"
          issue={issueFor('start_date')}
          type="date"
          value={draft.start_date}
          onChange={(e) => setDraft({ ...draft, start_date: e.target.value })}
        />
        <ProjectInput
          label="Target end date"
          issue={issueFor('target_end_date')}
          required
          type="date"
          value={draft.target_end_date}
          onChange={(e) => setDraft({ ...draft, target_end_date: e.target.value })}
        />
        <ProjectInput
          label="Actual end date"
          issue={issueFor('actual_end_date')}
          type="date"
          value={draft.actual_end_date}
          onChange={(e) => setDraft({ ...draft, actual_end_date: e.target.value })}
        />
        {canEditFinancial && (
          <ProjectInput
            label="Budget"
            issue={issueFor('budget_amount')}
            inputMode="decimal"
            value={draft.budget_amount}
            onChange={(e) => setDraft({ ...draft, budget_amount: e.target.value })}
          />
        )}
        <ProjectSelect
          label="Status"
          issue={issueFor('status')}
          value={draft.status}
          onChange={(e) => setDraft({ ...draft, status: e.target.value })}
        >
          <option value="planning">Planning</option>
          <option value="active">Active</option>
          <option value="on_hold">On hold</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </ProjectSelect>
        <ProjectTextArea
          label="Scope of work"
          issue={issueFor('scope_of_work')}
          required
          value={draft.scope_of_work}
          onChange={(e) => setDraft({ ...draft, scope_of_work: e.target.value })}
        />
        <ProjectTextArea
          label="Description"
          issue={issueFor('description')}
          value={draft.description}
          onChange={(e) => setDraft({ ...draft, description: e.target.value })}
        />
        <div className="flex flex-wrap items-end gap-2 sm:col-span-2 lg:col-span-3">
          <button
            className={projectSubmitClass}
            disabled={!canSave || isStale || needsComparison}
            type="submit"
          >
            {pending ? 'Saving…' : 'Save project'}
          </button>
          {error && (
            <button className={projectActionClass} type="button"
              onClick={() => { if (needsComparison) void refreshComparison(); else refresh(); }}>
              Compare saved details
            </button>
          )}
          <button className={projectActionClass} type="button" onClick={onClose}>
            Discard edits
          </button>
        </div>
      </fieldset>
    </form>
  );
}

function ProjectTeam({
  project,
  canEdit,
  canReviewHrRequests,
  active
}: {
  project: ProjectDetail;
  canEdit: boolean;
  canReviewHrRequests: boolean;
  active: boolean;
}) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const members = useQuery({
    queryKey: ['project-members', project.id],
    queryFn: () => listProjectMembers(project.id),
    enabled: active
  });
  const [selectedUser, setSelectedUser] = useState('');
  const [role, setRole] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [confirmedRevision, setConfirmedRevision] = useState(0);
  const [removal, setRemoval] = useState<{ userId: string; name: string; revision: number }>();
  const [reviewRequired, setReviewRequired] = useState(false);
  const cancelRemoval = useRef<HTMLButtonElement>(null);
  const locked = useRef(false);
  const currentMembers = accessDenied(members.error) ? undefined : members.data;
  const canAssign = project.allowed_member_actions?.includes('assign') ?? false;
  const canRevoke = project.allowed_member_actions?.includes('revoke') ?? false;
  const removalMember = currentMembers?.find((member) => member.user_id === removal?.userId);
  const needsReview = reviewRequired || removal?.revision !== project.revision;
  const currentRevisionReady = project.revision >= confirmedRevision;

  async function refreshTeam() {
    await Promise.all([
      ['project-members', project.id],
      ['project-detail', project.id],
      ['project-timeline', project.id],
      ['project-hr-assignment-requests', project.id],
      ['hr', 'assignment-requests'],
      ['projects'],
      ['dashboard-summary']
    ].map((queryKey) => queryClient.invalidateQueries({ queryKey })));
  }

  async function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current || !canAssign || !selectedUser || !currentRevisionReady) return;
    locked.current = true;
    setPending(true);
    setError('');
    try {
      await assignProjectMember(project.id, {
        user_id: selectedUser,
        role_in_project: role.trim() || null,
        expected_revision: project.revision
      });
      setSelectedUser('');
      setRole('');
      await refreshTeam();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to assign this member.'));
      void queryClient.invalidateQueries({ queryKey: ['project-detail', project.id] });
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  async function revoke() {
    if (!removal || !removalMember || !canRevoke || needsReview || locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await revokeProjectMember(project.id, removal.userId, removal.revision);
      setConfirmedRevision(result.revision);
      setRemoval(undefined);
      setNotice('Project access removed.');
    } catch (failure) {
      setError(formatApiError(failure, 'Could not confirm project access removal. Review the current team before retrying.'));
      setReviewRequired(true);
    } finally {
      await refreshTeam();
      locked.current = false;
      setPending(false);
    }
  }

  async function reviewRemoval() {
    if (!removal || locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    const detailKey = ['project-detail', project.id, user?.id];
    try {
      const [, refreshedMembers] = await Promise.all([
        queryClient.refetchQueries({ queryKey: detailKey, exact: true }, { throwOnError: true }),
        members.refetch({ throwOnError: true })
      ]);
      const current = queryClient.getQueryData<ProjectDetail>(detailKey);
      const target = refreshedMembers.data?.find((member) => member.user_id === removal.userId);
      if (!current?.allowed_member_actions?.includes('revoke') || !target) {
        setRemoval(undefined);
        return;
      }
      setRemoval({ userId: target.user_id, name: target.user_name || 'this member', revision: current.revision });
      setReviewRequired(false);
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to refresh the project team. Review the removal again to retry.'));
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  return (
    <div className="space-y-3">
      <h4 className="font-semibold">Project team</h4>
      {canReviewHrRequests && active && (
        <ProjectHrAssignments
          projectId={project.id}
          revision={project.revision}
          canApprove={canEdit}
        />
      )}
      {members.isPending && (
        <p role="status" className="text-sm">
          Loading project team…
        </p>
      )}
      {members.isFetching && members.data && (
        <p role="status" className="text-sm">
          Refreshing project team…
        </p>
      )}
      {members.isError && (
        <div role="alert">
          <p>{formatApiError(members.error, 'Unable to load project team.')}</p>
          <button
            type="button"
            className={projectActionClass}
            onClick={() => void members.refetch()}
          >
            Retry team
          </button>
        </div>
      )}
      {notice && <p role="status">{notice}</p>}
      {currentMembers?.length ? (
        <ul className="divide-y divide-theme-border">
          {currentMembers.map((member) => (
            <li className="py-2 text-sm" key={member.id}>
              <strong>{member.user_name || 'Unavailable user'}</strong>
              {member.role_in_project && ` · ${member.role_in_project}`}
              {canRevoke && (
                <button type="button" className={projectActionClass}
                  aria-label={`Remove ${member.user_name || 'member'}`}
                  disabled={pending || !currentRevisionReady}
                  onClick={() => {
                    setError('');
                    setNotice('');
                    setReviewRequired(false);
                    setRemoval({
                      userId: member.user_id,
                      name: member.user_name || 'this member',
                      revision: project.revision
                    });
                  }}>
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        members.isSuccess && <p className="text-sm">No assigned team members.</p>
      )}
      <Dialog open={Boolean(removal && canRevoke && currentMembers)}
        onClose={() => setRemoval(undefined)} title="Remove project access"
        description={removal ? `${removal.name} will lose access to this project. Their portal account will remain in place.` : undefined}
        busy={pending} initialFocus={cancelRemoval}>
        {error && <p role="alert">{error}</p>}
        {!removalMember && <p role="status">This member is no longer listed on the team.</p>}
        {removalMember && needsReview && (
          <button type="button" className={projectActionClass}
            disabled={pending || members.isFetching || !currentRevisionReady}
            onClick={() => void reviewRemoval()}>
            Review removal again
          </button>
        )}
        <button type="button" className={projectActionClass}
          disabled={pending || !removalMember || needsReview} onClick={() => void revoke()}>
          Remove access
        </button>
        <button ref={cancelRemoval} type="button" className={projectActionClass}
          disabled={pending} onClick={() => setRemoval(undefined)}>Cancel</button>
      </Dialog>
      {canAssign && active && (
        <form
          onSubmit={(event) => void assign(event)}
          className="rounded-md border border-theme-border p-3"
        >
          <h5 className="mb-2 font-semibold">Assign team member</h5>
          {error && !removal && (
            <p role="alert" className="alert-error mb-2 rounded-md p-2 text-sm">
              {error}
            </p>
          )}
          <fieldset disabled={pending || !currentRevisionReady} className="grid gap-3 sm:grid-cols-2">
            <ProjectUserPicker
              label="Team member"
              value={selectedUser}
              onChange={setSelectedUser}
              required
            />
            <ProjectInput
              label="Role in project"
              maxLength={50}
              value={role}
              onChange={(e) => setRole(e.target.value)}
            />
            <div>
              <button className={projectSubmitClass} disabled={!selectedUser} type="submit">
                {pending ? 'Assigning…' : 'Assign member'}
              </button>
            </div>
          </fieldset>
        </form>
      )}
    </div>
  );
}
