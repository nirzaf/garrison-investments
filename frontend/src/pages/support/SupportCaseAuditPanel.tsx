import { formatEventTimestamp } from '../../businessDate';
import { useEffect, useRef, useState, type FormEvent } from 'react';

import type { components } from '../../api/schema';
import { supportRequest } from '../../api/support';

type Audit = components['schemas']['SupportAuditPage'];

export function SupportCaseAuditPanel({ operatorId, onExpired }: { operatorId: string; onExpired: () => void }) {
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); }, []);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function load(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (active.current) return;
    const fields = new FormData(event.currentTarget);
    const caseId = encodeURIComponent(String(fields.get('audit_case')));
    active.current = new AbortController();
    const { signal } = active.current;
    setPending(true);
    setAudit(null);
    setError('');
    try {
      // The exclusive upper bound must include decisions committed just before this click.
      // A clock estimated from sign-in can lag by the sign-in response's transit time.
      const profile = await supportRequest('/me', { signal });
      if (profile.status === 401) return onExpired();
      if (!profile.ok) {
        setError('Could not verify the current session. Reconnect before reading the case audit.');
        return;
      }
      const identity = (await profile.json()) as components['schemas']['SupportProfile'];
      if (signal.aborted) return;
      if (identity.operator_id !== operatorId) return onExpired();
      if (!identity.capabilities.includes('logs.audit')) {
        setError('Audit evidence is unavailable for this account.');
        return;
      }
      const stamp = identity.business_clock?.utc_now;
      const now = Date.parse(stamp);
      if (!Number.isFinite(now) || !/(?:Z|[+-]\d{2}:\d{2})$/i.test(stamp)) {
        setError('Reconnect to the portal to get the current server time before loading this window.');
        return;
      }
      const params = new URLSearchParams({
        started_at: new Date(now - Number(fields.get('audit_hours')) * 3600000).toISOString(),
        ended_at: new Date(now).toISOString()
      });
      const response = await supportRequest('/cases/' + caseId + '/audit?' + params, { signal });
      if (signal.aborted) return;
      if (response.status === 401) onExpired();
      else if (!response.ok) setError('Audit evidence is unavailable for this case.');
      else setAudit(await response.json() as Audit);
    } catch {
      if (!signal.aborted) setError('The case audit could not be loaded.');
    } finally {
      active.current = null;
      setPending(false);
    }
  }

  return (
    <section aria-label="Case audit" className="space-y-2 border-t pt-3">
      <h2 className="font-semibold">Case audit</h2>
      <form className="space-y-2" onSubmit={(event) => void load(event)} onChange={() => setAudit(null)}>
        <label className="block">
          Case ID for audit
          <input disabled={pending} name="audit_case" required maxLength={36} className="block w-full rounded border p-2" />
        </label>
        <label className="block">
          Audit time window
          <select disabled={pending} name="audit_hours" className="block rounded border p-2">
            <option value="1">Last hour</option>
            <option value="6">Last 6 hours</option>
            <option value="24">Last 24 hours</option>
          </select>
        </label>
        <button type="submit" disabled={pending}>Read case audit</button>
      </form>
      {pending && <p role="status">Loading audit…</p>}
      {error && <p role="alert">{error}</p>}
      {audit && (
        <>
          {audit.events.length === 0 ? <p>No recorded audit events in this window.</p> : (
            <ul className="space-y-3">
              {audit.events.map((event) => (
                <li key={event.reference_id + ':' + event.operator_id} className="break-all">
                  <p>{event.family.replace(/_/g, ' ')} · {event.event.replace(/_/g, ' ')}</p>
                  <time dateTime={event.occurred_at}>{formatEventTimestamp(event.occurred_at)}</time>
                  <p>Operator {event.operator_id}</p>
                </li>
              ))}
            </ul>
          )}
          {audit.truncated && <p>Showing the 25 most recent events in this window.</p>}
        </>
      )}
    </section>
  );
}
