import { apiClient } from './client';
import { fetchKnownProtectedContent, verifyFileRecordId } from './fileUrls';
import type { components, paths } from './schema';

export type StorageLocationRecord = components['schemas']['LocationResponse'];
export type LocationCreatePayload = components['schemas']['LocationCreateRequest'];

export type InventoryItemRecord = components['schemas']['InventoryItemResponse'];
export type InventoryItemCreatePayload = components['schemas']['InventoryItemCreateRequest'];

export type InventoryCatalogueItem = components['schemas']['InventoryCatalogueItemResponse'];
export type InventoryCatalogueCreatePayload = components['schemas']['InventoryCatalogueItemCreateRequest'];
export type InventoryCatalogueUpdatePayload = components['schemas']['InventoryCatalogueItemUpdateRequest'];
export type InventoryCatalogueLifecyclePayload = components['schemas']['InventoryCatalogueLifecycleRequest'];
export type InventoryCatalogueSupplierOption = components['schemas']['InventoryCatalogueSupplierOption'];

export type StockRecord = components['schemas']['StockResponse'];

export type AssetRecord = components['schemas']['AssetResponse'];
export type AssetCreatePayload = components['schemas']['AssetCreateRequest'];

export type MovementRecord = components['schemas']['MovementResponse'];
export type MovementCreatePayload = components['schemas']['MovementCreateRequest'];

export type MaterialRequestRecord = components['schemas']['MaterialRequestResponse'];
export type MaterialRequestCreatePayload = components['schemas']['MaterialRequestSubmitRequest'];
export type MaterialQuantityCommand = components['schemas']['MaterialQuantityCommand'];
export type RequestProjectOption = components['schemas']['RequestProjectOption'];
type MaterialRequestPath = paths['/api/v1/inventory/requests'];
export type MaterialRequestFilters = NonNullable<
  MaterialRequestPath['get']['parameters']['query']
>;
export type MaterialRequestListParams = Omit<MaterialRequestFilters, 'limit' | 'offset'> & {
  limit: number;
  offset: number;
};

export type SupplierRecord = components['schemas']['SupplierResponse'];
export type SupplierListResponse = components['schemas']['SupplierListResponse'];
export type SupplierCreatePayload = components['schemas']['SupplierCreateRequest'];
export type SupplierDocumentUrl = components['schemas']['SupplierDocumentUrlResponse'];

export async function listSuppliers() {
  const { data } = await apiClient.get<SupplierListResponse>('/suppliers', {
    params: { active: true }
  });
  return data.items;
}

export async function createSupplier(payload: SupplierCreatePayload) {
  const { data } = await apiClient.post<SupplierRecord>('/suppliers', payload);
  return data;
}

export async function uploadSupplierTdsDocument(
  supplierId: string,
  file: File,
  options?: { expectedRevision?: number; idempotencyKey?: string }
) {
  const formData = new FormData();
  formData.append('file', file);
  if (options?.expectedRevision !== undefined) {
    formData.append('expected_revision', String(options.expectedRevision));
  }
  const headers: Record<string, string> = { 'Content-Type': 'multipart/form-data' };
  if (options?.idempotencyKey) {
    headers['Idempotency-Key'] = options.idempotencyKey;
  }
  const { data } = await apiClient.post<SupplierRecord>(
    `/suppliers/${supplierId}/tds-document`,
    formData,
    { headers }
  );
  return data;
}

export async function getSupplierTdsDocument(supplierId: string, signal: AbortSignal) {
  verifyFileRecordId(supplierId);
  const path = `/suppliers/${supplierId}/tds-document`;
  const { data } = await apiClient.get<SupplierDocumentUrl>(path, { signal });
  return fetchKnownProtectedContent(data, `${path}/content`, 30 * 1024 * 1024, signal);
}

export async function listLocations() {
  const { data } = await apiClient.get<StorageLocationRecord[]>('/inventory/locations');
  return data;
}

export async function createLocation(payload: LocationCreatePayload) {
  const { data } = await apiClient.post<StorageLocationRecord>('/inventory/locations', payload);
  return data;
}

