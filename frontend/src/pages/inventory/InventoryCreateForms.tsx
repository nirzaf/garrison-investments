import { useMutation } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { MapPinned, PackagePlus, Warehouse } from 'lucide-react';
import { useRef, useState, type ReactNode } from 'react';

import {
  createAsset,
  createInventoryItem,
  createLocation,
  type InventoryItemRecord,
  type StorageLocationRecord,
  type SupplierRecord
} from '../../api/inventory';
import { formatApiError } from '../../api/errors';
import { Button } from '../../components/shared/Button';
import { FormField } from '../../components/shared/FormField';

function InventoryCreateForm<Payload>({
  children,
  submitLabel,
  title,
  icon,
  create,
  readPayload,
  onRefresh
}: {
  children: ReactNode;
  submitLabel: string;
  title: string;
  icon: ReactNode;
  create: (payload: Payload) => Promise<unknown>;
  readPayload: (fields: FormData) => Payload;
  onRefresh: () => void;
}) {
  const inFlight = useRef(false);
  const [error, setError] = useState<string>();
  const [unconfirmed, setUnconfirmed] = useState(false);
  const mutation = useMutation({ mutationFn: create, retry: false });

  return (
    <form
      aria-label={title}
      className="rounded-lg border border-theme-border bg-theme-card p-4"
      onSubmit={async (event) => {
        event.preventDefault();
        if (unconfirmed || inFlight.current) return;
        const form = event.currentTarget;
        const payload = readPayload(new FormData(form));
        inFlight.current = true;
        setError(undefined);
        try {
          await mutation.mutateAsync(payload);
          if (!form.isConnected) return;
          form.reset();
          onRefresh();
        } catch (failure) {
          if (!form.isConnected) return;
          const status = isAxiosError(failure) ? failure.response?.status : undefined;
          if (status && status >= 400 && status < 500 && status !== 408) {
            setError(formatApiError(failure, 'Unable to save this entry.'));
          } else {
            setUnconfirmed(true);
            setError(
              'The result could not be confirmed. Check the current register before creating another entry.'
            );
            onRefresh();
          }
        } finally {
          inFlight.current = false;
        }
      }}
    >
      <h3 className="flex items-center gap-2 text-base font-semibold text-theme-text-primary">
        {icon}
        {title}
      </h3>
      <fieldset className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2" disabled={mutation.isPending}>
        {children}
      </fieldset>
      {error && (
        <p role="alert" className="mt-3 text-sm text-theme-status-error-text">
          {error}
        </p>
      )}
      <Button
        variant="primary"
        type="submit"
        className="mt-3 md:min-h-10"
        disabled={unconfirmed}
        loading={mutation.isPending}
      >
        {submitLabel}
      </Button>
    </form>
  );
}

export function InventoryLocationForm({ onRefresh }: { onRefresh: () => void }) {
  return (
    <InventoryCreateForm
      title="Storage location"
      icon={<Warehouse className="size-4" aria-hidden="true" />}
      submitLabel="Add location"
      create={createLocation}
      onRefresh={onRefresh}
      readPayload={(form) => ({
        name: String(form.get('name')),
        code: String(form.get('code')),
        location_type: String(form.get('location_type')),
        address: String(form.get('address') || '')
      })}
    >
      <FormField label="Location name" required>
        {(field) => <input {...field} className="form-field" name="name" required />}
      </FormField>
      <FormField label="Location code" required>
        {(field) => <input {...field} className="form-field" name="code" required />}
      </FormField>
      <FormField label="Location type">
        {(field) => (
          <select {...field} className="form-field" name="location_type">
            <option value="warehouse">Warehouse</option>
            <option value="site_store">Site store</option>
            <option value="project_site">Project site</option>
          </select>
        )}
      </FormField>
      <FormField label="Address">
        {(field) => <input {...field} className="form-field" name="address" />}
      </FormField>
    </InventoryCreateForm>
  );
}

