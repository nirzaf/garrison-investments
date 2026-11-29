import { Bell, BellOff, Check, CheckCheck } from 'lucide-react';
import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../../context/useAuth';
import { formatApiError } from '../../api/errors';
import { PageHeader } from '../../components/shared/PageHeader';
import { Link } from 'react-router-dom';

import {
  listNotifications,
  notificationQueryKey,
  markAllNotificationsRead,
  markNotificationRead,
  muteNotification,
  unmuteNotification
} from '../../api/notifications';
import { EmptyState } from '../../components/shared/EmptyState';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { isNotificationActionable, notificationWorkflowLink } from './workflowLinks';

const PAGE_SIZE = 100;

export function NotificationsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [offset, setOffset] = useState(0);
  const inFlight = useRef(false);
  const [notice, setNotice] = useState<string>();
  const key = notificationQueryKey(user?.id);
  const list = useQuery({
    queryKey: [...key, 'list', offset],
    queryFn: ({ signal }) => listNotifications(PAGE_SIZE, offset, signal),
    enabled: Boolean(user?.id)
  });
  const notifications = list.isError ? [] : list.data?.items ?? [];
  const total = list.isError ? 0 : list.data?.total ?? 0;
  const isLoading = list.isPending;
  const change = useMutation({
    networkMode: 'always',
    retry: false,
    gcTime: 0,
    mutationFn: async (action: () => Promise<unknown>) => { await action(); },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: key });
      setNotice('Notification settings updated.');
    }
  });
  const error = change.isError
    ? formatApiError(change.error, 'Unable to update notifications.')
    : list.isError ? formatApiError(list.error, 'Unable to load notifications.') : null;
  const loadNotifications = list.refetch;
  const mutate = (action: () => Promise<unknown>) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setNotice(undefined);
    change.mutate(action, { onSettled: () => { inFlight.current = false; } });
  };

  function refreshNotifications() {
    if (offset === 0) {
      void loadNotifications();
    } else {
      setOffset(0);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <PageHeader title="Notification History" />
        <div className="flex flex-wrap gap-2">
          <button
            className="inline-flex min-h-10 items-center justify-center rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-card-elevated"
            disabled={isLoading}
            onClick={refreshNotifications}
            type="button"
          >
            Refresh
          </button>
          <button
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-card-elevated"
            disabled={isLoading || change.isPending}
            onClick={() => mutate(markAllNotificationsRead)}
            type="button"
          >
            <CheckCheck className="h-4 w-4" />
            Mark all read
          </button>
        </div>
      </div>

      {notice && <p role="status" className="alert-success rounded-lg p-3 text-sm">{notice}</p>}
      {error ? (
        <div role="alert" className="alert-error flex flex-wrap items-center justify-between gap-2 rounded-md px-3 py-2 text-sm">
          <p>{error}</p>
          <button className="font-semibold underline" onClick={refreshNotifications} type="button">
            Retry
          </button>
        </div>
      ) : null}

      {isLoading ? (
        <p className="text-sm text-theme-text-secondary" role="status">
          Loading notifications…
        </p>
      ) : list.isError ? null : notifications.length === 0 ? (
        <EmptyState
          description="Workflow alerts, approvals, and reminders will appear here."
          title="No notifications"
        />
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
                        className="mt-2 inline-block text-sm font-semibold text-brand-600 underline"
                        to={link.to}
                      >
                        {link.label}
                      </Link>
                    )}
                    <p className="mt-2 text-xs text-theme-text-muted">
                      {new Date(notification.created_at).toLocaleString()}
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
                        aria-label="Mark notification read"
                        className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-theme-border text-theme-text-secondary hover:bg-theme-card-elevated"
                        disabled={change.isPending}
                        onClick={() => mutate(() => markNotificationRead(notification.id))}
                        type="button"
                      >
                        <Check className="h-4 w-4" />
                      </button>
                    ) : null}
                    <button
                      aria-label={notification.muted ? 'Unmute notification' : 'Mute notification'}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-theme-border text-theme-text-secondary hover:bg-theme-card-elevated"
                      disabled={change.isPending}
                      onClick={() => mutate(() => notification.muted ? unmuteNotification(notification.id) : muteNotification(notification.id))}
                      type="button"
                    >
                      {notification.muted ? (
                        <Bell className="h-4 w-4" />
                      ) : (
                        <BellOff className="h-4 w-4" />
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
        <nav aria-label="Notification pages" className="flex items-center justify-between gap-3">
          <button
            className="rounded-md border border-theme-border px-3 py-2 text-sm font-semibold disabled:opacity-50"
            disabled={isLoading || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            type="button"
          >
            Newer
          </button>
          <p className="text-sm text-theme-text-secondary">
            {offset + 1}–{Math.min(offset + notifications.length, total)} of {total}
          </p>
          <button
            className="rounded-md border border-theme-border px-3 py-2 text-sm font-semibold disabled:opacity-50"
            disabled={isLoading || offset + PAGE_SIZE >= total}
            onClick={() => setOffset(offset + PAGE_SIZE)}
            type="button"
          >
            Older
          </button>
        </nav>
      ) : null}
    </div>
  );
}
