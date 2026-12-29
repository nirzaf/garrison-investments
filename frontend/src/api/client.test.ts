import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { clearBrowserSession, getBrowserSession, startBrowserSession } from './browserSession';
import { apiClient, sessionRequestConfig } from './client';

vi.mock('./offlineDb', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./offlineDb')>();
  return {
    ...actual,
    readOfflineSession: vi.fn(async () => {
      const current = getBrowserSession();
      return current ? { ...current.scope, state: 'active' } : undefined;
    }),
    writeOfflineSession: vi.fn(async () => false)
  };
});

const scope = { namespace: 'app-and-api-a', ownerUserId: 'owner-a', generation: 'session-a' };

const originalAdapter = apiClient.defaults.adapter;

function response(
  config: InternalAxiosRequestConfig,
  status: number,
  data: unknown
): AxiosResponse {
  return { config, status, statusText: String(status), headers: {}, data };
}

function unauthorized(config: InternalAxiosRequestConfig, errorCode: string): never {
  throw new AxiosError(
    'Unauthorized',
    AxiosError.ERR_BAD_REQUEST,
    config,
    undefined,
    response(config, 401, { error_code: errorCode })
  );
}

afterEach(() => {
  apiClient.defaults.adapter = originalAdapter;
  clearBrowserSession();
});

describe('API client authentication and retries', () => {
  it.each([
    ['/auth/login', 'LOGIN_FAILED'],
    ['/auth/verify-otp', 'OTP_FAILED'],
    ['/auth/password-reset/confirm', 'PASSWORD_RESET_FAILED']
  ])('preserves the %s error without refreshing the session', async (path, code) => {
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) =>
      unauthorized(config, config.url === path ? code : 'REFRESH_FAILED')
    );
    apiClient.defaults.adapter = adapter;

    await expect(apiClient.post(path)).rejects.toMatchObject({
      response: { status: 401, data: { error_code: code } }
    });
    expect(adapter.mock.calls.map(([config]) => config.url)).toEqual([path]);
  });

  it('refreshes once for simultaneous expired protected requests and retries with the new token', async () => {
    const refreshed = vi.fn();
    const user = { id: scope.ownerUserId, permissions: ['hr:site_workers:read'] };
    startBrowserSession(scope, 'expired', refreshed);
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
      if (config.url === '/auth/refresh') {
        return response(config, 200, { access_token: 'renewed', user });
      }
      if (config.headers.Authorization !== 'Bearer renewed') unauthorized(config, 'EXPIRED');
      return response(config, 200, config.url);
    });
    apiClient.defaults.adapter = adapter;

    const results = await Promise.all([apiClient.get('/reports'), apiClient.get('/projects')]);
    expect(results.map(({ data }) => data)).toEqual(['/reports', '/projects']);
    const paths = adapter.mock.calls.map(([config]) => config.url);
    expect(paths.filter((path) => path === '/auth/refresh')).toHaveLength(1);
    expect(refreshed).toHaveBeenCalledExactlyOnceWith(user);
    expect(paths.filter((path) => path === '/reports')).toHaveLength(2);
    expect(paths.filter((path) => path === '/projects')).toHaveLength(2);
  });

  it('discards a refresh response for a different account and does not replay the write', async () => {
    const refreshed = vi.fn();
    startBrowserSession(scope, 'expired', refreshed);
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
      if (config.url === '/auth/refresh') {
        return response(config, 200, { access_token: 'other-token', user: { id: 'owner-b' } });
      }
      unauthorized(config, 'EXPIRED');
    });
    apiClient.defaults.adapter = adapter;

    await expect(apiClient.post('/reports', {}, sessionRequestConfig(scope))).rejects.toMatchObject(
      {
        code: AxiosError.ERR_CANCELED
      }
    );
    expect(adapter.mock.calls.map(([config]) => config.url)).toEqual(['/reports', '/auth/refresh']);
    expect(refreshed).not.toHaveBeenCalled();
    expect(getBrowserSession()).toBeNull();
  });

  it('rejects a deferred write from an earlier session before sending it', async () => {
    startBrowserSession({ ...scope, generation: 'session-b' }, 'current');
    const adapter = vi.fn();
    apiClient.defaults.adapter = adapter;

    await expect(apiClient.post('/reports', {}, sessionRequestConfig(scope))).rejects.toMatchObject(
      {
        code: AxiosError.ERR_CANCELED
      }
    );
    expect(adapter).not.toHaveBeenCalled();
  });

  it.each(['/dashboard/birthdays', '/dashboard/anniversaries'])(
    'discards a late %s response after switching accounts',
    async (path) => {
      startBrowserSession(scope, 'account-a');
      let release!: () => void;
      let started!: () => void;
      const delayed = new Promise<void>((resolve) => {
        release = resolve;
      });
      const requested = new Promise<void>((resolve) => {
        started = resolve;
      });
      const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
        const departing = config.headers.Authorization === 'Bearer account-a';
        if (departing) {
          started();
          await delayed;
        }
        return response(config, 200, {
          items: [
            {
              name: departing ? 'Synthetic prior account' : 'Synthetic current account',
              day: 1,
              month: 3
            }
          ],
          total: 1,
          offset: 0,
          limit: 25
        });
      });
      apiClient.defaults.adapter = adapter;

      const pending = apiClient.get(path);
      const discarded = expect(pending).rejects.toMatchObject({ code: AxiosError.ERR_CANCELED });
      await requested;
      startBrowserSession(
        { ...scope, ownerUserId: 'owner-b', generation: 'session-b' },
        'account-b'
      );
      release();
      await discarded;
      expect(adapter.mock.calls[0][0].signal?.aborted).toBe(true);
      expect((await apiClient.get(path)).data.items).toEqual([
        { name: 'Synthetic current account', day: 1, month: 3 }
      ]);
      expect(adapter.mock.calls.map(([config]) => config.headers.Authorization)).toEqual([
        'Bearer account-a',
        'Bearer account-b'
      ]);
    }
  );

  it('does not retry a payment write when the server response is lost', async () => {
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
      throw new AxiosError('Connection lost', AxiosError.ERR_NETWORK, config);
    });
    apiClient.defaults.adapter = adapter;

    await expect(apiClient.post('/finance/invoices/test/payments')).rejects.toMatchObject({
      code: AxiosError.ERR_NETWORK
    });
    expect(adapter).toHaveBeenCalledTimes(1);
  });

  it('cancels a quotation request without ending the active session', async () => {
    startBrowserSession(scope, 'account-a');
    const caller = new AbortController();
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => {
      caller.abort();
      expect(config.signal?.aborted).toBe(true);
      return response(config, 200, { items: [] });
    });
    apiClient.defaults.adapter = adapter;

    await expect(apiClient.get('/quotations', { signal: caller.signal })).rejects.toMatchObject({
      code: AxiosError.ERR_CANCELED
    });
    expect(getBrowserSession()?.controller.signal.aborted).toBe(false);
  });
});
