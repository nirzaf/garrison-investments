import { useQuery } from '@tanstack/react-query';
import { useId } from 'react';

import { listReportMaterialOptions, type ReportMaterialOption } from '../../api/reports';
import { useDebouncedSearch } from '../../useDebouncedSearch';

/**
 * A material name box that suggests items stocked at the project. Picking a suggestion
 * fills the item code and the stock unit, which is what approval matches against.
 * Typing a name that is not in the list still works, and the row then shows a warning.
 */
export function MaterialNameInput({
  projectId,
  value,
  warningId,
  onPick,
  onType
}: {
  projectId: string;
  value: string;
  warningId?: string;
  onPick: (option: ReportMaterialOption) => void;
  onType: (value: string) => void;
}) {
  const listId = useId();
  const term = useDebouncedSearch(value).trim();
  const options = useQuery({
    queryKey: ['report-material-options', projectId, term],
    queryFn: ({ signal }) =>
      listReportMaterialOptions({ project_id: projectId, search: term || undefined, limit: 20 }, signal),
    enabled: Boolean(projectId),
    staleTime: 60_000,
    retry: false
  });
  const items = options.data ?? [];
  return (
    <>
      <input
        className="form-field"
        list={projectId ? listId : undefined}
        autoComplete="off"
        maxLength={160}
        aria-describedby={warningId}
        placeholder={projectId ? 'Item code or name' : undefined}
        value={value}
        onChange={(event) => {
          const typed = event.target.value;
          const picked = items.find((item) => (item.item_code ?? item.name) === typed);
          if (picked) onPick(picked);
          else onType(typed);
        }}
      />
      {projectId && (
        <datalist id={listId}>
          {items.map((item) => (
            <option key={item.id} value={item.item_code ?? item.name}>
              {`${item.name} · ${item.unit} · ${Number(item.available_quantity)} available`}
            </option>
          ))}
        </datalist>
      )}
    </>
  );
}
