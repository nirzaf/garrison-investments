import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';

import {
  changePassword as changePasswordRequest,
  getMe,
  login as loginRequest,
  logout as logoutRequest,
  refreshBusinessClock,
  refreshSession,
  verifyOtp as verifyOtpRequest,
  type AuthUser
} from '../api/auth';
import { clearBusinessClock } from '../businessDate';
import {
  clearBrowserSession,
  getBrowserSession,
  isActiveOfflineScope,
  listenForSessionChanges,
  notifySessionChange,
  OFFLINE_NAMESPACE,
  onBrowserSessionCleared,
  startBrowserSession,
  withSessionLock,
  type SessionEndReason
} from '../api/browserSession';
import { readOfflineSession, writeOfflineSession, type OfflineSession } from '../api/offlineDb';
import { AuthContext, type AuthContextValue, type LoginResult } from './auth-context';

const refreshRetryDelaysMs = [300, 900];

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function getResponseStatus(error: unknown): number | undefined {
  if (typeof error !== 'object' || error === null || !('response' in error)) {
    return undefined;
  }
  return (error as { response?: { status?: number } }).response?.status;
}

async function refreshSessionWithRetry() {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      return await refreshSession();
    } catch (error) {
      const status = getResponseStatus(error);
      const isTerminalAuthFailure = status === 401 || status === 403;
      const isNonRetryableClientFailure = status !== undefined && status < 500;
      const hasAttemptsRemaining = attempt < refreshRetryDelaysMs.length;
      if (isTerminalAuthFailure || isNonRetryableClientFailure || !hasAttemptsRemaining) {
        throw error;
      }
      await delay(refreshRetryDelaysMs[attempt]);
    }
  }
  throw new Error('Session refresh failed');
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionEndReason, setSessionEndReason] = useState<SessionEndReason>();
  const queryClient = useQueryClient();

  const resetSessionView = useCallback((reason?: SessionEndReason) => {
    void queryClient.cancelQueries();
    queryClient.clear();
    clearBusinessClock();
    setUser(null);
    setSessionEndReason(reason);
  }, [queryClient]);

  useEffect(() => {
    let active = true;
    const unsubscribe = onBrowserSessionCleared(resetSessionView);
    const stopListening = listenForSessionChanges();
    void withSessionLock(async () => {
      const previous = await readOfflineSession(OFFLINE_NAMESPACE);
      if (!active || previous?.state === 'signed-out') return;
      const restored = await refreshSessionWithRetry();
      if (!active) return;
      const sameOwner = previous?.state === 'active' && previous.ownerUserId === restored.user.id;
      const scope: OfflineSession = sameOwner
        ? previous
        : {
            namespace: OFFLINE_NAMESPACE,
            ownerUserId: restored.user.id,
            generation: crypto.randomUUID(),
            state: 'active'
          };
      if (!sameOwner) {
        const applied = await writeOfflineSession(scope, previous?.generation ?? null);
        if (!applied || !active) return;
        notifySessionChange();
      } else if (!(await isActiveOfflineScope(scope))) {
        return;
      }
      if (!active) return;
      startBrowserSession(scope, restored.access_token, setUser);
      await refreshBusinessClock(scope).catch(() => undefined);
      setSessionEndReason(undefined);
      setUser(restored.user);
    })
      .catch(() => {
        if (active) clearBrowserSession();
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
      stopListening();
      unsubscribe();
    };
  }, [resetSessionView]);

  // An older session may predate the site-worker grant. Only a current server
  // response can restore it. Never infer access from the role or a personal HR link.
  const checkWorkforceAccess = user?.role === 'administrative_executive' &&
    !user.permissions?.includes('hr:site_workers:read');
  useEffect(() => {
    if (!checkWorkforceAccess) return;
    const session = getBrowserSession();
    if (!session || session.scope.ownerUserId !== user?.id) return;
    const token = session.accessToken;
    let active = true;
    void getMe(session.scope).then((fresh) => {
      if (active && getBrowserSession() === session && !session.controller.signal.aborted &&
          session.accessToken === token && fresh.id === session.scope.ownerUserId) {
        setUser(fresh);
      }
    }).catch(() => {
      // Keep the existing restrictions if the permission check is unavailable.
    });
    return () => { active = false; };
  }, [checkWorkforceAccess, user?.id]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    let pending = false;
    const refreshClock = () => {
      if (!active || pending || document.visibilityState === 'hidden') return;
      const session = getBrowserSession();
      if (!session || session.scope.ownerUserId !== user.id) return;
      pending = true;
      void refreshBusinessClock(session.scope)
        .catch(() => undefined)
        .finally(() => {
          pending = false;
        });
    };
    window.addEventListener('online', refreshClock);
    window.addEventListener('pageshow', refreshClock);
    document.addEventListener('visibilitychange', refreshClock);
    const interval = window.setInterval(refreshClock, 5 * 60 * 1000);
    return () => {
      active = false;
      window.removeEventListener('online', refreshClock);
      window.removeEventListener('pageshow', refreshClock);
      document.removeEventListener('visibilitychange', refreshClock);
      window.clearInterval(interval);
    };
  }, [user]);

  const login = useCallback(async (email: string, password: string): Promise<LoginResult> => {
    const challenge = await loginRequest(email, password);
    return {
      challengeId: challenge.challenge_id,
      expiresAt: challenge.expires_at,
      devOtp: challenge.dev_otp
    };
  }, []);

  const verifyOtp = useCallback(
    async (challengeId: string, otp: string): Promise<void> => {
      await withSessionLock(async () => {
        // Verify the browser can open the durable session store before consuming the OTP.
        await readOfflineSession(OFFLINE_NAMESPACE);
        const verified = await verifyOtpRequest(challengeId, otp);
        const scope: OfflineSession = {
          namespace: OFFLINE_NAMESPACE,
          ownerUserId: verified.user.id,
          generation: crypto.randomUUID(),
          state: 'active'
        };
        await writeOfflineSession(scope);
        clearBrowserSession();
        resetSessionView();
        startBrowserSession(scope, verified.access_token, setUser);
        await refreshBusinessClock(scope).catch(() => undefined);
        setSessionEndReason(undefined);
        setUser(verified.user);
        notifySessionChange();
      });
    },
    [resetSessionView]
  );

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string): Promise<void> => {
      const departing = getBrowserSession();
      await changePasswordRequest(currentPassword, newPassword);
      if (!departing) return;
      clearBrowserSession(departing);
      // Invalidate the browser generation while retaining the account's queued work.
      const suspended: OfflineSession = {
        ...departing.scope,
        generation: crypto.randomUUID(),
        state: 'suspended'
      };
      if (await writeOfflineSession(suspended, departing.scope.generation).catch(() => false)) {
        notifySessionChange();
      }
    },
    []
  );

  const logout = useCallback(async (): Promise<void> => {
    const departing = getBrowserSession();
    if (
      !departing ||
      !window.confirm(
        'Sign out and clear this account’s local drafts and queued uploads? Unsynced work will be lost.'
      )
    )
      return;

    departing.controller.abort();
    const signedOut: OfflineSession = {
      ...departing.scope,
      generation: crypto.randomUUID(),
      state: 'signed-out'
    };
    const applied = await writeOfflineSession(
      signedOut,
      departing.scope.generation,
      departing.scope
    );
    clearBrowserSession(departing, 'logout');
    if (!applied) return;
    notifySessionChange();
    await withSessionLock(async () => {
      const current = await readOfflineSession(OFFLINE_NAMESPACE);
      if (current?.generation === signedOut.generation) {
        // Network failure cannot undo local sign-out or permit automatic cookie refresh.
        await logoutRequest().catch(() => {});
      }
    });
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isLoading,
      sessionEndReason,
      login,
      verifyOtp,
      changePassword,
      logout
    }),
    [changePassword, isLoading, login, logout, sessionEndReason, user, verifyOtp]
  );

  return (
    <AuthContext.Provider key={getBrowserSession()?.scope.generation ?? 'signed-out'} value={value}>
      {children}
    </AuthContext.Provider>
  );
}