export async function listInventoryItems(search?: string) {
  const { data } = await apiClient.get<InventoryItemRecord[]>('/inventory/items', {
    params: { search }
  });
  return data;
}

type InventoryPageParams = { limit: number; offset: number };

async function getInventoryPage<T>(
  path: string,
  params: InventoryPageParams,
  signal?: AbortSignal
) {
  const { data, headers } = await apiClient.get<T[]>(path, { params, signal });
  return { items: data, total: Number(headers['x-total-count'] ?? data.length) };
}

export function listInventoryItemPage(
  params: InventoryPageParams & {
    search?: string;
    active?: boolean;
    item_type?: InventoryItemRecord['item_type'];
  },
  signal?: AbortSignal
) {
  return getInventoryPage<InventoryItemRecord>('/inventory/items', params, signal);
}

export function listInventoryCatalogueItems(
  params: InventoryPageParams & { search?: string; active?: boolean },
  signal?: AbortSignal
) {
  return getInventoryPage<InventoryCatalogueItem>('/inventory/catalogue/items', params, signal);
}

export async function listInventoryCatalogueSuppliers(
  params: { search?: string; limit?: number; offset?: number },
  signal?: AbortSignal
) {
  const { data } = await apiClient.get<components['schemas']['InventoryCatalogueSupplierListResponse']>(
    '/inventory/catalogue/suppliers', { params, signal }
  );
  return data;
}

export async function createInventoryCatalogueItem(payload: InventoryCatalogueCreatePayload) {
  const { data } = await apiClient.post<InventoryCatalogueItem>('/inventory/catalogue/items', payload);
  return data;
}

export async function updateInventoryCatalogueItem(
  itemId: string,
  payload: InventoryCatalogueUpdatePayload
) {
  const { data } = await apiClient.put<InventoryCatalogueItem>(
    `/inventory/catalogue/items/${itemId}`, payload
  );
  return data;
}

export async function changeInventoryCatalogueItemLifecycle(
  itemId: string,
  payload: InventoryCatalogueLifecyclePayload
) {
  const { data } = await apiClient.patch<components['schemas']['InventoryCatalogueLifecycleResponse']>(
    `/inventory/catalogue/items/${itemId}/lifecycle`, payload
  );
  return data;
}

export async function createInventoryItem(payload: InventoryItemCreatePayload) {
  const { data } = await apiClient.post<InventoryItemRecord>('/inventory/items', payload);
  return data;
}

export async function listItemStock(itemId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<StockRecord[]>(`/inventory/items/${itemId}/stock`, { signal });
  return data;
}

export async function listLowStock() {
  const { data } = await apiClient.get<StockRecord[]>('/inventory/low-stock');
  return data;
}

export async function listAssets() {
  const { data } = await apiClient.get<AssetRecord[]>('/inventory/assets');
  return data;
}

export async function createAsset(payload: AssetCreatePayload) {
  const { data } = await apiClient.post<AssetRecord>('/inventory/assets', payload);
  return data;
}

export function listMovements(
  params: InventoryPageParams & {
    item_id?: string;
    location_id?: string;
    project_id?: string;
  },
  signal?: AbortSignal
) {
  return getInventoryPage<MovementRecord>('/inventory/movements', params, signal);
}

export async function createMovement(payload: MovementCreatePayload, idempotencyKey: string) {
  const { data } = await apiClient.post<MovementRecord>('/inventory/movements', payload, {
    headers: { 'Idempotency-Key': idempotencyKey }
  });
  return data;
}

export function listMaterialRequests(
  params: MaterialRequestListParams,
  signal?: AbortSignal
) {
  return getInventoryPage<MaterialRequestRecord>('/inventory/requests', params, signal);
}

export async function createMaterialRequestDraft(
  projectId: string, target?: MaterialRequestRecord
) {
  const response = await apiClient.post<MaterialRequestRecord>('/inventory/requests/drafts', {
    project_id: projectId,
    correction_target_id: target?.id,
    correction_expected_revision: target?.revision
  });
  return response.data;
}

