import { sameScope } from '../api/offlineScope';
import type { HelpIdentity } from './types';

export type PreferenceState = 'visible' | 'dismissed' | 'temporary' | 'unavailable';
const marker = '{"version":1,"dismissed":true}';
type Hint = { id: string; revision: number };

export function hintKey(owner: HelpIdentity, view: string, hint: Hint): string {
  return [ownerPrefix(owner), view, hint.id, hint.revision].join(':');
}

function ownerPrefix(owner: HelpIdentity) {
  return [
    'garrisons',
    'guidance',
    encodeURIComponent(owner.namespace),
    'business',
    encodeURIComponent(owner.ownerUserId)
  ].join(':');
}

function isDismissed(raw: string | null): boolean {
  if (raw === null || raw.length > 96) return false;
  try {
    const parsed: unknown = JSON.parse(raw);
    return Boolean(
      parsed &&
      typeof parsed === 'object' &&
      Object.keys(parsed).length === 2 &&
      'version' in parsed &&
      parsed.version === 1 &&
      'dismissed' in parsed &&
      parsed.dismissed === true
    );
  } catch {
    return false;
  }
}

export function createPreferenceStore({
  storage,
  current,
  listen
}: {
  storage: () => Pick<Storage, 'getItem' | 'setItem'>;
  current: () => HelpIdentity | undefined;
  listen: (callback: (key: string | null) => void) => () => void;
}) {
  const temporary = new Set<string>();
  const subscribers = new Map<string, Set<() => void>>();
  const active = (owner: HelpIdentity, key: string) =>
    key.startsWith(`${ownerPrefix(owner)}:`) && sameScope(current(), owner);

  return {
    read(owner: HelpIdentity, key: string): PreferenceState {
      if (!active(owner, key)) return 'visible';
      if (temporary.has(key)) return 'temporary';
      try {
        return isDismissed(storage().getItem(key)) ? 'dismissed' : 'visible';
      } catch {
        return 'unavailable';
      }
    },
    dismiss(owner: HelpIdentity, key: string): void {
      if (!active(owner, key)) return;
      try {
        storage().setItem(key, marker);
        temporary.delete(key);
      } catch {
        temporary.add(key);
        if (temporary.size > 64) temporary.delete(temporary.values().next().value!);
      }
      subscribers.get(key)?.forEach((notify) => notify());
    },
    subscribe(owner: HelpIdentity, key: string, notify: () => void): () => void {
      const update = () => {
        if (active(owner, key)) notify();
      };
      const group = subscribers.get(key) ?? new Set<() => void>();
      group.add(update);
      subscribers.set(key, group);
      const stop = listen((changed) => {
        if (changed === key) update();
      });
      return () => {
        stop();
        group.delete(update);
        if (!group.size) subscribers.delete(key);
      };
    }
  };
}
