import type { EmployeeDirectoryRecord, OrgChartNode } from '../../api/hr';
import { StatusBadge } from '../../components/shared/StatusBadge';

function OrgBranch({ node }: { node: OrgChartNode }) {
  return (
    <li className="space-y-1">
      <p>
        {node.full_name} · {node.position_title ?? 'Unassigned position'} ·{' '}
        {node.department_name ?? 'Unassigned department'}
        {node.work_location && ` · ${node.work_location}`}
        {node.primary_assignment === 'active' && ' · Active primary project membership'}
        {node.primary_assignment === 'inactive' && ' · No active primary project membership'}
      </p>
      {node.direct_reports?.length ? (
        <ul className="ml-4 border-l border-theme-border pl-3">
          {node.direct_reports.map((child) => (
            <OrgBranch node={child} key={child.employee_id} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

export function HRDirectoryPanel({
  employees,
  total,
  departmentCount,
  positionCount,
  orgRoots,
  search,
  offset,
  loading,
  failed,
  onOrgOpen,
  onSearch,
  onOffsetChange,
  onInspect
}: {
  employees: EmployeeDirectoryRecord[];
  total: number;
  departmentCount: number;
  positionCount: number;
  orgRoots: OrgChartNode[] | null;
  search: string;
  offset: number;
  loading?: boolean;
  failed: boolean;
  onOrgOpen: () => void;
  onSearch: (value: string) => void;
  onOffsetChange: (value: number) => void;
  onInspect: (id: string) => void;
}) {
  return (
    <div className="min-w-0 lg:col-span-2 rounded-lg border border-theme-border bg-theme-card p-4">
      <h3 className="text-base font-semibold">
        Employee Directory ({total}) · {departmentCount} Depts · {positionCount} Positions
      </h3>
      <details
        className="mt-2 text-sm"
        onToggle={(event) => {
          if (event.currentTarget.open) onOrgOpen();
        }}
      >
        <summary>Organization chart</summary>
        {orgRoots?.length === 0 && <p>No reporting lines yet.</p>}
        <ul className="mt-2 space-y-2">
          {orgRoots?.map((node) => (
            <OrgBranch node={node} key={node.employee_id} />
          ))}
        </ul>
      </details>
      <label className="mt-3 block text-sm">
        Search employees
        <input
          className="form-field mt-1"
          value={search}
          onChange={(event) => onSearch(event.target.value)}
        />
      </label>
      <div className="flex flex-wrap gap-3 py-2 text-sm">
        <button
          className="button-secondary"
          type="button"
          disabled={offset === 0}
          onClick={() => onOffsetChange(Math.max(0, offset - 50))}
        >
          Previous
        </button>
        <button
          className="button-secondary"
          type="button"
          disabled={offset + 50 >= total}
          onClick={() => onOffsetChange(offset + 50)}
        >
          Next
        </button>
      </div>
      <div
        className="mt-3 overflow-x-auto focus-visible:outline-2 focus-visible:outline-brand-600"
        role="region"
        aria-label="Employee directory"
        tabIndex={0}
      >
        {loading && <p role="status">Loading employees…</p>}
        {!loading && !failed && employees.length === 0 && (
          <p>No employees match this directory page.</p>
        )}
        <table className="min-w-full text-left text-sm">
          <thead className="border-b border-theme-border text-xs uppercase text-theme-text-muted">
            <tr>
              <th className="py-2 pr-3">Code</th>
              <th className="py-2 pr-3">Name</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-theme-border">
            {employees.map((e) => (
              <tr key={e.id}>
                <td className="py-2 pr-3 font-mono text-xs">{e.employee_code}</td>
                <td className="py-2 pr-3">
                  {e.full_name}
                  <div className="text-xs text-theme-text-muted">
                    {e.work_email || 'No work email'}
                  </div>
                </td>
                <td className="py-2 pr-3">
                  <StatusBadge tone="neutral">{e.employment_status}</StatusBadge>
                </td>
                <td className="py-2">
                  <button
                    className="inline-flex min-h-11 items-center text-xs font-semibold text-theme-link hover:underline"
                    onClick={() => void onInspect(e.id)}
                    type="button"
                  >
                    Inspect
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
