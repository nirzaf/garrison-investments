import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';

import {
  changeInventoryCatalogueItemLifecycle,
  createInventoryCatalogueItem,
  listInventoryCatalogueItems,
  listInventoryCatalogueSuppliers,
  updateInventoryCatalogueItem,
  type InventoryCatalogueCreatePayload,
  type InventoryCatalogueItem,
  type InventoryCatalogueLifecyclePayload,
  type InventoryCatalogueUpdatePayload
} from '../../api/inventory';
import { formatApiError } from '../../api/errors';
import { Button } from '../../components/shared/Button';
import { Dialog } from '../../components/shared/Dialog';
import { EmptyState } from '../../components/shared/EmptyState';
import { FormField } from '../../components/shared/FormField';
import { Pagination } from '../../components/shared/Pagination';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { PageGuide } from '../../components/help/PageGuide';
import { materialGuides, materialHelp } from '../../guidance/content/materials';
import { HelpTooltip } from '../../components/help/HelpTooltip';

const pageSize = 20;
const supplierPageSize = 50;
const units = ['Nos', 'KG', 'TON', 'SQM', 'bag', 'm', 'm2'] as const;

type CatalogueFields = {
  name: string;
  item_code: string;
  category: string;
  item_type: 'consumable' | 'asset';
  unit: (typeof units)[number];
  minimum_stock: string;
  reorder_level: string;
  supplier_id: string;
};

const emptyFields: CatalogueFields = {
  name: '', item_code: '', category: '', item_type: 'consumable', unit: 'Nos',
  minimum_stock: '0', reorder_level: '0', supplier_id: ''
};

function fieldsFor(item: InventoryCatalogueItem): CatalogueFields {
  return {
    name: item.name,
    item_code: item.item_code ?? '',
    category: item.category,
    item_type: item.item_type === 'asset' ? 'asset' : 'consumable',
    unit: units.includes(item.unit as (typeof units)[number])
      ? item.unit as (typeof units)[number] : 'Nos',
    minimum_stock: String(item.minimum_stock),
    reorder_level: String(item.reorder_level),
    supplier_id: item.supplier_id ?? ''
  };
}

