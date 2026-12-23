import { skipToken, useQuery, useQueryClient } from '@tanstack/react-query';
import { type FormEvent, useState } from 'react';

import { formatApiError } from '../../api/errors';
import {
  createCalendar,
  createHoliday,
  createShift,
  decideCalendar,
  getWorkSchedule,
  listCalendars,
  listHolidays,
  listShifts,
  updateCalendar,
  type EmployeeDirectoryRecord,
  type HrSchemas,
  type WorkCalendarRecord
} from '../../api/hr';
import { useAuth } from '../../context/useAuth';
import { hrButtonClass, hrInputClass } from './HRAccessForms';
import { HREmployeePicker } from './HREmployeePicker';
import { HRShiftList } from './HRShiftList';
import { HRShiftProjectPicker } from './HRShiftProjectPicker';
import {
  calendarWarnings,
  COUNTRY_DEFAULTS,
  WEEKDAYS,
  type CalendarRules
} from './hrCalendarRules';
import { PageGuide } from '../../components/help/PageGuide';
import { hrGuides, hrHelp } from '../../guidance/content/hr';
import { HelpTooltip } from '../../components/help/HelpTooltip';

function readRules(form: HTMLFormElement): CalendarRules {
  const fields = new FormData(form);
  return {
    days: WEEKDAYS.filter((day) => fields.has(day)),
    hours: Number(fields.get('hours') ?? 0),
    timezone: String(fields.get('timezone') ?? '')
  };
}

function savedRules(calendar: WorkCalendarRecord): CalendarRules {
  return {
    days: calendar.work_days_json,
    hours: Number(calendar.daily_hours),
    timezone: calendar.timezone ?? ''
  };
}

function CalendarWarnings({ rules }: { rules: CalendarRules }) {
  return calendarWarnings(rules).map((warning) => (
    <p key={warning} className="alert-warning rounded-lg p-2 text-sm">
      {warning}
    </p>
  ));
}

// Publishing over this calendar ends it early instead of being refused.
function replacedBy(calendar: WorkCalendarRecord, calendars: WorkCalendarRecord[]) {
  return calendars.find(
    (other) =>
      other.status === 'published' &&
      other.project_id === calendar.project_id &&
      (other.effective_from ?? '') <= (calendar.effective_to ?? '') &&
      (other.effective_to ?? '') >= (calendar.effective_from ?? '')
  );
}

