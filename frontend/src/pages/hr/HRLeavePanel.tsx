import type { UseQueryResult } from '@tanstack/react-query';
import { useRef, useState, type Dispatch, type SetStateAction } from 'react';
import { formatEventTimestamp } from '../../businessDate';
import type { HrSchemas, LeaveRequestRecord, listLeaveRequests } from '../../api/hr';
import { isAccessDenied, normalizeApiError } from '../../api/errors';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { Button } from '../../components/shared/Button';
import { Dialog } from '../../components/shared/Dialog';
import { EmptyState } from '../../components/shared/EmptyState';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import { hrInputClass } from './HRAccessForms';
import { hrGuides, hrHelp } from '../../guidance/content/hr';

export const LEAVE_PAGE_SIZE = 25;

function leaveDecisionTimestamp(value: string) {
  return formatEventTimestamp(value);
}

function RestoreLeaveSupervisor({
  request,
  pending,
  actionsDisabled,
  onRestore
}: {
  request: LeaveRequestRecord;
  pending: boolean;
  actionsDisabled: boolean;
  onRestore: (id: string, payload: HrSchemas['LeaveRouteRefreshRequest']) => Promise<boolean>;
}) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const reasonInput = useRef<HTMLTextAreaElement>(null);

  function close() {
    setOpen(false);
    setReason('');
  }

  return (
    <>
      <button
        className="rounded border border-theme-border px-2 py-1"
        disabled={actionsDisabled}
        onClick={() => setOpen(true)}
        type="button"
      >
        Restore current supervisor
      </button>
      {open && (
        <Dialog
          open
          busy={pending}
          title="Restore the current supervisor"
          description="Record why this temporary fallback should return to the currently assigned supervisor."
          initialFocus={reasonInput}
          onClose={close}
        >
          <form
            className="mt-4 space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              if (actionsDisabled || !reason.trim()) return;
              void onRestore(request.id, {
                expected_revision: request.record_revision,
                restoration_reason: reason.trim()
              }).then((succeeded) => {
                if (succeeded) close();
              });
            }}
          >
            <label className="block text-sm">
              Restoration reason
              <textarea
                ref={reasonInput}
                className="mt-1 block w-full rounded border border-theme-border bg-theme-input p-2"
                disabled={pending}
                maxLength={500}
                onChange={(event) => setReason(event.target.value)}
                required
                rows={3}
                value={reason}
              />
            </label>
            <div className="flex justify-end gap-2">
              <button
                className="rounded border border-theme-border px-3 py-1.5"
                disabled={pending}
                onClick={close}
                type="button"
              >
                Cancel
              </button>
              <button
                className="rounded bg-brand-600 px-3 py-1.5 text-white"
                disabled={actionsDisabled || !reason.trim()}
                type="submit"
              >
                Restore supervisor
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </>
  );
}

