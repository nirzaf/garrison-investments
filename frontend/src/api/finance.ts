import { apiClient } from './client';
import { fetchKnownProtectedContent, verifyFileRecordId } from './fileUrls';
import type { components, paths } from './schema';

export type InvoiceRecord = components['schemas']['InvoiceResponse'];
export type InvoiceListResponse = components['schemas']['InvoiceListResponse'];
export type InvoiceCreatePayload = components['schemas']['InvoiceCreateRequest'];
export type InvoiceUpdatePayload = components['schemas']['InvoiceUpdateRequest'];
export type PaymentCreatePayload = components['schemas']['PaymentCreateRequest'];
export type InvoiceAttachmentUrl = components['schemas']['InvoiceAttachmentUrlResponse'];
export type InvoiceSupplierOptions = components['schemas']['InvoiceSupplierOptionsResponse'];
export type BudgetSummary = components['schemas']['BudgetSummaryResponse'];
export type InvoiceListFilters = NonNullable<
  paths['/api/v1/finance/invoices']['get']['parameters']['query']
>;

export async function listInvoices(params?: InvoiceListFilters) {
  const { data } = await apiClient.get<InvoiceListResponse>('/finance/invoices', { params });
  return data;
}

export async function getInvoice(invoiceId: string) {
  const { data } = await apiClient.get<InvoiceRecord>(`/finance/invoices/${invoiceId}`);
  return data;
}

export async function updateInvoice(invoiceId: string, payload: InvoiceUpdatePayload) {
  const { data } = await apiClient.patch<InvoiceRecord>(`/finance/invoices/${invoiceId}`, payload);
  return data;
}

export async function listInvoiceSupplierOptions(params: {
  search?: string;
  limit: number;
  offset: number;
}) {
  const { data } = await apiClient.get<InvoiceSupplierOptions>('/finance/supplier-options', {
    params
  });
  return data;
}

export async function getBudgetSummary(projectId: string) {
  const { data } = await apiClient.get<BudgetSummary>(
    `/finance/projects/${projectId}/budget-summary`
  );
  return data;
}

export async function createInvoice(payload: InvoiceCreatePayload) {
  const { data } = await apiClient.post<InvoiceRecord>('/finance/invoices', payload);
  return data;
}

export async function createPayment(
  invoiceId: string,
  payload: PaymentCreatePayload,
  idempotencyKey?: string
) {
  const { data } = await apiClient.post<InvoiceRecord>(
    `/finance/invoices/${invoiceId}/payments`,
    payload,
    idempotencyKey ? { headers: { 'Idempotency-Key': idempotencyKey } } : undefined
  );
  return data;
}

export async function uploadInvoiceAttachment(invoiceId: string, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post<InvoiceRecord>(
    `/finance/invoices/${invoiceId}/attachment`,
    formData,
    { headers: { 'Content-Type': 'multipart/form-data' } }
  );
  return data;
}

export async function getInvoiceAttachment(invoiceId: string, signal: AbortSignal) {
  verifyFileRecordId(invoiceId);
  const path = `/finance/invoices/${invoiceId}/attachment`;
  const { data } = await apiClient.get<InvoiceAttachmentUrl>(path, { signal });
  return fetchKnownProtectedContent(data, `${path}/content`, 10 * 1024 * 1024, signal);
}
