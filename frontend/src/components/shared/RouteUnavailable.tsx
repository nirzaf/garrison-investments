import { Link } from 'react-router-dom';
import { DataState } from './DataState';

export function RouteUnavailable({ status }: { status: 'forbidden' | 'notFound' }) {
  return <DataState status={status} action={
    <Link className="button-secondary text-theme-link" to="/dashboard">Back to Dashboard</Link>
  } />;
}
