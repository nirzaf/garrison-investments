import type { ReactNode } from 'react';
import { Button } from './Button';
import { EmptyState } from './EmptyState';

type View =
  | { status: 'loading' }
  | { status: 'error'; message: string; reason?: string; resolution?: string; retry?: () => void }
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
      return <div role="alert" className="alert-error flex flex-wrap items-center justify-between gap-3 rounded-lg p-4 text-sm">
        <div>
          <p>{view.message}</p>
          {view.reason && <p>{view.reason}</p>}
          {view.resolution && <p>{view.resolution}</p>}
        </div>
        {view.retry && <Button onClick={view.retry}>Retry</Button>}
      </div>;
    case 'empty':
      return <EmptyState title={view.title} description={view.message} action={view.action} />;
    case 'ready':
      return view.children;
    case 'refreshing':
      return <><p role="status" className="text-sm text-theme-text-secondary">Refreshing…</p>{view.children}</>;
    case 'stale':
      return <>
        <div className="alert-warning mb-4 flex flex-wrap items-center gap-3 rounded-lg p-3 text-sm">
          <p role="status">Stale · Last updated {new Date(view.updatedAt).toLocaleString()}</p>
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
