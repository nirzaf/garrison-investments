import { Plus, Trash2 } from 'lucide-react';
import {
  Children,
  cloneElement,
  isValidElement,
  memo,
  useId,
  useState,
  type ReactNode,
  type RefObject
} from 'react';
import type { ProjectOption } from '../../api/projects';
import type { DailyReportPayload } from '../../api/reports';
import { extraValue, type ReportExtraField } from './dailyReportForm';
import { visibleProjectOptions } from './projectOptionSearch';
import { MaterialNameInput } from './MaterialNameInput';

const noWarnings: Record<number, string> = {};

export function SectionHeader({ title }: { title: string }) {
  return <h3 className="mb-3 text-base font-semibold text-theme-text-primary">{title}</h3>;
}

export function Field({
  children,
  context,
  error,
  label
}: {
  children: React.ReactNode;
  context?: string;
  error?: string;
  label: string;
}) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-theme-text-secondary">
          {label}
          {context && <span className="sr-only"> for {context}</span>}
        </span>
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

function DynamicRows<T>({
  addLabel,
  error,
  gridClass,
  onAdd,
  onRemove,
  render,
  rowLabel,
  rows,
  title
}: {
  addLabel: string;
  error?: string;
  gridClass: string;
  onAdd: () => void;
  onRemove: (index: number) => void;
  render: (row: T, index: number, context: string) => React.ReactNode;
  rowLabel: string;
  rows: T[];
  title: string;
}) {
  const id = useId();
  const [identity, setIdentity] = useState(() => ({
    keys: rows.map((_, index) => index),
    nextKey: rows.length
  }));
  if (identity.keys.length !== rows.length) {
    const additional = Math.max(0, rows.length - identity.keys.length);
    setIdentity({
      keys: [
        ...identity.keys.slice(0, rows.length),
        ...Array.from({ length: additional }, (_, index) => identity.nextKey + index)
      ],
      nextKey: identity.nextKey + additional
    });
  }

  return (
    <section
      aria-labelledby={id}
      aria-describedby={error ? `${id}-error` : undefined}
      className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs"
    >
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 id={id} className="text-base font-semibold text-theme-text-primary">
          {title}
        </h3>
        <button id={`${id}-add`} className="button-secondary gap-2" onClick={onAdd} type="button">
          <Plus className="h-4 w-4" />
          {addLabel}
        </button>
      </div>
      {error && (
        <p id={`${id}-error`} className="mb-2 text-xs text-[var(--status-error-text)]">
          {error}
        </p>
      )}
      <div className="space-y-3">
        {rows.map((row, index) => {
          const label = `${rowLabel} row ${index + 1}`;
          return (
            <fieldset key={identity.keys[index]} className="min-w-0 space-y-2">
              <legend className="text-sm text-theme-text-secondary">{label}</legend>
              <div className={`grid items-end gap-3 ${gridClass}`}>
                {render(row, index, label)}
                <RemoveButton
                  label={label}
                  onClick={(event) => {
                    const group = event.currentTarget.closest('fieldset');
                    const neighbor = group?.nextElementSibling ?? group?.previousElementSibling;
                    (
                      neighbor?.querySelector('input') ?? document.getElementById(`${id}-add`)
                    )?.focus();
                    setIdentity((current) => ({
                      ...current,
                      keys: current.keys.filter((_, rowIndex) => rowIndex !== index)
                    }));
                    onRemove(index);
                  }}
                />
              </div>
            </fieldset>
          );
        })}
      </div>
    </section>
  );
}

function RemoveButton({
  label,
  onClick
}: {
  label: string;
  onClick: React.MouseEventHandler<HTMLButtonElement>;
}) {
  return (
    <button
      aria-label={`Remove ${label}`}
      className="button-secondary min-w-11 justify-self-start px-3 md:min-h-11"
      onClick={onClick}
      type="button"
    >
      <Trash2 className="h-4 w-4" />
    </button>
  );
}

type ResourceRows = Pick<
  DailyReportPayload,
  'manpower_entries' | 'equipment_entries' | 'material_consumption'
>;
export type OnResourceRowsChange = <K extends keyof ResourceRows>(
  key: K,
  value: ResourceRows[K]
) => void;

