import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router-dom';

import {
  getBrowserSession,
  OFFLINE_NAMESPACE,
  onBrowserSessionCleared
} from '../../api/browserSession';
import { useAuth } from '../../context/useAuth';
import { guidanceContext } from './guidanceContext';
import './help.css';

export function GuidanceProvider({ children }: { children: ReactNode }) {
  const { user, isAuthenticated } = useAuth();
  const { pathname, search } = useLocation();
  const [connection, setConnection] = useState(() => ({ online: navigator.onLine, resumedAt: 0 }));
  const scope = getBrowserSession()?.scope;
  const owner =
    isAuthenticated && scope?.ownerUserId === user?.id && scope?.namespace === OFFLINE_NAMESPACE
      ? scope
      : undefined;
  const viewKey = JSON.stringify([owner?.generation, owner?.ownerUserId, pathname, search]);
  const activeTooltip = useRef<(() => void) | null>(null);
  useEffect(() => {
    const update = () =>
      setConnection((previous) => ({
        online: navigator.onLine,
        resumedAt: navigator.onLine ? Date.now() : previous.resumedAt
      }));
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
    };
  }, []);
  const setActiveTooltip = useCallback((next: (() => void) | null, previous?: () => void) => {
    const active = activeTooltip.current;
    if (previous && active !== previous) return;
    activeTooltip.current = next;
    if (next && active !== next) active?.();
  }, []);

  useLayoutEffect(() => {
    const close = () => {
      const active = activeTooltip.current;
      activeTooltip.current = null;
      active?.();
    };
    const stop = onBrowserSessionCleared(close);
    return () => {
      stop();
      close();
    };
  }, [viewKey]);

  return (
    <guidanceContext.Provider value={{ owner, ...connection, viewKey, setActiveTooltip }}>
      {children}
    </guidanceContext.Provider>
  );
}
