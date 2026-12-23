import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { ArrowRightLeft } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';

import {
  cancelMaterialRequest,
  createMovement,
  listAssets,
  listInventoryItemPage,
  listInventoryItems,
  listItemStock,
  listLocations,
  listLowStock,
  listMaterialRequests,
  listMovements,
  listSuppliers,
  type InventoryItemRecord,
  type MaterialRequestRecord,
  type MovementCreatePayload
} from '../../api/inventory';
import { getBrowserSession } from '../../api/browserSession';
import { formatApiError, isAccessDenied } from '../../api/errors';
import { listProjects } from '../../api/projects';
import { EmptyState } from '../../components/shared/EmptyState';
import { Button } from '../../components/shared/Button';
import { FormField } from '../../components/shared/FormField';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import type { GuideStepOf } from '../../guidance/types';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { useAuth } from '../../context/useAuth';
import { useBusinessPolicy } from '../../api/businessPolicy';
import { businessDate } from '../../businessDate';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { InventoryAssetForm, InventoryItemForm, InventoryLocationForm } from './InventoryCreateForms';
import { InventoryRegistrationPanel } from './InventoryRegistrationPanel';
import {
  MaterialRequestForm,
  MaterialRequestReview,
  type MaterialOptionStatus
} from './MaterialRequestControls';
import { materialStatusLabel, requiredByText } from './materialRequestRegister';
import { materialGuides, materialHelp } from '../../guidance/content/materials';

const inventoryPageSize = 20;
const movementPageSize = 8;
type MaterialAction = NonNullable<MaterialRequestRecord['allowed_actions']>[number];
const materialActionSteps = {
  save_draft: 'draft',
  submit_correction: 'correct',
  resubmit: 'resubmit',
  replace_remainder: 'replaceRemainder',
  reserve: 'reserve',
  issue: 'issue',
  cancel: 'cancel'
} as const satisfies Record<MaterialAction, GuideStepOf<typeof materialGuides.inventory>>;
const inventoryViews = [
  ['stock', 'Stock'], ['requests', 'Requests'], ['registrations', 'Registrations'],
  ['assets', 'Assets'], ['movements', 'Movements']
] as const;
const requestStageOptions = [
  'drafts', 'awaiting_review', 'returned', 'approved', 'partially_fulfilled', 'completed'
] as const;
const requestUrgencyOptions = ['routine', 'urgent', 'critical'] as const;
const requestSortOptions = ['newest', 'required_date_asc'] as const;

type MovementForm = 'receipt' | 'movement';
type MovementAttempt = { form: MovementForm; payload: MovementCreatePayload; key: string };

