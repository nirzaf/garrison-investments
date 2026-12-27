import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { getBrowserSession } from '../../api/browserSession';
import { formatApiError, normalizeApiError } from '../../api/errors';
import { createRosterAllocation } from '../../api/hr';
import {
  listSiteAttendanceWorkers,
  writeSiteAttendance,
  type SiteAttendanceCompleteness,
  type SiteAttendanceDraft,
  type SiteAttendanceWorker
} from '../../api/siteAttendance';
import { useBusinessClock, localDateTimeToUtc } from '../../businessDate';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { HREmployeePicker } from './HREmployeePicker';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { siteAttendanceHelp } from '../../guidance/content/siteAttendance';

type Props = {
  projectId: string;
  workDate: string;
  onState: (state: 'dirty' | 'saving' | 'clean') => void;
  refresh: () => void;
};

export function RosterAdder({ projectId, workDate, onState, refresh }: Props) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [employee, setEmployee] = useState('');
  const [command, setCommand] = useState(() => crypto.randomUUID());
  const adding = useRef(false);
  const add = useMutation({
    onSettled: () => {
      adding.current = false;
    },
    mutationFn: createRosterAllocation,
    retry: false,
    onSuccess: () => {
      setEmployee('');
      setCommand(crypto.randomUUID());
      onState('clean');
      void client.invalidateQueries({ queryKey: ['hr', 'roster'] });
      refresh();
    },
    onError: () => onState('dirty')
  });
  return (
    <div className="space-y-2">
      <button
        type="button"
        className="form-button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        Add worker to roster
      </button>
      {open && (
        <form
          className="space-y-2 rounded border border-theme-border p-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!employee || adding.current) return;
            adding.current = true;
            onState('saving');
            add.mutate({
              id: command,
              employee_id: employee,
              project_id: projectId,
              work_date: workDate
            });
          }}
        >
          <p>
            Allocate the published shift for {workDate} to this project. Check existing assignments
            first.
          </p>
          <HREmployeePicker
            label="Roster worker"
            required
            value={employee}
            disabled={add.isPending}
            onChange={(id) => {
              setEmployee(id);
              setCommand(crypto.randomUUID());
              add.reset();
              onState(id ? 'dirty' : 'clean');
            }}
          />
          <button type="submit" className="form-button" disabled={!employee || add.isPending}>
            {add.isPending ? 'Adding…' : 'Allocate shift'}
          </button>
          {add.isSuccess && <p role="status">Shift allocated. You can add another worker.</p>}
          {add.isError && (
            <p role="alert">{formatApiError(add.error, 'Could not allocate this shift.')}</p>
          )}
        </form>
      )}
    </div>
  );
}

type Status = SiteAttendanceDraft['attendance_status'];
type Mark = {
  worker: SiteAttendanceWorker;
  status: Status;
  worked: string;
  overtime: string;
  notes: string;
  arrival: string;
  departure: string;
  zone?: string;
  error?: string;
};
type Saved = Pick<Mark, 'status' | 'worked' | 'overtime' | 'arrival' | 'departure' | 'zone'> & {
  id: string;
};
function loadDraft(key: string): Saved[] {
  try {
    const rows: Saved[] = JSON.parse(sessionStorage.getItem(key) ?? '[]');
    return Array.isArray(rows)
      ? rows.filter(
          (r) =>
            r &&
            typeof r.id === 'string' &&
            ['present', 'absent', 'on_leave', 'off_day'].includes(r.status) &&
            [r.worked, r.overtime, r.arrival, r.departure].every((v) => typeof v === 'string')
        )
      : [];
  } catch {
    return [];
  }
}
function blank(worker: SiteAttendanceWorker): Mark {
  return {
    worker,
    status: 'present',
    worked: '',
    overtime: '0',
    arrival: '',
    departure: '',
    notes: ''
  };
}
const limit = 20;
const rowLayout =
  'grid min-w-0 grid-cols-2 items-start gap-2 lg:grid-cols-[minmax(0,2fr)_1.3fr_1fr_1fr_1fr]';
const control = 'form-field min-w-0 min-h-11 w-full';

function Times({ row, update }: { row: Mark; update: (changes: Partial<Mark>) => void }) {
  const zone = useBusinessClock()?.business_timezone;
  if (!zone)
    return <p role="alert">Reconnect to load the business timezone before entering times.</p>;
  return (
    <>
      <label>
        Arrival ({zone})
        <input
          type="datetime-local"
          className={control}
          value={row.arrival}
          onChange={(e) => update({ arrival: e.target.value, zone })}
        />
      </label>
      <label>
        Departure ({zone})
        <input
          type="datetime-local"
          className={control}
          value={row.departure}
          onChange={(e) => update({ departure: e.target.value, zone })}
        />
      </label>
    </>
  );
}