export async function saveMaterialRequestDraft(
  draftId: string, body: components['schemas']['MaterialDraftSave']
) {
  const { data } = await apiClient.put<MaterialRequestRecord>(`/inventory/requests/drafts/${draftId}`, body);
  return data;
}

export async function submitMaterialCorrectionDraft(
  draftId: string, body: components['schemas']['MaterialRequestResubmitRequest']
) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/drafts/${draftId}/submit-correction`, body
  );
  return data;
}

export async function createMaterialRequest(payload: MaterialRequestCreatePayload) {
  const { data } = await apiClient.post<MaterialRequestRecord>('/inventory/requests', payload);
  return data;
}

export async function resubmitMaterialRequest(
  requestId: string, payload: components['schemas']['MaterialRequestResubmitRequest']
) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/resubmit`, payload
  );
  return data;
}

export async function replaceMaterialRequest(
  requestId: string, payload: components['schemas']['MaterialRequestReplacementRequest']
) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/replacement`, payload
  );
  return data;
}

export async function materialSubmissionHistory(requestId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<components['schemas']['MaterialSubmissionHistoryResponse']>(
    `/inventory/requests/${requestId}/submissions`, { signal }
  );
  return data;
}

export async function listRequestProjects(search?: string) {
  const { data } = await apiClient.get<components['schemas']['RequestProjectOptions']>(
    '/inventory/request-projects',
    { params: { search } }
  );
  return data;
}

export async function fulfillMaterialRequest(
  requestId: string,
  action: 'reserve' | 'issue',
  command: MaterialQuantityCommand,
  key: string
) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/${action}`,
    command,
    { headers: { 'Idempotency-Key': key } }
  );
  return data;
}

export async function reserveMaterialRequest(requestId: string) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/reserve`
  );
  return data;
}

export async function issueMaterialRequest(requestId: string) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/issue`
  );
  return data;
}

export async function cancelMaterialRequest(requestId: string) {
  const { data } = await apiClient.post<MaterialRequestRecord>(
    `/inventory/requests/${requestId}/cancel`
  );
  return data;
}

export type InventoryRegistration = components['schemas']['InventoryRegistrationResponse'];
export type InventoryRegistrationDraft = components['schemas']['InventoryRegistrationCreateRequest-Input'];

export async function listInventoryRegistrations(params: {
  registration_id?: string;
  offset: number;
  limit: number;
}) {
  const { data } = await apiClient.get<components['schemas']['InventoryRegistrationPageResponse']>(
    '/inventory/registrations', { params }
  );
  return data;
}

export async function listInventoryRegistrationHistory(id: string) {
  const { data } = await apiClient.get<InventoryRegistration[]>(
    `/inventory/registrations/${id}/history`
  );
  return data;
}

export async function listRegistrationCorrectionAssets(
  id: string, params: { search?: string; limit: number; offset: number }
) {
  const { data } = await apiClient.get<components['schemas']['RegistrationCorrectionAssets']>(
    `/inventory/registrations/${id}/correction-assets`, { params }
  );
  return data;
}

export async function createInventoryRegistration(
  draft: InventoryRegistrationDraft,
  previous?: InventoryRegistration,
  reason?: string,
  removeAssetIds?: string[]
) {
  const path = previous ? `/inventory/registrations/${previous.id}/correction` : '/inventory/registrations';
  const { data } = await apiClient.post<InventoryRegistration>(
    path, { ...draft, ...(previous ? {
      expected_submission_revision: previous.submission_revision,
      reason,
      remove_asset_ids: removeAssetIds
    } : {}) }
  );
  return data;
}

export async function submitInventoryRegistration(record: InventoryRegistration) {
  const { data } = await apiClient.post<InventoryRegistration>(
    `/inventory/registrations/${record.id}/submit`,
    { expected_submission_revision: record.submission_revision }
  );
  return data;
}

export async function decideInventoryRegistration(
  record: InventoryRegistration, decision: 'approved' | 'rejected' | 'returned', comments: string
) {
  const { data } = await apiClient.post<InventoryRegistration>(
    `/inventory/registrations/${record.id}/decision`,
    { expected_submission_revision: record.submission_revision, decision, comments }
  );
  return data;
}
