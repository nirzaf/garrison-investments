import { apiClient, sessionRequestConfig } from './client';
import type { OfflineScope } from './offlineDb';
import type { components } from './schema';

export type AttachmentRef = components['schemas']['AttachmentRef'];

export type SupervisorUpdatePayload = components['schemas']['SupervisorUpdateCreateRequest-Input'];

export type SupervisorUpdateRecord = components['schemas']['SupervisorUpdateResponse'];

export type SupervisorUpdateListResponse = components['schemas']['SupervisorUpdateListResponse'];

export async function listSupervisorUpdates(params: {
  project_id?: string;
  status?: string;
  limit?: number;
  offset?: number;
  review_only?: boolean;
  reporting_date?: string;
  supervisor_search?: string;
  update_id?: string;
}, signal?: AbortSignal): Promise<SupervisorUpdateListResponse> {
  const response = await apiClient.get<SupervisorUpdateListResponse>('/supervisor-updates', {
    params, signal
  });
  return response.data;
}

export async function listReportSupervisorUpdates(
  reportId: string,
  signal?: AbortSignal
): Promise<SupervisorUpdateRecord[]> {
  const response = await apiClient.get<SupervisorUpdateRecord[]>(
    `/reports/${reportId}/supervisor-updates`, { signal }
  );
  return response.data;
}

export async function correctVerifiedSupervisorUpdate(
  record: SupervisorUpdateRecord,
  reason: string,
  scope?: OfflineScope
): Promise<SupervisorUpdateRecord> {
  const { data } = await apiClient.post<SupervisorUpdateRecord>(
    `/supervisor-updates/${record.id}/correction`,
    { ...record, reason, expected_revision: record.revision },
    sessionRequestConfig(scope)
  );
  return data;
}

export async function createSupervisorUpdate(
  payload: SupervisorUpdatePayload,
  scope?: OfflineScope
): Promise<SupervisorUpdateRecord> {
  const response = await apiClient.post<SupervisorUpdateRecord>(
    '/supervisor-updates',
    payload,
    sessionRequestConfig(scope)
  );
  return response.data;
}

export async function updateSupervisorUpdate(
  updateId: string,
  payload: SupervisorUpdatePayload,
  scope?: OfflineScope
): Promise<SupervisorUpdateRecord> {
  const response = await apiClient.put<SupervisorUpdateRecord>(
    `/supervisor-updates/${updateId}`,
    payload,
    sessionRequestConfig(scope)
  );
  return response.data;
}

export async function submitSupervisorUpdate(
  updateId: string,
  expectedRevision: number,
  scope?: OfflineScope
): Promise<SupervisorUpdateRecord> {
  const response = await apiClient.post<SupervisorUpdateRecord>(
    `/supervisor-updates/${updateId}/submit`,
    { expected_revision: expectedRevision },
    sessionRequestConfig(scope)
  );
  return response.data;
}

export async function reviewSupervisorUpdate(
  updateId: string,
  decision: components['schemas']['SupervisorUpdateDecisionRequest']
) {
  const { data } = await apiClient.post<SupervisorUpdateRecord>(
    `/supervisor-updates/${updateId}/review`, decision
  );
  return data;
}

export async function listSupervisorSubmissionHistory(updateId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<components['schemas']['SupervisorUpdateSubmissionResponse'][]>(
    `/supervisor-updates/${updateId}/submissions`, { signal }
  );
  return data;
}

export async function resolveSupervisorReviewProject(updateId: string, signal: AbortSignal) {
  const [submission] = await listSupervisorSubmissionHistory(updateId, signal);
  if (!submission) return undefined;
  const { data } = await apiClient.get<components['schemas']['ProjectOption']>(
    `/reports/project-options/${submission.requirements.project_id}`, { signal }
  );
  return data;
}
