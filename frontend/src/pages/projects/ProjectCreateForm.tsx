import { useEffect, useId, useRef, useState, type FormEvent } from 'react';

import { normalizeApiError, type NormalizedApiError } from '../../api/errors';
import {
  normalizeProjectCreate,
  plannedBoqTotal,
  projectFieldPath,
  projectSetupIssues,
  type BoqDraft,
  type MilestoneDraft,
  type ProjectSetupDraft
} from '../../api/projectSetup';
import { createProject, type ProjectRecord } from '../../api/projects';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import {
  ProjectInput,
  ProjectSelect,
  ProjectTextArea,
  projectActionClass,
  projectSubmitClass
} from './ProjectFields';

function newMilestone(sortOrder: number): MilestoneDraft {
  return { rowId: crypto.randomUUID(), name: '', discipline: '', sort_order: sortOrder };
}

function newBoqItem(itemCode: string, milestoneId = ''): BoqDraft {
  return {
    rowId: crypto.randomUUID(),
    milestoneId,
    item_code: itemCode,
    description: '',
    discipline: '',
    phase: '',
    unit: 'lot',
    planned_quantity: '1',
    unit_rate: '0'
  };
}

function initialDraft(): ProjectSetupDraft {
  const milestone = { ...newMilestone(1), name: 'Mobilization', discipline: 'civil' };
  return {
    name: '',
    scope_of_work: '',
    target_end_date: '',
    status: 'planning',
    milestones: [milestone],
    boq_items: []
  };
}

