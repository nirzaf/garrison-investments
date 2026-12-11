import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { getBrowserSession } from '../../api/browserSession';
import { isAccessDenied } from '../../api/errors';
import {
  getReportProjectOption,
  listReportProjectOptions,
  type ProjectOption
} from '../../api/projects';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { FormField } from './FormField';

const pageSize = 30;

export type ProjectPickerPageState = 'loading' | 'ready' | 'error';
export type ProjectPickerSelectionState =
  'empty' | 'loading' | 'available' | 'unavailable' | 'unknown';

export function ProjectOptionPicker({
  selectedId,
  onChange,
  onSelectionState,
  onPageState,
  resolveSelected = getReportProjectOption,
  resolutionKey = 'reports',
  label = 'Project',
  error,
  disabled = false,
  selectRef
}: {
  selectedId: string;
  onChange: (projectId: string) => void;
  onSelectionState?: (option: ProjectOption | null, state: ProjectPickerSelectionState) => void;
  onPageState?: (state: ProjectPickerPageState, total: number) => void;
  resolveSelected?: (projectId: string, signal?: AbortSignal) => Promise<ProjectOption>;
  resolutionKey?: string;
  label?: string;
  error?: string;
  disabled?: boolean;
  selectRef?: React.Ref<HTMLSelectElement>;
}) {
  const { user } = useAuth();
  const scope = getBrowserSession()?.scope;
  const identity = [user?.id ?? '', scope?.generation ?? 0] as const;
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const term = useDebouncedSearch(search);
  const searchPending = search.trim() !== term;
  const projects = useQuery({
    queryKey: ['report-project-options', ...identity, term, offset],
    queryFn: ({ signal }) =>
      listReportProjectOptions(
        {
          search: term || undefined,
          limit: pageSize,
          offset
        },
        signal
      ),
    enabled: Boolean(user?.id),
    retry: false
  });
  const pageItems = projects.isSuccess && !projects.isFetching ? projects.data.items : [];
  const selectedOnPage = pageItems.some((item) => item.id === selectedId);
  const selectedProject = useQuery({
    queryKey: ['resolved-project-option', resolutionKey, ...identity, selectedId, term, offset],
    queryFn: ({ signal }) => resolveSelected(selectedId, signal),
    enabled: Boolean(
      user?.id && selectedId && projects.isSuccess && !projects.isFetching && !selectedOnPage
    ),
    retry: false
  });
  const selectedOption =
    pageItems.find((item) => item.id === selectedId) ??
    (selectedProject.isSuccess &&
    !selectedProject.isFetching &&
    selectedProject.data.id === selectedId
      ? selectedProject.data
      : null);
  const selectionState: ProjectPickerSelectionState = !selectedId
    ? 'empty'
    : selectedOption
      ? 'available'
      : projects.isError
        ? 'unknown'
        : selectedProject.isError && isAccessDenied(selectedProject.error)
          ? 'unavailable'
          : selectedProject.isError
            ? 'unknown'
            : 'loading';
  const pageState: ProjectPickerPageState = projects.isError
    ? 'error'
    : projects.isPending || projects.isFetching || searchPending
      ? 'loading'
      : 'ready';

  useEffect(() => {
    onSelectionState?.(selectedOption, selectionState);
  }, [onSelectionState, selectedOption, selectionState]);
  useEffect(() => {
    onPageState?.(pageState, projects.data?.total ?? 0);
  }, [onPageState, pageState, projects.data?.total]);

  const selectedIsOutsidePage = Boolean(selectedId && !selectedOnPage);
  const selectDisabled = disabled || !user?.id || pageState !== 'ready';
  const start = projects.data && projects.data.total > 0 ? offset + 1 : 0;
  const end = Math.min(offset + pageItems.length, projects.data?.total ?? 0);

  return (
    <FormField label={label} error={error}>
      {({ id, 'aria-describedby': describedBy }) => (
        <div className="space-y-2">
          <label
            className="block text-xs font-medium text-theme-text-secondary"
            htmlFor={`${id}-search`}
          >
            Search eligible projects
          </label>
          <input
            id={`${id}-search`}
            className="form-field"
            type="search"
            value={search}
            maxLength={100}
            disabled={disabled || !user?.id}
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
            aria-describedby={describedBy}
          />
          <select
            ref={selectRef}
            id={id}
            className="form-field"
            value={selectedId}
            disabled={selectDisabled}
            onChange={(event) => onChange(event.target.value)}
            aria-describedby={describedBy}
            aria-invalid={error ? true : undefined}
          >
            <option value="">Select a project</option>
            {selectedIsOutsidePage && (
              <option value={selectedId}>
                {selectedOption
                  ? `${selectedOption.code} - ${selectedOption.name}`
                  : selectionState === 'loading'
                    ? 'Checking saved project…'
                    : selectionState === 'unavailable'
                      ? 'Saved project is unavailable'
                      : 'Saved project could not be verified'}
              </option>
            )}
            {pageItems.map((project) => (
              <option key={project.id} value={project.id}>
                {project.code} - {project.name}
              </option>
            ))}
          </select>
          {pageState === 'loading' && (
            <p className="text-sm text-theme-text-muted" role="status">
              Loading project options…
            </p>
          )}
          {pageState === 'error' && (
            <div className="space-y-2" role="alert">
              <p className="text-sm text-[var(--status-error-text)]">
                Project options could not be loaded. Your current draft remains unchanged.
              </p>
              <button
                className="min-h-11 rounded-md border border-theme-border px-3 text-sm font-medium"
                type="button"
                onClick={() => void projects.refetch()}
              >
                Retry project options
              </button>
            </div>
          )}
          {selectionState === 'unavailable' && (
            <p className="text-sm text-[var(--status-error-text)]" role="status">
              The saved project is no longer available to this account. Your draft is retained;
              choose an eligible project or review project access.
            </p>
          )}
          {selectionState === 'unknown' && selectedId && (
            <div
              className="flex flex-wrap items-center gap-2 text-sm text-theme-text-muted"
              role="status"
            >
              <span>
                The saved project could not be verified. Your draft is retained; reconnect and retry
                before continuing.
              </span>
              {selectedProject.isError && (
                <button
                  className="min-h-11 rounded-md border border-theme-border px-3 font-medium"
                  type="button"
                  onClick={() => void selectedProject.refetch()}
                >
                  Retry saved project lookup
                </button>
              )}
            </div>
          )}
          {projects.isSuccess && !searchPending && pageItems.length === 0 && (
            <p className="text-sm text-theme-text-muted">No eligible projects match this search.</p>
          )}
          {projects.isSuccess && !searchPending && projects.data.total > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-theme-text-muted">
              <span>
                Showing {start}–{end} of {projects.data.total} projects
              </span>
              <div className="flex gap-2">
                <button
                  className="min-h-11 rounded-md border border-theme-border px-3 font-medium disabled:opacity-50"
                  type="button"
                  disabled={disabled || offset === 0 || projects.isFetching}
                  onClick={() => setOffset((current) => Math.max(0, current - pageSize))}
                >
                  Previous
                </button>
                <button
                  className="min-h-11 rounded-md border border-theme-border px-3 font-medium disabled:opacity-50"
                  type="button"
                  disabled={disabled || end >= projects.data.total || projects.isFetching}
                  onClick={() => setOffset((current) => current + pageSize)}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </FormField>
  );
}
