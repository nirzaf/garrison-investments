import { apiClient } from './client';
import { normalizeProtectedFileUrl } from './fileUrls';
import type { components, paths } from './schema';

type Schemas = components['schemas'];
type QuotationPath = paths['/api/v1/quotations'];
type QuotationFilters = QuotationPath['get']['parameters']['query'];
type CreateForm = QuotationPath['post']['requestBody']['content']['multipart/form-data'];
export type Quotation = Schemas['QuotationResponse'];
export type QuotationStatus = Quotation['status'];
export type QuotationFields = Omit<Schemas['QuotationUpdateRequest'], 'expected_revision'>;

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
  signal: AbortSignal
) {
  const form = new FormData();
  for (const [field, value] of Object.entries(fields)) {
    if (value !== undefined) form.append(field, value);
  }
  if (file) form.append('file', file);
  const { data } = await apiClient.post<Quotation>('/quotations', form, {
    headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key },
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
  signal: AbortSignal
) {
  const form = new FormData();
  form.set('file', file);
  form.set('expected_revision', String(revision));
  const { data } = await apiClient.post<Quotation>(`/quotations/${id}/attachment`, form, {
    headers: { 'Content-Type': 'multipart/form-data', 'Idempotency-Key': key },
    signal
  });
  return data;
}

export async function getQuotationDownload(id: string, signal: AbortSignal) {
  const { data } = await apiClient.get<Schemas['QuotationDownloadResponse']>(
    `/quotations/${id}/download`,
    { signal }
  );
  return normalizeProtectedFileUrl(data.url);
}
