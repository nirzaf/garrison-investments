import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState, type FormEvent } from 'react';
import { normalizeApiError, type NormalizedApiError } from '../../api/errors';
import { updateProject, type ProjectDetail, type ProjectUpdatePayload } from '../../api/projects';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import {
  ProjectInput,
  ProjectSelect,
  ProjectTextArea,
  projectActionClass,
  projectSubmitClass
} from './ProjectFields';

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

export function ProjectEditor({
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
  const differences = editorFields.filter(
    (field) =>
      (field !== 'budget_amount' || canEditFinancial) && draft[field] !== (project[field] ?? '')
  );
  const issueFor = (field: ProjectField) =>
    error?.fieldIssues.find((issue) => issue.field === field)?.message;

  function editField(field: ProjectField, value: string) {
    setDraft((current) => ({ ...current, [field]: value }));
    setError((current) =>
      current?.fieldIssues.some((issue) => issue.field === field)
        ? { ...current, fieldIssues: current.fieldIssues.filter((issue) => issue.field !== field) }
        : current
    );
  }

  async function refreshComparison() {
    setReviewReady(false);
    try {
      await queryClient.refetchQueries(
        { queryKey: ['project-detail', project.id], type: 'active' },
        { throwOnError: true }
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
      if (problem.cancelled) return;
      setError({
        ...problem,
        fieldIssues: problem.fieldIssues.filter(
          ({ field }) => canEditFinancial || field !== 'budget_amount'
        )
      });
      if (problem.code === 'PROJECT_REVISION_CONFLICT' || problem.retryable) {
        setNeedsComparison(true);
        await refreshComparison();
      }
      requestAnimationFrame(() =>
        (
          form.current?.querySelector<HTMLElement>('[aria-invalid="true"]:not(:disabled)') ??
          form.current?.querySelector<HTMLElement>('[data-api-error-summary]')
        )?.focus()
      );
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
        <ApiErrorNotice
          error={{
            ...error,
            fieldIssues: error.fieldIssues.filter(
              ({ field }) => !Object.prototype.hasOwnProperty.call(editableProjectFields, field)
            )
          }}
          pending={pending}
        />
      )}
      {(isStale || needsComparison) && (
        <section className="space-y-2 text-sm" aria-label="Review changes before retrying">
          <p role="status">Compare the saved project details and your draft before retrying.</p>
          <ul className="space-y-1">
            {differences.map((field) => (
              <li key={field}>
                <strong>{editableProjectFields[field]}</strong> · Saved {project[field] ?? '—'} ·
                Draft {draft[field] || '—'}
              </li>
            ))}
          </ul>
          <button
            type="button"
            className={projectActionClass}
            disabled={!canSave || pending || (needsComparison && !reviewReady)}
            onClick={() => {
              setDraft((current) => ({ ...current, expected_revision: project.revision }));
              setNeedsComparison(false);
              setError(null);
            }}
          >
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
          onChange={(e) => editField('name', e.target.value)}
        />
        <ProjectInput
          label="Client"
          issue={issueFor('client_name')}
          maxLength={200}
          value={draft.client_name}
          onChange={(e) => editField('client_name', e.target.value)}
        />
        <ProjectInput
          label="Contract number"
          issue={issueFor('contract_number')}
          maxLength={50}
          value={draft.contract_number}
          onChange={(e) => editField('contract_number', e.target.value)}
        />
        <ProjectInput
          label="Location"
          issue={issueFor('location')}
          value={draft.location}
          onChange={(e) => editField('location', e.target.value)}
        />
        <ProjectInput
          label="Start date"
          issue={issueFor('start_date')}
          type="date"
          value={draft.start_date}
          onChange={(e) => editField('start_date', e.target.value)}
        />
        <ProjectInput
          label="Target end date"
          issue={issueFor('target_end_date')}
          required
          type="date"
          value={draft.target_end_date}
          onChange={(e) => editField('target_end_date', e.target.value)}
        />
        <ProjectInput
          label="Actual end date"
          issue={issueFor('actual_end_date')}
          type="date"
          value={draft.actual_end_date}
          onChange={(e) => editField('actual_end_date', e.target.value)}
        />
        {canEditFinancial && (
          <ProjectInput
            label="Budget"
            issue={issueFor('budget_amount')}
            inputMode="decimal"
            value={draft.budget_amount}
            onChange={(e) => editField('budget_amount', e.target.value)}
          />
        )}
        <ProjectSelect
          label="Status"
          issue={issueFor('status')}
          value={draft.status}
          onChange={(e) => editField('status', e.target.value)}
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
          onChange={(e) => editField('scope_of_work', e.target.value)}
        />
        <ProjectTextArea
          label="Description"
          issue={issueFor('description')}
          value={draft.description}
          onChange={(e) => editField('description', e.target.value)}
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
            <button
              className={projectActionClass}
              type="button"
              onClick={() => {
                if (needsComparison) void refreshComparison();
                else refresh();
              }}
            >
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
