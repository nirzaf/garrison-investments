import { formatEventTimestamp } from '../../businessDate';
import { Bell, BellOff, Check, CheckCheck } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../../context/useAuth';
import { formatApiError } from '../../api/errors';
import { PageHeader } from '../../components/shared/PageHeader';
import { Pagination } from '../../components/shared/Pagination';
import { Link, useSearchParams } from 'react-router-dom';

import {
  getUnreadCount,
  listNotifications,
  notificationQueryKey,
  type NotificationCategory,
  markAllNotificationsRead,
  markNotificationRead,
  muteNotification,
  unmuteNotification
} from '../../api/notifications';
import { EmptyState } from '../../components/shared/EmptyState';
import { Button } from '../../components/shared/Button';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { isNotificationActionable, notificationWorkflowLink } from './workflowLinks';
import { PageGuide } from '../../components/help/PageGuide';
import { accountGuides } from '../../guidance/content/account';

const PAGE_SIZE = 100;

const categoryChoices: { value: NotificationCategory; label: string }[] = [
  { value: 'approval', label: 'Approvals' },
  { value: 'report', label: 'Reports' },
  { value: 'inventory', label: 'Inventory' },
  { value: 'hr', label: 'HR' },
  { value: 'other', label: 'Other' }
];

function readCategory(value: string | null): NotificationCategory | undefined {
  return categoryChoices.find((choice) => choice.value === value)?.value;
}

type FailedNotificationAction =
  | { kind: 'read' | 'mute' | 'unmute'; id: string; title: string }
  | { kind: 'mark_all' };

