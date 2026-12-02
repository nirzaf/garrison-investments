import { useEffect, useState } from 'react';

import type { components } from '../../api/schema';
import { supportRequest } from '../../api/support';
import { SupportAdminActionDialog } from './SupportAdminActionDialog';
import { buttonClass, formatObserved, panelCardClass } from './supportPanelUtils';

type RecoveryState = components['schemas']['RecoveryPortalRead'];
type Progress = NonNullable<RecoveryState['progress']>;
type Selection = {
  operation: 'backup' | 'restore';
  destination: components['schemas']['RecoveryDestination'];
  point?: components['schemas']['RecoveryPoint'];
};

const stages: Record<Progress['stage'], string> = {
  queued: 'Waiting for the recovery runner.',
  preflight: 'Checking recovery policy and destination.',
  capture: 'Capturing the database, retained files, and approved configuration.',
  resume: 'Local capture complete. Recovering the writers.',
  upload: 'Local capture complete. Uploading to SharePoint and checking readback.',
  published: 'SharePoint publication signed and verified.',
  restore: 'Verifying and restoring the set in the isolated environment.',
  verified: 'Isolated restore verified.'
};

export function SupportRecoverySets({ onExpired }: { onExpired: () => void }) {
  const [state, setState] = useState<RecoveryState>();
  const [denied, setDenied] = useState(false);
  const [error, setError] = useState(false);
  const [check, setCheck] = useState(0);
  const [selected, setSelected] = useState('');
  const [selection, setSelection] = useState<Selection>();
  const [queued, setQueued] = useState(false);
  const busy = queued || state?.busy === true;

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    async function load() {
      try {
        const response = await supportRequest('/recovery/sets', { signal: controller.signal });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          onExpired();
          return;
        }
        if (response.status === 403 || response.status === 404) {
          setState(undefined);
          setSelection(undefined);
          setDenied(true);
          return;
        }
        if (!response.ok) throw new Error('Recovery status unavailable');
        const current = (await response.json()) as RecoveryState;
        if (controller.signal.aborted) return;
        setState(current);
        setQueued(false);
        setError(false);
        if (current.busy) timer = window.setTimeout(() => void load(), 4000);
      } catch {
        if (controller.signal.aborted) return;
        setError(true);
        if (busy) timer = window.setTimeout(() => void load(), 4000);
      }
    }
    void load();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [busy, check, onExpired]);

  if (denied) return null;
  const catalog = state?.catalog;
  const point = catalog?.points.find((item) => item.backup_set_id === selected);

  return (
    <section aria-label="Backup & Restore" className={panelCardClass}>
      <h2 className="font-semibold">Backup &amp; Restore</h2>
      {error && (
        <p role="status" className="text-sm text-theme-text-secondary">
          {busy
            ? 'Recovery status is temporarily unavailable. Checking again.'
            : 'Could not check the recovery runner.'}
        </p>
      )}
      {state?.progress && (
        <p role={state.progress.failed ? 'alert' : 'status'} className="text-sm">
          {state.progress.failed
            ? `Failed during ${state.progress.stage}. Check the runner receipt before retrying.`
            : stages[state.progress.stage]}
        </p>
      )}
      {catalog ? (
        <div className="space-y-3 text-sm">
          <p className="break-words">Backup destination · {catalog.publication.label}</p>
          <button
            type="button"
            className={buttonClass}
            disabled={busy || error || !!selection}
            onClick={() => setSelection({ operation: 'backup', destination: catalog.publication })}
          >
            Back up now
          </button>
          <label className="block space-y-1">
            <span>Verified SharePoint restore point</span>
            <select
              className="block max-w-full rounded border border-theme-border-control bg-theme-card px-2 py-2"
              value={selected}
              disabled={busy || !!selection}
              onChange={(event) => setSelected(event.target.value)}
            >
              <option value="">
                {catalog.points.length ? 'Select a backup' : 'No verified restore points'}
              </option>
              {catalog.points.map((item) => (
                <option key={item.backup_set_id} value={item.backup_set_id}>
                  {formatObserved(item.snapshot_at)} · {item.backup_set_id}
                </option>
              ))}
            </select>
          </label>
          <p className="break-words">
            {catalog.isolated_restore?.label ?? 'The isolated restore destination is unavailable.'}
          </p>
          <button
            type="button"
            className={buttonClass}
            disabled={busy || error || !point || !catalog.isolated_restore || !!selection}
            onClick={() => {
              if (point && catalog.isolated_restore) {
                setSelection({
                  operation: 'restore',
                  destination: catalog.isolated_restore,
                  point
                });
              }
            }}
          >
            Restore a backup
          </button>
        </div>
      ) : (
        <p className="text-sm text-theme-text-secondary">
          {state
            ? 'The recovery runner has no approved SharePoint configuration.'
            : 'Checking recovery configuration…'}
        </p>
      )}
      {!busy && (
        <button
          type="button"
          className={buttonClass}
          onClick={() => setCheck((value) => value + 1)}
        >
          Check status
        </button>
      )}
      {selection && (
        <SupportAdminActionDialog
          title={selection.operation === 'restore' ? 'Confirm isolated restore' : 'Confirm backup'}
          description={
            selection.operation === 'restore'
              ? 'Review the selected set and exact isolated destination before confirming with your passkey.'
              : 'The runner briefly pauses writers, then resumes them before uploading to SharePoint.'
          }
          onExpired={onExpired}
          confirmation={{
            previewLabel: 'Review selection',
            details: (plan) => (
              <dl className="space-y-1 break-words text-sm">
                <dt className="font-medium">Destination</dt>
                <dd>{String(plan.after.destination)}</dd>
                {selection.point && (
                  <>
                    <dt className="font-medium">Backup set</dt>
                    <dd className="break-all">{String(plan.after.backup_set_id)}</dd>
                    <dt className="font-medium">Manifest SHA-256</dt>
                    <dd className="break-all">{String(plan.after.manifest_sha256)}</dd>
                  </>
                )}
              </dl>
            )
          }}
          onCancel={() => setSelection(undefined)}
          onCompleted={(receipt) => {
            setSelection(undefined);
            setQueued(receipt.status === 'delivery_pending');
            setCheck((value) => value + 1);
          }}
          buildRequest={() => ({
            command_kind: 'recovery_operation',
            operation: selection.operation,
            destination_sha256: selection.destination.sha256,
            backup_set_id: selection.point?.backup_set_id,
            manifest_sha256: selection.point?.manifest_sha256,
            reason_code: 'operational_recovery',
            reason:
              selection.operation === 'restore'
                ? 'Restore the selected authenticated set in isolation.'
                : 'Capture and publish a complete independent recovery set.'
          })}
        />
      )}
    </section>
  );
}
