import { useEffect, useState } from 'react';
import { flushPhotoQueue, listenForSyncMessages } from '../../api/offlineQueue';

type Connection = 'checking' | 'connected' | 'offline' | 'server_unavailable';

const messages: Record<Connection, string> = {
  checking: 'Checking connection…',
  connected: '',
  offline: 'Offline — eligible drafts can be saved on this device',
  server_unavailable: 'Portal temporarily unavailable'
};

export function OfflineIndicator({ scope }: { scope?: string }) {
  const [connection, setConnection] = useState<Connection>(() =>
    typeof navigator === 'undefined' || navigator.onLine ? 'checking' : 'offline'
  );

  useEffect(() => {
    let state: Connection = navigator.onLine ? 'checking' : 'offline';
    let probe: { controller: AbortController; timer: number } | undefined;
    let failures = 0;
    setConnection(state);

    const transition = (next: Connection) => {
      if (state === next) return;
      state = next;
      setConnection(next);
      if (next === 'connected') void flushPhotoQueue().catch(() => {});
    };

    const abortProbe = () => {
      const previous = probe;
      probe = undefined;
      if (previous) {
        window.clearTimeout(previous.timer);
        previous.controller.abort();
      }
    };

    const check = async () => {
      if (probe || !navigator.onLine || document.visibilityState !== 'visible') return;
      const current = new AbortController();
      const timer = window.setTimeout(() => current.abort(), 3_000);
      const attempt = { controller: current, timer };
      probe = attempt;
      const isCurrent = () => probe === attempt && navigator.onLine
        && document.visibilityState === 'visible';
      try {
        const response = await fetch('/health/readiness', { cache: 'no-store', redirect: 'manual', signal: current.signal });
        const body: unknown = response.ok ? await response.json().catch(() => null) : null;
        if (!isCurrent()) return;
        if (current.signal.aborted) throw new Error('Readiness timed out');
        failures = 0;
        transition(body && typeof body === 'object' && 'status' in body && body.status === 'ready'
          && 'database' in body && body.database === 'connected'
          ? 'connected' : 'server_unavailable');
      } catch {
        if (!isCurrent()) return;
        failures += 1;
        if (state !== 'connected' || failures >= 2) transition('server_unavailable');
      } finally {
        window.clearTimeout(timer);
        if (probe === attempt) probe = undefined;
      }
    };

    const online = () => {
      abortProbe();
      failures = 0;
      transition('checking');
      void check();
    };
    const offline = () => {
      abortProbe();
      transition('offline');
    };
    const visibility = () => {
      if (document.visibilityState === 'visible') void check();
      else abortProbe();
    };
    const unsubscribe = listenForSyncMessages();
    window.addEventListener('online', online);
    window.addEventListener('offline', offline);
    document.addEventListener('visibilitychange', visibility);
    const interval = window.setInterval(() => void check(), 15_000);
    void check();

    return () => {
      abortProbe();
      unsubscribe();
      window.clearInterval(interval);
      window.removeEventListener('online', online);
      window.removeEventListener('offline', offline);
      document.removeEventListener('visibilitychange', visibility);
    };
  }, [scope]);

  return (
    <div role="status">
      {connection !== 'connected' && (
        <p className={`border-b px-4 py-2 text-center text-sm font-medium ${connection === 'checking'
          ? 'alert-info border-theme-status-info-border' : 'alert-warning border-theme-status-warning-border'}`}>
          {messages[connection]}
        </p>
      )}
    </div>
  );
}
