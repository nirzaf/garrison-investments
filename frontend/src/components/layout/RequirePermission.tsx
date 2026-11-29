import type { ReactElement } from 'react';

import { useAuth } from '../../context/useAuth';
import { RouteUnavailable } from '../shared/RouteUnavailable';

export function RequirePermission({
  permission,
  children
}: {
  permission: string | string[];
  children: ReactElement;
}) {
  const { user } = useAuth();

  const requiredPermissions = Array.isArray(permission) ? permission : [permission];
  if (!requiredPermissions.some((required) => user?.permissions?.includes(required))) {
    return <RouteUnavailable status="forbidden" />;
  }

  return children;
}
