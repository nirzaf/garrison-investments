import { formatEventTimestamp } from '../../businessDate';
import { useQuery } from '@tanstack/react-query';
import { lazy, Suspense, useState, type ReactNode } from 'react';

import { formatApiError, isAccessDenied } from '../../api/errors';
import { usePhotoDownload, listPhotos } from '../../api/photos';
import {
  listReportSupervisorUpdates,
  listSupervisorSubmissionHistory,
  type SupervisorUpdateRecord
} from '../../api/supervisorUpdates';
const PdfEvidenceActions = lazy(() => import('./PdfEvidenceActions')
  .then(({ PdfEvidenceActions }) => ({ default: PdfEvidenceActions })));

export function EvidenceFiles({ update }: { update: SupervisorUpdateRecord }) {
  const updateId = update.id;
  const download = usePhotoDownload();
  const files = useQuery({
    queryKey: ['supervisor-evidence-files', updateId],
    queryFn: () => listPhotos({ entityType: 'supervisor_update', entityId: updateId })
  });
  const revisions = useQuery({
    queryKey: ['site-progress-submissions', updateId],
    queryFn: () => listSupervisorSubmissionHistory(updateId),
    enabled: update.submission_revision != null
  });
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function openFile(fileId: string) {
    setPending(fileId);
    setError(null);
    try {
      await download(fileId);
    } catch (cause) {
      setError(formatApiError(cause, 'Unable to open this attachment.'));
    } finally {
      setPending(null);
    }
  }

  if (files.isPending) return <p role="status">Loading attachments…</p>;
  if (files.isError) return <p role="alert">Unable to load attachments.</p>;
  const frozen = new Set(revisions.data?.find(
    (row) => row.submission_revision === update.submission_revision
  )?.evidence_ids ?? []);
  return (
    <div className="space-y-1">
      {error && <p role="alert">{error}</p>}
      {!files.data.items.length && <p>No attachments.</p>}
      {!isAccessDenied(revisions.error) && (
        <Suspense fallback={<p role="status">Opening PDF controls…</p>}>
          <PdfEvidenceActions label="site progress PDF"
            path={`/supervisor-updates/${updateId}/pdf`} projectId={update.project_id}
            source={`${update.id}:${update.revision}`}
            photos={update.submission_revision == null ? files.data.items :
              files.data.items.filter((file) => frozen.has(file.id))}
          />
        </Suspense>
      )}
      {files.data.items.map((file) => (
        <button
          className="block text-brand-600 underline"
          disabled={pending !== null}
          key={file.id}
          onClick={() => void openFile(file.id)}
          type="button"
        >
          {pending === file.id ? 'Opening…' : file.original_name}
        </button>
      ))}
    </div>
  );
}

export function SupervisorSubmissionHistory({ updateId }: { updateId: string }) {
  const history = useQuery({
    queryKey: ['site-progress-submissions', updateId],
    queryFn: () => listSupervisorSubmissionHistory(updateId)
  });
  if (history.isPending) return <p role="status">Loading submitted revisions…</p>;
  if (history.isError) {
    return <p role="alert">{formatApiError(history.error, 'Unable to load submitted revisions.')}</p>;
  }
  return [...history.data].reverse().map((row) => (
    <section key={row.submission_revision} className="my-2 border-l border-theme-border pl-3">
      <h4 className="font-medium">Submission {row.submission_revision}</h4>
      <p>{row.requirements.activity_scope}</p>
      <p>{row.requirements.progress_notes}</p>
      <p>Remaining work — {row.requirements.remaining_work}</p>
      <p>QS — {row.qs_decision ?? (row.qs_id ? 'Pending' : 'Not required')}
        {row.qs_decided_at && ` · ${formatEventTimestamp(row.qs_decided_at)}`}
      </p>
      {row.qs_comments && <p>{row.qs_comments}</p>}
      <p>{row.gpm_confirmation ? 'Group Project Manager' : 'Site Engineer'} — {
        row.engineer_decision ?? (row.qs_decision && row.qs_decision !== 'approved' ? 'Not reached' : 'Pending')
      }{row.engineer_decided_at && ` · ${formatEventTimestamp(row.engineer_decided_at)}`}</p>
      {row.engineer_comments && <p>{row.engineer_comments}</p>}
    </section>
  ));
}

export function SupervisorUpdateDetails({ update, children, initiallyOpen }: {
  update: SupervisorUpdateRecord;
  children?: ReactNode;
  initiallyOpen?: boolean;
}) {
  const [expanded, setExpanded] = useState(Boolean(initiallyOpen));
  const statusLabels: Record<string, string> = {
    draft: 'Draft',
    submitted: 'Legacy submission awaiting correction',
    pending_qs: 'Pending QS verification',
    pending_engineer: update.gpm_confirmation
      ? 'Pending Group Project Manager confirmation' : 'Pending Site Engineer confirmation',
    returned: 'Returned for correction',
    rejected: 'Rejected',
    verified: 'Confirmed'
  };
  return (
    <details
      className="rounded-md border border-theme-border p-3 text-sm"
      open={initiallyOpen}
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-medium">
        {update.update_date} · {update.supervisor_name && `${update.supervisor_name} · `}{update.work_location} · {statusLabels[update.status] ?? update.status}
      </summary>
      <div className="mt-3 space-y-2">
        {update.activity_scope && <p>Scope — {update.activity_scope}</p>}
        <p className="whitespace-pre-wrap">{update.progress_notes}</p>
        {update.remaining_work && <p>Remaining work — {update.remaining_work}</p>}
        {update.completed_area && <p>Completed area — {update.completed_area}</p>}
        {update.completed_quantity != null && (
          <p>Completed quantity — {update.completed_quantity} {update.quantity_unit}</p>
        )}
        {update.progress_percentage != null && <p>Reported progress — {update.progress_percentage}%</p>}
        <p>
          {update.attendance_count} attendance · {update.overtime_hours} overtime hours
        </p>
        {update.delay_notes && <p>Delays — {update.delay_notes}</p>}
        <p>Requirements — {update.required_notes}</p>
        {update.submitted_at && <p>Submitted {formatEventTimestamp(update.submitted_at)}</p>}
        {update.verified_at && (
          <p>
            Verified {formatEventTimestamp(update.verified_at)}
            {update.verified_by_name ? ` by ${update.verified_by_name}` : ''}
          </p>
        )}
        {update.verified_report_id && <p>Linked report {update.verified_report_id}</p>}
        {expanded && <EvidenceFiles key={update.revision} update={update} />}
        {expanded && update.submission_revision != null && (
          <SupervisorSubmissionHistory updateId={update.id} />
        )}
        {children}
      </div>
    </details>
  );
}

export function ReportSupervisorEvidence({ reportId }: { reportId: string }) {
  const [expanded, setExpanded] = useState(false);
  const evidence = useQuery({
    queryKey: ['report-supervisor-evidence', reportId],
    queryFn: () => listReportSupervisorUpdates(reportId),
    enabled: expanded
  });
  return (
    <details
      className="mt-4 rounded-md border border-theme-border p-3 text-sm"
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-medium">Supervisor evidence</summary>
      {expanded && (
        <div className="mt-2 space-y-2">
          {evidence.isPending && <p role="status">Loading supervisor evidence…</p>}
          {evidence.isError && <p role="alert">Unable to load supervisor evidence.</p>}
          {evidence.data?.length === 0 && <p>No linked supervisor updates are available.</p>}
          {evidence.data?.map((update) => (
            <SupervisorUpdateDetails key={update.id} update={update} />
          ))}
        </div>
      )}
    </details>
  );
}