export function ProjectCreateForm({
  onCreated,
  onCancel,
  planningOnly,
  allowFinancialSetup
}: {
  onCreated: (project: ProjectRecord) => void;
  onCancel: () => void;
  planningOnly: boolean;
  allowFinancialSetup: boolean;
}) {
  const [draft, setDraft] = useState(initialDraft);
  const [issues, setIssues] = useState<ReturnType<typeof projectSetupIssues>>([]);
  const [error, setError] = useState<NormalizedApiError | null>(null);
  const [pending, setPending] = useState(false);
  const [unconfirmed, setUnconfirmed] = useState(false);
  const attempt = useRef<{ key: string; payload: ReturnType<typeof normalizeProjectCreate> }>(null);
  const submitting = useRef(false);
  const focusAfterApiError = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const initialStatusHint = useId();
  const plannedTotal = plannedBoqTotal(draft.boq_items);

  useEffect(() => {
    if (pending || !focusAfterApiError.current) return;
    focusAfterApiError.current = false;
    (
      formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]:not(:disabled)') ??
      formRef.current?.querySelector<HTMLElement>('[data-api-error-summary]')
    )?.focus();
  }, [error, issues, pending]);

  function setField<K extends keyof ProjectSetupDraft>(field: K, value: ProjectSetupDraft[K], changedPaths: string[] = [field]) {
    setDraft((current) => ({ ...current, [field]: value }));
    setIssues((current) => current.filter(({ field: issuePath }) => {
      const path = projectFieldPath(issuePath);
      return !changedPaths.some((changed) => path === changed || path.startsWith(`${changed}.`));
    }));
    setError(null);
  }

  function editMilestone(rowId: string, fields: Partial<MilestoneDraft>) {
    setField(
      'milestones',
      draft.milestones.map((row) => (row.rowId === rowId ? { ...row, ...fields } : row)),
      Object.keys(fields).map((field) => `milestones.${draft.milestones.findIndex((row) => row.rowId === rowId)}.${field}`)
    );
  }

  function editBoqItem(rowId: string, fields: Partial<BoqDraft>) {
    setField(
      'boq_items',
      draft.boq_items.map((row) => (row.rowId === rowId ? { ...row, ...fields } : row)),
      Object.keys(fields).map((field) =>
        `boq_items.${draft.boq_items.findIndex((row) => row.rowId === rowId)}.${field === 'milestoneId' ? 'milestone_name' : field}`)
    );
  }

  function removeMilestone(rowId: string) {
    if (draft.boq_items.some((row) => row.milestoneId === rowId)) {
      setError(normalizeApiError(null, 'Clear or change the milestone selection on its BOQ items before removing it.'));
      return;
    }
    setField(
      'milestones',
      draft.milestones.filter((row) => row.rowId !== rowId)
    );
  }

  function moveBoqItem(index: number, direction: -1 | 1) {
    const rows = [...draft.boq_items];
    [rows[index], rows[index + direction]] = [rows[index + direction], rows[index]];
    setField('boq_items', rows);
  }

  function rowIssues(path: string) {
    return issues
      .filter(({ field }) => projectFieldPath(field) === projectFieldPath(path))
      .map(({ field, message }, index) => (
        <p key={`${field}-${index}`} className="text-sm text-[var(--status-error-text)]">
          {message}
        </p>
      ));
  }

  const issueFor = (field: string) => issues.find((issue) => projectFieldPath(issue.field) === projectFieldPath(field))?.message;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current || (unconfirmed && (!error?.retryable || error.retryAfterTooLong ||
        (error.retryAfter !== undefined && error.retryAfter > Date.now())))) return;
    submitting.current = true;
    setPending(true);
    setError(null);
    setIssues([]);
    try {
      attempt.current ??= { payload: normalizeProjectCreate(draft), key: crypto.randomUUID() };
      const project = await createProject(attempt.current.payload, attempt.current.key);
      attempt.current = null;
      setUnconfirmed(false);
      setDraft(initialDraft());
      onCreated(project);
    } catch (failure) {
      const problem = normalizeApiError(failure, 'Unable to create project.');
      if (problem.cancelled) return;
      if (attempt.current && (unconfirmed || problem.status === undefined || problem.retryable ||
          problem.code === 'PROJECT_CREATE_KEY_CONFLICT')) {
        focusAfterApiError.current = true;
        setUnconfirmed(true);
        setError(problem.code === 'PROJECT_CREATE_KEY_CONFLICT' ||
          (problem.status !== undefined && !problem.retryable) ? problem : {
            ...problem,
            message: 'Save not confirmed — retry the same attempt or review the project register.',
            retryable: true
          });
        return;
      }
      attempt.current = null;
      const fieldIssues = projectSetupIssues(failure).filter(({ field }) => {
        const path = projectFieldPath(field);
        return (allowFinancialSetup || (path !== 'budget_amount' && !/^boq_items(?:\.|$)/.test(path))) &&
          (!planningOnly || path !== 'status');
      });
      focusAfterApiError.current = true;
      setIssues(fieldIssues);
      setError({ ...problem, message: fieldIssues.length
        ? 'Correct the project fields below and try again.' : problem.message, fieldIssues: [] });
    } finally {
      submitting.current = false;
      setPending(false);
    }
  }

  return (
    <form
      ref={formRef}
      onSubmit={(event) => void submit(event)}
      className="rounded-lg border border-theme-border bg-theme-card p-4"
    >
      <h3 className="text-lg font-semibold">New project</h3>
      {error && <ApiErrorNotice error={error} pending={pending} className="mt-3" actions={unconfirmed ? [{
        label: 'Retry project save', onClick: () => formRef.current?.requestSubmit(), retry: true
      }] : []} />}
      <fieldset disabled={pending || unconfirmed} className="space-y-5 pt-3">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div>
            <ProjectInput
              label="Project name"
              issue={issueFor('name')}
              required
              maxLength={200}
              value={draft.name}
              onChange={(e) => setField('name', e.target.value)}
            />
          </div>
          <ProjectInput
            label="Client"
            issue={issueFor('client_name')}
            maxLength={200}
            value={draft.client_name ?? ''}
            onChange={(e) => setField('client_name', e.target.value)}
          />
          <ProjectInput
            label="Contract number"
            issue={issueFor('contract_number')}
            maxLength={50}
            value={draft.contract_number ?? ''}
            onChange={(e) => setField('contract_number', e.target.value)}
          />
          <ProjectInput
            label="Location"
            issue={issueFor('location')}
            value={draft.location ?? ''}
            onChange={(e) => setField('location', e.target.value)}
          />
          <ProjectInput
            label="Start date"
            issue={issueFor('start_date')}
            type="date"
            value={draft.start_date ?? ''}
            onChange={(e) => setField('start_date', e.target.value)}
          />
          <div>
            <ProjectInput
              label="Target end date"
              issue={issueFor('target_end_date')}
              required
              type="date"
              value={draft.target_end_date}
              onChange={(e) => setField('target_end_date', e.target.value)}
            />
          </div>
          {allowFinancialSetup && (
            <div>
              <ProjectInput
                label="Budget"
                issue={issueFor('budget_amount')}
                inputMode="decimal"
                value={draft.budget_amount ?? ''}
                onChange={(e) => setField('budget_amount', e.target.value)}
              />
            </div>
          )}
          <div>
            <ProjectSelect
              label="Initial status"
              issue={issueFor('status')}
              disabled={planningOnly}
              aria-describedby={planningOnly ? initialStatusHint : undefined}
              value={draft.status}
              onChange={(e) => setField('status', e.target.value)}
            >
              <option value="planning">Planning</option>
              <option value="active">Active</option>
              <option value="on_hold">On hold</option>
            </ProjectSelect>
            {planningOnly && <p id={initialStatusHint} className="mt-1 text-sm text-theme-text-secondary">
              New projects start in Planning for MEP Project Managers. Save the project and ask a director to assign your access.
            </p>}
          </div>
          <div className="sm:col-span-2">
            <ProjectTextArea
              label="Scope of work"
              issue={issueFor('scope_of_work')}
              required
              value={draft.scope_of_work}
              onChange={(e) => setField('scope_of_work', e.target.value)}
            />
          </div>
          <div className="sm:col-span-2">
            <ProjectTextArea
              label="Description"
              issue={issueFor('description')}
              value={draft.description ?? ''}
              onChange={(e) => setField('description', e.target.value)}
            />
          </div>
        </div>
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="font-semibold">Milestones</h4>
            <button
              className={projectActionClass}
              type="button"
              onClick={() =>
                setField('milestones', [
                  ...draft.milestones,
                  newMilestone(draft.milestones.length + 1)
                ])
              }
            >
              Add milestone
            </button>
          </div>
          {draft.milestones.map((row, index) => (
            <fieldset
              key={row.rowId}
              className="space-y-2 rounded-md border border-theme-border p-3"
            >
              <legend className="px-1 text-sm font-medium">Milestone {index + 1}</legend>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
                <ProjectInput
                  label="Milestone name"
                  issue={issueFor(`milestones.${index}.name`)}
                  required
                  maxLength={150}
                  value={row.name}
                  onChange={(e) => editMilestone(row.rowId, { name: e.target.value })}
                />
                <ProjectInput
                  label="Discipline"
                  issue={issueFor(`milestones.${index}.discipline`)}
                  maxLength={50}
                  value={row.discipline ?? ''}
                  onChange={(e) => editMilestone(row.rowId, { discipline: e.target.value })}
                />
                <ProjectInput
                  label="Planned start"
                  issue={issueFor(`milestones.${index}.planned_start_date`)}
                  type="date"
                  value={row.planned_start_date ?? ''}
                  onChange={(e) => editMilestone(row.rowId, { planned_start_date: e.target.value })}
                />
                <ProjectInput
                  label="Planned end"
                  issue={issueFor(`milestones.${index}.planned_end_date`)}
                  type="date"
                  value={row.planned_end_date ?? ''}
                  onChange={(e) => editMilestone(row.rowId, { planned_end_date: e.target.value })}
                />
                <ProjectInput
                  label="Sort order"
                  issue={issueFor(`milestones.${index}.sort_order`)}
                  type="number"
                  min="0"
                  max="2147483647"
                  required
                  value={row.sort_order}
                  onChange={(e) => editMilestone(row.rowId, { sort_order: e.target.valueAsNumber })}
                />
              </div>
              {rowIssues(`milestones.${index}`)}
              <button
                className={projectActionClass}
                type="button"
                onClick={() => removeMilestone(row.rowId)}
              >
                Remove milestone
              </button>
            </fieldset>
          ))}
        </div>
          {allowFinancialSetup && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="font-semibold">Bill of quantities</h4>
              <button
                className={projectActionClass}
                type="button"
                onClick={() => setField('boq_items', [...draft.boq_items, newBoqItem('')])}
              >
                Add BOQ item
              </button>
            </div>
            {!draft.boq_items.length && (
              <p className="text-sm text-theme-text-secondary">
                BOQ items can be added after project creation.
              </p>
            )}
            {draft.boq_items.map((row, index) => (
              <fieldset
                key={row.rowId}
                className="space-y-2 rounded-md border border-theme-border p-3"
              >
                <legend className="px-1 text-sm font-medium">BOQ item {index + 1}</legend>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <ProjectInput
                    label="Item code"
                    issue={issueFor(`boq_items.${index}.item_code`)}
                    required
                    maxLength={50}
                    value={row.item_code}
                    onChange={(e) => editBoqItem(row.rowId, { item_code: e.target.value })}
                  />
                  <ProjectInput
                    label="BOQ description"
                    issue={issueFor(`boq_items.${index}.description`)}
                    required
                    value={row.description}
                    onChange={(e) => editBoqItem(row.rowId, { description: e.target.value })}
                  />
                  <ProjectInput
                    label="Discipline"
                    issue={issueFor(`boq_items.${index}.discipline`)}
                    maxLength={50}
                    value={row.discipline ?? ''}
                    onChange={(e) => editBoqItem(row.rowId, { discipline: e.target.value })}
                  />
                  <ProjectInput
                    label="Phase"
                    issue={issueFor(`boq_items.${index}.phase`)}
                    maxLength={100}
                    value={row.phase ?? ''}
                    onChange={(e) => editBoqItem(row.rowId, { phase: e.target.value })}
                  />
                  <ProjectSelect
                    label="Linked milestone"
                    issue={issueFor(`boq_items.${index}.milestone_name`)}
                    value={row.milestoneId}
                    onChange={(e) => editBoqItem(row.rowId, { milestoneId: e.target.value })}
                  >
                    <option value="">No milestone</option>
                    {draft.milestones.map((item) => (
                      <option key={item.rowId} value={item.rowId}>
                        {item.name || 'Unnamed milestone'}
                      </option>
                    ))}
                  </ProjectSelect>
                  <ProjectInput
                    label="Unit"
                    issue={issueFor(`boq_items.${index}.unit`)}
                    required
                    maxLength={20}
                    value={row.unit}
                    onChange={(e) => editBoqItem(row.rowId, { unit: e.target.value })}
                  />
                  <ProjectInput
                    label="Planned quantity"
                    issue={issueFor(`boq_items.${index}.planned_quantity`)}
                    required
                    inputMode="decimal"
                    value={row.planned_quantity}
                    onChange={(e) => editBoqItem(row.rowId, { planned_quantity: e.target.value })}
                  />
                  <ProjectInput
                    label="Unit rate"
                    issue={issueFor(`boq_items.${index}.unit_rate`)}
                    required
                    inputMode="decimal"
                    value={row.unit_rate}
                    onChange={(e) => editBoqItem(row.rowId, { unit_rate: e.target.value })}
                  />
                </div>
                {rowIssues(`boq_items.${index}`)}
                <div className="flex flex-wrap gap-2">
                  <button
                    className={projectActionClass}
                    disabled={index === 0}
                    type="button"
                    onClick={() => moveBoqItem(index, -1)}
                  >
                    Move up
                  </button>
                  <button
                    className={projectActionClass}
                    disabled={index === draft.boq_items.length - 1}
                    type="button"
                    onClick={() => moveBoqItem(index, 1)}
                  >
                    Move down
                  </button>
                  <button
                    className={projectActionClass}
                    type="button"
                    onClick={() =>
                      setField(
                        'boq_items',
                        draft.boq_items.filter((item) => item.rowId !== row.rowId)
                      )
                    }
                  >
                    Remove BOQ item
                  </button>
                </div>
              </fieldset>
            ))}
            {rowIssues('boq_items')}
            {draft.boq_items.length > 0 && plannedTotal !== null && (
              <p className="text-sm text-theme-text-secondary">Planned BOQ total {plannedTotal}</p>
            )}
          </div>
          )}
      </fieldset>
        <div className="mt-5 flex flex-wrap gap-2">
          {!unconfirmed && <button className={projectSubmitClass} type="submit" disabled={pending}>
            {pending ? 'Creating…' : 'Create project'}
          </button>}
          <button className={projectActionClass} type="button" onClick={onCancel} disabled={pending}>
            {unconfirmed ? 'Review project register' : 'Cancel project setup'}
          </button>
        </div>
    </form>
  );
}
