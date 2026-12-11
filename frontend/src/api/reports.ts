import { apiClient, EXPORT_TIMEOUT_MS, sessionRequestConfig } from './client';
import type { OfflineScope } from './offlineDb';
import type { components } from './schema';

export type ReportFileRef = components['schemas']['ReportFileRef'];

export type ReportManpower = components['schemas']['ReportManpowerInput'];

export type ReportEquipment = components['schemas']['ReportEquipmentInput'];

export type ReportMaterialConsumption = components['schemas']['ReportMaterialConsumptionInput'];

type DailyReportCreateSchema = components['schemas']['DailyReportCreateRequest'];

export type DailyReportPayload = DailyReportCreateSchema & {
  supervisor_update_ids: string[];
  photo_refs: ReportFileRef[];
  attachment_refs: ReportFileRef[];
  manpower_entries: ReportManpower[];
  equipment_entries: ReportEquipment[];
  material_consumption: ReportMaterialConsumption[];
  extra_fields: Record<string, unknown>;
};

export type DailyReportRecord = components['schemas']['DailyReportResponse'];

export type DailyReportListResponse = components['schemas']['DailyReportListResponse'];

export async function listDailyReports(params: {
  project_id?: string;
  status?: string;
  limit?: number;
  offset?: number;
}, signal?: AbortSignal): Promise<DailyReportListResponse> {
  const response = await apiClient.get<DailyReportListResponse>('/reports', { params, signal });
  return response.data;
}

export async function createDailyReport(
  payload: DailyReportPayload,
  idempotencyKey?: string,
  scope?: OfflineScope
): Promise<DailyReportRecord> {
  const response = await apiClient.post<DailyReportRecord>('/reports', payload, {
    ...sessionRequestConfig(scope),
    headers: {
      ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
      ...(scope ? { 'X-Offline-Owner': scope.ownerUserId } : {})
    }
  });
  return response.data;
}

export async function getDailyReport(
  reportId: string,
  scope?: OfflineScope,
  signal?: AbortSignal
): Promise<DailyReportRecord> {
  const response = await apiClient.get<DailyReportRecord>(
    `/reports/${reportId}`,
    { ...sessionRequestConfig(scope), signal }
  );
  return response.data;
}

export async function checkDailyReportProject(
  projectId: string, scope: OfflineScope, signal?: AbortSignal
): Promise<void> {
  await apiClient.get(`/reports/project-options/${projectId}`, {
    ...sessionRequestConfig(scope), signal
  });
}

export async function updateDailyReport(
  reportId: string,
  payload: DailyReportPayload,
  expectedRevision: number,
  scope?: OfflineScope
): Promise<DailyReportRecord> {
  const response = await apiClient.put<DailyReportRecord>(
    `/reports/${reportId}`,
    { ...payload, expected_revision: expectedRevision },
    sessionRequestConfig(scope)
  );
  return response.data;
}

export async function submitDailyReport(
  reportId: string,
  scope?: OfflineScope
): Promise<DailyReportRecord> {
  const response = await apiClient.post<DailyReportRecord>(
    `/reports/${reportId}/submit`,
    undefined,
    sessionRequestConfig(scope)
  );
  return response.data;
}

export async function approveDailyReport(
  reportId: string,
  comments?: string,
  targetCovered = false
): Promise<DailyReportRecord> {
  const response = await apiClient.post<DailyReportRecord>(`/reports/${reportId}/approve`, {
    comments,
    target_covered: targetCovered
  });
  return response.data;
}

export async function rejectDailyReport(
  reportId: string,
  comments: string
): Promise<DailyReportRecord> {
  const response = await apiClient.post<DailyReportRecord>(`/reports/${reportId}/reject`, {
    comments
  });
  return response.data;
}

export async function overrideDailyReport(
  reportId: string,
  payload: { decision: 'approved' | 'rejected'; reason: string; targetCovered?: boolean }
): Promise<DailyReportRecord> {
  const response = await apiClient.post<DailyReportRecord>(`/reports/${reportId}/override`, {
    decision: payload.decision,
    reason: payload.reason,
    target_covered: payload.targetCovered ?? false
  });
  return response.data;
}

export async function downloadReportPdf(reportId: string): Promise<Blob> {
  const response = await apiClient.get<Blob>(`/reports/${reportId}/pdf`, {
    responseType: 'blob',
    timeout: EXPORT_TIMEOUT_MS
  });
  return response.data;
}

export type ReportMaterialOption = components['schemas']['ReportMaterialOption'];
export type ReportMaterialProblem = components['schemas']['ReportMaterialProblem'];

/** Consumable items stocked at the project, for the material picker on a daily report. */
export async function listReportMaterialOptions(
  params: { project_id: string; search?: string; limit?: number },
  signal?: AbortSignal
) {
  const response = await apiClient.get<components['schemas']['ReportMaterialOptionListResponse']>(
    '/reports/material-options', { params, signal }
  );
  return response.data.items;
}

/** Read-only check of consumption lines against today's stock. Nothing is reserved. */
export async function checkReportMaterials(
  body: components['schemas']['ReportMaterialCheckRequest'],
  signal?: AbortSignal
) {
  const response = await apiClient.post<components['schemas']['ReportMaterialCheckResponse']>(
    '/reports/material-check', body, { signal }
  );
  return response.data.problems;
}