function payload(row: Mark, projectId: string, date: string): SiteAttendanceDraft {
  const present = row.status === 'present';
  function instant(value: string) {
    if (!present || !value) return null;
    const result = localDateTimeToUtc(value, row.zone ?? '');
    if (!result.ok)
      throw new Error(
        'Check the local time. It must exist and be unambiguous in the work calendar timezone.'
      );
    return result.utc;
  }
  return {
    project_id: projectId,
    work_date: date,
    employee_id: row.worker.id,
    attendance_status: row.status,
    check_in_at: instant(row.arrival),
    check_out_at: instant(row.departure),
    worked_hours: present ? row.worked : '0',
    overtime_hours: present ? row.overtime : '0',
    notes: row.notes.trim() || null,
    historical_remediation: false,
    historical_reason: null
  };
}

// An empty worker list can mean a missing roster, records HR must fix, or finished attendance.
export function EmptySheetNotice({
  counts,
  workDate,
  searching,
  laterPage
}: {
  counts?: SiteAttendanceCompleteness;
  workDate: string;
  searching: boolean;
  laterPage: boolean;
}) {
  if (searching && !counts?.empty_roster)
    return <p>No matching outstanding workers. Clear the search or check recorded entries.</p>;
  if (laterPage) return <p>No further workers.</p>;
  if (counts && isRestDay(counts)) return <RestDayNotice counts={counts} workDate={workDate} />;
  if (counts?.expected_workers === 0)
    return (
      <div role="status" className="alert-warning space-y-1 rounded-lg p-3 text-sm">
        <p className="font-semibold">
          {counts.empty_roster
            ? 'No workers are rostered for this project on ' + workDate + '.'
            : 'No workers can be marked for this project on ' + workDate + '.'}
        </p>
        <p>
          This does not mean attendance is complete.{' '}
          {counts.empty_roster
            ? 'If anyone worked on site, ask HR to allocate their shift to this project for this date, then choose Refresh roster.'
            : 'Ask HR to correct the employment dates or conflicting assignments for this date, then choose Refresh roster.'}
        </p>
      </div>
    );
  if (!counts)
    return <p>No workers to mark. Refresh the roster to check whether attendance is complete.</p>;
  if (counts.missing_workers > 0)
    return (
      <p>
        Expected workers who cannot be marked here: {counts.missing_workers}. Ask HR to check their
        employment status and dates, then choose Refresh roster.
      </p>
    );
  return (
    <p>
      Attendance is recorded for every rostered worker ({counts.expected_workers}). If anyone is
      missing, ask HR to check their shift or roster for this project and date, then choose Refresh
      roster.
    </p>
  );
}

function isRestDay(counts: SiteAttendanceCompleteness) {
  return (
    counts.expected_workers === 0 && counts.unresolved_workers === 0 && counts.rest_day_workers > 0
  );
}

export function RestDayNotice({
  counts,
  workDate
}: {
  counts: SiteAttendanceCompleteness;
  workDate: string;
}) {
  if (!counts.rest_day_workers) return null;
  return (
    <p className="text-sm">
      {isRestDay(counts) ? 'No attendance is due on ' + workDate + '. ' : ''}
      Workers on a scheduled rest day or holiday: {counts.rest_day_workers}. Mark them only if they
      worked.
    </p>
  );
}