export const ReportResourceRows = memo(function ReportResourceRows({
  manpower,
  equipment,
  materials,
  manpowerError,
  fieldErrors = {},
  projectId = '',
  materialWarnings = noWarnings,
  onRowsChange
}: {
  manpower: ResourceRows['manpower_entries'];
  equipment: ResourceRows['equipment_entries'];
  materials: ResourceRows['material_consumption'];
  manpowerError?: string;
  fieldErrors?: Record<string, string>;
  /** Project whose stock the material picker suggests from. */
  projectId?: string;
  /** Advice per material row from the stock check; it never blocks saving. */
  materialWarnings?: Record<number, string>;
  onRowsChange: OnResourceRowsChange;
}) {
  const warningPrefix = useId();
  const rows = {
    manpower_entries: manpower,
    equipment_entries: equipment,
    material_consumption: materials
  };
  function updateRow<K extends keyof ResourceRows>(
    key: K,
    index: number,
    value: ResourceRows[K][number]
  ) {
    const updated = rows[key].map((row, rowIndex) => (rowIndex === index ? value : row));
    onRowsChange(key, updated as ResourceRows[K]);
  }

  function removeRow<K extends keyof ResourceRows>(key: K, index: number) {
    onRowsChange(key, rows[key].filter((_, rowIndex) => rowIndex !== index) as ResourceRows[K]);
  }

  return (
    <>
      <DynamicRows
        addLabel="Add manpower"
        error={manpowerError}
        rowLabel="Manpower"
        gridClass="md:grid-cols-[1fr_120px_140px_auto]"
        onRemove={(index) => removeRow('manpower_entries', index)}
        render={(entry, index, context) => (
          <>
            <Field
              label="Trade"
              context={context}
              error={fieldErrors[`manpower_entries.${index}.trade`] ??
                (!entry.trade.trim() ? manpowerError : undefined)}
            >
              <input
                className="form-field"
                onChange={(event) =>
                  updateRow('manpower_entries', index, { ...entry, trade: event.target.value })
                }
                value={entry.trade}
              />
            </Field>
            <Field label="Count" context={context} error={fieldErrors[`manpower_entries.${index}.count`]}>
              <input
                className="form-field"
                min="0"
                onChange={(event) =>
                  updateRow('manpower_entries', index, {
                    ...entry,
                    count: Number(event.target.value)
                  })
                }
                type="number"
                value={entry.count}
              />
            </Field>
            <Field label="Overtime hours" context={context}
              error={fieldErrors[`manpower_entries.${index}.overtime_hours`]}>
              <input
                className="form-field"
                min="0"
                onChange={(event) =>
                  updateRow('manpower_entries', index, {
                    ...entry,
                    overtime_hours: event.target.value
                  })
                }
                type="number"
                value={entry.overtime_hours}
              />
            </Field>
          </>
        )}
        rows={rows.manpower_entries}
        title="Manpower"
        onAdd={() =>
          onRowsChange('manpower_entries', [
            ...rows.manpower_entries,
            { trade: '', count: 0, overtime_hours: '0' }
          ])
        }
      />

      <DynamicRows
        addLabel="Add equipment"
        rowLabel="Equipment"
        gridClass="md:grid-cols-[1fr_100px_120px_1fr_auto]"
        onRemove={(index) => removeRow('equipment_entries', index)}
        render={(entry, index, context) => (
          <>
            <Field label="Equipment" context={context}
              error={fieldErrors[`equipment_entries.${index}.equipment_name`]}>
              <input
                className="form-field"
                onChange={(event) =>
                  updateRow('equipment_entries', index, {
                    ...entry,
                    equipment_name: event.target.value
                  })
                }
                value={entry.equipment_name}
              />
            </Field>
            <Field label="Quantity" context={context}
              error={fieldErrors[`equipment_entries.${index}.quantity`]}>
              <input
                className="form-field"
                min="0"
                onChange={(event) =>
                  updateRow('equipment_entries', index, {
                    ...entry,
                    quantity: Number(event.target.value)
                  })
                }
                type="number"
                value={entry.quantity}
              />
            </Field>
            <Field label="Hours used" context={context}
              error={fieldErrors[`equipment_entries.${index}.hours_used`]}>
              <input
                className="form-field"
                min="0"
                onChange={(event) =>
                  updateRow('equipment_entries', index, {
                    ...entry,
                    hours_used: event.target.value
                  })
                }
                type="number"
                value={entry.hours_used}
              />
            </Field>
            <Field label="Remarks" context={context}
              error={fieldErrors[`equipment_entries.${index}.remarks`]}>
              <input
                className="form-field"
                onChange={(event) =>
                  updateRow('equipment_entries', index, {
                    ...entry,
                    remarks: event.target.value
                  })
                }
                value={entry.remarks ?? ''}
              />
            </Field>
          </>
        )}
        rows={rows.equipment_entries}
        title="Equipment"
        onAdd={() =>
          onRowsChange('equipment_entries', [
            ...rows.equipment_entries,
            { equipment_name: '', quantity: 0, hours_used: '0', remarks: '' }
          ])
        }
      />

      <DynamicRows
        addLabel="Add material"
        rowLabel="Material"
        gridClass="md:grid-cols-[1fr_90px_120px_1fr_auto]"
        onRemove={(index) => removeRow('material_consumption', index)}
        render={(entry, index, context) => (
          <>
            <Field label="Material" context={context}
              error={fieldErrors[`material_consumption.${index}.material_name`]}>
              <MaterialNameInput
                projectId={projectId}
                value={entry.material_name}
                warningId={materialWarnings[index] ? `${warningPrefix}-${index}` : undefined}
                onType={(value) =>
                  updateRow('material_consumption', index, { ...entry, material_name: value })
                }
                onPick={(option) =>
                  updateRow('material_consumption', index, {
                    ...entry,
                    material_name: option.item_code ?? option.name,
                    unit: option.unit
                  })
                }
              />
              {materialWarnings[index] && (
                <span id={`${warningPrefix}-${index}`}
                  className="mt-1 block text-sm text-theme-status-warning-text">
                  {materialWarnings[index]}
                </span>
              )}
            </Field>
            <Field label="Unit" context={context}
              error={fieldErrors[`material_consumption.${index}.unit`]}>
              <input
                className="form-field"
                onChange={(event) =>
                  updateRow('material_consumption', index, {
                    ...entry,
                    unit: event.target.value
                  })
                }
                value={entry.unit}
              />
            </Field>
            <Field label="Quantity" context={context}
              error={fieldErrors[`material_consumption.${index}.quantity`]}>
              <input
                className="form-field"
                min="0"
                onChange={(event) =>
                  updateRow('material_consumption', index, {
                    ...entry,
                    quantity: event.target.value
                  })
                }
                type="number"
                value={entry.quantity}
              />
            </Field>
            <Field label="Remarks" context={context}
              error={fieldErrors[`material_consumption.${index}.remarks`]}>
              <input
                className="form-field"
                onChange={(event) =>
                  updateRow('material_consumption', index, {
                    ...entry,
                    remarks: event.target.value
                  })
                }
                value={entry.remarks ?? ''}
              />
            </Field>
          </>
        )}
        rows={rows.material_consumption}
        title="Material Consumption"
        onAdd={() =>
          onRowsChange('material_consumption', [
            ...rows.material_consumption,
            { material_name: '', unit: '', quantity: '0', remarks: '' }
          ])
        }
      />
    </>
  );
});

