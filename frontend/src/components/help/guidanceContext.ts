import { createContext, useContext } from 'react';

import type { createPreferenceStore } from '../../guidance/preferences';
import type { HelpIdentity } from '../../guidance/types';

export type TooltipOwner = (next: (() => void) | null, previous?: () => void) => void;

/** Each portal supplies its own signed-in identity, so this file imports neither one. */
export const guidanceContext = createContext<{
  owner?: HelpIdentity;
  /** Reads the live session, which can end before the owner re-renders. */
  current: () => HelpIdentity | undefined;
  preferences?: ReturnType<typeof createPreferenceStore>;
  online: boolean;
  resumedAt: number;
  viewKey: string;
  setActiveTooltip: TooltipOwner;
} | null>(null);

export function useGuidance(authorized: boolean) {
  const portal = useContext(guidanceContext);
  return {
    portal,
    eligibility: {
      owner: portal?.owner,
      current: portal?.current(),
      authorized,
      online: portal?.online ?? false
    }
  };
}
