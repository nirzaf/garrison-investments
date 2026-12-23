import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';

import type { TooltipOwner } from './guidanceContext';

const noSignal = () => () => {};

/** Connection state and the single open tooltip, closed when the view or session changes. */
export function useGuidanceSurface(
  viewKey: string,
  onSessionEnd: (close: () => void) => () => void = noSignal
) {
  const [connection, setConnection] = useState(() => ({ online: navigator.onLine, resumedAt: 0 }));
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
  const setActiveTooltip = useCallback<TooltipOwner>((next, previous) => {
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
    const stop = onSessionEnd(close);
    return () => {
      stop();
      close();
    };
  }, [viewKey, onSessionEnd]);

  return { ...connection, viewKey, setActiveTooltip };
}