export function InventoryCataloguePage() {
  const { user } = useAuth();
  const scope = `${user?.id ?? ''}:${user?.role ?? ''}`;
  const canManage = user?.permissions?.includes('inventory:catalogue:manage') ?? false;
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [activeFilter, setActiveFilter] = useState<'all' | 'active' | 'inactive'>('active');
  const [offset, setOffset] = useState(0);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<InventoryCatalogueItem | null>(null);
  const [fields, setFields] = useState<CatalogueFields>(emptyFields);
  const [supplierSearch, setSupplierSearch] = useState('');
  const [supplierOffset, setSupplierOffset] = useState(0);
  const [archiveTarget, setArchiveTarget] = useState<InventoryCatalogueItem | null>(null);
  const [error, setError] = useState<string>();
  const [notice, setNotice] = useState<string>();

  const items = useQuery({
    queryKey: ['inventory-catalogue-items', scope, search.trim(), activeFilter, offset],
    queryFn: ({ signal }) => listInventoryCatalogueItems({
      search: search.trim() || undefined,
      active: activeFilter === 'all' ? undefined : activeFilter === 'active',
      limit: pageSize,
      offset
    }, signal)
  });
  const suppliers = useQuery({
    queryKey: ['inventory-catalogue-suppliers', scope, supplierSearch.trim(), supplierOffset],
    queryFn: ({ signal }) => listInventoryCatalogueSuppliers({
      search: supplierSearch.trim() || undefined,
      limit: supplierPageSize,
      offset: supplierOffset
    }, signal),
    enabled: formOpen
  });
  const createMutation = useMutation({ mutationFn: createInventoryCatalogueItem, retry: false });
  const updateMutation = useMutation({ mutationFn: ({ id, payload }: {
    id: string; payload: InventoryCatalogueUpdatePayload
  }) => updateInventoryCatalogueItem(id, payload), onSuccess: refreshItems, retry: false });
  const lifecycleMutation = useMutation({ mutationFn: ({ id, payload }: {
    id: string; payload: InventoryCatalogueLifecyclePayload
  }) => changeInventoryCatalogueItemLifecycle(id, payload),
    // Keep the pending guard through refetch so the next action uses the committed revision.
    onSuccess: refreshItems,
    retry: false
  });
  const busy = createMutation.isPending || updateMutation.isPending || lifecycleMutation.isPending;

  const rowActionsDisabled = busy || items.isFetching || formOpen;

  function resetForm() {
    setFields(emptyFields);
    setEditing(null);
    setSupplierSearch('');
    setSupplierOffset(0);
    setError(undefined);
    setFormOpen(false);
  }

  function startCreate() {
    setFields(emptyFields);
    setEditing(null);
    setError(undefined);
    setNotice(undefined);
    setSupplierOffset(0);
    setFormOpen(true);
  }

  function startEdit(item: InventoryCatalogueItem) {
    setFields(fieldsFor(item));
    setEditing(item);
    setError(undefined);
    setNotice(undefined);
    setSupplierOffset(0);
    setFormOpen(true);
  }

  async function refreshItems() {
    await queryClient.invalidateQueries({ queryKey: ['inventory-catalogue-items', scope] });
  }

  async function saveItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError(undefined);
    setNotice(undefined);
    const shared = {
      name: fields.name.trim(),
      item_code: fields.item_code.trim() || null,
      category: fields.category.trim(),
      unit: fields.unit,
      minimum_stock: fields.minimum_stock,
      reorder_level: fields.reorder_level,
      supplier_id: fields.supplier_id || null
    };
    try {
      if (editing) {
        await updateMutation.mutateAsync({
          id: editing.id,
          payload: { ...shared, expected_updated_at: editing.updated_at }
        });
        setNotice('Inventory item updated.');
      } else {
        const payload: InventoryCatalogueCreatePayload = {
          ...shared,
          item_type: fields.item_type
        };
        await createMutation.mutateAsync(payload);
        // Keep the successful create visible even when it sorts beyond the current page.
        setSearch(shared.name);
        setActiveFilter('active');
        setOffset(0);
        setNotice('Inventory item created.');
        await refreshItems();
      }
      resetForm();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to save this inventory item. Your form values are still available.'));
      if (editing) void refreshItems();
    }
  }

  async function changeLifecycle(item: InventoryCatalogueItem, action: InventoryCatalogueLifecyclePayload['action']) {
    if (busy) return;
    setError(undefined);
    setNotice(undefined);
    try {
      await lifecycleMutation.mutateAsync({
        id: item.id,
        payload: { action, expected_updated_at: item.updated_at }
      });
      setNotice(action === 'archive' ? 'Inventory item archived.' : `Inventory item ${action}d.`);
      setArchiveTarget(null);
    } catch (failure) {
      setArchiveTarget(null);
      setError(formatApiError(failure, 'Unable to change this item. Refresh the catalogue and try again.'));
      void refreshItems();
    }
  }

  const rows = items.data?.items ?? [];
  const total = items.data?.total ?? 0;

  return (
    <section className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-brand-600">Inventory</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h1 className="text-2xl font-semibold text-theme-text-primary">Inventory Catalogue</h1>
            <PageGuide guide={materialGuides.catalogue} steps={['find', canManage && 'add', canManage && 'edit', canManage && 'retire']} />
          </div>
          <p className="mt-1 max-w-2xl text-sm text-theme-text-secondary">
            Maintain item names, codes, categories, units and stock thresholds. Catalogue changes do not record or adjust stock.
          </p>
        </div>
        {canManage ? <Button variant="primary" disabled={busy || formOpen} onClick={startCreate}>Add item</Button> : null}
      </header>

      {error ? <p role="alert" className="alert-error rounded-md px-3 py-2 text-sm">{error}</p> : null}
      {notice ? <p role="status" className="alert-success rounded-md px-3 py-2 text-sm">{notice}</p> : null}

      {formOpen ? (
        <section className="rounded-lg border border-theme-border bg-theme-card p-4">
          <h2 className="text-lg font-semibold text-theme-text-primary">
            {editing ? `Edit ${editing.name}` : 'New inventory item'}
          </h2>
          <form className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={saveItem}>
            <fieldset className="contents" disabled={busy}>
              <FormField label="Item name" required>
                {(control) => <input {...control} className="form-field" value={fields.name} required maxLength={180}
                  onChange={(event) => setFields((current) => ({ ...current, name: event.target.value }))} />}
              </FormField>
              <FormField label="Item code">
                {(control) => <input {...control} className="form-field" value={fields.item_code} maxLength={60}
                  onChange={(event) => setFields((current) => ({ ...current, item_code: event.target.value }))} />}
              </FormField>
              <FormField label="Category" required>
                {(control) => <input {...control} className="form-field" value={fields.category} required maxLength={80}
                  onChange={(event) => setFields((current) => ({ ...current, category: event.target.value }))} />}
              </FormField>
              {!editing ? <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
                <FormField label="Item type" required>
                {(control) => <select {...control} className="form-field" value={fields.item_type}
                  onChange={(event) => setFields((current) => ({ ...current, item_type: event.target.value as CatalogueFields['item_type'] }))}>
                  <option value="consumable">Consumable</option><option value="asset">Asset</option>
                </select>}
              </FormField>
                <HelpTooltip topic={materialHelp.itemType} />
              </div> : <div className="grid content-end gap-1 text-sm text-theme-text-secondary">
                <span>Item type</span><span className="form-field bg-theme-card-elevated">{editing.item_type}</span>
              </div>}
              <FormField label="Unit" required>
                {(control) => <select {...control} className="form-field" value={fields.unit}
                  onChange={(event) => setFields((current) => ({ ...current, unit: event.target.value as CatalogueFields['unit'] }))}>
                  {units.map((unit) => <option key={unit} value={unit}>{unit}</option>)}
                </select>}
              </FormField>
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
                <FormField label="Minimum stock">
                {(control) => <input {...control} className="form-field" type="number" min="0" step="0.001" value={fields.minimum_stock}
                  onChange={(event) => setFields((current) => ({ ...current, minimum_stock: event.target.value }))} />}
              </FormField>
                <HelpTooltip topic={materialHelp.minimumStock} />
              </div>
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
                <FormField label="Reorder level">
                {(control) => <input {...control} className="form-field" type="number" min="0" step="0.001" value={fields.reorder_level}
                  onChange={(event) => setFields((current) => ({ ...current, reorder_level: event.target.value }))} />}
              </FormField>
                <HelpTooltip topic={materialHelp.reorderLevel} />
              </div>
              <FormField label="Find an active supplier">
                {(control) => <input {...control} className="form-field" value={supplierSearch} maxLength={100}
                  onChange={(event) => { setSupplierSearch(event.target.value); setSupplierOffset(0); }} />}
              </FormField>
              <FormField label="Supplier">
                {(control) => <select {...control} className="form-field" value={fields.supplier_id}
                  onChange={(event) => setFields((current) => ({ ...current, supplier_id: event.target.value }))}>
                  <option value="">No supplier selected</option>
                  {editing?.supplier_id && !(suppliers.data?.items ?? []).some((supplier) => supplier.id === editing.supplier_id)
                    ? <option value={editing.supplier_id}>Existing supplier (not in active lookup)</option> : null}
                  {(suppliers.data?.items ?? []).map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}
                </select>}
              </FormField>
            </fieldset>
            {suppliers.data && suppliers.data.total > supplierPageSize ? (
              <Pagination offset={supplierOffset} limit={supplierPageSize} total={suppliers.data.total}
                pending={suppliers.isFetching} label="Supplier search results" onOffsetChange={setSupplierOffset} />
            ) : null}
            {suppliers.isError ? <p role="alert" className="text-sm text-theme-status-error-text sm:col-span-2 lg:col-span-3">
              {formatApiError(suppliers.error, 'Unable to load active supplier options.')}
            </p> : null}
            <div className="flex flex-wrap gap-2 sm:col-span-2 lg:col-span-3">
              <Button variant="primary" type="submit" loading={busy}>{editing ? 'Save changes' : 'Create item'}</Button>
              <Button disabled={busy} onClick={resetForm}>Cancel</Button>
            </div>
          </form>
        </section>
      ) : null}

      <section className="overflow-hidden rounded-lg border border-theme-border bg-theme-card">
        <div className="grid gap-3 border-b border-theme-border p-4 sm:grid-cols-[minmax(12rem,1fr)_12rem]">
          <FormField label="Search catalogue">
            {(control) => <input {...control} className="form-field" value={search} maxLength={100}
              onChange={(event) => { setSearch(event.target.value); setOffset(0); }} />}
          </FormField>
          <FormField label="Item status">
            {(control) => <select {...control} className="form-field" value={activeFilter}
              onChange={(event) => { setActiveFilter(event.target.value as typeof activeFilter); setOffset(0); }}>
              <option value="active">Active</option><option value="inactive">Inactive</option><option value="all">All current items</option>
            </select>}
          </FormField>
        </div>
        {items.isFetching && !items.isPending && (
          <p role="status" className="px-4 py-2 text-sm text-theme-text-secondary">Refreshing catalogue…</p>
        )}
        {items.isPending ? <p role="status" className="p-4 text-sm text-theme-text-secondary">Loading inventory catalogue…</p>
          : items.isError ? <p role="alert" className="p-4 text-sm text-theme-status-error-text">{formatApiError(items.error, 'Unable to load the inventory catalogue.')}</p>
          : rows.length === 0 ? <div className="p-4"><EmptyState title="No catalogue items found"
            description={search ? 'Try a different search or status filter.' : 'No current items match this status.'} /></div>
          : <div className="overflow-x-auto" role="region" aria-label="Inventory catalogue items" tabIndex={0}>
            <table className="w-full min-w-[900px] border-collapse text-sm">
              <thead><tr className="border-b border-theme-border text-left text-xs font-semibold uppercase text-theme-text-muted">
                <th className="p-3">Item</th><th className="p-3">Code</th><th className="p-3">Category</th>
                <th className="p-3">Type</th><th className="p-3">Unit</th><th className="p-3 text-right">Minimum stock</th>
                <th className="p-3 text-right">Reorder level</th><th className="p-3">Supplier</th><th className="p-3">Status</th>
                {canManage ? <th className="p-3">Actions</th> : null}
              </tr></thead>
              <tbody>{rows.map((item) => (
                <tr className="border-b border-theme-border last:border-0" key={item.id}>
                  <td className="p-3 font-medium text-theme-text-primary">{item.name}</td>
                  <td className="p-3">{item.item_code ?? '—'}</td><td className="p-3">{item.category}</td>
                  <td className="p-3">{item.item_type}</td><td className="p-3">{item.unit}</td>
                  <td className="p-3 text-right tabular-nums">{item.minimum_stock}</td>
                  <td className="p-3 text-right tabular-nums">{item.reorder_level}</td>
                  <td className="p-3">{suppliers.data?.items.find((supplier) => supplier.id === item.supplier_id)?.name ?? (item.supplier_id ? 'Assigned supplier' : '—')}</td>
                  <td className="p-3"><StatusBadge tone={item.is_active ? 'success' : 'neutral'}>{item.is_active ? 'Active' : 'Inactive'}</StatusBadge></td>
                  {canManage ? <td className="p-3"><div className="flex flex-wrap gap-1">
                    <Button disabled={rowActionsDisabled} onClick={() => startEdit(item)}>Edit</Button>
                    <Button disabled={rowActionsDisabled} onClick={() => void changeLifecycle(item, item.is_active ? 'deactivate' : 'activate')}>
                      {item.is_active ? 'Deactivate' : 'Activate'}
                    </Button>
                    <Button disabled={rowActionsDisabled} variant="destructive" onClick={() => setArchiveTarget(item)}>Archive</Button>
                  </div></td> : null}
                </tr>
              ))}</tbody>
            </table>
          </div>}
        {items.isSuccess ? <Pagination offset={offset} limit={pageSize} total={total} pending={items.isFetching}
          label="Inventory catalogue pages" onOffsetChange={setOffset} /> : null}
      </section>

      <Dialog open={archiveTarget !== null} onClose={() => setArchiveTarget(null)} title="Archive inventory item"
        description="Archiving removes the item from current catalogue options. Items with inventory history cannot be archived." busy={busy}>
        <p className="mb-4 text-sm text-theme-text-secondary">{archiveTarget?.name}</p>
        <div className="flex flex-wrap justify-end gap-2">
          <Button disabled={busy} onClick={() => setArchiveTarget(null)}>Cancel</Button>
          {archiveTarget ? <Button variant="destructive" loading={busy} onClick={() => void changeLifecycle(archiveTarget, 'archive')}>Archive item</Button> : null}
        </div>
      </Dialog>
    </section>
  );
}