export function AttendanceSheet({
  projectId,
  workDate,
  userId,
  counts,
  countsLoading,
  onState,
  refresh
}: Props & { userId: string; counts?: SiteAttendanceCompleteness; countsLoading: boolean }) {
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [draftKey] = useState(() =>
    JSON.stringify(['site-marks', getBrowserSession()?.scope, userId, projectId, workDate])
  );
  const [pending, setPending] = useState(() => loadDraft(draftKey));
  const [storageFailed, warn] = useState(false);
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
    };
  }, []);
  const [marks, showMarks] = useState<Record<string, Mark>>({});
  function setMarks(next: Record<string, Mark>) {
    showMarks(next);
    const safe = Object.values(next).map(
      ({ worker, status, worked, overtime, arrival, departure, zone }) => ({
        id: worker.id,
        status,
        worked,
        overtime,
        arrival,
        departure,
        zone
      })
    );
    try {
      if (safe.length) sessionStorage.setItem(draftKey, JSON.stringify(safe));
      else sessionStorage.removeItem(draftKey);
      warn(false);
    } catch {
      warn(true);
    }
  }
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);
  const busy = useRef(false);
  const term = useDebouncedSearch(search);
  const workers = useQuery({
    queryKey: ['site-attendance-workers', projectId, workDate, userId, 'missing', term, offset],
    queryFn: () =>
      listSiteAttendanceWorkers({
        project_id: projectId,
        work_date: workDate,
        missing_only: true,
        search: term || undefined,
        limit,
        offset
      })
  });
  const marked = Object.values(marks);
  const visible = workers.data?.items ?? [];
  // Keep edited workers visible when searching or moving through the roster.
  const rows = [
    ...marked.filter((m) => !visible.some((w) => w.id === m.worker.id)).map((m) => m.worker),
    ...visible
  ];
  async function checkRoster(ids: string[]) {
    const wanted = new Set(ids);
    const found = new Map<string, SiteAttendanceWorker>();
    const session = getBrowserSession();
    for (let offset = 0; wanted.size; offset += 100) {
      const page = await listSiteAttendanceWorkers({
        project_id: projectId,
        work_date: workDate,
        missing_only: true,
        offset,
        limit: 100
      });
      if (!session || session !== getBrowserSession()) throw new Error('Session changed');
      for (const w of page.items) if (wanted.delete(w.id)) found.set(w.id, w);
      if (!page.items.length || offset + page.items.length >= page.total) break;
    }
    return found;
  }
  async function restore() {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    try {
      const current = await checkRoster(pending.map((x) => x.id));
      const next: Record<string, Mark> = {};
      for (const { id, ...data } of pending) {
        const worker = current.get(id);
        if (worker) next[id] = { ...blank(worker), ...data, worker, notes: '' };
      }
      const skipped = pending.length - Object.keys(next).length;
      setPending([]);
      setMarks(next);
      onState(Object.keys(next).length ? 'dirty' : 'clean');
      setNotice(
        'Restored ' +
          Object.keys(next).length +
          ' marks. Recheck hours and enter any notes again.' +
          (skipped
            ? ' ' +
              skipped +
              ' already recorded or no longer eligible. Check the submitted records.'
            : '')
      );
    } catch {
      setNotice(
        'Could not verify this roster. Reconnect and check project access before restoring.'
      );
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }
  function resetSheet() {
    setMarks({});
    setPending([]);
    onState('clean');
    setNotice('Marks cleared.');
  }
  const available = visible.filter((w) => !w.rest_day && !marks[w.id]);
  function edit(worker: SiteAttendanceWorker, changes: Partial<Mark>) {
    const next = { ...marks };
    if (changes.status === undefined && !next[worker.id]) return;
    next[worker.id] = {
      ...(next[worker.id] ?? blank(worker)),
      ...(changes.status && changes.status !== next[worker.id]?.status
        ? { worked: '', overtime: '0', arrival: '', departure: '' }
        : {}),
      ...changes,
      error: undefined
    };
    setMarks(next);
    onState('dirty');
    setNotice('');
  }
  function unmark(id: string) {
    const next = { ...marks };
    delete next[id];
    setMarks(next);
    onState(Object.keys(next).length ? 'dirty' : 'clean');
    setNotice('');
  }
  async function submit() {
    if (!online || busy.current || !marked.length || !workers.isSuccess || workers.isFetching)
      return;
    const session = getBrowserSession();
    if (!session) {
      setNotice('Sign in again before submitting.');
      return;
    }
    const remaining = { ...marks };
    busy.current = true;
    setSaving(true);
    onState('saving');
    let saved = 0;
    try {
      const current = await checkRoster(marked.map((m) => m.worker.id));
      for (const row of marked) {
        if (session !== getBrowserSession()) break;
        const id = row.worker.id;
        const fresh = current.get(id);
        if (
          !fresh ||
          fresh.rest_day !== row.worker.rest_day ||
          fresh.scheduled_hours !== row.worker.scheduled_hours
        ) {
          remaining[id] = {
            ...row,
            error:
              'The roster changed or this worker is already recorded. Check the record and clear this mark before trying again.'
          };
          continue;
        }
        let draft: SiteAttendanceDraft;
        try {
          draft = payload(row, projectId, workDate);
        } catch {
          remaining[id] = {
            ...row,
            error: 'Check arrival and departure for invalid or ambiguous local times.'
          };
          continue;
        }
        try {
          await writeSiteAttendance(draft);
          delete remaining[id];
          saved++;
        } catch (error) {
          const { status } = normalizeApiError(error, 'Could not record attendance.');
          const uncertain = !status || status >= 500 || status === 408;
          remaining[id] = {
            ...row,
            error: uncertain
              ? 'Result unconfirmed. Check submitted records before trying again.'
              : formatApiError(error, 'Could not record attendance.')
          };
          if (uncertain || status === 401 || status === 403 || status === 429) break;
        }
      }
    } catch {
      for (const id of Object.keys(remaining))
        remaining[id] = {
          ...remaining[id],
          error: 'Unable to verify the roster. Reconnect and check access.'
        };
    } finally {
      busy.current = false;
      setSaving(false);
      setMarks(remaining);
      onState(Object.keys(remaining).length ? 'dirty' : 'clean');
      setNotice(saved + ' submitted for review. ' + (marked.length - saved) + ' still marked.');
      setOffset(0);
      refresh();
    }
  }
  return (
    <form
      onKeyDown={(event) => {
        if (event.key === 'Enter' && event.target instanceof HTMLInputElement)
          event.preventDefault();
      }}
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      {!online && <p role="status">Offline. Marks are unsent. Reconnect to verify and submit.</p>}
      {storageFailed && <p role="alert">Draft storage unavailable. Keep this page open.</p>}
      {pending.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <p>{pending.length} unsent marks saved in this tab. Notes are excluded.</p>
          <button
            className="form-button"
            type="button"
            disabled={!online || saving}
            onClick={restore}
          >
            Verify and restore marks
          </button>
          <button className="form-button" type="button" disabled={saving} onClick={resetSheet}>
            Discard saved marks
          </button>
        </div>
      )}
      <fieldset disabled={saving || pending.length > 0} className="min-w-0 space-y-2">
        <legend className="font-semibold">Attendance sheet</legend>
        <p className="text-sm text-theme-text-muted">
          Mark only the workers you checked. Marked rows stay visible across searches and pages.
        </p>
        <div className="flex flex-wrap items-end gap-2">
          <label className="min-w-0 flex-1">
            Search assigned workers
            <input
              type="search"
              maxLength={120}
              placeholder="Name or employee code"
              className={control}
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setOffset(0);
              }}
            />
          </label>
          <button
            type="button"
            className="form-button"
            disabled={workers.isFetching}
            onClick={() => {
              refresh();
            }}
          >
            Refresh roster
          </button>
        </div>
        {(workers.isFetching || (countsLoading && !visible.length)) && (
          <p role="status">Loading workers…</p>
        )}
        {workers.isError && (
          <p role="alert">
            {formatApiError(workers.error, 'Unable to load workers. Refresh the roster.')}
          </p>
        )}
        {workers.isSuccess && !workers.isFetching && !countsLoading && !visible.length && (
          <EmptySheetNotice
            counts={counts}
            workDate={workDate}
            searching={Boolean(term)}
            laterPage={offset > 0}
          />
        )}
        {rows.length > 0 && counts && <RestDayNotice counts={counts} workDate={workDate} />}
        {rows.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="form-button min-h-11"
              disabled={!available.length || workers.isFetching || term !== search}
              onClick={() => {
                const next = { ...marks };
                for (const worker of available) next[worker.id] = blank(worker);
                setMarks(next);
                onState('dirty');
                setNotice('Confirm actual hours for each worker before submitting.');
              }}
            >
              Mark unmarked present ({available.length} visible)
            </button>
            <button
              type="button"
              className="form-button min-h-11"
              disabled={!marked.length}
              onClick={resetSheet}
            >
              Reset marks
            </button>
            <p aria-live="polite">
              Present {marked.filter((m) => m.status === 'present').length} · Absent{' '}
              {marked.filter((m) => m.status === 'absent').length} · Unmarked{' '}
              {Math.max(
                0,
                (counts?.missing_workers ?? visible.filter((w) => !w.rest_day).length) -
                  marked.filter((m) => !m.worker.rest_day).length
              )}
            </p>
            {marked.length > 0 && (
              <p className="text-sm">
                Unsent marks {storageFailed ? 'in memory' : 'in this tab'}. Notes are not saved.
              </p>
            )}
            <HelpTooltip topic={siteAttendanceHelp.offDay} />
          </div>
        )}
        {workers.isSuccess && rows.length > 0 && (
          <div className="divide-y divide-theme-border">
            <div
              aria-hidden="true"
              className="hidden py-2 text-sm font-medium lg:grid lg:grid-cols-[minmax(0,2fr)_1.3fr_1fr_1fr_1fr] lg:gap-2"
            >
              <span>Worker</span>
              <span>Status</span>
              <span>Worked (h)</span>
              <span>Overtime (h)</span>
              <span>Details</span>
            </div>
            {rows.map((worker) => {
              const row = marks[worker.id];
              const update = (changes: Partial<Mark>) => edit(worker, changes);
              return (
                <div
                  key={worker.id}
                  role="group"
                  aria-label={worker.full_name + ' ' + worker.employee_code}
                  className={rowLayout + ' py-3'}
                >
                  <div className="col-span-2 min-w-0 break-words lg:col-span-1">
                    <strong>{worker.full_name}</strong>
                    <div className="text-sm text-theme-text-muted">
                      {worker.employee_code}
                      {worker.category && ' · ' + worker.category}
                      {worker.rest_day && ' · Rest day'}
                    </div>
                  </div>
                  <div className="col-span-2 lg:col-span-1">
                    <div className="flex gap-1">
                      {(['present', 'absent'] as const).map((status) => (
                        <button
                          key={status}
                          type="button"
                          aria-pressed={row?.status === status}
                          className="min-h-11 flex-1 rounded border border-theme-border px-1 aria-pressed:font-bold aria-pressed:underline"
                          onClick={() => update({ status })}
                        >
                          {status === 'present' ? 'Present' : 'Absent'}
                        </button>
                      ))}
                    </div>
                    <label>
                      <span className="lg:sr-only">Attendance status</span>
                      <select
                        className={control}
                        value={row?.status ?? ''}
                        onChange={(e) => {
                          const status = e.target.value as Status | '';
                          if (status) update({ status });
                          else unmark(worker.id);
                        }}
                      >
                        <option value="">Unmarked</option>
                        <option value="present">Present</option>
                        <option value="absent">Absent</option>
                        <option value="on_leave">Leave</option>
                        <option value="off_day">Off day</option>
                      </select>
                    </label>
                  </div>
                  {row?.status === 'present' ? (
                    <>
                      <div>
                        <label>
                          <span className="lg:sr-only">Worked hours</span>
                          <input
                            type="number"
                            inputMode="decimal"
                            required
                            className={control}
                            min="0"
                            max="24"
                            step="0.01"
                            placeholder={
                              worker.scheduled_hours
                                ? 'Plan ' + Number(worker.scheduled_hours) + ' h'
                                : 'Actual'
                            }
                            value={row.worked}
                            onChange={(e) => update({ worked: e.target.value })}
                          />
                        </label>
                        {worker.scheduled_hours && !worker.rest_day && (
                          <button
                            type="button"
                            className="min-h-11 underline"
                            onClick={() => update({ worked: String(worker.scheduled_hours) })}
                          >
                            Confirm {Number(worker.scheduled_hours)} h
                          </button>
                        )}
                      </div>
                      <details>
                        <summary className="min-h-11 cursor-pointer">
                          Overtime ({row.overtime || 0} h)
                        </summary>
                        <label>
                          <span className="lg:sr-only">Overtime hours</span>
                          <input
                            type="number"
                            inputMode="decimal"
                            required
                            className={control}
                            min="0"
                            max={row.worked || 24}
                            step="0.01"
                            value={row.overtime}
                            onChange={(e) => update({ overtime: e.target.value })}
                          />
                        </label>
                      </details>
                    </>
                  ) : (
                    <div className="hidden lg:col-span-2 lg:block" />
                  )}
                  {row && <RowDetails row={row} update={update} />}
                  {row?.error && (
                    <p role="alert" className="alert-error col-span-full">
                      {row.error}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        )}
        {workers.isSuccess && (offset > 0 || workers.data.total > limit) && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="form-button"
              disabled={!offset}
              onClick={() => setOffset(offset - limit)}
            >
              Previous roster page
            </button>
            <button
              type="button"
              className="form-button"
              disabled={offset + limit >= workers.data.total}
              onClick={() => setOffset(offset + limit)}
            >
              Next roster page
            </button>
          </div>
        )}
        {marked.length > 0 && (
          <button
            type="submit"
            className="form-button min-h-11"
            disabled={!online || !workers.isSuccess || workers.isFetching}
          >
            {saving ? 'Submitting…' : 'Submit site attendance (' + marked.length + ')'}
          </button>
        )}
      </fieldset>
      <p role="status">{notice}</p>
    </form>
  );
}

function RowDetails({ row, update }: { row: Mark; update: (changes: Partial<Mark>) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        className="min-h-11 text-brand-600 underline"
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {open ? 'Hide details' : row.status === 'present' ? 'Times & notes' : 'Notes'}
      </button>
      {open && (
        <div className="col-span-full grid min-w-0 gap-2 sm:grid-cols-2">
          {row.status === 'present' && <Times row={row} update={update} />}
          <label className="col-span-full">
            Exception notes
            <textarea
              className={control}
              maxLength={2000}
              value={row.notes}
              onChange={(e) => update({ notes: e.target.value })}
            />
          </label>
        </div>
      )}
    </>
  );
}
