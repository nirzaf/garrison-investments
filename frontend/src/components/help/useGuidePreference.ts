import { useCallback, useContext, useSyncExternalStore } from 'react';
import { guideHints, type GuideHintView } from '../../guidance/registry';
import { hintKey, type PreferenceState } from '../../guidance/preferences';
import type { HelpIdentity } from '../../guidance/types';
import { guidanceContext } from './guidanceContext';

export function useGuidePreference(owner?: HelpIdentity, view?: GuideHintView) {
  const store = useContext(guidanceContext)?.preferences;
  const key = owner && view ? hintKey(owner, view, guideHints[view]) : undefined;
  const subscribe = useCallback(
    (notify: () => void) =>
      store && owner && key ? store.subscribe(owner, key, notify) : () => {},
    [store, owner, key]
  );
  const read = useCallback(
    (): PreferenceState => (store && owner && key ? store.read(owner, key) : 'visible'),
    [store, owner, key]
  );
  const state = useSyncExternalStore(subscribe, read);
  return {
    state,
    dismiss: () => {
      if (owner && key) store?.dismiss(owner, key);
    }
  };
}