export function NotificationsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [offset, setOffset] = useState(0);
  const inFlight = useRef(false);
  const retryingMutation = useRef(false);
  const [notice, setNotice] = useState<string>();
  const [failedAction, setFailedAction] = useState<FailedNotificationAction | null>(null);
  const [isRetryingMutation, setIsRetryingMutation] = useState(false);
  const key = notificationQueryKey(user?.id);
  const [searchParams, setSearchParams] = useSearchParams();
  const unreadOnly = searchParams.get('show') === 'unread';
  const category = readCategory(searchParams.get('type'));
  const filtered = unreadOnly || Boolean(category);
  const updateFilters = (next: { unread?: boolean; category?: NotificationCategory }) => {
    setSearchParams((current) => {
      const params = new URLSearchParams(current);
      if (next.unread) params.set('show', 'unread');
      else params.delete('show');
      if (next.category) params.set('type', next.category);
      else params.delete('type');
      return params;
    }, { replace: true });
    setOffset(0);
  };

  useEffect(() => {
    setOffset(0);
    setNotice(undefined);
    setFailedAction(null);
  }, [user?.id]);

  const list = useQuery({
    queryKey: [...key, 'list', offset, unreadOnly, category ?? ''],
    queryFn: ({ signal }) =>
      listNotifications(PAGE_SIZE, offset, signal, { unread: unreadOnly, category }),
    enabled: Boolean(user?.id)
  });

  useEffect(() => {
    if (!list.data) return;
    if (offset > 0 && offset >= list.data.total) {
      const clamped =
        list.data.total === 0 ? 0 : Math.floor((list.data.total - 1) / PAGE_SIZE) * PAGE_SIZE;
      setOffset(clamped);
    }
  }, [list.data, offset]);

  const notifications = list.isError ? [] : list.data?.items ?? [];
  const total = list.isError ? 0 : list.data?.total ?? 0;
  const isLoading = list.isPending;

  const change = useMutation({
    networkMode: 'always',
    retry: false,
    gcTime: 0,
    mutationFn: async (spec: FailedNotificationAction) => {
      switch (spec.kind) {
        case 'read':
          return markNotificationRead(spec.id);
        case 'mute':
          return muteNotification(spec.id);
        case 'unmute':
          return unmuteNotification(spec.id);
        case 'mark_all':
          return markAllNotificationsRead();
      }
    },
    onSuccess: async (_data, spec) => {
      setFailedAction(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: key }),
        queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] })
      ]);
      setNotice(
        spec.kind === 'mark_all'
          ? 'All notifications marked read.'
          : 'Notification settings updated.'
      );
    },
    onError: (_err, spec) => {
      setFailedAction(spec);
    }
  });

  const error = change.isError
    ? formatApiError(change.error, 'Unable to update notifications.')
    : list.isError
      ? formatApiError(list.error, 'Unable to load notifications.')
      : null;

  const loadNotifications = list.refetch;
  const mutate = (spec: FailedNotificationAction) => {
    if (inFlight.current || retryingMutation.current) return;
    inFlight.current = true;
    setNotice(undefined);
    setFailedAction(null);
    change.mutate(spec, {
      onSettled: () => {
        inFlight.current = false;
      }
    });
  };

  function refreshNotifications() {
    change.reset();
    setFailedAction(null);
    if (offset === 0) {
      void loadNotifications();
    } else {
      setOffset(0);
    }
  }

  async function retryFailedAction() {
    if (!failedAction || inFlight.current || retryingMutation.current) return;
    const spec = failedAction;
    retryingMutation.current = true;
    setIsRetryingMutation(true);
    setNotice(undefined);
    try {
      if (spec.kind === 'mark_all') {
        const unread = await getUnreadCount();
        if (unread === 0) {
          change.reset();
          setFailedAction(null);
          await Promise.all([
            queryClient.invalidateQueries({ queryKey: key }),
            queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] })
          ]);
          setNotice('All notifications are already marked read.');
          return;
        }
      } else {
        const currentPage = await listNotifications(PAGE_SIZE, offset, undefined, {
          unread: unreadOnly,
          category
        });
        const target = currentPage.items.find((item) => item.id === spec.id);
        if (target) {
          const alreadyApplied =
            (spec.kind === 'read' && target.is_read) ||
            (spec.kind === 'mute' && target.muted) ||
            (spec.kind === 'unmute' && !target.muted);
          if (alreadyApplied) {
            change.reset();
            setFailedAction(null);
            await Promise.all([
              queryClient.invalidateQueries({ queryKey: key }),
              queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] })
            ]);
            setNotice(
              spec.kind === 'read'
                ? `"${spec.title}" is already marked read.`
                : spec.kind === 'mute'
                  ? `"${spec.title}" is already muted.`
                  : `"${spec.title}" is already unmuted.`
            );
            return;
          }
        }
      }
    } catch {
      // If pre-retry verification fails transiently, fall through to explicit retry.
    } finally {
      retryingMutation.current = false;
      setIsRetryingMutation(false);
    }
    mutate(spec);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <PageHeader title="Notification History" actions={<PageGuide guide={accountGuides.notifications} steps={['open', 'read', 'closed']} />} />
        <div className="flex flex-wrap gap-2">
          <button
            className="inline-flex min-h-11 items-center justify-center rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-card-elevated"
            disabled={isLoading || isRetryingMutation}
            onClick={refreshNotifications}
            type="button"
          >
            Refresh
          </button>
          <button
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-card-elevated"
            disabled={isLoading || change.isPending || isRetryingMutation}
            onClick={() => mutate({ kind: 'mark_all' })}
            type="button"
          >
            <CheckCheck className="h-4 w-4" aria-hidden="true" />
            Mark all read
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <div className="inline-flex rounded-md border border-theme-border bg-theme-card p-1" role="group"
          aria-label="Show">
          {[{ unread: false, label: 'All' }, { unread: true, label: 'Unread' }].map((choice) => (
            <button key={choice.label} type="button" aria-pressed={unreadOnly === choice.unread}
              className={`min-h-11 rounded px-3 text-sm font-medium ${unreadOnly === choice.unread
                ? 'bg-brand-600 text-white' : 'text-theme-text-secondary hover:bg-theme-card-elevated'}`}
              onClick={() => updateFilters({ unread: choice.unread, category })}>
              {choice.label}
            </button>
          ))}
        </div>
        <label className="text-sm">
          Type
          <select className="form-field" value={category ?? ''}
            onChange={(event) =>
              updateFilters({ unread: unreadOnly, category: readCategory(event.target.value) })
            }>
            <option value="">All types</option>
            {categoryChoices.map((choice) => (
              <option key={choice.value} value={choice.value}>{choice.label}</option>
            ))}
          </select>
        </label>
        <span className="text-sm text-theme-text-secondary" role="status">
          {isLoading || list.isError ? '' : `${total} ${filtered ? 'matching' : 'in total'}`}
        </span>
      </div>

      {notice && (
        <p role="status" className="alert-success rounded-lg p-3 text-sm">
          {notice}
        </p>
      )}
      {error ? (
        <div
          role="alert"
          className="alert-error flex flex-wrap items-center justify-between gap-2 rounded-md px-3 py-2 text-sm"
        >
          <p>{error}</p>
          <div className="flex flex-wrap gap-3">
            {change.isError && failedAction && !list.isError ? (
              <button
                className="min-h-11 px-2 font-semibold underline"
                disabled={change.isPending || isRetryingMutation}
                onClick={() => void retryFailedAction()}
                type="button"
              >
                {isRetryingMutation ? 'Checking state…' : 'Retry update'}
              </button>
            ) : null}
            <button
              className="min-h-11 px-2 font-semibold underline"
              disabled={isLoading || isRetryingMutation}
              onClick={refreshNotifications}
              type="button"
            >
              {change.isError && !list.isError ? 'Refresh list' : 'Retry'}
            </button>
          </div>
        </div>
      ) : null}

      {isLoading ? (
        <p className="text-sm text-theme-text-secondary" role="status">
          Loading notifications…
        </p>
      ) : list.isError ? null : notifications.length === 0 ? (
        filtered ? (
          <EmptyState
            title="No notifications match"
            description={unreadOnly ? 'You have read everything that matches.' : 'Nothing of this type yet.'}
            action={<Button onClick={() => updateFilters({})}>Show all notifications</Button>}
          />
        ) : (
          <EmptyState
            description="Workflow alerts, approvals, and reminders will appear here."
            title="No notifications"
          />
        )
      ) : (
        <div className="space-y-3">
          {notifications.map((notification) => {
            const isActionable = isNotificationActionable(notification);
            const link = notificationWorkflowLink(notification);
            return (
              <article
                className="w-full rounded-lg border border-theme-border bg-theme-card p-4 text-left shadow-xs hover:bg-theme-card-elevated"
                key={notification.id}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-theme-text-primary">
                      {notification.title}
                    </p>
                    <p className="mt-1 whitespace-pre-line break-words text-sm text-theme-text-secondary">
                      {link?.message ?? notification.body}
                    </p>
                    {!isActionable && (
                      <p className="mt-2 text-xs text-theme-text-muted">No longer actionable</p>
                    )}
                    {link && (
                      <Link
                        className="mt-2 inline-flex min-h-11 items-center text-sm font-semibold text-theme-link underline"
                        to={link.to}
                      >
                        {link.label}
                      </Link>
                    )}
                    <p className="mt-2 text-xs text-theme-text-muted">
                      {formatEventTimestamp(notification.created_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusBadge
                      tone={
                        !isActionable || notification.is_read
                          ? 'neutral'
                          : notification.muted
                            ? 'warning'
                            : 'info'
                      }
                    >
                      {!isActionable
                        ? 'superseded'
                        : notification.muted
                          ? 'muted'
                          : notification.is_read
                            ? 'read'
                            : 'unread'}
                    </StatusBadge>
                    {!notification.is_read ? (
                      <button
                        aria-label={`Mark "${notification.title}" read`}
                        className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-theme-border text-theme-text-secondary hover:bg-theme-card-elevated"
                        disabled={change.isPending || isRetryingMutation}
                        onClick={() =>
                          mutate({ kind: 'read', id: notification.id, title: notification.title })
                        }
                        type="button"
                      >
                        <Check className="h-4 w-4" aria-hidden="true" />
                      </button>
                    ) : null}
                    <button
                      aria-label={
                        notification.muted
                          ? `Unmute "${notification.title}"`
                          : `Mute "${notification.title}"`
                      }
                      className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-theme-border text-theme-text-secondary hover:bg-theme-card-elevated"
                      disabled={change.isPending || isRetryingMutation}
                      onClick={() =>
                        mutate({
                          kind: notification.muted ? 'unmute' : 'mute',
                          id: notification.id,
                          title: notification.title
                        })
                      }
                      type="button"
                    >
                      {notification.muted ? (
                        <Bell className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <BellOff className="h-4 w-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {total > PAGE_SIZE ? (
        <Pagination
          label="Notification pages"
          offset={offset}
          limit={PAGE_SIZE}
          total={total}
          pending={list.isFetching}
          onOffsetChange={setOffset}
        />
      ) : null}
    </div>
  );
}
