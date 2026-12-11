import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { readSidebarCollapsed, writeSidebarCollapsed } from './sidebarPreference';

describe('sidebar preference', () => {
  beforeEach(() => {
    const values = new Map<string, string>();
    vi.stubGlobal('window', {
      localStorage: {
        getItem: (key: string) => values.get(key) ?? null,
        setItem: (key: string, value: string) => values.set(key, value),
        removeItem: (key: string) => values.delete(key)
      }
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  it('remembers the choice per user', () => {
    writeSidebarCollapsed('user-a', true);
    expect(readSidebarCollapsed('user-a')).toBe(true);
    expect(readSidebarCollapsed('user-b')).toBe(false);
    writeSidebarCollapsed('user-a', false);
    expect(readSidebarCollapsed('user-a')).toBe(false);
  });

  it('reads as expanded with no user or when storage fails', () => {
    expect(readSidebarCollapsed(undefined)).toBe(false);
    vi.stubGlobal('window', {
      localStorage: { getItem: () => { throw new Error('blocked'); } }
    });
    expect(readSidebarCollapsed('user-a')).toBe(false);
  });
});
