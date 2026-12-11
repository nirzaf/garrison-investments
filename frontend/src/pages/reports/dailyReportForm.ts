import type { DailyReportPayload, DailyReportRecord } from '../../api/reports';
import type { ApiFieldIssue } from '../../api/errors';
import { businessDate } from '../../businessDate';

export const emptyPayload: DailyReportPayload = {
  project_id: '',
  report_date: '',
  work_location: '',
  manpower_total: 0,
  overtime_hours: '0',
  work_completed: '',
  progress_percentage: '0',
  safety_incidents: 0,
  safety_notes: '',
  wir_status: 'pending',
  inspection_status: 'pending',
  delay_notes: '',
  late_reason: '',
  next_day_plan: '',
  supervisor_update_ids: [],
  photo_refs: [],
  attachment_refs: [],
  manpower_entries: [{ trade: '', count: 0, overtime_hours: '0' }],
  equipment_entries: [],
  material_consumption: [],
  extra_fields: {
    day_type: 'weekday',
    weather_condition: '',
    site_visitors: '',
    subcontractors: '',
    wir_number: ''
  }
};

/** The server asks for at least this many characters when a report is dated before today. */
export const LATE_REASON_MIN = 10;

export function isLateReportDate(reportDate: string, today = businessDate()) {
  return Boolean(reportDate) && reportDate < today;
}

/** The message to show when a past-dated report has no usable reason, or null when it is fine. */
export function lateReasonError(form: Pick<DailyReportPayload, 'report_date' | 'late_reason'>, today = businessDate()) {
  if (!isLateReportDate(form.report_date, today)) return null;
  return (form.late_reason ?? '').trim().length >= LATE_REASON_MIN
    ? null
    : `Say why this report is late, in at least ${LATE_REASON_MIN} characters.`;
}

export function createEmptyPayload(): DailyReportPayload {
  return { ...emptyPayload, report_date: businessDate() };
}

export type ReportExtraField =
  'day_type' | 'weather_condition' | 'site_visitors' | 'subcontractors' | 'wir_number';

export type MappedReportValidation = {
  fieldErrors: Record<string, string>;
  unmappedCount: number;
};

const reportFields = new Set([
  'project_id', 'report_date', 'work_location', 'work_completed', 'progress_percentage',
  'safety_incidents', 'safety_notes', 'wir_status', 'inspection_status', 'delay_notes',
  'late_reason', 'next_day_plan'
]);
const extraFields = new Set<ReportExtraField>([
  'day_type', 'weather_condition', 'site_visitors', 'subcontractors', 'wir_number'
]);
type ValidationRow = Record<string, unknown>;
type RowValidationDefinition = {
  rows: (form: DailyReportPayload) => ValidationRow[];
  fields: Set<string>;
  identityFields: string[];
};

const rowFields: Record<string, RowValidationDefinition> = {
  manpower_entries: {
    rows: (form) => (form.manpower_entries ?? []) as ValidationRow[],
    fields: new Set(['trade', 'count', 'overtime_hours']),
    identityFields: ['trade', 'count', 'overtime_hours']
  },
  equipment_entries: {
    rows: (form) => (form.equipment_entries ?? []) as ValidationRow[],
    fields: new Set(['equipment_name', 'quantity', 'hours_used', 'remarks']),
    identityFields: ['equipment_name', 'quantity', 'hours_used', 'remarks']
  },
  material_consumption: {
    rows: (form) => (form.material_consumption ?? []) as ValidationRow[],
    fields: new Set(['material_name', 'unit', 'quantity', 'remarks']),
    identityFields: ['boq_item_id', 'material_name', 'unit', 'quantity', 'remarks']
  }
};

function sameRowExceptField(
  current: ValidationRow,
  submitted: ValidationRow,
  identityFields: string[],
  errorField: string
): boolean {
  return identityFields.every((field) =>
    field === errorField || Object.is(current[field] ?? null, submitted[field] ?? null)
  );
}

