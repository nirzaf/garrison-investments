// Shared by the foreground application and the module service worker.
export function reportPayload(payload) {
  return {
    ...payload,
    manpower_entries: (payload.manpower_entries ?? []).filter(
      (entry) => typeof entry?.trade === 'string' && entry.trade.trim()
    ),
    equipment_entries: (payload.equipment_entries ?? []).filter(
      (entry) => typeof entry?.equipment_name === 'string' && entry.equipment_name.trim()
    ),
    material_consumption: (payload.material_consumption ?? []).filter(
      (entry) => typeof entry?.material_name === 'string' && entry.material_name.trim()
    )
  };
}

export function reportDraftErrors(payload) {
  const errors = {};
  if (!payload.project_id) errors.project_id = 'Select a project.';
  if (!payload.report_date) errors.report_date = 'Select a date.';
  if (!payload.work_location.trim()) errors.work_location = 'Enter the work location.';
  if (!payload.work_completed.trim()) errors.work_completed = 'Enter work completed.';
  if (!payload.next_day_plan.trim()) errors.next_day_plan = 'Enter the next-day plan.';
  const required = {
    weather_condition: 'Select or enter the weather condition.',
    site_visitors: 'Enter site visitors or write none.',
    subcontractors: 'Enter subcontractors or write none.',
    wir_number: 'Enter the WIR number or write not required.'
  };
  for (const [field, message] of Object.entries(required)) {
    const value = payload.extra_fields?.[field];
    if (typeof value !== 'string' || !value.trim()) errors[field] = message;
  }
  const progress = Number(payload.progress_percentage);
  if (!Number.isFinite(progress) || progress < 0 || progress > 100) {
    errors.progress_percentage = 'Progress must be between 0 and 100.';
  }
  if ((payload.manpower_entries ?? []).some(
    (entry) => typeof entry?.trade !== 'string' || !entry.trade.trim()
  )) {
    errors.manpower_entries = 'Every manpower row needs a trade.';
  }
  (payload.material_consumption ?? []).forEach((entry, index) => {
    const name = typeof entry?.material_name === 'string' ? entry.material_name : '';
    const unit = typeof entry?.unit === 'string' ? entry.unit : '';
    if (name.trim() && !unit.trim()) {
      errors[`material_consumption.${index}.unit`] = 'Enter a unit for this material';
    }
  });
  return errors;
}

const safeErrorCode = /^[A-Z][A-Z0-9_]{0,79}$/;
const safeErrorPathPart = /^[A-Za-z_][A-Za-z0-9_-]{0,79}$/;
const safeRequestId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const reportFields = new Set([
  'project_id', 'report_date', 'work_location', 'work_completed', 'progress_percentage',
  'manpower_total', 'overtime_hours', 'safety_incidents', 'safety_notes', 'wir_status',
  'inspection_status', 'delay_notes', 'next_day_plan', 'supervisor_update_ids',
  'photo_refs', 'attachment_refs'
]);
const rowFields = {
  manpower_entries: new Set(['trade', 'count', 'overtime_hours']),
  equipment_entries: new Set(['equipment_name', 'quantity', 'hours_used', 'remarks']),
  material_consumption: new Set(['material_name', 'unit', 'quantity', 'remarks'])
};
const extraFields = new Set([
  'day_type', 'weather_condition', 'site_visitors', 'subcontractors', 'wir_number'
]);
const materialFailureCodes = new Set([
  'item_not_found',
  'item_ambiguous',
  'item_not_consumable',
  'unit_mismatch',
  'quantity_invalid',
  'project_stock_missing',
  'insufficient_project_stock'
]);

function safeIssue(entry, code) {
  if (!entry || typeof entry !== 'object') return undefined;
  if (Array.isArray(entry.loc) && entry.loc.length > 0 && entry.loc.length <= 17) {
    const loc = entry.loc.map((part) =>
      typeof part === 'number'
        ? Number.isSafeInteger(part) && part >= 0 && part <= 999999 ? String(part) : null
        : typeof part === 'string' && safeErrorPathPart.test(part) ? part : null
    );
    if (loc.some((part) => part === null)) return undefined;
    if (loc[0] === 'body' || loc[0] === 'query' || loc[0] === 'path' || loc[0] === 'header') loc.shift();
    const field = loc.join('.');
    if (!safeReportFieldPath(loc)) return undefined;
    const type = typeof entry.type === 'string' ? entry.type : '';
    const message = /^material_consumption\.\d+\.unit$/.test(field)
      ? 'Enter a unit for this material'
      : type === 'missing' ? 'This field is required.'
      : type === 'greater_than' || type === 'greater_than_equal' ? 'Enter a valid value.'
      : type === 'date_parsing' || type === 'date_from_datetime_parsing' ? 'Enter a valid date.'
      : type === 'uuid_parsing' ? 'Select a valid record.'
      : 'Check this value.';
    return { field, message };
  }
  if (code !== 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED' ||
      typeof entry.field !== 'string' || typeof entry.message !== 'string' ||
      !/^material_consumption\[\d{1,6}\]$/.test(entry.field) ||
      !materialFailureCodes.has(entry.message)) return undefined;
  const index = /^material_consumption\[(\d{1,6})\]$/.exec(entry.field);
  const message = entry.message === 'item_not_found'
    ? 'does not match an inventory catalogue item.'
    : entry.message === 'item_ambiguous'
      ? 'matches more than one inventory item.'
      : entry.message === 'item_not_consumable'
        ? 'is inactive or cannot be consumed.'
        : entry.message === 'unit_mismatch'
          ? 'uses a different unit than the inventory catalogue.'
          : entry.message === 'quantity_invalid'
            ? 'quantity must be greater than zero.'
            : entry.message === 'project_stock_missing'
              ? 'has no active stock recorded for this project.'
              : 'exceeds the available project stock.';
  return { field: index ? `material_consumption.${Number(index[1])}` : entry.field, message: index ? `Material line ${Number(index[1]) + 1}: ${message}` : message };
}

