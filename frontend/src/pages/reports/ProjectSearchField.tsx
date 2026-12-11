import { useId } from 'react';

export function ProjectSearchField({
  search,
  setSearch,
  searching,
  lookupFailed,
  shownCount
}: {
  search: string;
  setSearch: (value: string) => void;
  searching: boolean;
  lookupFailed: boolean;
  shownCount: number;
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  const hint = searching
    ? 'Searching all your projects…'
    : lookupFailed
      ? 'Could not search every project. Showing the ones already loaded.'
      : search.trim()
        ? `${shownCount} matching ${shownCount === 1 ? 'project' : 'projects'}`
        : 'Type a project code or name to narrow the list.';
  return (
    <div className="grid gap-1">
      <label htmlFor={id} className="text-sm font-medium text-theme-text-secondary">
        Find project
      </label>
      <input
        id={id}
        className="form-field"
        type="search"
        maxLength={100}
        value={search}
        aria-describedby={hintId}
        onChange={(event) => setSearch(event.target.value)}
      />
      <p id={hintId} className="text-sm text-theme-text-secondary" role="status">{hint}</p>
    </div>
  );
}
