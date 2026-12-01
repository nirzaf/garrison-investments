import { createContext, useContext } from 'react';
import { getBrowserSession } from '../../api/browserSession';
import { createPreferenceStore } from '../../guidance/preferences';
import type { HelpIdentity } from '../../guidance/types';

export const guidanceContext = createContext<{
  owner?: HelpIdentity;
  online: boolean;
  resumedAt: number;
  viewKey: string;
  setActiveTooltip: (next: (() => void) | null, previous?: () => void) => void;
} | null>(null);

export function useGuidance(authorized: boolean) {
  const portal = useContext(guidanceContext);
  return {
    portal,
    eligibility: {
      owner: portal?.owner,
      current: getBrowserSession()?.scope,
      authorized,
      online: portal?.online ?? false
    }
  };
}

export const guidePreferences = createPreferenceStore({
  storage: () => window.localStorage,
  current: () => getBrowserSession()?.scope,
  listen: (change) => {
    const listener = (event: StorageEvent) => change(event.key);
    window.addEventListener('storage', listener);
    return () => window.removeEventListener('storage', listener);
  }
});