/** Map sanitized server paths only when the current row still matches the exact rejected body. */
export function mapReportValidationIssues(
  form: DailyReportPayload,
  issues: ApiFieldIssue[],
  submittedPayload?: DailyReportPayload
): MappedReportValidation {
  const fieldErrors: Record<string, string> = {};
  let unmappedCount = 0;
  for (const issue of issues) {
    const path = issue.field.replace(/^body\./, '');
    if (reportFields.has(path)) {
      const field = path as keyof DailyReportPayload;
      if (submittedPayload && !Object.is(form[field], submittedPayload[field])) {
        unmappedCount += 1;
        continue;
      }
      fieldErrors[path] = issue.message;
      continue;
    }
    const extraMatch = /^extra_fields\.([A-Za-z_][A-Za-z0-9_]*)$/.exec(path);
    if (extraMatch && extraFields.has(extraMatch[1] as ReportExtraField)) {
      const key = extraMatch[1] as ReportExtraField;
      if (submittedPayload && !Object.is(form.extra_fields?.[key], submittedPayload.extra_fields?.[key])) {
        unmappedCount += 1;
        continue;
      }
      fieldErrors[key] = issue.message;
      continue;
    }
    const rowMatch = /^(manpower_entries|equipment_entries|material_consumption)\.(\d+)\.([A-Za-z_][A-Za-z0-9_]*)$/.exec(path);
    if (rowMatch) {
      const [, collection, submittedIndexText, field] = rowMatch;
      const row = rowFields[collection];
      const submittedIndex = Number(submittedIndexText);
      const rejectedRows = submittedPayload ? row.rows(submittedPayload) : [];
      const rejectedRow = rejectedRows[submittedIndex];
      if (row.fields.has(field) && rejectedRow) {
        const matches = row.rows(form).flatMap((current, index) =>
          sameRowExceptField(current, rejectedRow, row.identityFields, field) &&
          Object.is(current[field] ?? null, rejectedRow[field] ?? null)
            ? [index]
            : []
        );
        if (matches.length !== 1) {
          unmappedCount += 1;
          continue;
        }
        const message = collection === 'material_consumption' && field === 'unit'
          ? 'Enter a unit for this material'
          : issue.message;
        fieldErrors[`${collection}.${matches[0]}.${field}`] = message;
        continue;
      }
    }
    unmappedCount += 1;
  }
  return { fieldErrors, unmappedCount };
}

export function extraValue(form: DailyReportPayload, key: ReportExtraField) {
  const value = form.extra_fields?.[key];
  return typeof value === 'string' ? value : '';
}

export function parseRefs(value: string, kind: string) {
  return value
    .split('\n')
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => ({ name, kind }));
}

function restoreRefs(refs: DailyReportRecord['photo_refs'], defaultKind: string) {
  return refs.flatMap(({ name, kind }) =>
    typeof name === 'string' ? [{ name, kind: typeof kind === 'string' ? kind : defaultKind }] : []
  );
}

export function reportForm(report: DailyReportRecord): DailyReportPayload {
  return {
    project_id: report.project_id,
    report_date: report.report_date,
    work_location: report.work_location,
    manpower_total: report.manpower_total,
    overtime_hours: report.overtime_hours,
    work_completed: report.work_completed,
    progress_percentage: report.progress_percentage,
    safety_incidents: report.safety_incidents,
    safety_notes: report.safety_notes,
    wir_status: report.wir_status,
    inspection_status: report.inspection_status,
    delay_notes: report.delay_notes,
    late_reason: report.late_reason ?? '',
    next_day_plan: report.next_day_plan,
    supervisor_update_ids: report.supervisor_update_ids,
    photo_refs: restoreRefs(report.photo_refs, 'photo'),
    attachment_refs: restoreRefs(report.attachment_refs, 'file'),
    manpower_entries: report.manpower_entries.map(({ trade, count, overtime_hours }) => ({
      trade,
      count,
      overtime_hours
    })),
    equipment_entries: report.equipment_entries.map(
      ({ equipment_name, quantity, hours_used, remarks }) => ({
        equipment_name,
        quantity,
        hours_used,
        remarks
      })
    ),
    material_consumption: report.material_consumption.map(
      ({ boq_item_id, material_name, quantity, unit, remarks }) => ({
        boq_item_id,
        material_name,
        quantity,
        unit,
        remarks
      })
    ),
    extra_fields: { ...emptyPayload.extra_fields, ...report.extra_fields }
  };
}

export function withManpowerTotals(form: DailyReportPayload): DailyReportPayload {
  const totals = form.manpower_entries.reduce(
    (total, entry) => ({
      count: total.count + Number(entry.count || 0),
      hours: total.hours + Number(entry.overtime_hours || 0)
    }),
    { count: 0, hours: 0 }
  );
  return { ...form, manpower_total: totals.count, overtime_hours: String(totals.hours) };
}

export function formHasDraftContent(payload: DailyReportPayload) {
  return Boolean(
    payload.project_id ||
    payload.work_location.trim() ||
    payload.work_completed.trim() ||
    payload.delay_notes?.trim() ||
    payload.next_day_plan.trim() ||
    payload.safety_notes?.trim() ||
    payload.report_date !== businessDate() ||
    payload.progress_percentage !== emptyPayload.progress_percentage ||
    payload.safety_incidents !== emptyPayload.safety_incidents ||
    payload.supervisor_update_ids.length > 0 ||
    payload.photo_refs.length > 0 ||
    payload.attachment_refs.length > 0 ||
    (payload.equipment_entries?.length ?? 0) > 0 ||
    (payload.material_consumption?.length ?? 0) > 0 ||
    (payload.manpower_entries ?? []).some(
      (entry) =>
        entry.trade.trim() || Number(entry.count || 0) > 0 || Number(entry.overtime_hours || 0) > 0
    ) ||
    Object.entries(payload.extra_fields ?? {}).some(([key, value]) => {
      if (key === 'day_type') return value !== emptyPayload.extra_fields?.day_type;
      return typeof value === 'string' ? value.trim() : Boolean(value);
    })
  );
}
