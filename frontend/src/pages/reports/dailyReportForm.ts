import type { DailyReportPayload, DailyReportRecord } from '../../api/reports';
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

export function createEmptyPayload(): DailyReportPayload {
  return { ...emptyPayload, report_date: businessDate() };
}

export type ReportExtraField =
  'day_type' | 'weather_condition' | 'site_visitors' | 'subcontractors' | 'wir_number';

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
    payload.equipment_entries.length > 0 ||
    payload.material_consumption.length > 0 ||
    payload.manpower_entries.some(
      (entry) =>
        entry.trade.trim() || Number(entry.count || 0) > 0 || Number(entry.overtime_hours || 0) > 0
    ) ||
    Object.entries(payload.extra_fields ?? {}).some(([key, value]) => {
      if (key === 'day_type') return value !== emptyPayload.extra_fields?.day_type;
      return typeof value === 'string' ? value.trim() : Boolean(value);
    })
  );
}