export function InventoryItemForm({
  suppliers,
  currency,
  onRefresh
}: {
  suppliers: SupplierRecord[];
  currency?: string;
  onRefresh: () => void;
}) {
  return (
    <InventoryCreateForm
      title="Inventory item"
      icon={<PackagePlus className="size-4" aria-hidden="true" />}
      submitLabel="Add item"
      create={createInventoryItem}
      onRefresh={onRefresh}
      readPayload={(form) => ({
        name: String(form.get('name')),
        item_code: String(form.get('item_code') || ''),
        category: String(form.get('category')),
        item_type: String(form.get('item_type')),
        unit: String(form.get('unit')),
        minimum_stock: String(form.get('minimum_stock') || '0'),
        reorder_level: String(form.get('reorder_level') || '0'),
        unit_cost: String(form.get('unit_cost') || '').trim() || null,
        supplier_id: String(form.get('supplier_id'))
      })}
    >
      <FormField label="Item name" required>
        {(field) => <input {...field} className="form-field" name="name" required />}
      </FormField>
      <FormField label="Item code">
        {(field) => <input {...field} className="form-field" name="item_code" />}
      </FormField>
      <FormField label="Category" required>
        {(field) => <input {...field} className="form-field" name="category" required />}
      </FormField>
      <FormField label="Item type">
        {(field) => (
          <select {...field} className="form-field" name="item_type">
            <option value="consumable">Consumable</option>
            <option value="asset">Asset tagged</option>
          </select>
        )}
      </FormField>
      <FormField label="Unit">
        {(field) => (
          <select {...field} className="form-field" name="unit">
            <option>Nos</option>
            <option>KG</option>
            <option>TON</option>
            <option>SQM</option>
            <option>bag</option>
            <option>m</option>
            <option>m2</option>
          </select>
        )}
      </FormField>
      <FormField label={currency ? `Unit cost (${currency})` : 'Unit cost'}>
        {(field) => (
          <input
            {...field}
            className="form-field"
            name="unit_cost"
            type="number"
            min="0"
            step="0.01"
          />
        )}
      </FormField>
      <FormField label="Minimum stock">
        {(field) => <input {...field} className="form-field" name="minimum_stock" />}
      </FormField>
      <FormField label="Reorder level">
        {(field) => <input {...field} className="form-field" name="reorder_level" />}
      </FormField>
      <div className="sm:col-span-2">
        <FormField label="Supplier" required>
          {(field) => (
            <select {...field} className="form-field" name="supplier_id" required>
              <option value="">Select supplier</option>
              {suppliers.map((supplier) => (
                <option key={supplier.id} value={supplier.id}>
                  {supplier.name}
                </option>
              ))}
            </select>
          )}
        </FormField>
      </div>
    </InventoryCreateForm>
  );
}

export function InventoryAssetForm({
  items,
  locations,
  onRefresh
}: {
  items: InventoryItemRecord[];
  locations: StorageLocationRecord[];
  onRefresh: () => void;
}) {
  return (
    <InventoryCreateForm
      title="Asset tracker"
      icon={<MapPinned className="size-4" aria-hidden="true" />}
      submitLabel="Add asset"
      create={createAsset}
      onRefresh={onRefresh}
      readPayload={(form) => ({
        item_id: String(form.get('item_id')),
        asset_tag: String(form.get('asset_tag')),
        current_location_id: String(form.get('current_location_id')),
        condition: String(form.get('condition') || 'good')
      })}
    >
      <FormField label="Asset item" required>
        {(field) => (
          <select {...field} className="form-field" name="item_id" required>
            <option value="">Asset item</option>
            {items
              .filter((item) => item.item_type === 'asset')
              .map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
          </select>
        )}
      </FormField>
      <FormField label="Asset tag" required>
        {(field) => <input {...field} className="form-field" name="asset_tag" required />}
      </FormField>
      <FormField label="Current location" required>
        {(field) => (
          <select {...field} className="form-field" name="current_location_id" required>
            <option value="">Current location</option>
            {locations.map((location) => (
              <option key={location.id} value={location.id}>
                {location.name}
              </option>
            ))}
          </select>
        )}
      </FormField>
      <FormField label="Condition">
        {(field) => (
          <select {...field} className="form-field" name="condition">
            <option value="good">Good</option>
            <option value="calibration_due">Calibration due</option>
            <option value="repair">Repair</option>
            <option value="damaged">Damaged</option>
          </select>
        )}
      </FormField>
    </InventoryCreateForm>
  );
}
