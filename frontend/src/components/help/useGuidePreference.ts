import { useCallback, useSyncExternalStore } from 'react';
import { guideHints, type GuideHintView } from '../../guidance/registry';
import { hintKey, type PreferenceState } from '../../guidance/preferences';
import type { HelpIdentity } from '../../guidance/types';
import { guidePreferences } from './guidanceContext';

export function useGuidePreference(owner?: HelpIdentity, view?: GuideHintView) {
  const key = owner && view ? hintKey(owner, view, guideHints[view]) : undefined;
  const subscribe = useCallback(
    (notify: () => void) =>
      owner && key ? guidePreferences.subscribe(owner, key, notify) : () => {},
    [owner, key]
  );
  const read = useCallback(
    (): PreferenceState => (owner && key ? guidePreferences.read(owner, key) : 'visible'),
    [owner, key]
  );
  const state = useSyncExternalStore(subscribe, read);
  return {
    state,
    dismiss: () => {
      if (owner && key) guidePreferences.dismiss(owner, key);
    }
  };
}