function safeReportFieldPath(parts) {
  if (!parts.length || parts.some((part) => part.length > 80)) return false;
  if (parts.length === 1) return reportFields.has(parts[0]);
  if (parts[0] === 'extra_fields') return parts.length === 2 && extraFields.has(parts[1]);
  const fields = rowFields[parts[0]];
  return Boolean(fields && parts.length === 3 && /^\d{1,6}$/.test(parts[1]) && fields.has(parts[2]));
}

/** Keep only safe, useful metadata from a failed background report request. */
export function sanitizeReportDraftFailure(status, body, requestId) {
  const safeStatus = Number.isInteger(status) && status >= 100 && status <= 599
    ? status
    : undefined;
  const source = body && typeof body === 'object' ? body : {};
  const rawCode = typeof source.error_code === 'string' ? source.error_code : '';
  const code = safeErrorCode.test(rawCode) ? rawCode : null;
  const rawErrors = Array.isArray(source.errors)
    ? source.errors
    : Array.isArray(source.detail)
      ? source.detail
      : [];
  const fieldIssues = rawErrors.slice(0, 50).flatMap((entry) => {
    const issue = safeIssue(entry, code);
    return issue ? [issue] : [];
  });
  const safeId = typeof requestId === 'string' && safeRequestId.test(requestId.trim())
    ? requestId.trim()
    : undefined;
  return {
    ...(safeStatus === undefined ? {} : { status: safeStatus }),
    code,
    fieldIssues,
    ...(safeId ? { requestId: safeId } : {})
  };
}

export async function persistOwnedDraft(draft, adapter) {
  const {
    localRevision,
    lastSyncedLocalRevision,
    baseServerRevision,
    serverReport,
    pendingCreate
  } = draft;
  if (lastSyncedLocalRevision >= localRevision && serverReport) return 'saved';
  if (!pendingCreate && Object.keys(reportDraftErrors(draft.payload)).length) return 'local';
  if (serverReport && baseServerRevision == null) return 'blocked';

  let submittedPayload;
  try {
    if (adapter.authorize && !(await adapter.authorize(draft))) return 'suspended';
    if (serverReport) {
      submittedPayload = reportPayload(draft.payload);
      const report = await adapter.update(
        serverReport.id,
        submittedPayload,
        baseServerRevision
      );
      if (report.revision !== baseServerRevision + 1 || report.status !== 'draft')
        return 'conflict';
      await adapter.acknowledge(localRevision, report);
    } else {
      // Retain the exact first attempted payload across retries and local edits.
      const attempt = pendingCreate ?? {
        revision: localRevision,
        payload: reportPayload(draft.payload)
      };
      submittedPayload = attempt.payload;
      if (!(await adapter.rememberCreate(attempt))) return 'suspended';
      const report = await adapter.create(attempt.payload, draft.localDraftId);
      if (report.revision !== 1 || report.status !== 'draft') return 'conflict';
      await adapter.acknowledge(attempt.revision, report);
    }
    return 'saved';
  } catch (error) {
    const status = adapter.status(error);
    if (status === 401 || status === 403 || adapter.cancelled(error)) return 'suspended';
    const code = adapter.validationCode?.(error);
    if (status === 409 && code === 'DAILY_REPORT_REVISION_CONFLICT') {
      try {
        await adapter.recordValidation?.(error, submittedPayload);
      } catch {
        // A failed local error receipt must still stop automatic retries of a conflict.
      }
      return 'conflict';
    }
    if (status === 404 || status === 409 || status === 422 ||
        (status !== undefined && status < 500 && status !== 408 && status !== 429)) {
      try {
        await adapter.recordValidation?.(error, submittedPayload);
      } catch {
        // Preserve the local draft and stop automatic retries even without an error receipt.
      }
      return 'blocked';
    }
    adapter.recordRetry?.(error);
    return 'retry';
  }
}

const recordId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

async function readEditableOwnedReport(id, adapter) {
  if (!recordId.test(id)) return undefined;
  const report = await adapter.getReport(id);
  if (report.id === id && report.engineer_id === adapter.ownerUserId &&
      (report.status === 'draft' || report.status === 'rejected')) return report;
}

export async function checkQueuedUploadAccess(intent, adapter) {
  const report = await readEditableOwnedReport(intent.reportId, adapter);
  if (!report) return false;
  // A reply may have been lost after the upload advanced the revision. The API
  // still checks the original key and revision before any new write.
  return report.revision === intent.expectedRevision || report.revision === intent.expectedRevision + 1;
}

export async function checkDraftAccess(draft, adapter) {
  const candidate = draft.pendingCreate?.payload ?? draft.payload;
  if (!recordId.test(candidate.project_id)) return false;
  await adapter.checkProject(candidate.project_id);
  if (!draft.serverReport) return true;
  const report = await readEditableOwnedReport(draft.serverReport.id, adapter);
  if (!report) return false;
  if (report.project_id !== candidate.project_id) {
    if (!recordId.test(report.project_id)) return false;
    await adapter.checkProject(report.project_id);
  }
  return true;
}