export function InventoryPage() {
  const { user } = useAuth();
  const requestScope = [user?.id, user?.role, getBrowserSession()?.scope.generation].join(':');
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const view = inventoryViews.find(([key]) => key === searchParams.get('view'))?.[0];
  const registrationId = searchParams.get('registrationId');
  const focusedRequestId = searchParams.get('materialRequestId');
  const activeView = view ?? (registrationId ? 'registrations' : focusedRequestId ? 'requests' : 'stock');
  useEffect(() => {
    const destinationId = view
      ? `inventory-${view}`
      : location.hash === '#inventory-setup' ? 'inventory-setup' : undefined;
    if (!destinationId) return;
    const destination = document.getElementById(destinationId);
    destination?.focus({ preventScroll: true });
    destination?.scrollIntoView({ block: 'start' });
  }, [location.hash, view]);
  const queryClient = useQueryClient();
  const [pickedItem, setPickedItem] = useState<InventoryItemRecord>();
  const movementInFlight = useRef(false);
  const [movementAttempt, setMovementAttempt] = useState<MovementAttempt | null>(null);
  const [movementError, setMovementError] = useState<{ form: MovementForm; detail: string } | null>(
    null
  );
  const [stockLocation, setStockLocation] = useState('');
  const [itemSearch, setItemSearch] = useState('');
  const [committedSearch, setCommittedSearch] = useState('');
  const [itemOffset, setItemOffset] = useState(0);
  const requestOffsetValue = Number(searchParams.get('requestOffset') ?? 0);
  const requestOffset = Number.isSafeInteger(requestOffsetValue) && requestOffsetValue > 0
    ? requestOffsetValue : 0;
  const requestSearchParam = searchParams.get('requestSearch') ?? '';
  const [requestSearchInput, setRequestSearchInput] = useState(requestSearchParam);
  const requestSearch = useDebouncedSearch(requestSearchInput);
  const requestStageValue = searchParams.get('requestStage') ?? '';
  const requestStage = requestStageOptions.find((stage) => stage === requestStageValue);
  const requestUrgencyValue = searchParams.get('requestUrgency') ?? '';
  const requestUrgency = requestUrgencyOptions.find((urgency) => urgency === requestUrgencyValue);
  const requestRequiredFrom = searchParams.get('requiredFrom') ?? '';
  const requestRequiredTo = searchParams.get('requiredTo') ?? '';
  const requestSortValue = searchParams.get('requestSort') ?? 'newest';
  const requestSort = requestSortOptions.find((sort) => sort === requestSortValue) ?? 'newest';
  const requestProjectId = searchParams.get('projectId') ?? '';
  const [movementOffset, setMovementOffset] = useState(0);
  const materialRequestRefs = useRef<Record<string, HTMLElement | null>>({});
  const canManageInventory = user?.permissions?.includes('inventory:manage') ?? false;
  const { data: businessPolicy } = useBusinessPolicy();
  const registerToday = businessDate(undefined, businessPolicy?.business_timezone);
  // Administrative Executives manage stock and fulfil requests, but do not raise them.
  const canCreateMaterialRequest =
    (canManageInventory && user?.role !== 'administrative_executive') ||
    user?.role === 'quantity_surveyor' ||
    user?.role === 'site_supervisor' || user?.role === 'senior_site_supervisor';
  useEffect(() => setRequestSearchInput(requestSearchParam), [requestSearchParam]);
  useEffect(() => {
    if (requestSearch === requestSearchParam) return;
    const next = new URLSearchParams(searchParams);
    if (requestSearch) next.set('requestSearch', requestSearch);
    else next.delete('requestSearch');
    next.delete('requestOffset');
    setSearchParams(next);
  }, [requestSearch, requestSearchParam, searchParams, setSearchParams]);
  const updateRequestFilters = (updates: Record<string, string>) => {
    const next = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(updates)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    next.delete('requestOffset');
    setSearchParams(next);
  };
  const setRequestOffset = (offset: number) => {
    const next = new URLSearchParams(searchParams);
    if (offset > 0) next.set('requestOffset', String(offset));
    else next.delete('requestOffset');
    setSearchParams(next);
  };
  const clearRequestFilters = () => {
    setRequestSearchInput('');
    const next = new URLSearchParams(searchParams);
    for (const key of [
      'requestSearch', 'requestStage', 'requestUrgency', 'requiredFrom', 'requiredTo',
      'requestSort', 'requestOffset', 'projectId'
    ]) next.delete(key);
    setSearchParams(next);
  };
  const needsLocations = activeView !== 'stock' || canManageInventory;
  const locations = useQuery({
    queryKey: ['inventory-locations'], queryFn: listLocations, enabled: needsLocations
  });
  const suppliers = useQuery({
    queryKey: ['suppliers'],
    queryFn: listSuppliers,
    enabled: canManageInventory && activeView === 'stock'
  });
  const needsItemCatalogue = ['registrations', 'assets', 'movements'].includes(activeView);
  const items = useQuery({
    queryKey: ['inventory-items'], queryFn: () => listInventoryItems(), enabled: needsItemCatalogue
  });
  const materialOptionStatus: MaterialOptionStatus = {
    locations: {
      loading: locations.isPending,
      loaded: locations.isSuccess,
      error: locations.isError
        ? formatApiError(locations.error, 'Unable to load source locations.')
        : undefined
    }
  };
  const visibleItems = useQuery({
    queryKey: ['inventory-items', committedSearch, itemOffset],
    queryFn: ({ signal }) =>
      listInventoryItemPage(
        {
          search: committedSearch || undefined,
          limit: inventoryPageSize,
          offset: itemOffset
        },
        signal
      ),
    enabled: activeView === 'stock'
  });
  const lowStock = useQuery({
    queryKey: ['inventory-low-stock'], queryFn: listLowStock, enabled: activeView === 'stock'
  });
  const assets = useQuery({
    queryKey: ['inventory-assets'], queryFn: listAssets,
    enabled: activeView === 'assets' || activeView === 'movements'
  });
  const movements = useQuery({
    queryKey: ['inventory-movements', movementOffset],
    queryFn: ({ signal }) =>
      listMovements({ limit: movementPageSize, offset: movementOffset }, signal),
    enabled: activeView === 'movements'
  });
  const materialRequests = useQuery({
    queryKey: [
      'material-requests', requestOffset, requestScope, requestSearchParam, requestStage,
      requestUrgency, requestRequiredFrom, requestRequiredTo, requestSort, requestProjectId
    ],
    queryFn: ({ signal }) =>
      listMaterialRequests({
        limit: inventoryPageSize,
        offset: requestOffset,
        search: requestSearchParam || undefined,
        project_id: requestProjectId || undefined,
        stage: requestStage,
        urgency: requestUrgency,
        required_from: requestRequiredFrom || undefined,
        required_to: requestRequiredTo || undefined,
        sort: requestSort
      }, signal),
    enabled: activeView === 'requests'
  });
  const focusedRequest = useQuery({
    queryKey: ['material-requests', 'detail', focusedRequestId, requestScope],
    queryFn: ({ signal }) =>
      listMaterialRequests(
        {
          limit: 1,
          offset: 0,
          request_id: focusedRequestId ?? undefined
        },
        signal
      ),
    enabled: activeView === 'requests' && Boolean(focusedRequestId) && requestOffset === 0
  });
  const focusedUnavailable = Boolean(focusedRequestId) && requestOffset === 0 && (
    isAccessDenied(focusedRequest.error) ||
    (focusedRequest.isSuccess && focusedRequest.data.items.length === 0)
  );
  const pageRequests = materialRequests.isError ? [] : (materialRequests.data?.items ?? []).filter(
    (row) => !focusedUnavailable || row.id !== focusedRequestId
  );
  const linkedRequest = focusedRequest.isError || isAccessDenied(materialRequests.error)
    ? undefined : focusedRequest.data?.items[0];
  const visibleRequests =
    requestOffset === 0 && linkedRequest && !pageRequests.some((row) => row.id === linkedRequest.id)
      ? [linkedRequest, ...pageRequests]
      : pageRequests;
  const linkedRequestOutsideFilters = requestOffset === 0 && Boolean(linkedRequest) &&
    !pageRequests.some((row) => row.id === linkedRequest?.id);
  const hasRequestFilters = Boolean(
    requestSearchParam || requestStage || requestUrgency || requestRequiredFrom ||
    requestRequiredTo || requestProjectId || requestSort !== 'newest'
  );
  const projects = useQuery({
    queryKey: ['projects', 'active'],
    queryFn: () => listProjects({ status: 'active' }),
    enabled: activeView === 'movements' && canManageInventory &&
      (user?.permissions?.includes('projects:read') ?? false)
  });
  const selectedItem = pickedItem ?? visibleItems.data?.items[0];
  const stock = useQuery({
    queryKey: ['inventory-stock', selectedItem?.id],
    queryFn: ({ signal }) => listItemStock(selectedItem!.id, signal),
    enabled: activeView === 'stock' && Boolean(selectedItem)
  });
  const visibleBalances = isAccessDenied(stock.error) ? undefined : stock.data;
  const balances =
    visibleBalances?.filter((row) => !stockLocation || row.location_id === stockLocation) ?? [];

  function refreshInventory() {
    for (const key of [
      'material-requests',
      'inventory-stock',
      'inventory-low-stock',
      'inventory-movements',
      'approvals'
    ]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  }

  const createMovementMutation = useMutation({
    mutationFn: ({ payload, key }: MovementAttempt) => createMovement(payload, key),
    onSuccess: () => {
      refreshInventory();
      void queryClient.invalidateQueries({ queryKey: ['inventory-assets'] });
    }
  });
  async function submitMovement(
    form: MovementForm,
    element: HTMLFormElement,
    payload: MovementCreatePayload
  ) {
    if (movementInFlight.current || (movementAttempt && movementAttempt.form !== form)) return;
    const attempt = movementAttempt ?? { form, payload, key: crypto.randomUUID() };
    movementInFlight.current = true;
    setMovementAttempt(attempt);
    setMovementError(null);
    try {
      await createMovementMutation.mutateAsync(attempt);
      setMovementAttempt(null);
      element.reset();
    } catch (failure) {
      const response = isAxiosError<{ error_code?: string }>(failure)
        ? failure.response
        : undefined;
      const status = response?.status;
      const code = response?.data?.error_code;
      const rejected =
        Boolean(code) &&
        (status === 400 ||
          status === 404 ||
          status === 422 ||
          (status === 409 && code !== 'MOVEMENT_REPLAY_CONFLICT'));
      if (rejected) setMovementAttempt(null);
      setMovementError({
        form,
        detail:
          rejected || code === 'MOVEMENT_REPLAY_CONFLICT'
            ? formatApiError(failure, 'Unable to record stock movement.')
            : 'The stock movement result could not be confirmed. Retry this movement to check the result.'
      });
    } finally {
      movementInFlight.current = false;
    }
  }

  const cancelRequestMutation = useMutation({
    mutationFn: cancelMaterialRequest,
    onSuccess: refreshInventory
  });
  useEffect(() => {
    if (!focusedRequestId) return;
    const element = materialRequestRefs.current[focusedRequestId];
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [focusedRequestId, materialRequests.data, focusedRequest.data]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setCommittedSearch(itemSearch.trim());
      setItemOffset(0);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [itemSearch]);

  const requestActions = materialRequests.isSuccess && !materialRequests.isFetching && !focusedRequest.isFetching
    ? new Set(visibleRequests.filter((request) => !focusedRequestId || request.id === focusedRequestId)
        .flatMap((request) => request.allowed_actions ?? []))
    : new Set<MaterialAction>();

  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-brand-600">Materials</p>
          <h1 className="text-2xl font-semibold text-theme-text-primary">Inventory And Stores</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {activeView === 'stock' && <StatusBadge tone={!lowStock.data || lowStock.isError ? 'neutral' : lowStock.data.length > 0 ? 'warning' : 'success'}>
            {lowStock.isPending ? 'Checking stock…' : lowStock.isError || !lowStock.data
              ? 'Stock status unavailable' : `${lowStock.data.length} low stock`}
          </StatusBadge>}
          <PageGuide guide={materialGuides.inventory} freshAt={materialRequests.dataUpdatedAt} steps={[
            ...Array.from(requestActions, (action) => materialActionSteps[action]),
            'track', 'stock']} />
        </div>
      </div>

      <nav aria-label="Materials sections" className="flex flex-wrap gap-2">
        {inventoryViews.map(([key, label]) => (
          <button key={key} type="button" className={activeView === key ? "form-button" : "button-secondary"}
            aria-pressed={activeView === key} onClick={() => {
              if (activeView === key) {
                const destination = document.getElementById(`inventory-${key}`);
                destination?.focus({ preventScroll: true });
                destination?.scrollIntoView({ block: 'start' });
              } else {
                const next = new URLSearchParams(searchParams);
                next.set('view', key);
                setSearchParams(next);
              }
            }}>{label}</button>
        ))}
      </nav>
      <div id="inventory-registrations" tabIndex={-1} className="scroll-mt-28"
        hidden={activeView !== 'registrations'}>
      <InventoryRegistrationPanel
        items={items.data ?? []}
        locations={locations.data ?? []}
        active={activeView === 'registrations'}
        refreshStock={refreshInventory}
      />
      </div>

      {canManageInventory ? (
        <div id="inventory-setup" tabIndex={-1} hidden={activeView !== 'stock'}
          className="grid gap-4 lg:grid-cols-2">
          <InventoryLocationForm key={requestScope}
            onRefresh={() => void queryClient.invalidateQueries({ queryKey: ['inventory-locations'] })}
          />

          <InventoryItemForm key={requestScope} suppliers={suppliers.data ?? []} currency={businessPolicy?.business_currency}
            onRefresh={() => void queryClient.invalidateQueries({ queryKey: ['inventory-items'] })}
          />
        </div>
      ) : null}

      <div hidden={activeView !== 'stock'} className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="rounded-lg border border-theme-border bg-theme-card">
          <div className="border-b border-theme-border px-4 py-3">
            <h3 id="inventory-stock" tabIndex={-1} className="scroll-mt-28 text-base font-semibold text-theme-text-primary">Inventory items</h3>
            <input
              aria-label="Search inventory"
              className="form-field mt-2"
              onChange={(event) => setItemSearch(event.target.value)}
              placeholder="Search inventory"
              value={itemSearch}
            />
          </div>
          {visibleItems.data?.items.length ? (
            <div className="divide-y divide-theme-border">
              {visibleItems.data.items.map((item) => (
                <button
                  className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-theme-main"
                  key={item.id}
                  aria-pressed={item.id === selectedItem?.id}
                  disabled={movementAttempt?.form === 'receipt'}
                  onClick={() => {
                    setPickedItem(item);
                    setStockLocation('');
                  }}
                  type="button"
                >
                  <span className="min-w-0">
                    <span className="block font-medium text-theme-text-primary">{item.name}</span>
                    <span className="block text-sm text-theme-text-muted">
                      {item.item_code ? <span className="break-all">{item.item_code}</span> : 'No code'}
                      {' - '}{item.category}
                    </span>
                  </span>
                  <StatusBadge tone="info">{item.item_type}</StatusBadge>
                </button>
              ))}
            </div>
          ) : (
            <EmptyState
              title={visibleItems.isPending ? 'Loading inventory' : 'No inventory items found'}
              description={visibleItems.isError ? 'Unable to load inventory items.' : ''}
            />
          )}
          <InventoryPager
            label="Inventory item pages"
            offset={itemOffset}
            setOffset={setItemOffset}
            size={inventoryPageSize}
            total={visibleItems.data?.total ?? 0}
            disabled={visibleItems.isPending || itemSearch.trim() !== committedSearch}
          />
          {selectedItem && (
            <div className="space-y-3 border-t border-theme-border p-4">
              <h4 className="font-semibold">
                Stock matrix · {selectedItem.name} ({selectedItem.unit})
              </h4>
              <label className="text-sm">
                Filter by location
                <select
                  className="form-field"
                  value={stockLocation}
                  onChange={(event) => setStockLocation(event.target.value)}
                >
                  <option value="">All locations</option>
                  {visibleBalances?.map((row) => (
                    <option key={row.id} value={row.location_id}>
                      {row.location_name}
                    </option>
                  ))}
                </select>
              </label>
              {stockLocation && (
                <PdfRecordActions
                  label="stock page PDF" preview={false}
                  authorized={stock.isSuccess && visibleItems.isSuccess &&
                    stock.data.some((row) => row.location_id === stockLocation)}
                  path="/inventory/stock.pdf"
                  params={{
                    location_id: stockLocation, search: committedSearch || undefined,
                    limit: inventoryPageSize, offset: itemOffset
                  }}
                  sourceIdentity={`${requestScope}:${stockLocation}:${visibleItems.dataUpdatedAt}`}
                  onDenied={() => void stock.refetch()}
                />
              )}
              {stock.isPending && <p role="status">Loading stock balances…</p>}
              {stock.isError && (
                <p role="alert">
                  {visibleBalances
                    ? 'Unable to refresh stock balances. Showing the last loaded balances.'
                    : 'Unable to load stock balances.'}
                </p>
              )}
              {stock.isSuccess && balances.length === 0 && (
                <p>No recorded balances for this selection.</p>
              )}
              {balances.length > 0 && (
                <>
                <div className="flex justify-end"><HelpTooltip topic={materialHelp.stockLevels} /></div>
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr>
                      <th scope="col">Location</th>
                      <th scope="col">On hand</th>
                      <th scope="col">Reserved</th>
                      <th scope="col">Available</th>
                    </tr>
                  </thead>
                  <tbody>
                    {balances.map((row) => (
                      <tr className="border-t border-theme-border" key={row.id}>
                        <th scope="row" className="py-2 font-medium">
                          {row.location_name}
                        </th>
                        <td>{row.on_hand_qty}</td>
                        <td>{row.reserved_qty}</td>
                        <td>
                          {row.available_qty}
                          {row.available_qty.startsWith('-') && (
                            <span role="alert"> · Reconciliation required</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </>
              )}
            </div>
          )}
        </div>

        {canManageInventory ? (
          <div className="rounded-lg border border-theme-border bg-theme-card p-4">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <h3 className="text-base font-semibold text-theme-text-primary">Quick receive</h3>
              <PageGuide guide={materialGuides.stockRecords} steps={['receive', 'setup']} />
            </div>
            <p className="mt-1 text-sm text-theme-text-secondary">
              {selectedItem ? `Receive ${selectedItem.name}` : 'Select an item to receive stock.'}
            </p>
            <form
              aria-label="Receive stock"
              className="mt-3 space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                if (!selectedItem) return;
                const form = new FormData(event.currentTarget);
                void submitMovement('receipt', event.currentTarget, {
                  item_id: selectedItem.id,
                  movement_type: 'receive',
                  to_location_id: String(form.get('location_id')),
                  quantity: String(form.get('quantity') || '0'),
                  notes: String(form.get('notes') || '')
                });
              }}
            >
              <fieldset className="min-w-0 space-y-3" disabled={movementAttempt !== null}>
                <LocationSelect
                  locations={locations.data?.filter((location) => location.is_active) ?? []}
                  name="location_id"
                  label="Receipt destination"
                  required
                />
                <FormField label="Quantity" required>
                  {(control) => (
                    <input {...control} className="form-field" name="quantity" required />
                  )}
                </FormField>
                <FormField label="Notes">
                  {(control) => (
                    <input {...control} className="form-field" name="notes" />
                  )}
                </FormField>
              </fieldset>
              {locations.isError && <p role="alert">Unable to load receipt destinations.</p>}
              {movementError?.form === 'receipt' && <p role="alert">{movementError.detail}</p>}
              <button
                disabled={
                  !selectedItem ||
                  createMovementMutation.isPending ||
                  movementAttempt?.form === 'movement' ||
                  (!movementAttempt && (locations.isPending || locations.isError))
                }
                type="submit"
                className="form-button w-full"
              >
                {movementAttempt?.form === 'receipt'
                  ? createMovementMutation.isPending
                    ? 'Receiving…'
                    : 'Retry receipt'
                  : 'Receive stock'}
              </button>
            </form>
          </div>
        ) : null}
      </div>

      {canManageInventory ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <div hidden={activeView !== 'assets'}>
          <InventoryAssetForm key={requestScope} items={items.data ?? []} locations={locations.data ?? []}
            onRefresh={() => void queryClient.invalidateQueries({ queryKey: ['inventory-assets'] })}
          />
          </div>

          <div hidden={activeView !== 'movements'}>
          <form
            aria-label="Record stock movement"
            className="rounded-lg border border-theme-border bg-theme-card p-4"
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              void submitMovement('movement', event.currentTarget, {
                item_id: String(form.get('item_id')),
                asset_id: String(form.get('asset_id') || '') || undefined,
                movement_type: String(form.get('movement_type')),
                quantity: String(form.get('quantity') || '0'),
                from_location_id: String(form.get('from_location_id') || '') || undefined,
                to_location_id: String(form.get('to_location_id') || '') || undefined,
                project_id: String(form.get('project_id') || '') || undefined,
                notes: String(form.get('notes') || '')
              });
            }}
          >
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <h3 className="flex items-center gap-2 text-base font-semibold text-theme-text-primary">
                <ArrowRightLeft className="h-4 w-4" />
                Movement
              </h3>
              <PageGuide guide={materialGuides.stockRecords} steps={['move', 'setup']} />
            </div>
            <fieldset
              className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2"
              disabled={movementAttempt !== null}
            >
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
                <FormField label="Movement type">
                {(control) => (
                  <select {...control} className="form-field" name="movement_type">
                    <option value="transfer">Transfer</option>
                    <option value="issue">Issue</option>
                    <option value="return">Return</option>
                    <option value="consume">Consume</option>
                    <option value="adjustment">Adjustment</option>
                    <option value="wastage">Wastage</option>
                    <option value="damaged">Damaged</option>
                  </select>
                )}
              </FormField>
                <HelpTooltip topic={materialHelp.movementType} />
              </div>
              <FormField label="Movement item" required>
                {(control) => (
                  <select {...control} className="form-field" name="item_id" required>
                    <option value="">Item</option>
                    {items.data?.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                )}
              </FormField>
              <FormField label="Movement asset tag">
                {(control) => (
                  <select {...control} className="form-field" name="asset_id">
                    <option value="">No asset tag</option>
                    {assets.data?.map((asset) => (
                      <option key={asset.id} value={asset.id}>
                        {asset.asset_tag}
                      </option>
                    ))}
                  </select>
                )}
              </FormField>
              <FormField label="Quantity" required>
                {(control) => (
                  <input {...control} className="form-field" name="quantity" required />
                )}
              </FormField>
              <LocationSelect
                locations={locations.data ?? []}
                name="from_location_id"
                label="From"
              />
              <LocationSelect locations={locations.data ?? []} name="to_location_id" label="To" />
              <FormField label="Movement project">
                {(control) => (
                  <select {...control} className="form-field" name="project_id">
                    <option value="">No project</option>
                    {projects.data?.items.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.code} - {project.name}
                      </option>
                    ))}
                  </select>
                )}
              </FormField>
              <FormField label="Notes">
                {(control) => (
                  <input {...control} className="form-field" name="notes" />
                )}
              </FormField>
            </fieldset>
            {movementError?.form === 'movement' && (
              <p className="mt-3" role="alert">
                {movementError.detail}
              </p>
            )}
            <button
              type="submit"
              className="form-button mt-3"
              disabled={createMovementMutation.isPending || movementAttempt?.form === 'receipt'}
            >
              {movementAttempt?.form === 'movement'
                ? createMovementMutation.isPending
                  ? 'Recording…'
                  : 'Retry movement'
                : 'Record movement'}
            </button>
          </form>
          </div>
        </div>
      ) : null}

      <div hidden={activeView !== 'requests'} className="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
        {canCreateMaterialRequest && (
          <MaterialRequestForm
            locations={locations.data ?? []}
            optionStatus={materialOptionStatus}
            active={activeView === 'requests'}
            onSuccess={refreshInventory}
          />
        )}

        <div className="rounded-lg border border-theme-border bg-theme-card">
          <div className="flex items-center gap-1 border-b border-theme-border px-4 py-3">
            <h3 id="inventory-requests" tabIndex={-1} className="scroll-mt-28 text-base font-semibold text-theme-text-primary">Request lifecycle</h3>
            <HelpTooltip topic={materialHelp.materialStages} reserve
              authorized={visibleRequests.some((request) => request.submission_revision != null)} />
          </div>
          <div className="grid gap-3 border-b border-theme-border p-4 sm:grid-cols-2 xl:grid-cols-3">
            <label className="text-sm">Search request or project
              <input aria-label="Search requests" className="form-field mt-1" type="search"
                maxLength={100} value={requestSearchInput}
                onChange={(event) => setRequestSearchInput(event.target.value)} />
            </label>
            <label className="text-sm">Stage
              <select aria-label="Request stage" className="form-field mt-1" value={requestStage ?? ''}
                onChange={(event) => updateRequestFilters({ requestStage: event.target.value })}>
                <option value="">All stages</option>
                <option value="drafts">Drafts</option>
                <option value="awaiting_review">Awaiting review</option>
                <option value="returned">Returned</option>
                <option value="approved">Approved</option>
                <option value="partially_fulfilled">Partially fulfilled</option>
                <option value="completed">Completed</option>
              </select>
            </label>
            <label className="text-sm">Urgency
              <select aria-label="Request urgency" className="form-field mt-1" value={requestUrgency ?? ''}
                onChange={(event) => updateRequestFilters({ requestUrgency: event.target.value })}>
                <option value="">Any urgency</option>
                <option value="routine">Routine</option>
                <option value="urgent">Urgent</option>
                <option value="critical">Critical</option>
              </select>
            </label>
            <label className="text-sm">Required date from
              <input aria-label="Required date from" className="form-field mt-1" type="date"
                value={requestRequiredFrom}
                onChange={(event) => updateRequestFilters({ requiredFrom: event.target.value })} />
            </label>
            <label className="text-sm">Required date to
              <input aria-label="Required date to" className="form-field mt-1" type="date"
                value={requestRequiredTo}
                onChange={(event) => updateRequestFilters({ requiredTo: event.target.value })} />
            </label>
            <label className="text-sm">Sort requests
              <select aria-label="Sort requests" className="form-field mt-1" value={requestSort}
                onChange={(event) => updateRequestFilters({ requestSort: event.target.value })}>
                <option value="newest">Newest first</option>
                <option value="required_date_asc">Required date, earliest first</option>
              </select>
            </label>
            {hasRequestFilters && <div className="flex items-end">
              <Button variant="secondary" onClick={clearRequestFilters}>Clear request filters</Button>
            </div>}
            {materialRequests.isSuccess && <p className="self-end text-sm text-theme-text-muted" role="status">
              {materialRequests.data.total === 0 ? 'No matching requests.' : `Showing ${requestOffset + 1}–${Math.min(requestOffset + (materialRequests.data.items.length), materialRequests.data.total)} of ${materialRequests.data.total} requests`}
            </p>}
            {linkedRequestOutsideFilters && <p className="sm:col-span-2 xl:col-span-3 text-sm text-theme-text-muted" role="status">
              The directly opened request is shown even though it does not match the current list filters.
            </p>}
          </div>
          {visibleRequests.length ? (
            <div className="divide-y divide-theme-border">
              {visibleRequests.map((request) => (
                <article
                  className={`px-4 py-3 text-sm ${
                    request.id === focusedRequestId ? 'bg-theme-main' : ''
                  }`}
                  key={request.id}
                  ref={(element) => {
                    materialRequestRefs.current[request.id] = element;
                  }}
                >
                  <div className="flex flex-wrap justify-between gap-2">
                    <p className="font-medium">
                      {request.request_number} · {request.lines.length}{' '}
                      {request.lines.length === 1 ? 'line' : 'lines'}
                    </p>
                    <StatusBadge tone={materialStatusLabel(request.status).tone}>
                      {materialStatusLabel(request.status).label}
                    </StatusBadge>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-theme-text-secondary">
                    {request.project_code && (
                      <button
                        type="button"
                        className="min-h-11 underline-offset-2 hover:underline"
                        aria-label={`Show only requests for ${request.project_code}`}
                        onClick={() => updateRequestFilters({ projectId: request.project_id })}
                      >
                        {request.project_code}
                        {request.project_name ? ` · ${request.project_name}` : ''}
                      </button>
                    )}
                    {request.urgency && request.urgency !== 'routine' && (
                      <StatusBadge tone={request.urgency === 'critical' ? 'danger' : 'warning'}>
                        {request.urgency === 'critical' ? 'Critical' : 'Urgent'}
                      </StatusBadge>
                    )}
                    {requiredByText(request.required_date, registerToday) && (
                      <span className="tabular-nums">
                        {requiredByText(request.required_date, registerToday)}
                      </span>
                    )}
                  </div>
                  <PdfRecordActions
                    label="material request PDF" preview={false}
                    authorized={request.id === focusedRequestId
                      ? focusedRequest.isSuccess || materialRequests.isSuccess
                      : materialRequests.isSuccess}
                    path={`/inventory/requests/${request.id}/pdf`}
                    sourceIdentity={`${requestScope}:${request.id}:${request.revision}`}
                    onDenied={refreshInventory}
                  />
                  <MaterialRequestReview
                    request={request}
                    locations={locations.data ?? []}
                    optionStatus={materialOptionStatus}
                    active={activeView === 'requests'}
                    requestScope={requestScope}
                    authorityPending={materialRequests.isFetching ||
                      focusedRequest.isFetching || cancelRequestMutation.isPending}
                    onSuccess={refreshInventory}
                  />
                  {request.allowed_actions?.includes('cancel') && (
                      <button
                        className="mt-2 text-sm text-[var(--status-error-text)] underline"
                        type="button"
                        disabled={materialRequests.isFetching || focusedRequest.isFetching || cancelRequestMutation.isPending}
                        onClick={() => cancelRequestMutation.mutate(request.id)}
                      >
                        Cancel request
                      </button>
                    )}
                  {cancelRequestMutation.isError &&
                    cancelRequestMutation.variables === request.id && (
                      <p role="alert">
                        {formatApiError(
                          cancelRequestMutation.error,
                          'Unable to cancel the request.'
                        )}
                      </p>
                    )}
                </article>
              ))}
            </div>
          ) : materialRequests.isSuccess && hasRequestFilters ? (
            <EmptyState
              title="No requests match these filters"
              description="Try another search, or clear the filters to see every request you can view."
              action={
                <Button variant="secondary"
                  onClick={clearRequestFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : materialRequests.isSuccess ? (
            <EmptyState
              title="No material requests"
              description={canCreateMaterialRequest
                ? 'Choose an eligible project to start a material request.'
                : 'Requests available to your account will appear here.'}
              action={canCreateMaterialRequest && (
                <Button variant="primary" onClick={() => document.getElementById('new-material-request')?.focus()}>
                  Go to material request form
                </Button>
              )}
            />
          ) : materialRequests.isPending ? (
            <p className="p-4" role="status">Loading material requests…</p>
          ) : (
            <p className="p-4" role="alert">{formatApiError(materialRequests.error, 'Unable to load material requests.')}</p>
          )}
          <InventoryPager
            label="Material request pages"
            offset={requestOffset}
            setOffset={setRequestOffset}
            size={inventoryPageSize}
            total={materialRequests.data?.total ?? 0}
            disabled={materialRequests.isPending}
          />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div hidden={activeView !== 'assets'} className="rounded-lg border border-theme-border bg-theme-card">
          <div className="border-b border-theme-border px-4 py-3">
            <h3 id="inventory-assets" tabIndex={-1} className="scroll-mt-28 text-base font-semibold text-theme-text-primary">
              Current tool locations
            </h3>
          </div>
          {assets.data?.length ? (
            <div className="divide-y divide-theme-border">
              {assets.data.map((asset) => (
                <div className="flex items-center justify-between px-4 py-3 text-sm" key={asset.id}>
                  <span>
                    <span className="block font-medium text-theme-text-primary">
                      {asset.asset_tag}
                    </span>
                    <span className="text-theme-text-muted">
                      {locationName(locations.data, asset.current_location_id)} · {asset.condition}
                    </span>
                  </span>
                  <StatusBadge tone={asset.status === 'available' ? 'success' : 'warning'}>
                    {asset.status}
                  </StatusBadge>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No assets tracked"
              description="Asset-tagged tools will appear here."
            />
          )}
        </div>

        <div hidden={activeView !== 'movements'} className="rounded-lg border border-theme-border bg-theme-card">
          <div className="border-b border-theme-border px-4 py-3">
            <h3 id="inventory-movements" tabIndex={-1} className="scroll-mt-28 text-base font-semibold text-theme-text-primary">Recent movements</h3>
          </div>
          {movements.data?.items.length ? (
            <div className="divide-y divide-theme-border">
              {movements.data.items.map((movement) => (
                <div
                  className="grid gap-2 px-4 py-3 text-sm sm:grid-cols-[1fr_auto]"
                  key={movement.id}
                >
                  <div>
                    <p className="font-medium text-theme-text-primary">
                      {itemName(items.data, movement.item_id)} · {movement.quantity}
                    </p>
                    <p className="text-theme-text-muted">
                      {movement.movement_type} from{' '}
                      {locationName(locations.data, movement.from_location_id)} to{' '}
                      {locationName(locations.data, movement.to_location_id)}
                    </p>
                  </div>
                  <StatusBadge tone="info">
                    {businessDate(new Date(movement.created_at), businessPolicy?.business_timezone)}
                  </StatusBadge>
                  <PdfRecordActions
                    label="movement PDF" preview={false} authorized={movements.isSuccess}
                    path={`/inventory/movements/${movement.id}/pdf`}
                    sourceIdentity={`${requestScope}:${movement.id}`}
                    onDenied={() => void movements.refetch()}
                  />
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No movements" description="Stock movements will appear here." />
          )}
          <InventoryPager
            label="Stock movement pages"
            offset={movementOffset}
            setOffset={setMovementOffset}
            size={movementPageSize}
            total={movements.data?.total ?? 0}
            disabled={movements.isPending}
          />
        </div>
      </div>
    </section>
  );
}

function InventoryPager({
  label,
  offset,
  setOffset,
  size,
  total,
  disabled
}: {
  label: string;
  offset: number;
  setOffset: (offset: number) => void;
  size: number;
  total: number;
  disabled: boolean;
}) {
  if (offset === 0 && total <= size) return null;
  return (
    <nav
      aria-label={label}
      className="flex items-center justify-end gap-3 border-t border-theme-border px-4 py-3"
    >
      <button
        className="form-field disabled:opacity-50"
        disabled={disabled || offset === 0}
        onClick={() => setOffset(offset - size)}
        type="button"
      >
        Previous
      </button>
      <span aria-live="polite" className="text-sm text-theme-text-secondary">
        Page {offset / size + 1}
      </span>
      <button
        className="form-field disabled:opacity-50"
        disabled={disabled || offset + size >= total}
        onClick={() => setOffset(offset + size)}
        type="button"
      >
        Next
      </button>
    </nav>
  );
}

function LocationSelect({
  label,
  locations,
  name,
  required
}: {
  label: string;
  locations: Array<{ id: string; name: string }>;
  name: string;
  required?: boolean;
}) {
  return (
    <FormField label={label} required={required}>
      {(control) => (
        <select {...control} className="form-field" name={name} required={required}>
          <option value="">Select location</option>
          {locations.map((location) => (
            <option key={location.id} value={location.id}>{location.name}</option>
          ))}
        </select>
      )}
    </FormField>
  );
}

function locationName(
  locations: Array<{ id: string; name: string }> | undefined,
  locationId: string | null
) {
  if (!locationId) return '-';
  return locations?.find((location) => location.id === locationId)?.name ?? locationId;
}

function itemName(items: Array<{ id: string; name: string }> | undefined, itemId: string) {
  return items?.find((item) => item.id === itemId)?.name ?? itemId;
}
