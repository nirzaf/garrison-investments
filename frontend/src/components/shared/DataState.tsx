import { formatEventTimestamp } from '../../businessDate';
import type { ReactNode } from 'react';
import type { NormalizedApiError } from '../../api/errors';
import { ApiErrorNotice } from './ApiErrorNotice';
import { Button } from './Button';
import { EmptyState } from './EmptyState';

type View =
  | { status: 'loading' }
  | ({ status: 'error'; retry?: () => void; pending?: boolean } & (
      | { error: NormalizedApiError }
      | { message: string; reason?: string; resolution?: string }
    ))
  | { status: 'empty'; title: string; message: string; action?: ReactNode }
  | { status: 'ready' | 'refreshing'; children: ReactNode }
  | { status: 'stale'; children: ReactNode; updatedAt: number; retry: () => void }
  | { status: 'offline' | 'forbidden' | 'notFound'; reason?: string; resolution?: string; action?: ReactNode };

const unavailable = {
  offline: ['Offline', 'This view requires a connection to the portal.'],
  forbidden: ['Access denied', 'Your account does not have access to this view.'],
  notFound: ['Not found', 'This page or record may no longer be available.']
};

export function DataState(view: View) {
  switch (view.status) {
    case 'loading':
      return <div aria-busy="true" className="min-h-24 rounded-lg border border-theme-border bg-theme-card p-4">
        <p role="status" className="text-sm text-theme-text-secondary">Loading…</p>
        <div aria-hidden="true" className="mt-4 h-3 w-2/3 rounded-full bg-theme-card-elevated" />
      </div>;
    case 'error':
      return <ApiErrorNotice error={'error' in view ? view.error : {
        code: null, message: view.message, reason: view.reason ?? '', resolution: view.resolution ?? '',
        retryable: Boolean(view.retry), fieldIssues: []
      }} pending={view.pending} actions={view.retry ? [{ label: 'Retry', onClick: view.retry, retry: true }] : []} />;
    case 'empty':
      return <EmptyState title={view.title} description={view.message} action={view.action} />;
    case 'ready':
      return view.children;
    case 'refreshing':
      return <><p role="status" className="text-sm text-theme-text-secondary">Refreshing…</p>{view.children}</>;
    case 'stale':
      return <>
        <div className="alert-warning mb-4 flex flex-wrap items-center gap-3 rounded-lg p-3 text-sm">
          <p role="status">Stale · Last updated {formatEventTimestamp(new Date(view.updatedAt))}</p>
          <Button onClick={view.retry}>Retry</Button>
        </div>
        {view.children}
      </>;
    default: {
      const [title, description] = unavailable[view.status];
      return <EmptyState title={title} description={[view.reason ?? description, view.resolution].filter(Boolean).join(' ')} action={view.action} />;
    }
  }
}
