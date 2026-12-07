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
  if (serverReport && baseServerRevision == null) return 'conflict';

  let submittedPayload;
  try {
    if (adapter.authorize && !(await adapter.authorize(draft))) return 'conflict';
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
    if (status === 404 || status === 409) return 'conflict';
    if (status === 422 && adapter.validationCode?.(error) === 'VALIDATION_ERROR') {
      try {
        await adapter.recordValidation?.(error, submittedPayload);
      } catch {
        // A failed local error receipt must still stop automatic retries of invalid input.
      }
      return 'blocked';
    }
    if (status !== undefined && status < 500 && status !== 408 && status !== 429) return 'blocked';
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
