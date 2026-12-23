import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';

import { formatApiError } from '../../api/errors';
import { changeShift, type ShiftListRecord } from '../../api/hr';
import { businessDate } from '../../businessDate';
import { hrButtonClass, hrInputClass } from './HRAccessForms';
import { defaultChangeDate, matchesShift } from './hrShifts';
import { HRShiftProjectPicker } from './HRShiftProjectPicker';

const secondaryButton =
  'min-h-11 rounded border border-theme-border px-3 py-1.5 disabled:opacity-50 md:min-h-10';

export function HRShiftList({
  shifts,
  canChange,
  onChanged
}: {
  shifts: ShiftListRecord[];
  canChange: boolean;
  onChanged: () => Promise<unknown>;
}) {
  const [search, setSearch] = useState('');
  const [changingId, setChangingId] = useState('');
  const [notice, setNotice] = useState('');
  const visible = shifts.filter((shift) => matchesShift(shift, search));

  return (
    <section className="space-y-2" aria-label="Employee shifts">
      <h5 className="font-semibold">Employee shifts</h5>
      {shifts.length > 0 && (
        <label className="block max-w-md">
          Find a shift
          <input
            type="search"
            className={hrInputClass}
            placeholder="Worker, project or “no project”"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
      )}
      {notice && <p role="status">{notice}</p>}
      {!visible.length && (
        <p className="text-sm">{shifts.length ? 'No matching shifts.' : 'No shifts yet.'}</p>
      )}
      <ul className="space-y-2 text-sm">
        {visible.map((shift) => (
          <li key={shift.id} className="space-y-1 rounded border border-theme-border p-2">
            <p className="break-words font-medium">
              {shift.employee_name} ({shift.employee_code}) · {shift.shift_name}
            </p>
            <p className="break-words">
              {shift.project_id
                ? `${shift.project_name} (${shift.project_code})`
                : 'No project · not on any site attendance roster'}
            </p>
            <p>
              {shift.effective_from} to {shift.effective_to ?? 'open'} ·{' '}
              {shift.start_time.slice(0, 5)}–{shift.end_time.slice(0, 5)}
            </p>
            {canChange &&
              (changingId === shift.id ? (
                <ShiftChangeForm
                  shift={shift}
                  onClose={() => setChangingId('')}
                  onSaved={async (message) => {
                    setChangingId('');
                    setNotice(message);
                    await onChanged();
                  }}
                />
              ) : (
                <button
                  type="button"
                  className={secondaryButton}
                  aria-label={`Change shift for ${shift.employee_name}, ${shift.shift_name}`}
                  onClick={() => {
                    setNotice('');
                    setChangingId(shift.id);
                  }}
                >
                  Change shift
                </button>
              ))}
          </li>
        ))}
      </ul>
    </section>
  );
}

function ShiftChangeForm({
  shift,
  onClose,
  onSaved
}: {
  shift: ShiftListRecord;
  onClose: () => void;
  onSaved: (message: string) => Promise<void>;
}) {
  const [action, setAction] = useState<'reassign' | 'stop'>('reassign');
  const [applyFrom, setApplyFrom] = useState(() => defaultChangeDate(shift, businessDate()));
  const save = useMutation({
    mutationFn: (payload: Parameters<typeof changeShift>[1]) => changeShift(shift.id, payload),
    onSuccess: () =>
      onSaved(
        action === 'reassign'
          ? `Shift moved for ${shift.employee_name} from ${applyFrom}.`
          : `Shift stopped for ${shift.employee_name} from ${applyFrom}.`
      )
  });

  return (
    <form
      className="space-y-3 border-t border-theme-border pt-2"
      aria-label={`Change shift for ${shift.employee_name}`}
      onSubmit={(event) => {
        event.preventDefault();
        if (save.isPending) return;
        const fields = new FormData(event.currentTarget);
        save.mutate({
          action,
          apply_from: applyFrom,
          project_id: action === 'reassign' ? String(fields.get('shift_project')) : null,
          reason: String(fields.get('reason')).trim(),
          expected_updated_at: shift.updated_at
        });
      }}
    >
      <fieldset disabled={save.isPending} className="grid items-start gap-3 sm:grid-cols-2">
        <label>
          Change
          <select
            autoFocus
            aria-label="Change"
            className={hrInputClass}
            value={action}
            onChange={(event) => setAction(event.target.value as typeof action)}
          >
            <option value="reassign">Move to another project</option>
            <option value="stop">Stop this shift</option>
          </select>
        </label>
        <label>
          {action === 'reassign' ? 'First day on the new project' : 'First day without this shift'}
          <input
            type="date"
            required
            className={hrInputClass}
            min={shift.effective_from}
            max={shift.effective_to ?? undefined}
            value={applyFrom}
            onChange={(event) => setApplyFrom(event.target.value)}
          />
        </label>
        {action === 'reassign' && (
          <HRShiftProjectPicker
            label="New site project"
            name="shift_project"
            emptyLabel="Choose project"
            required
          />
        )}
        <label>
          Reason
          <input name="reason" required maxLength={500} pattern=".*\S.*" className={hrInputClass} />
        </label>
      </fieldset>
      <p>
        {applyFrom === shift.effective_from
          ? action === 'reassign'
            ? 'This changes the whole shift.'
            : 'This removes the whole shift. You can then add a corrected one.'
          : `Days before ${applyFrom || 'this date'} stay as they are.`}
      </p>
      {save.isError && (
        <p role="alert" className="text-red-700">
          {formatApiError(save.error, 'Could not change the shift.')}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className={hrButtonClass} disabled={save.isPending}>
          {save.isPending ? 'Saving…' : action === 'reassign' ? 'Move shift' : 'Stop shift'}
        </button>
        <button
          type="button"
          className={secondaryButton}
          disabled={save.isPending}
          onClick={onClose}
        >
          Keep as is
        </button>
      </div>
    </form>
  );
}
