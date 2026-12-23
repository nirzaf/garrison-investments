import { formatEventTimestamp } from '../../businessDate';
import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import { getAuditLogs } from '../../api/audit';
import { formatApiError } from '../../api/errors';
import { DataTable } from '../../components/shared/DataTable';
import { DataState } from '../../components/shared/DataState';
import { EmptyState } from '../../components/shared/EmptyState';
import { Pagination } from '../../components/shared/Pagination';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { PageGuide } from '../../components/help/PageGuide';
import { accountGuides } from '../../guidance/content/account';

const actionOptions = [
  '',
  'auth.login_success',
  'auth.login_failed',
  'auth.logout',
  'reports.approved',
  'reports.rejected',
  'report_exports.downloaded',
  'documents.downloaded',
  'photos.original.downloaded'
];

const entityOptions = ['', 'users', 'projects', 'daily_reports', 'documents', 'photos'];
const pageSize = 50;

function readableAction(action: string) {
  return action.split('_').join(' ').split('.').join(' / ');
}

export function AuditLogPage() {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedSearch(search);
  const searchReady = search.trim() === debouncedSearch;
  const [action, setAction] = useState('');
  const [entityType, setEntityType] = useState('');
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    setOffset(0);
  }, [user?.id]);

  const filters = useMemo(
    () => ({
      search: debouncedSearch || undefined,
      action: action || undefined,
      entity_type: entityType || undefined,
      limit: pageSize,
      offset
    }),
    [action, entityType, debouncedSearch, offset]
  );

  const { data, error, isPending, isError, isFetching, refetch } = useQuery({
    queryKey: ['audit-logs', user?.id, filters],
    queryFn: ({ signal }) => getAuditLogs(filters, signal),
    enabled: searchReady,
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey?.[1] === user?.id ? previousData : undefined
  });

  useEffect(() => {
    if (!data) return;
    if (offset > 0 && offset >= data.total) {
      setOffset(data.total === 0 ? 0 : Math.floor((data.total - 1) / pageSize) * pageSize);
    }
  }, [data, offset]);

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h1 className="text-xl font-semibold text-theme-text-primary">Audit Logs</h1>
            <PageGuide guide={accountGuides.auditLogs} steps={['search', 'read']} />
          </div>
          <p className="text-sm text-theme-text-secondary">
            Admin-only trace of access, approvals, downloads, and security events.
          </p>
        </div>
      </div>

      <div className="grid gap-3 rounded-lg border border-theme-border bg-theme-card p-4 md:grid-cols-[1fr_220px_220px]">
        <label className="space-y-1 text-sm font-medium text-theme-text-secondary">
          Search
          <div className="flex items-center gap-2 rounded-md border border-theme-border bg-theme-card px-3 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-[var(--focus-ring)]">
            <Search className="h-4 w-4 text-theme-text-muted" aria-hidden="true" />
            <input
              className="min-h-11 flex-1 border-0 bg-transparent text-sm text-theme-text-primary outline-none"
              onChange={(event) => {
                setOffset(0);
                setSearch(event.target.value);
              }}
              placeholder="Action, entity, comment"
              value={search}
            />
          </div>
        </label>
        <label className="space-y-1 text-sm font-medium text-theme-text-secondary">
          Action
          <select
            className="min-h-11 w-full rounded-md border border-theme-border bg-theme-card px-3 text-sm text-theme-text-primary"
            onChange={(event) => {
              setOffset(0);
              setAction(event.target.value);
            }}
            value={action}
          >
            {actionOptions.map((option) => (
              <option key={option} value={option}>
                {option ? readableAction(option) : 'All actions'}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm font-medium text-theme-text-secondary">
          Entity
          <select
            className="min-h-11 w-full rounded-md border border-theme-border bg-theme-card px-3 text-sm text-theme-text-primary"
            onChange={(event) => {
              setOffset(0);
              setEntityType(event.target.value);
            }}
            value={entityType}
          >
            {entityOptions.map((option) => (
              <option key={option} value={option}>
                {option ? option.split('_').join(' ') : 'All entities'}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="overflow-hidden rounded-lg border border-theme-border bg-theme-card">
        {isPending || !searchReady ? (
          <DataState status="loading" />
        ) : isError ? (
          <DataState
            status="error"
            message={formatApiError(error, 'Unable to load audit logs.')}
            retry={() => void refetch()}
          />
        ) : data && data.items.length > 0 ? (
          <DataTable
            label="Audit log results"
            rows={data.items}
            rowKey={(log) => log.id}
            columns={[
              { name: 'Time', cell: (log) => formatEventTimestamp(log.created_at) },
              {
                name: 'Action',
                cell: (log) => <StatusBadge tone="info">{readableAction(log.action)}</StatusBadge>
              },
              {
                name: 'Entity',
                cell: (log) => (
                  <>
                    {log.entity_type ?? '—'}
                    <p className="break-all">{log.entity_id}</p>
                  </>
                )
              },
              {
                name: 'Actor',
                cell: (log) => <span className="break-all">{log.user_id ?? 'System'}</span>
              },
              {
                name: 'Context',
                cell: (log) => (
                  <>
                    <p className="break-words">{log.comments ?? '—'}</p>
                    <p className="break-all text-xs text-theme-text-muted">
                      {log.ip_address ?? ''} {log.user_agent ? `· ${log.user_agent}` : ''}
                    </p>
                  </>
                )
              }
            ]}
            mobileCard={(log) => (
              <div className="space-y-2 text-sm">
                <StatusBadge tone="info">{readableAction(log.action)}</StatusBadge>
                <p>{formatEventTimestamp(log.created_at)}</p>
                <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 break-words">
                  <dt>Entity</dt>
                  <dd>
                    {log.entity_type ?? '—'} {log.entity_id}
                  </dd>
                  <dt>Actor</dt>
                  <dd>{log.user_id ?? 'System'}</dd>
                  <dt>Context</dt>
                  <dd>
                    {log.comments ?? '—'}
                    <p>
                      {log.ip_address ?? ''} {log.user_agent}
                    </p>
                  </dd>
                </dl>
              </div>
            )}
          />
        ) : (
          <EmptyState title="No audit logs found" description="Adjust the filters and try again." />
        )}
        {data && searchReady && (
          <Pagination
            label="Audit log pages"
            offset={offset}
            limit={pageSize}
            total={data.total}
            pending={isFetching}
            onOffsetChange={setOffset}
          />
        )}
      </div>
    </section>
  );
}
