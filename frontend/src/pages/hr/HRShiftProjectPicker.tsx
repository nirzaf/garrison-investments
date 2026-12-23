import { useQuery } from '@tanstack/react-query';
import { useId, useState } from 'react';

import { formatApiError } from '../../api/errors';
import { listHrAssignmentProjects } from '../../api/hr';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { hrInputClass } from './HRAccessForms';

const pageSize = 25;

export function HRShiftProjectPicker({
  label,
  name,
  emptyLabel,
  hint,
  required = false
}: {
  label: string;
  name: string;
  emptyLabel: string;
  hint?: string;
  required?: boolean;
}) {
  const id = useId();
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState({ id: '', label: '' });
  const term = useDebouncedSearch(search);
  const projects = useQuery({
    queryKey: ['hr', 'assignment-projects', term, 0],
    queryFn: () => listHrAssignmentProjects(term, pageSize, 0)
  });
  const items = projects.data?.items ?? [];
  const total = projects.data?.total ?? 0;

  return (
    <div className="min-w-0 space-y-1">
      <label className="block" htmlFor={id}>
        {label}
      </label>
      <input
        type="search"
        aria-label={`Search ${label}`}
        className={hrInputClass}
        placeholder="Filter by name or code"
        maxLength={100}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      <select
        id={id}
        name={name}
        className={hrInputClass}
        required={required}
        aria-describedby={`${id}-hint`}
        value={selected.id}
        onChange={(event) => {
          const option = items.find((row) => row.id === event.target.value);
          setSelected(
            option ? { id: option.id, label: `${option.name} (${option.code})` } : { id: '', label: '' }
          );
        }}
      >
        <option value="">{emptyLabel}</option>
        {selected.id && !items.some((row) => row.id === selected.id) && (
          <option value={selected.id}>{selected.label}</option>
        )}
        {items.map((row) => (
          <option key={row.id} value={row.id}>
            {row.name} ({row.code})
          </option>
        ))}
      </select>
      <div id={`${id}-hint`} className="space-y-1 text-xs text-theme-text-secondary">
        {hint && <p>{hint}</p>}
        {projects.isLoading && <p role="status">Loading projects…</p>}
        {projects.isSuccess && !items.length && <p>No matching projects.</p>}
        {total > items.length && (
          <p>
            Showing {items.length} of {total}. Search to narrow the list.
          </p>
        )}
      </div>
      {projects.isError && (
        <p role="alert" className="text-sm">
          {formatApiError(projects.error, 'Could not load projects.')}{' '}
          <button type="button" className="underline" onClick={() => void projects.refetch()}>
            Retry projects
          </button>
        </p>
      )}
    </div>
  );
}
