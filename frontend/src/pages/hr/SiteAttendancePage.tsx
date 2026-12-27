import { WorkforceReport } from './WorkforceReport';
import { AttendanceSheet, RestDayNotice, RosterAdder } from './AttendanceSheet';
import { WorkflowNotice } from '../../components/shared/WorkflowNotice';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { formatApiError, normalizeApiError } from '../../api/errors';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { listHrAssignmentProjects } from '../../api/hr';
import { listReportProjectOptions } from '../../api/projects';
import {
  getSiteAttendanceCompleteness,
  listSiteAttendance,
  listSiteAttendanceHistory,
  listSiteAttendanceProjectOptions,
  listSiteAttendanceWorkers,
  reviewSiteAttendance,
  writeSiteAttendance,
  type SiteAttendanceDraft,
  type SiteAttendanceRecord,
  type SiteAttendanceWorker
} from '../../api/siteAttendance';
import {
  businessDate,
  formatEventTimestamp,
  getBusinessClock,
  localDateTimeToUtc,
  utcToLocalDateTime,
  useBusinessClock
} from '../../businessDate';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { PageGuide } from '../../components/help/PageGuide';
import { siteAttendanceGuides, siteAttendanceHelp } from '../../guidance/content/siteAttendance';
import { HelpTooltip } from '../../components/help/HelpTooltip';

const pageSize = 30;
const isSupervisor = (role?: string) => role === 'site_supervisor' || role === 'senior_site_supervisor';

type Project = { id: string; name: string; code: string; status?: string };
type SheetState = 'clean' | 'dirty' | 'saving';

const NO_WORKER: SiteAttendanceWorker = { id: '', employee_code: '', full_name: '', rest_day: false, category:null, scheduled_hours:null };

export function SiteAttendancePage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const focusedEntry = params.get('attendanceId') ?? undefined;
  return <AttendanceWorkspace key={JSON.stringify([user?.id, user?.role, user?.permissions, focusedEntry])}
    focusedEntry={focusedEntry} />;
}

