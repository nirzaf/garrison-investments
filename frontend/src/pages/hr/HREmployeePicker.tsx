import { useEffect, useId, useRef, useState } from 'react';

import {
  getEmployee,
  isAbortError,
  listEmployees,
  type EmployeeDirectoryRecord
} from '../../api/hr';
import { formatApiError } from '../../api/errors';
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

export function HREmployeePicker({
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
  const { user } = useAuth();
  const pickerId = useId();
  const searchInputId = useId();
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedSearch(search);
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<EmployeeDirectoryRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [internalValue, setInternalValue] = useState(defaultValue);
  const [retainedLabels, setRetainedLabels] = useState<Record<string, string>>({});
  const activeController = useRef<AbortController | null>(null);

  const selectedId = value !== undefined ? value : internalValue;

  // Reset picker caches on account switch.
  useEffect(() => {
    setItems([]);
    setTotal(0);
    setError(null);
    setRetainedLabels({});
    setOffset(0);
    setSearch('');
  }, [user?.id]);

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
        setRetainedLabels((current) => {
          const next = { ...current };
          for (const emp of result.items) {
            next[emp.id] = formatEmployeeLabel(emp);
          }
          return next;
        });
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted || isAbortError(failure)) return;
        setError(formatApiError(failure, 'Unable to load employees.'));
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [user?.id, debouncedSearch, search, offset]);

  // Resolve preselected IDs that fall outside the first fetched page.
  useEffect(() => {
    if (!selectedId || retainedLabels[selectedId]) return;
    const controller = new AbortController();
    void getEmployee(selectedId, controller.signal)
      .then((detail) => {
        if (controller.signal.aborted) return;
        setRetainedLabels((current) => ({
          ...current,
          [detail.id]: formatEmployeeLabel(detail)
        }));
      })
      .catch(() => {
        // Ignore abort/lookup errors; the raw option fallback keeps selection intact.
      });
    return () => controller.abort();
  }, [selectedId, retainedLabels]);

  const visibleItems = excludeId ? items.filter((emp) => emp.id !== excludeId) : items;
  const selectedMissingFromPage =
    Boolean(selectedId) && !visibleItems.some((emp) => emp.id === selectedId);

  return (
    <div className="min-w-0 space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="block text-sm font-medium text-theme-text-primary" htmlFor={pickerId}>
          {label}
        </label>
        <div className="flex min-w-0 max-w-full flex-wrap items-center gap-1.5">
          <input
            aria-label={`Search ${label}`}
            className="min-h-9 min-w-0 max-w-full rounded border border-theme-border bg-theme-input px-2 py-1 text-xs text-theme-text-primary"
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
        disabled={disabled}
        id={pickerId}
        name={name}
        onChange={(event) => {
          const nextId = event.target.value;
          if (value === undefined) setInternalValue(nextId);
          const matched = visibleItems.find((emp) => emp.id === nextId);
          if (matched) {
            setRetainedLabels((current) => ({
              ...current,
              [matched.id]: formatEmployeeLabel(matched)
            }));
          }
          onChange?.(nextId, matched);
        }}
        required={required}
        value={selectedId}
      >
        {allowEmpty ? (
          <option value="">{emptyLabel}</option>
        ) : (
          <option disabled value="">
            {placeholder}
          </option>
        )}
        {selectedMissingFromPage ? (
          <option value={selectedId}>{retainedLabels[selectedId] ?? selectedId}</option>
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
          <span role="alert" className="text-[var(--status-error-text)]">
            {error}
          </span>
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
