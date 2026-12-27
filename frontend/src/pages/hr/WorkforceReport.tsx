import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { apiClient, EXPORT_TIMEOUT_MS } from '../../api/client';
import { formatApiError } from '../../api/errors';
import type { HrSchemas as S } from '../../api/hr';
import { businessDate } from '../../businessDate';
import { PageGuide } from '../../components/help/PageGuide';
import { workforceGuides } from '../../guidance/content/workforce';
import { fields } from './siteWorkerFields';
import { button, Field, grid, input } from './SiteWorkerForms';

type Day = S['WorkforceDay'];
type Params = Record<string, string | null>;
type Dimension = 'project' | 'category' | 'day' | 'employee_code' | 'stage';
const dimensions = {
  project: 'Project',
  category: 'Trade',
  day: 'Daily trend',
  employee_code: 'Individual',
  stage: 'Review stage'
};
function Results({ data, open }: { data: S['WorkforceSummary']; open: boolean }) {
  const [dimension, groupBy] = useState<Dimension>('project');
  const [group, select] = useState('');
  const [page, move] = useState(0);
  const buckets = new Map<string, Day[]>();
  for (const item of data.items) {
    const key = item[dimension];
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key)!.push(item);
  }
  const rows = group ? (buckets.get(group) ?? []) : data.items;
  return (
    <>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-5">
        {Object.entries({
          'Expected worker-days': data.expected,
          Present: data.present,
          Absent: data.absent,
          Unmarked: data.missing,
          Leave: data.leave,
          'Off day': data.off_day,
          Submitted: data.submitted,
          Confirmed: data.confirmed,
          'Recorded hours': data.hours,
          Coverage: data.expected
            ? Math.round((data.submitted * 1000) / data.expected) / 10 + '%'
            : '—'
        }).map(([title, n]) => (
          <div key={title} className="rounded border border-theme-border p-3">
            <dt className="text-sm">{title}</dt>
            <dd className="text-xl font-semibold tabular-nums">{n}</dd>
          </div>
        ))}
      </dl>
      {!data.expected ? (
        <p>No matching worker-days in your project scope.</p>
      ) : (
        <>
          <label>
            Breakdown
            <select
              className={input}
              value={dimension}
              onChange={(e) => {
                groupBy(e.target.value as Dimension);
                select('');
                move(0);
              }}
            >
              {Object.entries(dimensions).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm tabular-nums">
              <thead>
                <tr>
                  {[
                    dimensions[dimension],
                    'Expected',
                    'Present',
                    'Absent',
                    'Leave',
                    'Unmarked',
                    'Confirmed',
                    'Hours'
                  ].map((x) => (
                    <th className="px-2" key={x}>
                      {x}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Array.from(buckets, ([key, items]) => (
                  <tr key={key} className="border-b border-theme-border">
                    <th className="px-2">
                      <button
                        className="min-h-11 text-left underline"
                        aria-pressed={key === group}
                        onClick={() => {
                          select(group === key ? '' : key);
                          move(0);
                        }}
                      >
                        {key.replace(/_/g, ' ')}
                        {dimension === 'employee_code' && ' · ' + items[0].name}
                      </button>
                    </th>
                    <td className="px-2">{items.length}</td>
                    {['present', 'absent', 'on_leave', 'unmarked'].map((status) => (
                      <td className="px-2" key={status}>
                        {items.filter((x) => x.attendance_status === status).length}
                      </td>
                    ))}
                    <td className="px-2">{items.filter((x) => x.stage === 'confirmed').length}</td>
                    <td className="px-2">
                      {(
                        items.reduce((sum, x) => sum + Math.round(Number(x.hours) * 100), 0) / 100
                      ).toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3 className="font-semibold">
            {group || 'All records'} · {rows.length} worker-days
          </h3>
          {group && (
            <button
              className={button}
              onClick={() => {
                select('');
                move(0);
              }}
            >
              Clear group
            </button>
          )}
          {rows.slice(page, page + 30).map((r) => (
            <div
              key={r.employee_code + r.day + r.project_id}
              className="grid gap-1 border-b border-theme-border py-2 sm:grid-cols-3"
            >
              <span>
                {r.day} · {r.project}
                {r.moved && ' · Changed site'}
              </span>
              <span>
                {r.employee_code} · {r.name} · {r.category}
              </span>
              <span>
                {r.attendance_status.replace(/_/g, ' ')} · {r.hours} h ·{' '}
                {r.stage.replace(/_/g, ' ')} {r.supervisor && ' · ' + r.supervisor}{' '}
                {open && r.entry_id && (
                  <Link className="underline" to={'/hr/site-attendance?attendanceId=' + r.entry_id}>
                    Open record
                  </Link>
                )}
              </span>
            </div>
          ))}
          {rows.length > 30 && (
            <div className="flex gap-2">
              <button className={button} disabled={!page} onClick={() => move(page - 30)}>
                Previous records
              </button>
              <button
                className={button}
                disabled={page + 30 >= rows.length}
                onClick={() => move(page + 30)}
              >
                Next records
              </button>
            </div>
          )}
        </>
      )}
    </>
  );
}
export function WorkforceReport({ canOpenEntries = false }: { canOpenEntries?: boolean }) {
  const [result, setResult] = useState<{ data: S['WorkforceSummary']; params: Params }>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [dates, setDates] = useState({ start: businessDate(), end: businessDate() });
  async function run(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const params = fields(e.currentTarget);
    setBusy(true);
    setError('');
    setResult(undefined);
    try {
      const { data } = await apiClient.get<S['WorkforceSummary']>('/hr/site-attendance/summary', {
        params
      });
      setResult({ data, params });
    } catch (err) {
      setError(formatApiError(err, 'Unable to load attendance.'));
    } finally {
      setBusy(false);
    }
  }
  async function download(ext: 'pdf' | 'xlsx', print = false) {
    if (!result) return;
    setBusy(true);
    setError('');
    const view = print ? window.open('about:blank', '_blank') : null;
    try {
      const response = await apiClient.get<Blob>('/hr/site-attendance/export.' + ext, {
        params: result.params,
        responseType: 'blob',
        timeout: EXPORT_TIMEOUT_MS
      });
      const url = URL.createObjectURL(response.data);
      if (view) {
        view.opener = null;
        view.location.replace(url);
      } else {
        const link = document.createElement('a');
        link.href = url;
        link.download = 'workforce.' + ext;
        link.click();
      }
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch {
      view?.close();
      setError(
        'Could not export. Check your access and narrow the report. PDF accepts up to 1,000 worker-days.'
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="space-y-3 rounded-lg border border-theme-border p-3">
      <summary className="cursor-pointer font-semibold">Workforce attendance dashboard</summary>
      <PageGuide
        guide={workforceGuides.workforceReport}
        steps={['filter', result && 'group', result && 'export']}
      />
      <form onSubmit={run} onChange={() => setResult(undefined)}>
        <fieldset className={grid} disabled={busy}>
          <label>
            Full month
            <input
              className={input}
              type="month"
              onChange={(e) => {
                const m = e.target.value;
                if (m) {
                  const [y, n] = m.split('-').map(Number);
                  setDates({
                    start: m + '-01',
                    end: new Date(Date.UTC(y, n, 0)).toISOString().slice(0, 10)
                  });
                }
              }}
            />
          </label>
          {(['start', 'end'] as const).map((k) => (
            <label key={k}>
              {k === 'start' ? 'From date' : 'Through date'}
              <input
                className={input}
                name={k}
                type="date"
                required
                value={dates[k]}
                onChange={(e) => setDates({ ...dates, [k]: e.target.value })}
              />
            </label>
          ))}
          <Field label="Project code or name" name="project" optional />
          <Field label="Trade name" name="category" optional />
          <Field label="Worker name or ID" name="worker" optional />
          <Field label="Supervisor name" name="supervisor" optional />
          {Object.entries({
            employment_status: [
              'active',
              'on_probation',
              'on_leave',
              'notice_period',
              'suspended',
              'resigned',
              'terminated',
              'archived'
            ],
            attendance_status: ['unmarked', 'present', 'absent', 'off_day', 'on_leave'],
            review_status: [
              'pending_engineer',
              'pending_hr',
              'confirmed',
              'returned',
              'rejected',
              'unverified',
              'unmarked'
            ]
          }).map(([key, values]) => (
            <label key={key}>
              Filter {key.replace(/_/g, ' ')}
              <select name={key} className={input}>
                <option value="">All</option>
                {values.map((v) => (
                  <option key={v} value={v}>
                    {v.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <button className={button}>Run report</button>
        </fieldset>
      </form>
      {busy && <p role="status">Preparing report…</p>}
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <strong>
              {dates.start} – {dates.end}
            </strong>
            <button className={button} disabled={busy} onClick={() => download('xlsx')}>
              Full Excel
            </button>
            <button className={button} disabled={busy} onClick={() => download('pdf')}>
              Full PDF
            </button>
            <button className={button} disabled={busy} onClick={() => download('pdf', true)}>
              Open PDF for printing
            </button>
          </div>
          <Results data={result.data} open={canOpenEntries} />
        </>
      )}
    </details>
  );
}