function AttendanceWorkspace({ focusedEntry }: { focusedEntry?: string }) {
  const { user } = useAuth();
  const clock = useBusinessClock();
  const [workDate, setWorkDate] = useState(() => businessDate());
  const [projects, setProjects] = useState<Project[]>([]);
  const [historical, setHistorical] = useState(false);
  const states = useRef(new Map<string, SheetState>());
  const [projectOffset, setProjectOffset] = useState(0);
  function canLeave(id?: string) {
    const selected = id ? [states.current.get(id)] : [...states.current.values()];
    if (selected.includes('saving')) {
      window.alert('Wait for attendance to finish saving.');
      return false;
    }
    if (selected.includes('dirty') && !window.confirm('Leave this selection? Saved marks stay in this tab. Unsaved notes and form details will be lost.')) return false;
    if (id) states.current.delete(id);
    else states.current.clear();
    return true;
  }
  useEffect(() => {
    function protect(event: BeforeUnloadEvent) {
      if (states.current.size) event.preventDefault();
    }
    window.addEventListener('beforeunload', protect);
    return () => window.removeEventListener('beforeunload', protect);
  }, []);
  const [projectSearch, setProjectSearch] = useState('');
  const workDateEdited = useRef(false);
  const supervisor = isSupervisor(user?.role);
  useEffect(() => {
    if (workDateEdited.current || states.current.size) return;
    const currentBusinessDate = businessDate();
    if (currentBusinessDate) setWorkDate(currentBusinessDate);
  }, [clock]);
  const historicalDateValid = Boolean(workDate && workDate < businessDate());
  const term = useDebouncedSearch(projectSearch);
  const projectChoices = useQuery({
    queryKey: ['site-attendance-projects', user?.id, user?.role, term, historical, projectOffset],
    queryFn: async () => {
      if (supervisor) {
        return listSiteAttendanceProjectOptions({
          historical, search: term || undefined, limit: pageSize, offset: projectOffset
        });
      }
      return user?.role === 'hr_manager'
        ? listHrAssignmentProjects(term, pageSize, projectOffset)
        : listReportProjectOptions({ search: term || undefined, limit: pageSize, offset: projectOffset });
    },
    enabled: Boolean(user && !focusedEntry)
  });
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <h1 className="text-2xl font-semibold">Site attendance</h1>
        <PageGuide guide={siteAttendanceGuides.siteAttendance} steps={[!supervisor && 'read', supervisor && !historical && 'mark', supervisor && !historical && 'missingWorker', supervisor && 'historical', !supervisor && 'review', user?.role === 'hr_manager' && 'allocate']} />
      </div>
      {!focusedEntry && <WorkforceReport canOpenEntries />}
      {focusedEntry ? (
        <Link to="/hr/site-attendance" className="text-brand-600 underline">All site attendance</Link>
      ) : (
        <div className="grid gap-3 sm:grid-cols-3">
          {supervisor && (
            <div className="space-y-1 sm:col-span-3">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={historical} onChange={(event) => {
                  const next = event.target.checked;
                  if (!canLeave()) return;
                  if (!next) setProjects(projects.filter(row => row.status !== 'completed'));
                  setProjectOffset(0);
                  setHistorical(next);
                }} />
                Record historical attendance using dated employment and project-assignment evidence
              </label>
              {historical ? <WorkflowNotice stage="Historical attendance"
                prerequisites={[
                  'Choose a past work date and an active or completed project.',
                  'Verify dated employment and project-assignment evidence and enter a reason.'
                ]} /> : <WorkflowNotice stage="Current attendance"
                prerequisites={['Add one or more active projects. Mark workers and submit each sheet for review.']} />}
            </div>
          )}
          <label>Attendance date
            <input className="form-field" type="date" value={workDate}
              aria-invalid={historical && !historicalDateValid}
              aria-describedby={historical && !historicalDateValid ? 'attendance-date-error' : undefined}
              onChange={(event) => {
                if (canLeave()) {
                  workDateEdited.current = true;
                  setWorkDate(event.target.value);
                }
              }} />
            {historical && !historicalDateValid && (
              <span id="attendance-date-error" role="alert">Choose a past date for historical attendance.</span>
            )}
          </label>

          <label>Search projects
            <input type="search" className="form-field" value={projectSearch} maxLength={100}
              onChange={event => { setProjectSearch(event.target.value); setProjectOffset(0); }} />
          </label>
          <label>Add attendance project
            <select className="form-field" value="" disabled={projectChoices.isFetching}
              onChange={event => {
                const match = projectChoices.data?.items.find(row => row.id === event.target.value);
                if (match && !projects.some(row => row.id === match.id)) setProjects([...projects, match]);
              }}>
              <option value="">{projects.length ? 'Add another project' : 'All accessible projects'}</option>
              {projectChoices.data?.items.map(row => <option key={row.id} value={row.id}
                disabled={projects.some(item => item.id === row.id)}>{row.name} · {row.code}</option>)}
            </select>
          </label>
          <div className="sm:col-span-3 flex flex-wrap items-center gap-2">
            {projectChoices.isError && <span role="alert">Unable to load projects. <button className="underline" onClick={() => void projectChoices.refetch()}>Retry</button></span>}
            {projectChoices.isSuccess && !projectChoices.data.items.length && <span>No matching projects.</span>}
            {projectOffset > 0 && <button className="form-button" onClick={() => setProjectOffset(projectOffset-pageSize)}>Previous projects</button>}
            {projectChoices.data?.items.length === pageSize && <button className="form-button" onClick={() => setProjectOffset(projectOffset+pageSize)}>More projects</button>}
            {projects.map(row => <button key={row.id} type="button"
              className="min-h-11 max-w-full break-words rounded border border-theme-border bg-theme-card px-3 text-sm"
              aria-label={'Remove '+row.name+' '+row.code} onClick={() => {
                if (canLeave(row.id)) setProjects(projects.filter(item => item.id !== row.id));
              }}>{row.name} · {row.code} ×</button>)}
            {projects.length > 1 && <button className="min-h-11 underline" onClick={() => { if (canLeave()) setProjects([]); }}>Clear projects</button>}
          </div>
        </div>
      )}
      {(projects.length ? projects : [undefined]).map(project => {
        const id = project?.id ?? 'all';
        return <ProjectAttendance key={JSON.stringify([id,workDate,historical])} project={project} workDate={workDate}
          historical={historical} focusedEntry={focusedEntry} onState={state => {
            if (state === 'clean') states.current.delete(id);
            else states.current.set(id, state);
          }} />;
      })}
    </section>
  );
}

