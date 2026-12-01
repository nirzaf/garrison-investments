import type { AxiosProgressEvent } from 'axios';
import { apiClient, EXPORT_TIMEOUT_MS } from './client';
import { fetchKnownProtectedContent, verifyFileRecordId } from './fileUrls';
import type { components, paths } from './schema';

const QUOTATION_UPLOAD_TIMEOUT_MS = 180_000;

type Schemas = components['schemas'];
type QuotationPath = paths['/api/v1/quotations'];
type QuotationFilters = QuotationPath['get']['parameters']['query'];
type CreateForm = QuotationPath['post']['requestBody']['content']['multipart/form-data'];
export type Quotation = Schemas['QuotationResponse'];
export type QuotationStatus = Quotation['status'];
export type QuotationFields = Omit<Schemas['QuotationUpdateRequest'], 'expected_revision'>;
export type QuotationPdfComposition = Schemas['QuotationPdfComposition'];
export type QuotationPdfGenerateRequest = Schemas['QuotationPdfGenerateRequest'];

export async function listQuotations(filters: QuotationFilters, signal: AbortSignal) {
  const { data } = await apiClient.get<Schemas['QuotationListResponse']>('/quotations', {
    params: filters,
    signal
  });
  return data;
}

export async function getQuotation(id: string, signal: AbortSignal) {
  const { data } = await apiClient.get<Quotation>(`/quotations/${id}`, { signal });
  return data;
}

export async function createQuotation(
  fields: Omit<CreateForm, 'file'>,
  file: File | null,
  key: string,
  signal: AbortSignal,
  onUploadProgress?: (event: AxiosProgressEvent) => void
) {
  const form = new FormData();
  for (const [field, value] of Object.entries(fields)) {
    if (value !== undefined) form.append(field, value);
  }
  if (file) form.append('file', file);
  const { data } = await apiClient.post<Quotation>('/quotations', form, {
    headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key },
    ...(file ? { timeout: QUOTATION_UPLOAD_TIMEOUT_MS, onUploadProgress } : {}),
    signal
  });
  return data;
}

export async function updateQuotation(
  id: string,
  fields: Schemas['QuotationUpdateRequest'],
  signal: AbortSignal
) {
  const { data } = await apiClient.patch<Quotation>(`/quotations/${id}`, fields, { signal });
  return data;
}

export async function attachQuotationPdf(
  id: string,
  revision: number,
  file: File,
  key: string,
  signal: AbortSignal,
  onUploadProgress?: (event: AxiosProgressEvent) => void
) {
  const form = new FormData();
  form.set('file', file);
  form.set('expected_revision', String(revision));
  const { data } = await apiClient.post<Quotation>(`/quotations/${id}/attachment`, form, {
    headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key },
    timeout: QUOTATION_UPLOAD_TIMEOUT_MS,
    onUploadProgress,
    signal
  });
  return data;
}

async function getQuotationFile(id: string, variant: 'download' | 'preview', signal: AbortSignal) {
  verifyFileRecordId(id);
  const path = `/quotations/${id}/${variant}`;
  const { data } = await apiClient.get<Schemas['QuotationDownloadResponse']>(path, { signal });
  return fetchKnownProtectedContent(data, `${path}/content`, 60 * 1024 * 1024, signal);
}

export function getQuotationDownload(id: string, signal: AbortSignal) {
  return getQuotationFile(id, 'download', signal);
}

export function getQuotationPreview(id: string, signal: AbortSignal) {
  return getQuotationFile(id, 'preview', signal);
}

export async function generateQuotationPdf(
  id: string, body: QuotationPdfGenerateRequest, key: string, signal: AbortSignal
) {
  verifyFileRecordId(id);
  const { data } = await apiClient.post<Schemas['QuotationPdfGenerateResponse']>(
    `/quotations/${id}/pdf/generate`, body, {
      headers: { 'Idempotency-Key': key }, timeout: EXPORT_TIMEOUT_MS, signal,
      'axios-retry': { retries: 0 }
    }
  );
  return data;
}

export async function listQuotationAttachments(id: string, offset: number, signal: AbortSignal) {
  verifyFileRecordId(id);
  const { data } = await apiClient.get<Schemas['QuotationAttachmentListResponse']>(
    `/quotations/${id}/attachments`, { params: { offset, limit: 20 }, signal }
  );
  return data;
}