export function HRLeavePanel({
  leaveQueue,
  leaveOffset,
  leaveStatus,
  leaveNeedsAttention,
  pending,
  leaveDecisionNotes,
  setLeaveOffset,
  setLeaveStatus,
  setLeaveNeedsAttention,
  setLeaveDecisionNotes,
  setError,
  onDecision,
  onFallback,
  onRefreshRoute
}: {
  leaveQueue: UseQueryResult<Awaited<ReturnType<typeof listLeaveRequests>>>;
  leaveOffset: number;
  leaveStatus: string;
  leaveNeedsAttention: boolean;
  pending: boolean;
  leaveDecisionNotes: Record<string, string>;
  setLeaveOffset: (value: number) => void;
  setLeaveStatus: (value: string) => void;
  setLeaveNeedsAttention: (value: boolean) => void;
  setLeaveDecisionNotes: Dispatch<SetStateAction<Record<string, string>>>;
  setError: (message: string) => void;
  onDecision: (
    id: string,
    payload: HrSchemas['LeaveRequestDecisionRequest'],
    fallback: string
  ) => void;
  onFallback: (id: string, payload: HrSchemas['LeaveFallbackRequest'], fallback: string) => void;
  onRefreshRoute: (id: string, payload: HrSchemas['LeaveRouteRefreshRequest']) => Promise<boolean>;
}) {
  const queueData = isAccessDenied(leaveQueue.error) ? undefined : leaveQueue.data;
  const actionsReady = leaveQueue.isSuccess && leaveQueue.fetchStatus === 'idle' && !leaveQueue.isPlaceholderData;
  const actionsDisabled = pending || !actionsReady;
  const queueActions = actionsReady
    ? new Set(leaveQueue.data.items.flatMap((item) => item.allowed_actions ?? []))
    : new Set<string>();
  return (
    <div className="rounded-lg border border-theme-border bg-theme-card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          <h3 className="text-base font-semibold">
            Leave Requests{queueData && ` (${queueData.total})`}
          </h3>
          <HelpTooltip topic={hrHelp.leaveRouting} reserve authorized={Boolean(queueData)} />
        </div>
        <PageGuide guide={hrGuides.leave} reserve authorized={Boolean(queueData)} freshAt={leaveQueue.dataUpdatedAt} steps={['find',
          (queueActions.has('approve') || queueActions.has('reject')) && 'review',
          (queueActions.has('route_to_hr_fallback') || queueActions.has('refresh_route') ||
            queueActions.has('restore_supervisor')) && 'reroute',
          queueData?.items.some((row) => row.status === 'approved' && row.allowed_actions?.includes('cancel')) && 'reverse']} />
      </div>
      <label className="block">
        Request status
        <select
          className={hrInputClass}
          value={leaveStatus}
          disabled={pending || leaveNeedsAttention}
          onChange={(event) => {
            setLeaveOffset(0);
            setLeaveStatus(event.target.value);
          }}
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="submitted">Submitted</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </label>
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={leaveNeedsAttention}
          disabled={pending}
          onChange={(event) => {
            setLeaveOffset(0);
            if (event.target.checked) setLeaveStatus('');
            setLeaveNeedsAttention(event.target.checked);
          }}
        />
        Needs rerouting or setup
      </label>
      {leaveNeedsAttention && (
        <p className="text-xs text-theme-text-muted">This view includes submitted requests only.</p>
      )}
      {leaveQueue.isPending && <p role="status">Loading leave requests…</p>}
      {leaveQueue.isError && (
        <ApiErrorNotice
          error={normalizeApiError(leaveQueue.error, 'Could not load leave requests.')}
          pending={leaveQueue.isFetching}
          actions={[{ label: 'Retry', onClick: () => void leaveQueue.refetch(), retry: true }]}
        />
      )}
      {queueData?.items.length === 0 && <EmptyState title="No matching leave requests"
        description={leaveStatus || leaveNeedsAttention
          ? 'Clear the filters to see any other leave requests in your scope.'
          : 'Leave requests in your scope will appear when employees submit them.'}
        action={(leaveStatus || leaveNeedsAttention) && <Button variant="primary" onClick={() => {
          setLeaveOffset(0);
          setLeaveStatus('');
          setLeaveNeedsAttention(false);
        }}>Clear filters</Button>} />}
      {queueData?.items.map((lr) => (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded border border-theme-border p-2.5 text-xs"
          key={lr.id}
          data-testid={`leave-request-${lr.id}`}
        >
          <div className="min-w-0 break-words">
            {lr.start_date} → {lr.end_date} ({lr.days_requested}d) · {lr.status}
            {lr.status === 'submitted' &&
              lr.approval_route &&
              lr.route_status !== 'refresh_required' &&
              ` · Pending decision: ${lr.approval_route === 'supervisor' ? 'direct supervisor' : 'HR fallback'}`}
            {['approved', 'rejected', 'cancelled'].includes(lr.status) &&
              ` · Final decision by ${lr.decided_by_name ?? 'actor unavailable'} · ${lr.decided_at ? leaveDecisionTimestamp(lr.decided_at) : 'time unavailable'}`}
            {lr.setup_error_code === 'LEAVE_APPROVER_NOT_CONFIGURED' &&
              ' · HR fallback is not staffed; the request remains submitted.'}
            {lr.current_reviewer_name && ` · Current reviewer: ${lr.current_reviewer_name}`}
            {lr.route_status === 'refresh_required' && ' · Review assignment needs refreshing.'}
            {lr.fallback_reason_code && ` · Route reason: ${lr.fallback_reason_code}`}
            {lr.fallback_until && ` · Fallback through ${lr.fallback_until}`}
            {lr.reconciliation_status === 'required' && ' · Historical dates need reconciliation.'}
            {(lr.manager_recommendation || lr.requires_manager_recommendation) && (
              <details>
                <summary>Historical manager advisory</summary>
                {lr.manager_recommendation ?? 'No advisory was recorded.'}
              </details>
            )}
          </div>
          {(lr.allowed_actions?.includes('approve') || lr.allowed_actions?.includes('reject')) &&
            lr.approval_route === 'hr_fallback' && (
              <div className="flex flex-wrap gap-2">
                <label>
                  Rejection reason{' '}
                  <input
                    className="rounded border border-theme-border bg-theme-input"
                    value={leaveDecisionNotes[lr.id] ?? ''}
                    onChange={(event) =>
                      setLeaveDecisionNotes((notes) => ({
                        ...notes,
                        [lr.id]: event.target.value
                      }))
                    }
                  />
                </label>
                {lr.allowed_actions?.includes('approve') && (
                  <button
                    className="rounded bg-brand-600 px-2 py-1 text-white"
                    disabled={actionsDisabled}
                    onClick={() =>
                      void onDecision(
                        lr.id,
                        { decision: 'approved', expected_revision: lr.record_revision },
                        'Could not approve leave.'
                      )
                    }
                    type="button"
                  >
                    Approve
                  </button>
                )}
                {lr.allowed_actions?.includes('reject') && (
                  <button
                    className="rounded border border-theme-border px-2 py-1"
                    disabled={actionsDisabled || !leaveDecisionNotes[lr.id]?.trim()}
                    onClick={() =>
                      void onDecision(
                        lr.id,
                        {
                          decision: 'rejected',
                          notes: leaveDecisionNotes[lr.id],
                          expected_revision: lr.record_revision
                        },
                        'Could not reject leave.'
                      )
                    }
                    type="button"
                  >
                    Reject
                  </button>
                )}
              </div>
            )}
          {lr.allowed_actions?.includes('route_to_hr_fallback') &&
            lr.approval_route !== 'hr_fallback' && (
              <details>
                <summary className="cursor-pointer">Record HR fallback</summary>
                <form
                  className="mt-2 flex flex-wrap items-end gap-2"
                  onSubmit={(event) => {
                    event.preventDefault();
                    if (actionsDisabled) return;
                    const fields = new FormData(event.currentTarget);
                    const reasonCode = String(
                      fields.get('reason_code')
                    ) as HrSchemas['LeaveFallbackRequest']['reason_code'];
                    const until = String(fields.get('until') ?? '');
                    if (reasonCode === 'manager_temporarily_unavailable' && !until) {
                      setError('Set an end date for temporary HR fallback.');
                      return;
                    }
                    void onFallback(
                      lr.id,
                      {
                        reason_code: reasonCode,
                        reason: String(fields.get('reason') ?? '').trim(),
                        expected_revision: lr.record_revision,
                        until: until || null
                      },
                      'Could not route leave to HR fallback.'
                    );
                  }}
                >
                  <label className="block">
                    Fallback reason
                    <select
                      className={hrInputClass}
                      name="reason_code"
                      defaultValue="manager_temporarily_unavailable"
                    >
                      <option value="manager_missing">No direct supervisor assigned</option>
                      <option value="manager_ineligible">Direct supervisor is ineligible</option>
                      <option value="manager_absent">Direct supervisor is on approved leave</option>
                      <option value="manager_temporarily_unavailable">
                        Temporary unavailability
                      </option>
                    </select>
                  </label>
                  <label className="block">
                    Temporary fallback through
                    <input className={hrInputClass} name="until" type="date" />
                  </label>
                  <label className="block">
                    Reason (recorded in the audit trail)
                    <input className={hrInputClass} name="reason" maxLength={500} required />
                  </label>
                  <button
                    className="rounded border border-theme-border px-2 py-1"
                    disabled={actionsDisabled}
                    type="submit"
                  >
                    Route to HR
                  </button>
                </form>
              </details>
            )}
          {lr.allowed_actions?.includes('restore_supervisor') && (
            <RestoreLeaveSupervisor
              key={lr.record_revision}
              request={lr}
              pending={pending}
              actionsDisabled={actionsDisabled}
              onRestore={onRefreshRoute}
            />
          )}
          {lr.allowed_actions?.includes('refresh_route') &&
            !lr.allowed_actions?.includes('restore_supervisor') && (
              <button
                className="rounded border border-theme-border px-2 py-1"
                disabled={actionsDisabled}
                onClick={() =>
                  void onRefreshRoute(lr.id, {
                    expected_revision: lr.record_revision
                  })
                }
                type="button"
              >
                Refresh review assignment
              </button>
            )}
          {lr.allowed_actions?.includes('cancel') && lr.status === 'approved' && (
            <details>
              <summary className="cursor-pointer">Reverse approved leave</summary>
              <form
                className="mt-2 flex flex-wrap items-end gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  if (actionsDisabled) return;
                  const reason = String(new FormData(event.currentTarget).get('reason')).trim();
                  void onDecision(
                    lr.id,
                    {
                      decision: 'cancelled',
                      notes: reason,
                      expected_revision: lr.record_revision
                    },
                    'Could not reverse approved leave.'
                  );
                }}
              >
                <label className="block">
                  Reversal reason (visible to employee)
                  <input className={hrInputClass} name="reason" maxLength={500} required />
                </label>
                <button
                  className="rounded border border-theme-border px-2 py-1"
                  disabled={actionsDisabled}
                  type="submit"
                >
                  Confirm reversal
                </button>
              </form>
            </details>
          )}
        </div>
      ))}
      {(leaveOffset > 0 || (queueData?.total ?? 0) > LEAVE_PAGE_SIZE) && (
        <nav className="flex gap-3" aria-label="Leave request pages">
          <button
            type="button"
            disabled={pending || leaveOffset === 0}
            onClick={() => setLeaveOffset(leaveOffset - LEAVE_PAGE_SIZE)}
          >
            Previous requests
          </button>
          <button
            type="button"
            disabled={pending || leaveOffset + LEAVE_PAGE_SIZE >= (queueData?.total ?? 0)}
            onClick={() => setLeaveOffset(leaveOffset + LEAVE_PAGE_SIZE)}
          >
            Next requests
          </button>
        </nav>
      )}
    </div>
  );
}
