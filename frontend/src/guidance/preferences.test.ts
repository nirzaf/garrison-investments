import { describe, expect, it, vi } from 'vitest';
import { createPreferenceStore, hintKey } from './preferences';

const owner = { ownerUserId: 'synthetic-a', namespace: 'test origin and API', generation: 'one' };
const hint = { id: 'first-project', revision: 1 };
const key = hintKey(owner, 'dailyReports', hint);

function fixtures() {
  const entries = new Map<string, string>();
  const events = new Set<(changed: string | null) => void>();
  const storage = {
    getItem: vi.fn((name: string) => entries.get(name) ?? null),
    setItem: vi.fn((name: string, value: string) => {
      entries.set(name, value);
    })
  };
  const active = { scope: owner };
  const options = {
    storage: () => storage,
    current: () => active.scope,
    listen: (notify: (changed: string | null) => void) => {
      events.add(notify);
      return () => {
        events.delete(notify);
      };
    }
  };
  return { store: createPreferenceStore(options), options, entries, events, storage, active };
}

describe('hint dismissal', () => {
  it('persists only a marker, independently of other hints and sessions', () => {
    const { store, options, entries, active } = fixtures();
    const materials = hintKey(owner, 'materialRequest', hint);
    store.dismiss(owner, key);
    store.dismiss(owner, materials);
    expect(Object.fromEntries(entries)).toEqual({
      [key]: '{"version":1,"dismissed":true}',
      [materials]: '{"version":1,"dismissed":true}'
    });
    active.scope = { ...owner, generation: 'two' };
    const reload = createPreferenceStore(options);
    expect(reload.read(active.scope, key)).toBe('dismissed');
    expect(hintKey(active.scope, 'dailyReports', hint)).toBe(key);
    expect(
      reload.read(active.scope, hintKey(active.scope, 'dailyReports', { ...hint, revision: 2 }))
    ).toBe('visible');
    active.scope = { ...owner, ownerUserId: 'synthetic-b' };
    expect(reload.read(active.scope, hintKey(active.scope, 'dailyReports', hint))).toBe('visible');
    active.scope = { ...owner, namespace: 'other environment' };
    expect(reload.read(active.scope, hintKey(active.scope, 'dailyReports', hint))).toBe('visible');
  });

  it('notifies the matching same-tab and storage-event subscribers and ignores a departed session', () => {
    const { store, events, active, storage } = fixtures();
    const notify = vi.fn();
    const stop = store.subscribe(owner, key, notify);
    store.dismiss(owner, key);
    expect(notify).toHaveBeenCalledTimes(1);
    events.forEach((event) => event('other-key'));
    expect(notify).toHaveBeenCalledTimes(1);
    events.forEach((event) => event(key));
    expect(notify).toHaveBeenCalledTimes(2);
    active.scope = { ...owner, generation: 'departed' };
    events.forEach((event) => event(key));
    store.dismiss(owner, key);
    expect(store.read(owner, key)).toBe('visible');
    expect(storage.setItem).toHaveBeenCalledTimes(1);
    expect(notify).toHaveBeenCalledTimes(2);
    stop();
    expect(events.size).toBe(0);
  });

  it.each([
    '{',
    'x'.repeat(97),
    '{"version":2,"dismissed":true}',
    '[]',
    '{"version":1,"dismissed":true,"extra":true}'
  ])('ignores malformed or unsupported marker %s', (raw) => {
    const { store, entries } = fixtures();
    entries.set(key, raw);
    expect(store.read(owner, key)).toBe('visible');
  });

  it('uses page-lifetime dismissal for blocked reads and quota errors', () => {
    const { store, storage, options } = fixtures();
    storage.getItem.mockImplementationOnce(() => {
      throw new DOMException('', 'SecurityError');
    });
    expect(store.read(owner, key)).toBe('unavailable');
    storage.setItem.mockImplementationOnce(() => {
      throw new DOMException('', 'QuotaExceededError');
    });
    store.dismiss(owner, key);
    expect(store.read(owner, key)).toBe('temporary');
    expect(createPreferenceStore(options).read(owner, key)).toBe('visible');
  });
});
