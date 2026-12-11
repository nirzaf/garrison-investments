import { useEffect, useState } from 'react';

import { listReportProjectOptions, type ProjectOption } from '../../api/projects';
import { useDebouncedSearch } from '../../useDebouncedSearch';

/** Show the search box once the list is long enough that scrolling it is slow. */
export const projectSearchThreshold = 8;

export function mergeProjectOptions(current: ProjectOption[], found: ProjectOption[]) {
  const known = new Set(current.map((project) => project.id));
  const added = found.filter((project) => !known.has(project.id));
  if (!added.length) return current;
  return [...current, ...added];
}

/**
 * Projects whose code or name contains the search, always keeping the selected
 * project so a chosen value never disappears from the list.
 */
export function visibleProjectOptions(
  options: ProjectOption[],
  search: string,
  selectedId: string
) {
  const term = search.trim().toLocaleLowerCase();
  if (!term) return options;
  return options.filter((project) =>
    project.id === selectedId ||
    project.code.toLocaleLowerCase().includes(term) ||
    project.name.toLocaleLowerCase().includes(term)
  );
}

/**
 * Filters the projects already loaded and asks the server for more matches, so a
 * project beyond the first page of options can still be found. Found projects come
 * from the same eligibility list, so they are merged into the page's own options.
 */
export function useProjectOptionSearch(merge: (found: ProjectOption[]) => void) {
  const [search, setSearch] = useState('');
  const [searching, setSearching] = useState(false);
  const [lookupFailed, setLookupFailed] = useState(false);
  const term = useDebouncedSearch(search).trim();
  useEffect(() => {
    if (!term) return;
    const controller = new AbortController();
    setSearching(true);
    setLookupFailed(false);
    listReportProjectOptions({ search: term.slice(0, 100), limit: 30 }, controller.signal)
      .then(({ items }) => {
        if (!controller.signal.aborted) merge(items);
      })
      .catch(() => {
        if (!controller.signal.aborted) setLookupFailed(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setSearching(false);
      });
    return () => controller.abort();
  }, [merge, term]);
  return { search, setSearch, searching: Boolean(term) && searching, lookupFailed };
}
