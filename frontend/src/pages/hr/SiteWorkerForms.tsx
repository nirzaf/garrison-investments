import { useState } from 'react';
import type { HrSchemas as S } from '../../api/hr';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { workforceHelp } from '../../guidance/content/workforce';

export const grid = 'grid gap-3 sm:grid-cols-2 lg:grid-cols-3 items-end';
export const input = 'form-field w-full min-h-11 min-w-0';
export const button = 'form-button min-h-11';
export function Field({
  label,
  name,
  value,
  type = 'text',
  optional = false,
  pattern,
  maxLength
}: {
  label: string;
  name: string;
  value?: string | null;
  type?: string;
  optional?: boolean;
  pattern?: string;
  maxLength?: number;
}) {
  return (
    <label className="min-w-0">
      {label}
      <input
        name={name}
        className={input}
        type={type}
        defaultValue={value ?? ''}
        required={!optional}
        pattern={pattern}
        maxLength={maxLength}
      />
    </label>
  );
}
export function Choices({
  label,
  name,
  items,
  value
}: {
  label: string;
  name: string;
  items: string[];
  value?: string;
}) {
  return (
    <label>
      {label}
      <select className={input} name={name} required defaultValue={value}>
        {items.map((x) => (
          <option key={x} value={x}>
            {x.replace(/_/g, ' ')}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Identity({ data }: { data?: S['SiteIdentity'] }) {
  return (
    <>
      <Field
        label="Passport number"
        name="passport_number"
        value={data?.passport_number}
        maxLength={64}
      />
      <div className="flex items-end gap-1">
        <Field
          label="Issuing country (e.g. LK)"
          name="passport_country"
          pattern="[A-Z]{2}"
          value={data?.passport_country}
        />
        <HelpTooltip topic={workforceHelp.identityCountry} />
      </div>
      <Field
        label="Passport expiry (optional)"
        type="date"
        name="passport_expiry"
        optional
        value={data?.passport_expiry}
      />
      <Field label="Nationality (optional)" name="nationality" optional value={data?.nationality} />
      <Field
        label="Private remarks (optional)"
        name="remarks"
        optional
        maxLength={1000}
        value={data?.remarks}
      />
    </>
  );
}
export function Pay() {
  return (
    <>
      <Field label="Basic salary" name="base_salary" pattern="[0-9]{1,16}([.][0-9]{1,2})?" />
      <Field label="Currency (e.g. LKR)" name="currency" pattern="[A-Z]{3}" />
      <Choices
        label="Salary frequency"
        name="pay_frequency"
        items={['monthly', 'biweekly', 'weekly', 'daily']}
      />
    </>
  );
}
export function Project({
  options,
  change
}: {
  options: S['AllocationOptions'];
  change?: (id: string) => void;
}) {
  return (
    <label>
      Site project
      <select
        className={input}
        name="project_id"
        required
        onChange={(e) => change?.(e.target.value)}
      >
        <option value="">Choose project</option>
        {options.projects.map((p) => (
          <option key={p.id} value={p.id}>
            {p.code} · {p.name}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Allocation({ options }: { options: S['AllocationOptions'] }) {
  const [project, setProject] = useState('');
  return (
    <>
      <Project options={options} change={setProject} />
      <label>
        Published work calendar
        <select key={project} className={input} name="calendar_id" required>
          <option value="">Choose calendar</option>
          {options.calendars
            .filter((c) => !c.project_id || c.project_id === project)
            .map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} · {c.daily_hours} h · {c.effective_from} – {c.effective_to}
              </option>
            ))}
        </select>
      </label>
      <Field label="Shift name" name="shift_name" value="Day shift" />
      <Field label="First day" name="effective_from" type="date" />
      <div className="flex items-end gap-1">
        <Field label="Last day (optional)" name="effective_to" type="date" optional />
        <HelpTooltip topic={workforceHelp.shiftWindow} />
      </div>
    </>
  );
}
export function Registration({
  options,
  trades,
  worker,
  identity
}: {
  options?: S['AllocationOptions'];
  trades: S['Trade'][];
  worker?: S['WorkerProfile'];
  identity?: S['SiteIdentity'];
}) {
  const [deploy, setDeploy] = useState(false);
  return (
    <>
      {!worker && (
        <>
          <Field label="Employee ID (auto if blank)" name="employee_code" optional />
          <Field label="Full name" name="full_name" maxLength={120} />
          <Field label="Joining date" name="join_date" type="date" />
          <Choices
            label="Employment type"
            name="employment_category"
            items={['permanent', 'contract', 'daily_wage', 'probation', 'intern', 'consultant']}
          />
          <Choices
            label="Employment status"
            name="employment_status"
            items={['active', 'on_probation']}
          />
        </>
      )}
      <label>
        Worker category
        <select
          className={input}
          name="category_id"
          defaultValue={worker?.category_id ?? ''}
          required
        >
          <option value="">Choose trade</option>
          {trades
            .filter((t) => t.is_active || t.id === worker?.category_id)
            .map((t) => (
              <option key={t.id} value={t.id}>
                {t.code} · {t.title}
              </option>
            ))}
        </select>
      </label>
      <Field label="Mobile (optional)" name="mobile" type="tel" optional value={worker?.mobile} />
      {(!worker || identity) && <Identity data={identity} />}
      {!worker && (
        <>
          <Pay />
          {options && (
            <label className="col-span-full">
              <input
                type="checkbox"
                checked={deploy}
                onChange={(e) => setDeploy(e.target.checked)}
              />{' '}
              Allocate to a project now
            </label>
          )}
          {deploy && options && <Allocation options={options} />}
        </>
      )}
    </>
  );
}
