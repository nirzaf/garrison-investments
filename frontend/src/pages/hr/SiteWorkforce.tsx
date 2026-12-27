import { useEffect, useState, type FormEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiClient, EXPORT_TIMEOUT_MS } from '../../api/client';
import { formatApiError } from '../../api/errors';
import type { HrSchemas as S } from '../../api/hr';
import { PageGuide } from '../../components/help/PageGuide';
import { workforceGuides } from '../../guidance/content/workforce';
import {
  Allocation,
  button,
  Field,
  grid,
  input,
  Pay,
  Project,
  Registration
} from './SiteWorkerForms';
import { fields, registration } from './siteWorkerFields';
import { WorkforceReport } from './WorkforceReport';

const root = '/hr/site-workers';
const panel = 'space-y-3 rounded-lg border border-theme-border p-4 min-w-0';
const template =
  'employee_code,full_name,category_code,passport_number,passport_country,base_salary,currency,pay_frequency,join_date,employment_category,employment_status,mobile,nationality,passport_expiry,remarks';

// Keep private responses in the mounted view only, outside query persistence.
function useResource<T>(path: string | null, revision: number) {
  const [state, setState] = useState<{
    path: string;
    revision: number;
    value?: T;
    error?: string;
  }>();
  // Forget sensitive results immediately when the operator leaves their view.
  if (state && (state.path !== path || state.revision !== revision)) setState(undefined);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    apiClient
      .get<T>(root + path, { signal: controller.signal })
      .then(({ data }) => {
        if (!controller.signal.aborted) setState({ path, revision, value: data });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setState({
            path,
            revision,
            error: formatApiError(error, 'Unable to load site workforce.')
          });
      });
    return () => controller.abort();
  }, [path, revision]);
  return path && state?.path === path && state.revision === revision ? state : undefined;
}
function Transfer({
  shift,
  options
}: {
  shift: S['ShiftAssignmentListItem'];
  options: S['AllocationOptions'];
}) {
  const [move, setMove] = useState(true);
  return (
    <>
      <label>
        Change shift
        <select
          className={input}
          name="action"
          onChange={(e) => setMove(e.target.value === 'reassign')}
        >
          <option value="reassign">Transfer to project</option>
          <option value="stop">Stop shift</option>
        </select>
      </label>
      {move && <Project options={options} />}
      <Field label="Apply from" type="date" name="apply_from" value={shift.effective_from} />
      <Field label="Reason" name="reason" />
      <input type="hidden" name="expected_updated_at" value={shift.updated_at} />
      <button className={button}>Save shift change</button>
    </>
  );
}

