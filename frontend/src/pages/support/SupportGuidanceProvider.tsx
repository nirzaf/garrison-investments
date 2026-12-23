import { useMemo, type ReactNode } from 'react';

import { guidanceContext } from '../../components/help/guidanceContext';
import { useGuidanceSurface } from '../../components/help/useGuidanceSurface';

/** Contextual help for a technical session. It knows nothing about business accounts. */
export function SupportGuidanceProvider({
  operatorId,
  view,
  children
}: {
  operatorId: string;
  view: string;
  children: ReactNode;
}) {
  const surface = useGuidanceSurface(JSON.stringify([operatorId, view]));
  // The shell unmounts when the technical session ends, which also ends this identity.
  const identity = useMemo(() => {
    const owner = { namespace: 'technical-portal', ownerUserId: operatorId, generation: 'session' };
    return { owner, current: () => owner };
  }, [operatorId]);
  return (
    <guidanceContext.Provider value={{ ...identity, ...surface }}>
      {children}
    </guidanceContext.Provider>
  );
}
