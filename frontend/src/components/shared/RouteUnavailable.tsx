import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { DataState } from './DataState';

export function RouteUnavailable({ status, reason, resolution, action }: {
  status: 'forbidden' | 'notFound';
  reason?: string;
  resolution?: string;
  action?: ReactNode;
}) {
  return <DataState status={status} reason={reason} resolution={resolution} action={action ?? (
    <Link className="button-secondary text-theme-link" to="/dashboard">Back to Dashboard</Link>
  )} />;
}