export default function SiteWorkforce({ permissions }: { permissions: string[] }) {
  const can = (suffix: string) => permissions.includes('hr:site_workers:' + suffix);
  const read = can('read'),
    manage = can('manage'),
    pay = can('compensation'),
    approve = can('compensation_approve');
  const tabs = [
    ...(read ? ['Worker register'] : []),
    ...(manage ? ['Register worker', 'Worker categories', 'Bulk registration'] : []),
    ...(pay ? ['Salary register'] : []),
    ...(approve ? ['Salary decisions'] : [])
  ];
  const [tab, setTab] = useState(tabs[0]);
  const [worker, setWorker] = useState('');
  const [reveal, setReveal] = useState(false);
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [revision, refresh] = useState(0);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState(false);
  const client = useQueryClient();
  const active = tab === 'Worker register';
  const salary = (pay && tab === 'Salary register') || (approve && tab === 'Salary decisions');
  const trades = useResource<S['Trade'][]>(
    read && (worker || tab === 'Worker categories' || tab === 'Register worker')
      ? '/categories'
      : null,
    revision
  );
  const roster = useResource<S['WorkerPage']>(
    active && !worker ? '?offset=' + offset + '&search=' + encodeURIComponent(search) : null,
    revision
  );
  const profile = useResource<S['WorkerProfile']>(worker ? '/' + worker : null, revision);
  const identity = useResource<S['SiteIdentity']>(
    worker && reveal && can('identity') ? '/' + worker + '/identity' : null,
    revision
  );
  const options = useResource<S['AllocationOptions']>(
    can('allocate') && (worker || tab === 'Register worker') ? '/options' : null,
    revision
  );
  const terms = useResource<S['SalaryPage']>(
    salary ? '/salaries?offset=' + offset : null,
    revision
  );
  const w = profile?.value;
  const total = roster?.value?.total ?? terms?.value?.total;
  const loadError = [trades, roster, profile, identity, options, terms].find(
    (x) => x?.error
  )?.error;
  function go(next: string, id = '') {
    setTab(next);
    setWorker(id);
    setReveal(false);
    setOffset(0);
    setPreview(false);
    setNotice('');
    setError('');
    setSearch('');
  }
  function submit(
    path: string,
    message: string,
    body: (form: HTMLFormElement) => unknown = fields,
    method = 'post'
  ) {
    return async (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      if (busy) return;
      const form = e.currentTarget;
      const data = body(form);
      setBusy(true);
      setError('');
      setNotice('');
      try {
        const res = await apiClient.request({
          url: root + path,
          method,
          data,
          ...(data instanceof FormData && {
            headers: { 'Content-Type': 'multipart/form-data' },
            timeout: EXPORT_TIMEOUT_MS
          })
        });
        if (data instanceof FormData && !res.data.applied) {
          setPreview(true);
          setNotice(
            res.data.count + ' valid rows. Review the selected file before registering everyone.'
          );
          return;
        }
        if (path === '') go('Worker register', res.data.id);
        if (data instanceof FormData) {
          setPreview(false);
          form.reset();
        }
        setNotice(data instanceof FormData ? res.data.count + ' workers registered.' : message);
        setReveal(false);
        refresh((r) => r + 1);
        void client.invalidateQueries({ queryKey: ['site-attendance-workers'] });
        void client.invalidateQueries({ queryKey: ['site-attendance-completeness'] });
        void client.invalidateQueries({ queryKey: ['hr'] });
      } catch (err) {
        setError(
          formatApiError(err, 'Unable to save. Refresh and check the record before retrying.')
        );
      } finally {
        setBusy(false);
      }
    };
  }
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold">{worker ? 'Worker profile' : tab}</h2>
        {approve ? (
          <PageGuide guide={workforceGuides.salaryReview} steps={['decide']} />
        ) : (
          <PageGuide
            guide={workforceGuides.workers}
            steps={[
              manage && 'create',
              manage && 'edit',
              can('allocate') && 'allocate',
              pay && 'pay',
              manage && 'categories'
            ]}
          />
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t}
            disabled={busy}
            type="button"
            aria-pressed={tab === t && !worker}
            className={
              tab === t && !worker ? button : 'min-h-11 rounded border border-theme-border px-3'
            }
            onClick={() => go(t)}
          >
            {t}
          </button>
        ))}
        <button
          className="min-h-11 underline"
          disabled={busy}
          onClick={() => {
            refresh((x) => x + 1);
            setPreview(false);
            setReveal(false);
            setError('');
            setNotice('');
          }}
        >
          Reload records
        </button>
      </div>
      {read && (
        <p className="text-sm text-theme-text-muted">
          No portal access. Registration creates an employee and a salary proposal for independent
          review. Attendance requires an allocation.
        </p>
      )}
      {(error || loadError) && (
        <p role="alert" className="alert-error">
          {error || loadError}
        </p>
      )}
      <p role="status">
        {busy
          ? 'Saving…'
          : notice ||
            (!loadError &&
            ((salary && !terms) ||
              (worker && !w) ||
              (active && !worker && !roster) ||
              (['Worker categories', 'Register worker'].includes(tab) && !trades))
              ? 'Loading records…'
              : '')}
      </p>
      <fieldset disabled={busy} className="min-w-0 space-y-3" key={tab + worker + revision}>
        {active && !worker && (
          <>
            <form
              className="flex flex-wrap items-end gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                setSearch(fields(e.currentTarget).search ?? '');
                setOffset(0);
              }}
            >
              <Field label="Name, worker ID or trade" name="search" optional value={search} />
              <button className={button}>Find workers</button>
            </form>
            {roster?.value?.items.map((r) => (
              <button
                key={r.id}
                className="flex min-h-11 w-full flex-wrap justify-between gap-2 border-b border-theme-border py-3 text-left"
                onClick={() => go(tab, r.id)}
              >
                <strong className="text-brand-600">
                  {r.employee_code} · {r.full_name}
                </strong>
                <span>
                  {r.category} · {r.employment_status.replace(/_/g, ' ')}
                </span>
              </button>
            ))}
            {total === 0 && <p>No matching site workers.</p>}
          </>
        )}
        {tab === 'Register worker' && trades?.value && manage && (
          <form
            autoComplete="off"
            className={grid}
            onSubmit={submit(
              '',
              'Worker registered. Salary awaiting director review.',
              registration
            )}
          >
            <Registration options={options?.value} trades={trades.value} />
            <div className="col-span-full flex gap-3">
              <button className={button}>Register site worker</button>
              <button type="button" onClick={() => go('Worker register')}>
                Cancel
              </button>
            </div>
          </form>
        )}
        {w && trades?.value && (
          <>
            <p>
              <strong>
                {w.employee_code} · {w.full_name}
              </strong>{' '}
              · {w.employment_category} · {w.employment_status} · Joined {w.join_date}
            </p>
            {can('identity') && (
              <button className={button} onClick={() => setReveal(!reveal)}>
                {reveal ? 'Hide identity' : 'Open private identity'}
              </button>
            )}
            {manage && (
              <form
                autoComplete="off"
                className={grid}
                onSubmit={submit(
                  '/' + worker,
                  'Worker updated.',
                  (f) => {
                    const { category_id, mobile, ...privateData } = fields(f);
                    return {
                      category_id,
                      mobile,
                      expected_revision: w.record_revision,
                      identity: identity?.value ? privateData : null
                    };
                  },
                  'patch'
                )}
              >
                <Registration trades={trades.value} worker={w} identity={identity?.value} />
                <button disabled={reveal && !identity?.value} className={button}>
                  Update worker
                </button>
              </form>
            )}
            <h3 className="font-semibold">Project allocations</h3>
            {!w.shifts.length && <p>No shift assigned.</p>}
            {w.shifts.map((s) => (
              <details className={panel} key={s.id}>
                <summary>
                  {s.project_name ?? 'No project'} · {s.shift_name} · {s.effective_from} –{' '}
                  {s.effective_to ?? 'Open'}
                </summary>
                {options?.value && (
                  <form
                    className={grid}
                    onSubmit={submit(
                      '/' + worker + '/allocations/' + s.id + '/change',
                      'Shift changed.'
                    )}
                  >
                    <Transfer shift={s} options={options.value} />
                  </form>
                )}
              </details>
            ))}
            {options?.value && (
              <details className={panel}>
                <summary>Assign a shift</summary>
                <form
                  className={grid}
                  onSubmit={submit('/' + worker + '/allocations', 'Shift allocated.')}
                >
                  <Allocation options={options.value} />
                  <button className={button}>Save allocation</button>
                </form>
              </details>
            )}
            {pay && (
              <details className={panel}>
                <summary>Propose salary change</summary>
                <form
                  className={grid}
                  autoComplete="off"
                  onSubmit={submit('/' + worker + '/salary', 'Proposal sent for review.')}
                >
                  <Pay />
                  <Field name="effective_from" label="Effective from" type="date" />
                  <button className={button}>Propose salary</button>
                </form>
              </details>
            )}
          </>
        )}
        {tab === 'Worker categories' && manage && (
          <>
            <form className={grid} onSubmit={submit('/categories', 'Category added.')}>
              <Field name="code" label="Category code" />
              <Field name="title" label="Trade name" />
              <Field name="headcount_limit" type="number" label="Headcount limit" />
              <button className={button}>Add category</button>
            </form>
            {trades?.value?.map((t) => (
              <details key={t.id} className={panel}>
                <summary>
                  {t.code} · {t.title} · Limit {t.headcount_limit}
                  {!t.is_active && ' · Inactive'}
                </summary>
                <form
                  className={grid}
                  onSubmit={submit(
                    '/categories/' + t.id,
                    'Category updated.',
                    (f) => ({
                      ...fields(f),
                      is_active: new FormData(f).has('is_active'),
                      expected_updated_at: t.updated_at
                    }),
                    'patch'
                  )}
                >
                  <Field name="title" label="Trade name" value={t.title} />
                  <Field
                    name="headcount_limit"
                    type="number"
                    label="Headcount limit"
                    value={String(t.headcount_limit)}
                  />
                  <label>
                    <input name="is_active" type="checkbox" defaultChecked={t.is_active} /> Active
                  </label>
                  <button className={button}>Update category</button>
                </form>
              </details>
            ))}
          </>
        )}
        {tab === 'Bulk registration' && manage && (
          <form
            className={panel}
            onSubmit={submit('/import?apply=' + preview, 'Registered.', (f) => new FormData(f))}
          >
            <a
              className="underline"
              download="site-workers.csv"
              href={'data:text/csv;charset=utf-8,' + encodeURIComponent(template + '\r\n')}
            >
              Download column template
            </a>
            <p>
              Use up to 100 rows in CSV or XLSX. Use YYYY-MM-DD dates, text for passport numbers and
              active category codes. Assign shifts after registration. Keep the file private.
            </p>
            <label>
              Worker file
              <input
                className={input}
                type="file"
                name="file"
                required
                accept=".xlsx,.csv"
                onChange={() => {
                  setPreview(false);
                  setNotice('');
                }}
              />
            </label>
            <button className={button}>
              {preview ? 'Register all workers' : 'Validate workbook'}
            </button>
          </form>
        )}
        {salary &&
          terms?.value?.items.map((t) => (
            <article key={t.id} className={panel}>
              <strong>
                {t.employee_code} · {t.full_name}
              </strong>
              <p>
                {t.currency} {t.base_salary} · {t.pay_frequency} from {t.effective_from} ·{' '}
                {t.approval_status}
              </p>
              {t.can_decide && approve && (
                <form
                  className={grid}
                  onSubmit={submit('/salaries/' + t.id + '/decision', 'Decision recorded.')}
                >
                  <label>
                    Decision
                    <select name="decision" required className={input}>
                      <option value="">Select decision</option>
                      <option value="approve">Approve</option>
                      <option value="reject">Reject</option>
                    </select>
                  </label>
                  <Field name="reason" label="Decision reason" />
                  <button className={button}>Record decision</button>
                </form>
              )}
            </article>
          ))}
        {salary && total === 0 && <p>No salary terms to display.</p>}
        {total !== undefined && (total > 30 || offset > 0) && (
          <div className="flex items-center gap-3">
            <button className={button} disabled={!offset} onClick={() => setOffset(offset - 30)}>
              Previous
            </button>
            {offset + 1}–{Math.min(offset + 30, total)} of {total}
            <button
              className={button}
              disabled={offset + 30 >= total}
              onClick={() => setOffset(offset + 30)}
            >
              Next
            </button>
          </div>
        )}
      </fieldset>
      {read && active && !worker && <WorkforceReport />}
    </section>
  );
}
