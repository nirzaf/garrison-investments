import { apiClient } from './client';
import type { components } from './schema';

export type ImportPreview = components['schemas']['ImportPreviewResponse'];
export type ImportRunResult = components['schemas']['ImportRunResponse'];
export type ImportSummaryIssue = { row: number; field: string; message: string };

export type AsyncImportResult = components['schemas']['ImportQueueResponse'];

export const importTemplates = [
  'users',
  'projects',
  'suppliers',
  'materials',
  'documents',
  'boq',
  'opening_stock'
];

/** Inventory managers who cannot manage users may import inventory files only. */
export function importTemplatesFor(permissions: string[]) {
  return permissions.includes('users:manage')
    ? importTemplates
    : importTemplates.filter((name) => ['materials', 'opening_stock'].includes(name));
}

const safeImportMessages = new Set([
  'Required column missing.',
  'Value is required.',
  'Must be an ISO date in YYYY-MM-DD format.',
  'Your role cannot assign this role.',
  'Invalid value for this field.',
  'Must be a number.',
  'Must fit an exact stock quantity.',
  'Must be positive number.',
  'Invalid project status.',
  'End date must be on or after the start date.',
  'The planned amount is too large.',
  'Referenced record is ambiguous.',
  'Referenced record is inactive.',
  'Referenced record not found.',
  'Password must be at least 8 characters.',
  'Password must include an uppercase letter.',
  'Password must include a lowercase letter.',
  'Password must include a number.',
  'Password must include a symbol.'
]);

export function importSummaryIssues(summary: Record<string, unknown>): ImportSummaryIssue[] {
  if (!Array.isArray(summary.errors)) return [];
  return summary.errors.slice(0, 1000).flatMap((entry) => {
    if (entry === null || typeof entry !== 'object') return [];
    const { row, field, message } = entry as Record<string, unknown>;
    if (typeof row !== 'number' || !Number.isInteger(row) || row < 1 || row > 50_001 ||
        typeof field !== 'string' || !/^[a-z][a-z0-9_]{0,63}$/.test(field) ||
        typeof message !== 'string' ||
        !(safeImportMessages.has(message) || /^Must be at most \d{1,3} characters\.$/.test(message))) {
      return [];
    }
    return [{ row, field, message }];
  });
}

export function importSummaryFailureCode(summary: Record<string, unknown>): string | undefined {
  return typeof summary.error_code === 'string' && /^[A-Z][A-Z0-9_]{0,79}$/.test(summary.error_code)
    ? summary.error_code
    : undefined;
}

export async function downloadTemplate(template: string) {
  const { data } = await apiClient.get<Blob>(`/imports/templates/${template}`, {
    responseType: 'blob'
  });
  return data;
}

export async function previewImport(template: string, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post<ImportPreview>(`/imports/${template}/preview`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  });
  return data;
}

export async function runImport(template: string, file: File, key: string) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post<ImportRunResult>(`/imports/${template}/run`, formData, {
    headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key }
  });
  return data;
}

export async function runImportAsync(template: string, file: File, key: string) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post<AsyncImportResult>(
    `/imports/${template}/run-async`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key }
    }
  );
  return data;
}

export async function getImportBatchStatus(batchId: string) {
  const { data } = await apiClient.get<ImportRunResult>(`/imports/batches/${batchId}`);
  return data;
}

export async function listImportBatches(params: { limit?: number; offset?: number } = {}) {
  const { data } = await apiClient.get<{ items: ImportRunResult[]; total: number }>(
    '/imports/batches',
    { params }
  );
  return data;
}
