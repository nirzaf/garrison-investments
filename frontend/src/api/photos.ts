import { useEffect, useRef } from 'react';

import { apiClient, sessionRequestConfig } from './client';
import { formatApiError, isAccessDenied } from './errors';
import { classifyReportFile, type ReportFileKind } from './fileValidation';
import type { OfflineScope } from './offlineDb';
import { downloadProtectedBlob, fetchProtectedPhoto } from './fileUrls';
import type { components } from './schema';
import type { EvidenceClassification } from '../components/evidence/EvidenceClassificationField';

export type PhotoRecord = components['schemas']['PhotoResponse'];
export type PhotoListResponse = components['schemas']['PhotoListResponse'];
export type ProtectedFileUrl = components['schemas']['ProtectedFileUrlResponse'];

export type MediaUploadIntent = {
  file: File;
  kind: ReportFileKind;
  classification: EvidenceClassification;
  key: string;
  expectedReportRevision?: number;
};

export async function prepareMediaFiles(
  files: FileList | File[],
  kind: ReportFileKind,
  remainingSlots: number,
  classification: EvidenceClassification = 'unclassified'
) {
  const items: MediaUploadIntent[] = [];
  const errors: string[] = [];
  for (const file of Array.from(files)) {
    try {
      const normalizedKind = await classifyReportFile(file, kind);
      if (normalizedKind === 'photo' && remainingSlots <= 0) {
        throw new Error('This draft already has all five photo slots in use.');
      }
      items.push({ file, kind: normalizedKind, classification, key: crypto.randomUUID() });
      if (normalizedKind === 'photo') remainingSlots -= 1;
    } catch (error) {
      errors.push(`${file.name} — ${error instanceof Error ? error.message : 'Invalid file.'}`);
    }
  }
  return { items, errors };
}

export async function uploadMediaFiles(
  entityType: string,
  entityId: string,
  items: MediaUploadIntent[],
  scope?: OfflineScope,
  reportRevision?: number
) {
  const uploaded: PhotoRecord[] = [];
  const failed: MediaUploadIntent[] = [];
  const errors: string[] = [];
  for (const item of items) {
    const intent = {
      ...item,
      expectedReportRevision: 'expectedReportRevision' in item
        ? item.expectedReportRevision : reportRevision
    };
    try {
      const result = await uploadEntityFilesWithRevision({
        entityType,
        entityId,
        kind: intent.kind,
        classification: intent.classification,
        files: [intent.file],
        idempotencyKey: intent.key,
        scope,
        expectedReportRevision: entityType === 'daily_report'
          ? intent.expectedReportRevision
          : undefined
      });
      uploaded.push(...result.files);
      if (reportRevision !== undefined && result.reportRevision === reportRevision + 1) {
        reportRevision = result.reportRevision;
      }
    } catch (error) {
      if (entityType === 'supervisor_update' && isAccessDenied(error)) throw error;
      failed.push(intent);
      errors.push(`${item.file.name} — ${formatApiError(error, 'Unable to upload file.')}`);
    }
  }
  return { uploaded, failed, errors, reportRevision };
}

type UploadEntityFiles = {
  entityType: string;
  entityId: string;
  kind: 'photo' | 'attachment';
  classification?: EvidenceClassification;
  files: FileList | File[];
  idempotencyKey?: string;
  scope?: OfflineScope;
  expectedReportRevision?: number;
};

export async function uploadEntityFiles(params: UploadEntityFiles): Promise<PhotoRecord[]> {
  return (await uploadEntityFilesWithRevision(params)).files;
}

export async function uploadEntityFilesWithRevision(
  params: UploadEntityFiles
): Promise<{ files: PhotoRecord[]; reportRevision?: number }> {
  const formData = new FormData();
  formData.append('entity_type', params.entityType);
  formData.append('entity_id', params.entityId);
  formData.append('kind', params.kind);
  formData.append('classification', params.classification ?? 'unclassified');
  if (params.expectedReportRevision !== undefined) {
    formData.append('expected_report_revision', String(params.expectedReportRevision));
  }
  Array.from(params.files).forEach((file) => formData.append('files', file));
  const response = await apiClient.post<PhotoRecord[]>('/photos/upload', formData, {
    ...sessionRequestConfig(params.scope),
    headers: {
      'Content-Type': 'multipart/form-data',
      ...(params.idempotencyKey ? { 'Idempotency-Key': params.idempotencyKey } : {})
    }
  });
  const revision = Number(response.headers['x-report-revision']);
  return {
    files: response.data,
    reportRevision: Number.isSafeInteger(revision) && revision > 0 ? revision : undefined
  };
}

export async function listPhotos(
  params?: {
    entityType?: string;
    entityId?: string;
    kind?: 'photo' | 'attachment';
    limit?: number;
    offset?: number;
    deleted?: boolean;
  },
  signal?: AbortSignal
): Promise<PhotoListResponse> {
  const response = await apiClient.get<PhotoListResponse>('/photos', {
    signal,
    params: {
      entity_type: params?.entityType,
      entity_id: params?.entityId,
      kind: params?.kind,
      limit: params?.limit,
      offset: params?.offset,
      deleted: params?.deleted
    }
  });
  return response.data;
}

export async function deletePhoto(photoId: string, reason?: string): Promise<void> {
  await apiClient.delete(`/photos/${photoId}`, { data: { reason } });
}

export async function classifyPhoto(
  photoId: string,
  classification: 'operational' | 'financial',
  reason: string,
  expectedClassification: EvidenceClassification,
  expectedUpdatedAt: string
): Promise<PhotoRecord> {
  const response = await apiClient.patch<PhotoRecord>(`/photos/${photoId}/classification`, {
    classification,
    reason,
    expected_classification: expectedClassification,
    expected_updated_at: expectedUpdatedAt
  });
  return response.data;
}

export async function recoverPhoto(photoId: string, reason?: string): Promise<PhotoRecord> {
  const response = await apiClient.post<PhotoRecord>(`/photos/${photoId}/recover`, { reason });
  return response.data;
}

export function usePhotoDownload() {
  const inFlight = useRef<AbortController>(null);
  useEffect(() => () => inFlight.current?.abort(), []);
  return async (photoId: string) => {
    inFlight.current?.abort();
    const controller = new AbortController();
    inFlight.current = controller;
    const file = await fetchProtectedPhoto(photoId, 'download', controller.signal);
    if (!controller.signal.aborted) downloadProtectedBlob(file.blob, file.filename);
  };
}