function ProjectAttendance({project,workDate,historical,focusedEntry,onState}: {
  project?: Project; workDate: string; historical: boolean; focusedEntry?: string;
  onState: (state: SheetState) => void;
}) {
  const {user} = useAuth();
  const supervisor = isSupervisor(user?.role);
  const validSubmissionDate = Boolean(workDate && (historical ? workDate < businessDate() : workDate <= businessDate()));
  const [offset, setOffset] = useState(0);
  const [correction, setCorrection] = useState<SiteAttendanceRecord>();
  const eligibleProject = project?.status === 'active' ||
    (historical && project?.status === 'completed');
  const queryClient = useQueryClient();
  const entries = useQuery({
    queryKey: ['site-attendance', user?.id, project?.id, workDate, focusedEntry, offset],
    queryFn: () => listSiteAttendance({
      project_id: project?.id,
      work_date: focusedEntry ? undefined : workDate,
      entry_id: focusedEntry,
      limit: pageSize,
      offset
    }),
    enabled: Boolean(workDate || focusedEntry)
  });
  const [missingOffset, setMissingOffset] = useState(0);
  const completeness = useQuery({
    queryKey: ['site-attendance-completeness', user?.id, project?.id, workDate, missingOffset],
    queryFn: () => getSiteAttendanceCompleteness({
      project_id: project!.id, work_date: workDate, limit: pageSize, offset: missingOffset
    }),
    enabled: Boolean(project && workDate && !focusedEntry &&
      (!supervisor || (eligibleProject && validSubmissionDate)))
  });
  const maySubmit = supervisor && eligibleProject && validSubmissionDate && !focusedEntry;

  const draftState = useRef<SheetState>('clean');
  function updateDraft(state: SheetState) {
    draftState.current = state;
    onState(state);
  }
  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ['site-attendance'] });
    void queryClient.invalidateQueries({ queryKey: ['site-attendance-workers', project?.id] });
    void queryClient.invalidateQueries({ queryKey: ['site-attendance-completeness'] });
    void queryClient.invalidateQueries({ queryKey: ['site-attendance-history'] });
  }


  return (
    <section aria-label={project ? project.name+" "+project.code : "Attendance records"} className="min-w-0 space-y-3 rounded-lg border border-theme-border bg-theme-card p-3">
      {project && <h2 className="break-words text-lg font-semibold">{project.name} · {project.code}</h2>}
      {project && supervisor && workDate > businessDate() && <p role="alert">Choose today or a past date to record attendance.</p>}
      {project && (
        <PdfRecordActions
          label="site attendance PDF" preview={false}
          authorized={!focusedEntry && entries.isSuccess && completeness.isSuccess}
          path="/hr/site-attendance/report.pdf"
          params={{ project_id: project.id, work_date: workDate, offset, limit: pageSize }}
          sourceIdentity={`${project.id}:${workDate}:${offset}:${entries.dataUpdatedAt}`}
          onDenied={refresh}
        />
      )}
      {project && !focusedEntry && completeness.isError && <p role="alert">Unable to load attendance completeness.</p>}
      {completeness.isSuccess && (
        <section aria-label="Attendance completeness" className="space-y-2">
          <p>Expected: {completeness.data.expected_workers} · Recorded: {completeness.data.recorded_workers}
            {' · '}Missing: {completeness.data.missing_workers} · Confirmed: {completeness.data.confirmed_workers}</p>
          {completeness.data.unresolved_workers > 0 && (
            <p>{completeness.data.unresolved_workers} worker obligation(s) need HR reconciliation.</p>
          )}
          {(!maySubmit || historical) && completeness.data.empty_roster && (
            <p>No eligible workers are rostered for this project and date. This does not mean attendance is complete.
              {' '}A worker appears after HR allocates their shift to this project for this date.
              {' '}Joining the project team does not add them to the roster.</p>
          )}
          {(!maySubmit || historical) && <RestDayNotice counts={completeness.data} workDate={workDate} />}
          {completeness.data.is_complete && <p>Attendance is complete.</p>}
          {(!maySubmit || historical) && <>
          <ul>{completeness.data.items.map((worker) => (
            <li key={worker.id}>{worker.full_name} · {worker.employee_code}</li>
          ))}</ul>
          {missingOffset > 0 && <button type="button" onClick={() => setMissingOffset(missingOffset - pageSize)}>Previous missing workers</button>}
          {missingOffset + pageSize < completeness.data.missing_workers &&
            <button type="button" onClick={() => setMissingOffset(missingOffset + pageSize)}>Next missing workers</button>}
          </>}
        </section>
      )}
      {project && workDate && completeness.isSuccess && user?.role === 'hr_manager'
        && user.permissions?.includes('hr:attendance:record') && user.permissions.includes('hr:employees:read') &&
        <RosterAdder projectId={project.id} workDate={workDate} refresh={refresh} onState={updateDraft} />}
      {correction ? (
        <AttendanceForm
          key={correction.id}
          projectId={correction.submission.requirements.project_id}
          workDate={correction.submission.requirements.work_date}
          correction={correction}
          historical={Boolean(correction.submission.requirements.historical_reason)}
          onCancel={() => { updateDraft('clean'); setCorrection(undefined); }}
          onSuccess={() => { updateDraft('clean'); setCorrection(undefined); refresh(); }}
        />
      ) : maySubmit && project && (
        historical ? <AttendanceForm projectId={project.id}
          workDate={workDate} historical onEdit={() => updateDraft('dirty')}
          onSuccess={() => { updateDraft('clean'); refresh(); }} /> :
        <AttendanceSheet projectId={project.id} workDate={workDate} refresh={refresh}
          counts={completeness.isError ? undefined : completeness.data} countsLoading={completeness.isFetching}
          userId={user!.id} onState={updateDraft} />
      )}
      {entries.isLoading && <p role="status">Loading attendance…</p>}
      {entries.isError && <ApiErrorNotice error={normalizeApiError(entries.error, 'Unable to load attendance.')} />}
      {entries.isSuccess && !focusedEntry && (
        <p>Present submitted: {entries.data.submitted_present} · Present confirmed by HR: {entries.data.confirmed_present}</p>
      )}
      {entries.isSuccess && entries.data.total === 0 && <p>No visible site attendance.</p>}
      {entries.data?.items.map((record) => (
        <SiteAttendanceDetails key={record.id} record={record} userId={user?.id} role={user?.role}
          onCorrection={() => {
            if (draftState.current === 'saving') return;
            if ((draftState.current === 'dirty' || correction) && !window.confirm('Discard unsaved attendance details to correct this record?')) return;
            updateDraft('dirty');
            setCorrection(record);
          }} refresh={refresh} />
      ))}
      {!focusedEntry && (entries.data?.total ?? 0) > pageSize && (
        <div className="flex gap-3">
          <button className="form-button" type="button" disabled={!offset}
            onClick={() => setOffset(offset - pageSize)}>Previous workers</button>
          <button className="form-button" type="button" disabled={offset + pageSize >= (entries.data?.total ?? 0)}
            onClick={() => setOffset(offset + pageSize)}>Next workers</button>
        </div>
      )}
    </section>
  );
}

