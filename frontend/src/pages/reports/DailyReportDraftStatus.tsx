import { memo } from 'react';
import type { LocalReportDraft, QueuedUploadIssue } from '../../api/offlineQueue';

export type DraftStatus = LocalReportDraft['syncState'] | 'idle' | 'syncing' | 'storage-full';

type Props = {
  draftStatus: DraftStatus;
  syncConflicts: number;
  savedReportId: string | null;
  isOnline: boolean;
  isSaving: boolean;
  draftHydrated: boolean;
  queuedUploadIssues: QueuedUploadIssue[];
  queuedUploadPending: boolean;
  queuedUploads: number;
  draftAccessMessage: string | null;
  reloadServerDraft: () => void;
  copyDraftText: () => void;
  saveDraft: () => void;
  removeQueuedUpload: (issue: QueuedUploadIssue) => void;
  retryQueuedUploads: () => void;
  checkDraftAccess: () => void;
};

export const DailyReportDraftStatus = memo(function DailyReportDraftStatus({
  draftStatus,
  syncConflicts,
  savedReportId,
  isOnline,
  isSaving,
  draftHydrated,
  queuedUploadIssues,
  queuedUploadPending,
  queuedUploads,
  draftAccessMessage,
  reloadServerDraft,
  copyDraftText,
  saveDraft,
  removeQueuedUpload,
  retryQueuedUploads,
  checkDraftAccess
}: Props) {
  return (
    <>
      {draftStatus === 'conflict' || syncConflicts > 0 ? (
        <div
          className="alert-warning rounded-md border border-[var(--status-warning-border)] px-3 py-2 text-sm"
          role="alert"
        >
          The server could not accept this draft version. Your local draft and queued uploads are
          still saved on this device. Reload the server draft to compare before retrying.
          <div className="mt-2 flex flex-wrap gap-2">
            {savedReportId ? (
              <button className="button-secondary" type="button" onClick={reloadServerDraft}>
                Reload server draft
              </button>
            ) : null}
            <button className="button-secondary" type="button" onClick={copyDraftText}>
              Copy text into new draft
            </button>
          </div>
        </div>
      ) : null}
      {draftStatus === 'syncing' ? <p role="status">Syncing draft…</p> : null}
      {draftStatus === 'saved' ? <p role="status">Draft saved to server.</p> : null}
      {isOnline &&
      (draftStatus === 'local' || draftStatus === 'retry' || draftStatus === 'blocked' ||
        draftStatus === 'suspended') ? (
        <div role="status" className="flex flex-wrap items-center gap-2">
          <p>
            {draftStatus === 'blocked'
              ? 'Draft was not synchronized. Your draft and queued uploads remain on this device; review the highlighted fields or message in the form, correct the issue, then choose Save draft.'
              : draftStatus === 'suspended'
                ? 'Draft was not synchronized because your session or report access could not be verified. Your draft and queued uploads remain on this device; sign in again or ask the project owner to confirm access.'
              : 'Draft saved on this device.'}
          </p>
          {draftStatus !== 'blocked' && draftStatus !== 'suspended' && (
            <button
              className="button-secondary"
              type="button"
              disabled={isSaving}
              onClick={saveDraft}
            >
              Retry sync
            </button>
          )}
        </div>
      ) : null}
      {draftHydrated && queuedUploadIssues.length ? (
        <section
          aria-label="Queued uploads needing attention"
          className="alert-warning rounded-md border border-[var(--status-warning-border)] px-3 py-2 text-sm"
        >
          <h3 className="font-semibold">Queued uploads needing attention</h3>
          <ul className="mt-2 space-y-2">
            {queuedUploadIssues.map((issue) => (
              <li key={issue.id} className="flex flex-wrap items-center gap-2">
                <span>
                  {issue.name}. {issue.reason}
                </span>
                <button
                  aria-label={`Remove queued file ${issue.name}`}
                  className="button-secondary"
                  disabled={queuedUploadPending}
                  type="button"
                  onClick={() => removeQueuedUpload(issue)}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
          {queuedUploadIssues.some((issue) => issue.canRetry) ? (
            <button
              className="button-secondary mt-2"
              type="button"
              disabled={!isOnline || queuedUploadPending}
              onClick={retryQueuedUploads}
            >
              Retry pending uploads
            </button>
          ) : null}
        </section>
      ) : null}
      {!isOnline &&
      draftStatus !== 'storage-full' &&
      (draftStatus === 'local' || queuedUploads > 0) ? (
        <div className="alert-warning rounded-md border border-[var(--status-warning-border)] px-3 py-2 text-sm">
          Local draft active
          {queuedUploads > 0
            ? `, ${queuedUploads} upload${queuedUploads > 1 ? 's' : ''} queued`
            : ''}
          . Sync resumes automatically when the connection is available.
        </div>
      ) : null}

      {!draftHydrated && draftAccessMessage && (
        <div className="alert-warning rounded-md p-3" role="alert">
          <p>{draftAccessMessage}</p>
          <button type="button" className="button-secondary mt-2" onClick={checkDraftAccess}>
            Check draft access
          </button>
        </div>
      )}
      {!draftHydrated && !draftAccessMessage && <p role="status">Checking saved draft access…</p>}
    </>
  );
});
