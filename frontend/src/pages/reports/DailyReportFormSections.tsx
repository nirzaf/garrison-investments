import { Plus, Trash2 } from 'lucide-react';
import { Children, cloneElement, isValidElement, memo, useId, type RefObject } from 'react';
import type { ProjectOption } from '../../api/projects';
import type { DailyReportPayload } from '../../api/reports';
import { extraValue, type ReportExtraField } from './dailyReportForm';

export function SectionHeader({ title }: { title: string }) {
  return <h3 className="mb-3 text-base font-semibold text-theme-text-primary">{title}</h3>;
}

export function Field({
  children,
  error,
  label
}: {
  children: React.ReactNode;
  error?: string;
  label: string;
}) {
  const id = useId();
  return (
    <div>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-theme-text-secondary">{label}</span>
        {Children.map(children, (child) => {
          if (
            !error ||
            !isValidElement<{ 'aria-describedby'?: string; 'aria-invalid'?: boolean }>(child) ||
            (child.type !== 'input' && child.type !== 'select' && child.type !== 'textarea')
          )
            return child;
          return cloneElement(child, {
            'aria-invalid': true,
            'aria-describedby': [child.props['aria-describedby'], id].filter(Boolean).join(' ')
          });
        })}
      </label>
      {error && (
        <span id={id} className="mt-1 block text-xs text-[var(--status-error-text)]">
          {error}
        </span>
      )}
    </div>
  );
}

export function DynamicRows<T>({
  addLabel,
  error,
  onAdd,
  render,
  rows,
  title
}: {
  addLabel: string;
  error?: string;
  onAdd: () => void;
  render: (row: T, index: number) => React.ReactNode;
  rows: T[];
  title: string;
}) {
  return (
    <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-base font-semibold text-theme-text-primary">{title}</h3>
        <button
          className="inline-flex items-center gap-2 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main"
          onClick={onAdd}
          type="button"
        >
          <Plus className="h-4 w-4" />
          {addLabel}
        </button>
      </div>
      {error ? <p className="mb-2 text-xs text-[var(--status-error-text)]">{error}</p> : null}
      <div className="space-y-3">{rows.map((row, index) => render(row, index))}</div>
    </section>
  );
}

export function RemoveButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      aria-label="Remove row"
      className="inline-flex min-h-10 items-center justify-center rounded-md border border-theme-border px-3 text-theme-text-secondary hover:bg-theme-main"
      onClick={onClick}
      type="button"
    >
      <Trash2 className="h-4 w-4" />
    </button>
  );
}

export const ReportMetadata = memo(function ReportMetadata({
  form,
  projects,
  projectInputRef,
  errors,
  onChange,
  onExtraChange
}: {
  form: DailyReportPayload;
  projects: ProjectOption[];
  projectInputRef?: RefObject<HTMLSelectElement | null>;
  errors: Record<string, string>;
  onChange: (
    field: 'project_id' | 'report_date' | 'work_location' | 'progress_percentage',
    value: string
  ) => void;
  onExtraChange: (field: ReportExtraField, value: string) => void;
}) {
  return (
    <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="Project" error={errors.project_id}>
          <select
            ref={projectInputRef}
            className="form-field"
            onChange={(event) => onChange('project_id', event.target.value)}
            value={form.project_id}
          >
            <option value="">Select project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.code} - {project.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Report date" error={errors.report_date}>
          <input
            className="form-field"
            onChange={(event) => onChange('report_date', event.target.value)}
            type="date"
            value={form.report_date}
          />
        </Field>
        <Field label="Work area / location" error={errors.work_location}>
          <input
            className="form-field"
            onChange={(event) => onChange('work_location', event.target.value)}
            value={form.work_location}
          />
        </Field>
        <Field label="Progress %" error={errors.progress_percentage}>
          <input
            className="form-field"
            max="100"
            min="0"
            onChange={(event) => onChange('progress_percentage', event.target.value)}
            type="number"
            value={form.progress_percentage}
          />
        </Field>
        <Field label="Day type">
          <select
            className="form-field"
            onChange={(event) => onExtraChange('day_type', event.target.value)}
            value={extraValue(form, 'day_type') || 'weekday'}
          >
            <option value="weekday">Weekday</option>
            <option value="friday">Friday</option>
            <option value="public_holiday">Public holiday</option>
          </select>
        </Field>
        <Field label="Weather" error={errors.weather_condition}>
          <input
            className="form-field"
            list="weather-options"
            onChange={(event) => onExtraChange('weather_condition', event.target.value)}
            placeholder="Sunny, cloudy, rainy, windy"
            value={extraValue(form, 'weather_condition')}
          />
          <datalist id="weather-options">
            <option value="Sunny" />
            <option value="Cloudy" />
            <option value="Rainy" />
            <option value="Windy" />
            <option value="Dusty" />
          </datalist>
        </Field>
      </div>
    </section>
  );
});
