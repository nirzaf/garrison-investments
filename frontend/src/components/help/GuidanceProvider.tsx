import type { ReactNode } from 'react';
import { useLocation } from 'react-router-dom';

import {
  getBrowserSession,
  OFFLINE_NAMESPACE,
  onBrowserSessionCleared
} from '../../api/browserSession';
import { useAuth } from '../../context/useAuth';
import { createPreferenceStore } from '../../guidance/preferences';
import { guidanceContext } from './guidanceContext';
import { useGuidanceSurface } from './useGuidanceSurface';

const current = () => getBrowserSession()?.scope;
const preferences = createPreferenceStore({
  storage: () => window.localStorage,
  current,
  listen: (change) => {
    const listener = (event: StorageEvent) => change(event.key);
    window.addEventListener('storage', listener);
    return () => window.removeEventListener('storage', listener);
  }
});

export function GuidanceProvider({ children }: { children: ReactNode }) {
  const { user, isAuthenticated } = useAuth();
  const { pathname, search } = useLocation();
  const scope = current();
  const owner =
    isAuthenticated && scope?.ownerUserId === user?.id && scope?.namespace === OFFLINE_NAMESPACE
      ? scope
      : undefined;
  const surface = useGuidanceSurface(
    JSON.stringify([owner?.generation, owner?.ownerUserId, pathname, search]),
    onBrowserSessionCleared
  );

  return (
    <guidanceContext.Provider value={{ owner, current, preferences, ...surface }}>
      {children}
    </guidanceContext.Provider>
  );
}