export const ReportMetadata = memo(function ReportMetadata({
  form,
  projects,
  projectSearch,
  projectSearchTerm = '',
  minReportDate,
  late = false,
  projectInputRef,
  errors,
  onChange,
  onExtraChange
}: {
  form: DailyReportPayload;
  projects: ProjectOption[];
  /** Search above the project list; shown when the page passes one. */
  projectSearch?: ReactNode;
  projectSearchTerm?: string;
  /** Earliest date the picker offers. */
  minReportDate?: string;
  /** True when the report date is before today, so the late reason field shows. */
  late?: boolean;
  projectInputRef?: RefObject<HTMLSelectElement | null>;
  errors: Record<string, string>;
  onChange: (
    field: 'project_id' | 'report_date' | 'work_location' | 'progress_percentage' | 'late_reason',
    value: string
  ) => void;
  onExtraChange: (field: ReportExtraField, value: string) => void;
}) {
  return (
    <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
      <div className="grid gap-4 md:grid-cols-2">
        {projectSearch}
        <Field label="Project" error={errors.project_id}>
          <select
            ref={projectInputRef}
            className="form-field"
            onChange={(event) => onChange('project_id', event.target.value)}
            value={form.project_id}
          >
            <option value="">Select project</option>
            {visibleProjectOptions(projects, projectSearchTerm, form.project_id).map((project) => (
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
            min={minReportDate}
            value={form.report_date}
          />
        </Field>
        {late && (
          <div className="md:col-span-2">
            <Field label="Why is this report late?" error={errors.late_reason}>
              <textarea
                className="form-field min-h-20"
                aria-describedby="late-reason-hint"
                maxLength={1000}
                onChange={(event) => onChange('late_reason', event.target.value)}
                value={form.late_reason ?? ''}
              />
            </Field>
            <p id="late-reason-hint" className="mt-1 text-sm text-theme-text-secondary">
              This date is before today. Approvers will see the report marked as late, with your reason.
            </p>
          </div>
        )}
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
        <Field label="Day type" error={errors.day_type}>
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
