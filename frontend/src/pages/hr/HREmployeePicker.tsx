import { useEffect, useId, useRef, useState } from 'react';

import {
  getEmployee,
  isAbortError,
  listEmployees,
  type EmployeeDirectoryRecord
} from '../../api/hr';
import { isAccessDenied, normalizeApiError, type NormalizedApiError } from '../../api/errors';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';

const PICKER_PAGE_SIZE = 25;

type HREmployeePickerProps = {
  label: string;
  name?: string;
  required?: boolean;
  disabled?: boolean;
  value?: string;
  defaultValue?: string;
  placeholder?: string;
  excludeId?: string;
  allowEmpty?: boolean;
  emptyLabel?: string;
  className?: string;
  onChange?: (employeeId: string, employee?: EmployeeDirectoryRecord) => void;
};

function formatEmployeeLabel(employee: Pick<EmployeeDirectoryRecord, 'full_name' | 'employee_code'>) {
  return `${employee.full_name} (${employee.employee_code})`;
}

export function HREmployeePicker(props: HREmployeePickerProps) {
  const { user } = useAuth();
  return <ScopedEmployeePicker key={JSON.stringify([user?.id, user?.role, user?.permissions])} {...props} />;
}

function ScopedEmployeePicker({
  label,
  name,
  required,
  disabled,
  value,
  defaultValue = '',
  placeholder = 'Select employee',
  excludeId,
  allowEmpty = false,
  emptyLabel = 'None',
  className = 'mt-1 w-full rounded border border-theme-border bg-theme-input px-2.5 py-2 text-sm text-theme-text-primary',
  onChange
}: HREmployeePickerProps) {
  const pickerId = useId();
  const searchInputId = useId();
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedSearch(search);
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<EmployeeDirectoryRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<NormalizedApiError | null>(null);
  const [internalValue, setInternalValue] = useState(defaultValue);
  const [retained, setRetained] = useState<{ id: string; label: string }>();
  const [listDenied, setListDenied] = useState(false);
  const [deniedId, setDeniedId] = useState<string>();
  const activeController = useRef<AbortController | null>(null);
  const detailController = useRef<AbortController | null>(null);

  const selectedId = value !== undefined ? value : internalValue;

  useEffect(() => {
    if (value === undefined) {
      setInternalValue(defaultValue);
    }
  }, [defaultValue, value]);

  useEffect(() => {
    if (search.trim() !== debouncedSearch) return;
    activeController.current?.abort();
    const controller = new AbortController();
    activeController.current = controller;
    setLoading(true);
    setError(null);
    void listEmployees(
      {
        search: debouncedSearch || undefined,
        offset,
        limit: PICKER_PAGE_SIZE
      },
      controller.signal
    )
      .then((result) => {
        if (controller.signal.aborted) return;
        setItems(result.items);
        setTotal(result.total);
        setListDenied(false);
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted || isAbortError(failure)) return;
        if (isAccessDenied(failure)) {
          detailController.current?.abort();
          setListDenied(true);
          setItems([]);
          setTotal(0);
          setRetained(undefined);
        }
        setError(normalizeApiError(failure, 'Unable to load employees.'));
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [debouncedSearch, search, offset]);

  // Resolve preselected IDs that fall outside the first fetched page.
  const listed = items.find((item) => item.id === selectedId);
  const retainedLabel = retained?.id === selectedId ? retained.label : undefined;
  useEffect(() => {
    if (!selectedId || listDenied || deniedId === selectedId) return;
    if (listed) {
      setRetained({ id: listed.id, label: formatEmployeeLabel(listed) });
      return;
    }
    if (retainedLabel) return;
    const controller = new AbortController();
    detailController.current = controller;
    void getEmployee(selectedId, controller.signal)
      .then((detail) => {
        if (controller.signal.aborted) return;
        setRetained({ id: detail.id, label: formatEmployeeLabel(detail) });
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted || !isAccessDenied(failure)) return;
        setDeniedId(selectedId);
        setRetained(undefined);
      });
    return () => controller.abort();
  }, [selectedId, listed, retainedLabel, listDenied, deniedId]);

  const selectableId = listDenied || deniedId === selectedId ? '' : selectedId;
  const visibleItems = listDenied ? [] : items.filter((emp) => emp.id !== excludeId && emp.id !== deniedId);
  const selectedMissingFromPage =
    Boolean(selectableId && retainedLabel) && !visibleItems.some((emp) => emp.id === selectableId);

  return (
    <div className="min-w-0 space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="block text-sm font-medium text-theme-text-primary" htmlFor={pickerId}>
          {label}
        </label>
        <div className="flex min-w-0 max-w-full flex-wrap items-center gap-1.5">
          <input
            aria-label={`Search ${label}`}
            className="min-h-11 min-w-0 max-w-full rounded border border-theme-border-control bg-theme-input px-2 py-1 text-xs text-theme-text-primary md:min-h-9"
            disabled={disabled}
            id={searchInputId}
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
            placeholder="Filter by name or code"
            type="search"
            value={search}
          />
          {total > PICKER_PAGE_SIZE ? (
            <div className="flex items-center gap-1 text-xs">
              <button
                aria-label={`Previous ${label} page`}
                className="min-h-9 rounded border border-theme-border px-2 py-1 text-theme-text-secondary disabled:opacity-50"
                disabled={disabled || loading || offset === 0}
                onClick={() => setOffset((current) => Math.max(0, current - PICKER_PAGE_SIZE))}
                type="button"
              >
                Prev
              </button>
              <button
                aria-label={`Next ${label} page`}
                className="min-h-9 rounded border border-theme-border px-2 py-1 text-theme-text-secondary disabled:opacity-50"
                disabled={disabled || loading || offset + PICKER_PAGE_SIZE >= total}
                onClick={() => setOffset((current) => current + PICKER_PAGE_SIZE)}
                type="button"
              >
                Next
              </button>
            </div>
          ) : null}
        </div>
      </div>

      <select
        className={`min-w-0 max-w-full ${className ?? ""}`}
        disabled={disabled || listDenied}
        id={pickerId}
        name={name}
        onChange={(event) => {
          const nextId = event.target.value;
          if (value === undefined) setInternalValue(nextId);
          const matched = visibleItems.find((emp) => emp.id === nextId);
          if (matched) {
            setRetained({ id: matched.id, label: formatEmployeeLabel(matched) });
          }
          onChange?.(nextId, matched);
        }}
        required={required}
        value={selectedMissingFromPage || visibleItems.some((item) => item.id === selectableId) ? selectableId : ''}
      >
        {allowEmpty ? (
          <option value="">{emptyLabel}</option>
        ) : (
          <option disabled value="">
            {placeholder}
          </option>
        )}
        {selectedMissingFromPage ? (
          <option value={selectableId}>{retainedLabel}</option>
        ) : null}
        {visibleItems.map((emp) => (
          <option key={emp.id} value={emp.id}>
            {formatEmployeeLabel(emp)}
          </option>
        ))}
      </select>

      <div className="flex items-center justify-between text-xs text-theme-text-muted">
        {loading ? (
          <span role="status">Loading employees…</span>
        ) : error ? (
          <ApiErrorNotice error={error} />
        ) : (
          <span>
            {total === 0
              ? 'No matching employees'
              : `Showing ${offset + 1}–${Math.min(offset + PICKER_PAGE_SIZE, total)} of ${total}`}
          </span>
        )}
      </div>
    </div>
  );
}