export function HRWorkCalendar({
  canReview
}: {
  employees?: EmployeeDirectoryRecord[];
  canReview: boolean;
}) {
  const client = useQueryClient();
  const { user } = useAuth();
  const [expanded, setExpanded] = useState(false);
  const [formType, setFormType] = useState<'calendar' | 'holiday' | 'shift'>('calendar');
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const [savedCount, setSavedCount] = useState(0);
  const [editing, setEditing] = useState<WorkCalendarRecord | null>(null);
  const [rules, setRules] = useState<CalendarRules | null>(null);
  const [lookup, setLookup] = useState<{ employeeId: string; date: string } | null>(null);
  const schedule = useQuery({
    queryKey: ['hr', 'schedule'],
    enabled: expanded,
    queryFn: async () => {
      const [calendars, holidays, shifts] = await Promise.all([
        listCalendars(),
        listHolidays(),
        listShifts()
      ]);
      return { calendars: calendars.items, holidays: holidays.items, shifts: shifts.items };
    }
  });
  const workday = useQuery({
    queryKey: ['hr', 'schedule', lookup],
    queryFn: lookup ? () => getWorkSchedule(lookup.employeeId, lookup.date) : skipToken
  });

  async function refresh() {
    await Promise.all(
      [
        ['hr', 'schedule'],
        ['site-attendance-workers'],
        ['site-attendance-completeness']
      ].map((queryKey) => client.invalidateQueries({ queryKey }))
    );
  }

  async function change(action: () => Promise<unknown>, message: string) {
    if (pending) return;
    setPending(true);
    setError('');
    try {
      await action();
      await refresh();
    } catch (failure) {
      setError(formatApiError(failure, message));
    } finally {
      setPending(false);
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const field = (name: string) => String(fields.get(name) ?? '');
    await change(async () => {
      if (formType === 'calendar') {
        const calendar = {
          code: field('code'),
          name: field('name'),
          work_days_json: WEEKDAYS.filter((day) => fields.has(day)),
          standard_start_time: field('start_time'),
          standard_end_time: field('end_time'),
          daily_hours: field('hours'),
          effective_from: field('date'),
          effective_to: field('end_date'),
          timezone: field('timezone'),
          is_default: fields.has('default'),
          expect_attendance_on_rest_days: fields.has('rest_day_attendance'),
          project_id: field('project_id').trim() || null
        };
        if (editing) {
          await updateCalendar(editing.id, { ...calendar, expected_revision: editing.revision });
          setEditing(null);
        } else {
          await createCalendar(calendar);
        }
      } else if (formType === 'holiday') {
        await createHoliday({
          calendar_id: field('calendar'),
          name: field('name'),
          holiday_date: field('date'),
          holiday_type: 'company',
          is_paid: fields.has('paid')
        });
      } else {
        await createShift({
          employee_id: field('employee'),
          calendar_id: field('calendar'),
          project_id: field('shift_project') || null,
          shift_name: field('name'),
          effective_from: field('date'),
          effective_to: field('end_date') || null,
          start_time: field('start_time'),
          end_time: field('end_time')
        });
      }
      form.reset();
      setRules(null);
      setSavedCount((count) => count + 1);
    }, 'Could not save the work schedule.');
  }

  async function decide(
    calendar: WorkCalendarRecord,
    action: HrSchemas['WorkCalendarDecisionRequest']['action'],
    reason?: string,
    replaceCurrent = false
  ) {
    await change(
      () =>
        decideCalendar(calendar.id, {
          action,
          expected_revision: calendar.revision,
          reason,
          replace_current: replaceCurrent
        }),
      'Could not change the calendar status.'
    );
  }

  return (
    <details
      className="space-y-3 border-t border-theme-border pt-3"
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold">
        Work calendars, holidays and shifts
      </summary>
      <PageGuide guide={hrGuides.schedules} steps={['calendar', canReview && 'replace', canReview && 'shift', canReview && 'changeShift']} />
      {schedule.isLoading && <p role="status">Loading schedules…</p>}
      {schedule.isError && (
        <p role="alert">{formatApiError(schedule.error, 'Could not load schedules.')}</p>
      )}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      <form
        key={editing?.id ?? 'create-schedule'}
        className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-3"
        onChange={(event) => {
          if (formType === 'calendar') setRules(readRules(event.currentTarget));
        }}
        onSubmit={(event) => void save(event)}
      >
        <label>
          Schedule record{' '}
          <select
            value={formType}
            className={hrInputClass}
            onChange={(event) => {
              setEditing(null);
              setRules(null);
              setFormType(event.target.value as typeof formType);
            }}
          >
            <option value="calendar">Work calendar</option>
            <option value="holiday">Company holiday</option>
            {canReview && <option value="shift">Employee shift</option>}
          </select>
        </label>
        <label>
          Name <input name="name" className={hrInputClass} defaultValue={editing?.name} required />
        </label>
        {formType === 'calendar' ? (
          <>
            <div
              role="group"
              aria-label="Country defaults"
              className="flex flex-wrap items-center gap-2 sm:col-span-2 lg:col-span-3"
            >
              <span>Fill in workdays, hours and timezone for:</span>
              {COUNTRY_DEFAULTS.map((item) => (
                <button
                  key={item.country}
                  type="button"
                  className="min-h-11 rounded border border-theme-border px-3 py-1.5 disabled:opacity-50 md:min-h-10"
                  onClick={(event) => {
                    const form = event.currentTarget.form;
                    if (!form) return;
                    const input = (name: string) =>
                      form.elements.namedItem(name) as HTMLInputElement;
                    for (const day of WEEKDAYS) input(day).checked = item.days.includes(day);
                    input('hours').value = String(item.hours);
                    input('timezone').value = item.timezone;
                    setRules(readRules(form));
                  }}
                >
                  {item.country}
                </button>
              ))}
              <span className="text-sm text-theme-text-muted">
                You can change any value before review.
              </span>
            </div>
            <label>
              Calendar code{' '}
              <input name="code" className={hrInputClass} defaultValue={editing?.code} required />
            </label>
            <label>
              Calendar effective from{' '}
              <input
                name="date"
                type="date"
                className={hrInputClass}
                defaultValue={editing?.effective_from ?? ''}
                required
              />
            </label>
            <label>
              Calendar effective through{' '}
              <input
                name="end_date"
                type="date"
                className={hrInputClass}
                defaultValue={editing?.effective_to ?? ''}
                required
              />
            </label>
            <label>
              IANA timezone{' '}
              <input
                name="timezone"
                className={hrInputClass}
                placeholder="Asia/Colombo"
                defaultValue={editing?.timezone ?? ''}
                required
              />
            </label>
            <label>
              Project ID (optional){' '}
              <input
                name="project_id"
                className={hrInputClass}
                defaultValue={editing?.project_id ?? ''}
              />
            </label>
            <label>
              <input name="default" type="checkbox" defaultChecked={editing?.is_default ?? false} />{' '}
              Company default
            </label>
            <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
              <label>
              <input
                name="rest_day_attendance"
                type="checkbox"
                defaultChecked={editing?.expect_attendance_on_rest_days ?? false}
              />{' '}
              Require attendance on rest days and holidays
            </label>
              <HelpTooltip topic={hrHelp.restDays} />
            </div>
            <fieldset className="flex flex-wrap gap-2">
              <legend>Workdays</legend>
              {WEEKDAYS.map((day) => (
                <label key={day}>
                  <input
                    name={day}
                    type="checkbox"
                    defaultChecked={editing?.work_days_json.includes(day)}
                  />{' '}
                  {day}
                </label>
              ))}
            </fieldset>
            <label>
              Scheduled daily hours{' '}
              <input
                name="hours"
                className={hrInputClass}
                type="number"
                min="0.01"
                max="24"
                step="0.01"
                defaultValue={editing?.daily_hours}
                required
              />
            </label>
            {(rules || editing) && (
              <div role="status" className="space-y-1 sm:col-span-2 lg:col-span-3">
                <CalendarWarnings rules={rules ?? savedRules(editing!)} />
              </div>
            )}
          </>
        ) : (
          <>
            <label>
              Calendar{' '}
              <select name="calendar" required defaultValue="" className={hrInputClass}>
                <option value="" disabled>
                  Select calendar
                </option>
                {schedule.data?.calendars
                  .filter((calendar) =>
                    formType === 'holiday'
                      ? calendar.status === 'draft'
                      : calendar.status === 'published'
                  )
                  .map((calendar) => (
                    <option key={calendar.id} value={calendar.id}>
                      {calendar.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              {formType === 'holiday' ? 'Holiday date' : 'Effective from'}{' '}
              <input name="date" className={hrInputClass} type="date" required />
            </label>
          </>
        )}
        {formType === 'holiday' && (
          <label>
            <input name="paid" type="checkbox" /> Paid holiday
          </label>
        )}
        {formType === 'shift' && (
          <>
            <HREmployeePicker
              key={`employee-${savedCount}`}
              className={hrInputClass}
              label="Employee"
              name="employee"
              required
            />
            <label>
              Effective to <input name="end_date" className={hrInputClass} type="date" />
            </label>
            <HRShiftProjectPicker
              key={`project-${savedCount}`}
              label="Site project"
              name="shift_project"
              emptyLabel="Use the calendar’s or worker’s primary project"
              hint="Choose the site where the worker’s attendance is marked."
            />
          </>
        )}
        {formType !== 'holiday' && (
          <>
            <label>
              Start time{' '}
              <input
                name="start_time"
                className={hrInputClass}
                type="time"
                defaultValue={editing?.standard_start_time}
                required
              />
            </label>
            <label>
              End time{' '}
              <input
                name="end_time"
                className={hrInputClass}
                type="time"
                defaultValue={editing?.standard_end_time}
                required
              />
            </label>
          </>
        )}
        <div>
          <button className={hrButtonClass} disabled={pending} type="submit">
            {editing ? 'Save draft changes' : 'Save schedule'}
          </button>
          {editing && (
            <button
              type="button"
              className={hrButtonClass}
              onClick={() => {
                setEditing(null);
                setRules(null);
              }}
            >
              Cancel edit
            </button>
          )}
        </div>
      </form>
      <ul className="space-y-1 text-sm">
        {schedule.data?.calendars.map((calendar) => (
          <li key={calendar.id} className="space-y-1 border-b border-theme-border py-2">
            <div>
              {calendar.name} · {calendar.work_days_json.join(', ')} · {calendar.daily_hours} h
            </div>
            <div>
              {calendar.status}
              {calendar.timezone &&
                ` · ${calendar.effective_from} through ${calendar.effective_to} · ${calendar.timezone}`}
            </div>
            <div>
              {calendar.expect_attendance_on_rest_days
                ? 'Attendance is required every day, including rest days and holidays'
                : 'Rest days and holidays do not count as missing attendance'}
            </div>
            {calendar.status !== 'published' && (
              <CalendarWarnings rules={savedRules(calendar)} />
            )}
            {calendar.status === 'draft' && (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => {
                    setFormType('calendar');
                    setRules(null);
                    setEditing(calendar);
                  }}
                >
                  Edit calendar
                </button>
                <button
                  type="button"
                  disabled={pending || !calendar.timezone}
                  onClick={() => void decide(calendar, 'submit')}
                >
                  Submit calendar
                </button>
              </div>
            )}
            {canReview &&
              calendar.status === 'submitted' &&
              calendar.created_by_id !== user?.id &&
              calendar.submitted_by_id !== user?.id && (
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => void decide(calendar, 'approve')}
                >
                  Approve calendar
                </button>
              )}
            {canReview && calendar.status === 'approved' && (
              <PublishCalendar
                current={replacedBy(calendar, schedule.data?.calendars ?? [])}
                start={calendar.effective_from}
                disabled={pending}
                onPublish={(replace) => void decide(calendar, 'publish', undefined, replace)}
              />
            )}
            {canReview && (calendar.status === 'submitted' || calendar.status === 'approved') && (
              <form
                className="flex flex-wrap items-center gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  const reason = String(new FormData(event.currentTarget).get('reason') ?? '');
                  void decide(calendar, 'return_to_draft', reason);
                }}
              >
                <input
                  name="reason"
                  aria-label="Return reason"
                  required
                  minLength={2}
                  maxLength={500}
                  className={hrInputClass}
                />
                <button type="submit" disabled={pending}>
                  Return to draft
                </button>
              </form>
            )}
          </li>
        ))}
        {schedule.data?.holidays.map((holiday) => (
          <li key={holiday.id}>
            {holiday.holiday_date} · {holiday.name}
          </li>
        ))}
      </ul>
      {schedule.data && (
        <HRShiftList shifts={schedule.data.shifts} canChange={canReview} onChanged={refresh} />
      )}
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          setLookup({ employeeId: String(data.get('employee')), date: String(data.get('date')) });
        }}
      >
        <HREmployeePicker
          className={hrInputClass}
          label="Schedule for employee"
          name="employee"
          required
        />
        <label>
          Work date <input name="date" required type="date" className={hrInputClass} />
        </label>
        <button type="submit" className={hrButtonClass}>
          Find work schedule
        </button>
      </form>
      {workday.isLoading && <p role="status">Looking up the work schedule…</p>}
      {workday.isError && (
        <p role="alert">{formatApiError(workday.error, 'Could not load the work schedule.')}</p>
      )}
      {workday.data && (
        <p role="status">
          {workday.data.calendar
            ? `${workday.data.work_date} · ${workday.data.calendar.name} · ${workday.data.calendar.timezone} · ${workday.data.holiday?.name ?? (workday.data.is_workday ? 'Workday' : 'Non-working day')}${workday.data.shift ? ` · ${workday.data.shift.shift_name}` : ''}`
            : `No published schedule covers ${workday.data.work_date}.`}
        </p>
      )}
    </details>
  );
}

function PublishCalendar({
  current,
  start,
  disabled,
  onPublish
}: {
  current?: WorkCalendarRecord;
  start: string | null;
  disabled: boolean;
  onPublish: (replace: boolean) => void;
}) {
  if (!current)
    return (
      <button type="button" disabled={disabled} onClick={() => onPublish(false)}>
        Publish calendar
      </button>
    );
  return (
    <div className="space-y-1">
      <p>
        {current.name} will end the day before {start}. Its later shifts move to this calendar.
        Earlier days, recorded attendance and approved leave stay as they are.
      </p>
      <button
        type="button"
        className={hrButtonClass}
        disabled={disabled}
        onClick={() => onPublish(true)}
      >
        Publish and replace {current.name}
      </button>
    </div>
  );
}