function AttendanceForm({ projectId, workDate, correction, historical, onCancel, onEdit, onSuccess }: {
  projectId: string;
  workDate: string;
  correction?: SiteAttendanceRecord;
  historical?: boolean;
  onCancel?: () => void;
  onEdit?: () => void;
  onSuccess: () => void;
}) {
  const [workerSearch, setWorkerSearch] = useState('');
  const [worker, setWorker] = useState<SiteAttendanceWorker>(correction?.worker ?? NO_WORKER);
  const saved = correction?.submission.requirements;
  const historicalMode = historical ?? Boolean(saved?.historical_reason);
  const clock = useBusinessClock();
  const attendanceTimezone = saved?.arrival_assessment?.timezone ?? clock?.business_timezone;
  const [status, setStatus] = useState<SiteAttendanceDraft['attendance_status']>(saved?.attendance_status ?? 'present');
  const [arrival, setArrival] = useState(() => utcToLocalDateTime(
    saved?.check_in_at,
    attendanceTimezone ?? getBusinessClock()?.business_timezone ?? 'UTC'
  ));
  const [departure, setDeparture] = useState(() => utcToLocalDateTime(
    saved?.check_out_at,
    attendanceTimezone ?? getBusinessClock()?.business_timezone ?? 'UTC'
  ));
  const [worked, setWorked] = useState(String(saved?.worked_hours ?? '0'));
  const [overtime, setOvertime] = useState(String(saved?.overtime_hours ?? '0'));
  const [notes, setNotes] = useState(saved?.notes ?? '');
  const [historicalReason, setHistoricalReason] = useState(saved?.historical_reason ?? '');
  const [correctionReason, setCorrectionReason] = useState('');
  const [timeError, setTimeError] = useState('');
  const term = useDebouncedSearch(workerSearch);
  const workers = useQuery({
    queryKey: ['site-attendance-workers', projectId, workDate, historicalMode, term],
    queryFn: () => listSiteAttendanceWorkers({ project_id: projectId, work_date: workDate, historical: historicalMode, search: term, limit: pageSize, offset: 0 }),
    enabled: !correction
  });
  const arrivalInstant = status === 'present' && arrival
    ? localDateTimeToUtc(arrival, attendanceTimezone ?? '')
    : null;
  const departureInstant = status === 'present' && departure
    ? localDateTimeToUtc(departure, attendanceTimezone ?? '')
    : null;
  const submit = useMutation({
    mutationFn: () => writeSiteAttendance({
      employee_id: worker.id, project_id: projectId, work_date: workDate, attendance_status: status,
      check_in_at: arrivalInstant?.ok ? arrivalInstant.utc : null,
      check_out_at: departureInstant?.ok ? departureInstant.utc : null,
      worked_hours: status === 'present' ? worked : '0',
      overtime_hours: status === 'present' ? overtime : '0',
      notes: notes || null,
      historical_reason: historicalMode ? historicalReason.trim() : null,
      historical_remediation: historicalMode
    }, correction, correctionReason.trim()),
    onSuccess: () => {
      setWorker(NO_WORKER);
      setNotes('');
      setArrival('');
      setDeparture('');
      setStatus('present');
      setWorked('0');
      setOvertime('0');
      setHistoricalReason('');
      setTimeError('');
      onSuccess();
    }
  });
  return (
    <form className="rounded-lg border border-theme-border bg-theme-card p-4"
      onChange={onEdit}
      onSubmit={(event) => {
        event.preventDefault();
        if (!submit.isPending && worker.id && (!historicalMode || historicalReason.trim().length >= 2)) {
          if (status === 'present' && (arrival || departure) && !attendanceTimezone) {
            setTimeError('Load the business timezone before entering attendance times.');
            return;
          }
          if (arrivalInstant && !arrivalInstant.ok) {
            setTimeError(arrivalInstant.reason === 'ambiguous'
              ? `The arrival time occurs twice during the clock change in ${attendanceTimezone}. Choose a different time.`
              : arrivalInstant.reason === 'nonexistent'
                ? `The arrival time does not exist during the clock change in ${attendanceTimezone}. Choose a valid local time.`
                : 'Enter a valid arrival date and time.');
            return;
          }
          if (departureInstant && !departureInstant.ok) {
            setTimeError(departureInstant.reason === 'ambiguous'
              ? `The departure time occurs twice during the clock change in ${attendanceTimezone}. Choose a different time.`
              : departureInstant.reason === 'nonexistent'
                ? `The departure time does not exist during the clock change in ${attendanceTimezone}. Choose a valid local time.`
                : 'Enter a valid departure date and time.');
            return;
          }
          setTimeError('');
          submit.mutate();
        }
      }}>
      <fieldset className="grid gap-3 sm:grid-cols-2" disabled={submit.isPending}>
        <legend className="mb-2 font-medium">{correction ? 'Correct site attendance' : 'Record site worker attendance'}</legend>
        {correction ? <><PageGuide guide={siteAttendanceGuides.siteAttendance} steps={['correct']} /><p>{worker.full_name} · {workDate}</p></> : <>
          <label>Search assigned workers
            <input className="form-field" value={workerSearch} onChange={(event) => setWorkerSearch(event.target.value)} />
          </label>
          <label>Site worker
            <select className="form-field" required value={worker.id}
              onChange={(event) => {
                const match = workers.data?.items.find((row) => row.id === event.target.value);
                setWorker(match ?? NO_WORKER);
                setArrival('');
                setDeparture('');
                setTimeError('');
              }}>
              <option value="">Choose a {historicalMode ? 'historically assigned' : 'rostered'} worker</option>
              {worker.id && !workers.data?.items.some((row) => row.id === worker.id) && (
                <option value={worker.id}>{worker.full_name}</option>
              )}
              {workers.data?.items.map((row) => (
                <option value={row.id} key={row.id}>{row.full_name} · {row.employee_code}</option>
              ))}
            </select>
            {workers.isPending && <span role="status">Loading workers…</span>}
            {workers.isError && <span role="alert">{formatApiError(workers.error, 'Unable to load workers.')}</span>}
            {workers.data?.total === 0 && <span>No assigned workers match.</span>}
          </label>
        </>}
        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
          <label>Attendance status
          <select className="form-field" value={status}
            onChange={(event) => setStatus(event.target.value as typeof status)}>
            <option value="present">Present</option><option value="absent">Absent</option>
            <option value="on_leave">Leave</option><option value="off_day">Off day</option>
          </select>
        </label>
          <HelpTooltip topic={siteAttendanceHelp.offDay} />
        </div>
        {status === 'present' && <>
          <label>Arrival time{attendanceTimezone ? ` (${attendanceTimezone})` : ''}
            <input className="form-field" type="datetime-local" value={arrival}
              disabled={!attendanceTimezone}
              onChange={(event) => { setArrival(event.target.value); setTimeError(''); }} />
          </label>
          <label>Departure time{attendanceTimezone ? ` (${attendanceTimezone})` : ''}
            <input className="form-field" type="datetime-local" value={departure}
              disabled={!attendanceTimezone}
              onChange={(event) => { setDeparture(event.target.value); setTimeError(''); }} />
          </label>
          {!attendanceTimezone && (
            <p className="alert-error sm:col-span-2" role="alert">
              Unable to load the business timezone. Reconnect before entering attendance times.
            </p>
          )}
          {attendanceTimezone && (
            <p className="sm:col-span-2 text-xs text-theme-text-muted">
              Enter these wall-clock times in {attendanceTimezone}; the portal stores the corresponding UTC instants.
            </p>
          )}
          <label>Worked hours
            <input className="form-field" type="number" min="0" max="24" step="0.01" required value={worked}
              onChange={(event) => setWorked(event.target.value)} />
          </label>
          <label>Overtime hours
            <input className="form-field" type="number" min="0" max={worked || '24'} step="0.01" required value={overtime}
              onChange={(event) => setOvertime(event.target.value)} />
          </label>
        </>}
        <label>Attendance exception notes
          <textarea className="form-field" maxLength={2000} value={notes}
            onChange={(event) => setNotes(event.target.value)} />
        </label>
        {historicalMode && <label>Historical attendance reason
          <textarea className="form-field" required minLength={2} maxLength={500}
            value={historicalReason} onChange={(event) => setHistoricalReason(event.target.value)} />
        </label>}
        {correction && <label>Correction reason
          <textarea className="form-field" required minLength={2} maxLength={500}
            value={correctionReason} onChange={(event) => setCorrectionReason(event.target.value)} />
        </label>}
        <div className="flex gap-3">
          <button className="form-button" type="submit"
            disabled={!worker.id ||
              (Boolean(correction) && correctionReason.trim().length < 2) ||
              (historicalMode && historicalReason.trim().length < 2)}>
            {submit.isPending ? 'Submitting…' : correction ? 'Resubmit attendance' : 'Submit site attendance'}
          </button>
          {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
        </div>
      </fieldset>
      {timeError && <p className="alert-error mt-2" role="alert">{timeError}</p>}
      {submit.isError && <ApiErrorNotice error={normalizeApiError(submit.error, 'Unable to submit attendance.')} />}
    </form>
  );
}

function SiteAttendanceDetails({ record, userId, role, onCorrection, refresh }: {
  record: SiteAttendanceRecord;
  userId?: string;
  role?: string;
  onCorrection: () => void;
  refresh: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [comments, setComments] = useState('');
  const submission = record.submission;
  const details = submission.requirements;
  const isEngineer = record.stage === 'pending_engineer'
    && (role === 'mep_project_manager' || role === 'group_project_manager')
    && submission.engineer_id === userId;
  const isHR = record.stage === 'pending_hr' && role === 'hr_manager' && submission.engineer_id !== userId;
  const eligibleCorrection = isSupervisor(role) && submission.submitted_by === userId &&
    ['approved', 'returned', 'rejected'].includes(record.stage);
  const history = useQuery({
    queryKey: ['site-attendance-history', record.id, record.record_revision],
    queryFn: () => listSiteAttendanceHistory(record.id),
    enabled: open
  });
  const review = useMutation({
    mutationFn: (decision: 'approved' | 'returned' | 'rejected') =>
      reviewSiteAttendance(record, isHR ? 'hr' : 'engineer', decision, comments),
    onSuccess: refresh
  });
  return (
    <details className="rounded-md border border-theme-border p-3" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer">
        {record.worker.full_name} · {record.worker.employee_code} · {details.work_date} · {record.stage.replace(/_/g, ' ')}
      </summary>
      <div className="mt-3 space-y-2">
        <p>{details.attendance_status.replace(/_/g, ' ')} · {details.worked_hours} worked hours · {details.overtime_hours} overtime</p>
        {details.arrival_assessment ? (
          <ArrivalAssessmentView
            assessment={details.arrival_assessment}
            actualArrival={details.check_in_at}
          />
        ) : (
          <p>
            {details.check_in_at
              ? `Recorded arrival ${formatEventTimestamp(details.check_in_at)}`
              : 'Arrival assessment unavailable for this submission.'}
          </p>
        )}
        {details.correction_reason && <p>Correction reason: {details.correction_reason}</p>}
        {details.notes && <p>{details.notes}</p>}
        {history.data?.map((entry) => (
          <p key={entry.submission_revision}>Submission {entry.submission_revision} · Site Engineer: {entry.engineer_decision ?? 'Pending'} · HR: {entry.hr_decision ?? 'Pending'}
            {entry.engineer_comments && ` · ${entry.engineer_comments}`}
            {entry.hr_comments && ` · ${entry.hr_comments}`}
          </p>
        ))}
        {history.isError && <p role="alert">Unable to load earlier attendance submissions.</p>}
        {eligibleCorrection && <button type="button" className="form-button" onClick={onCorrection}>Correct attendance</button>}
        {(isEngineer || isHR) && <>
          <label className="block">Attendance review comments
            <textarea className="form-field" maxLength={2000} value={comments}
              onChange={(event) => setComments(event.target.value)} />
          </label>
          <div className="flex flex-wrap gap-3">
            {([
              ['approved', isHR ? 'Verify attendance for HR' : 'Approve as Site Engineer'],
              ['returned', 'Return attendance for correction'], ['rejected', 'Reject site attendance']
            ] as const).map(([decision, label]) => (
              <button key={decision} type="button" className="form-button"
                disabled={review.isPending || (decision !== 'approved' && !comments.trim())}
                onClick={() => review.mutate(decision)}>{label}</button>
            ))}
          </div>
          {review.isError && <ApiErrorNotice error={normalizeApiError(review.error, 'Unable to review attendance.')} />}
        </>}
      </div>
    </details>
  );
}

function ArrivalAssessmentView({ assessment, actualArrival }: {
  assessment: NonNullable<SiteAttendanceRecord['submission']['requirements']['arrival_assessment']>;
  actualArrival?: string | null;
}) {
  const actual = actualArrival
    ? formatEventTimestamp(actualArrival, assessment.timezone ?? undefined)
    : null;
  if (assessment.status === 'unresolved') {
    return <p>{actual ? `Recorded arrival ${actual} · ` : ''}Arrival timing unresolved from the saved schedule.</p>;
  }
  if (assessment.status === 'not_applicable') {
    return <p>{actual ? `Recorded arrival ${actual} · ` : ''}Arrival timing is not applicable.</p>;
  }
  const scheduled = assessment.scheduled_start_at
    ? formatEventTimestamp(assessment.scheduled_start_at, assessment.timezone ?? undefined)
    : null;
  if (!scheduled) {
    return <p>{actual ? `Recorded arrival ${actual} · ` : ''}Arrival timing unresolved from the saved schedule.</p>;
  }
  return (
    <p>
      Planned start {scheduled} · Actual arrival {actual ?? 'not recorded'} · {assessment.status === 'on_time'
        ? 'arrived on or before start'
        : `arrived ${assessment.minutes_after_start ?? 0} minute${assessment.minutes_after_start === 1 ? '' : 's'} after start`}
    </p>
  );
}
