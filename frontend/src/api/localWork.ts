import type { DraftSyncState } from '../../public/report-draft-sync.js';
import {
  FORM_DRAFTS,
  OWNER_INDEX,
  REPORT_DRAFTS,
  SUPERVISOR_DRAFTS,
  ownerKey,
  withOwnedOfflineTransaction,
  type OfflineScope
} from './offlineDb';

/**
 * A summary of unfinished work kept on this device for the signed-in owner.
 * It carries no form values, so the dashboard can list it without restoring a draft.
 */
export type LocalWorkItem = {
  id: string;
  kind: 'daily-report' | 'site-update' | 'form';
  title: string;
  detail: string;
  to: string;
  updatedAt?: string;
  attention: boolean;
};

const formTitles: Record<string, { title: string; to: string }> = {
  'project-create': { title: 'New project setup', to: '/projects?create=1' }
};

const reportStates: Record<DraftSyncState, { detail: string; attention: boolean }> = {
  local: { detail: 'Saved on this device and not yet sent', attention: false },
  saved: { detail: 'Saved to the portal and not yet submitted', attention: false },
  retry: { detail: 'Waiting to sync when the connection returns', attention: false },
  suspended: { detail: 'Sync is paused until you sign in again', attention: true },
  conflict: { detail: 'Changed elsewhere. Open it to choose a version', attention: true },
  blocked: { detail: 'Needs a correction before it can be sent', attention: true }
};

type ReportRow = { localDraftId: string; savedAt?: string; syncState?: DraftSyncState };
type SupervisorRow = { localDraftId: string; values?: unknown };
type FormRow = {
  localDraftId: string;
  formId: string;
  route: string;
  state: 'editing' | 'failed' | 'conflict' | 'cleared';
  updatedAt?: string;
};

export function summarizeLocalWork(
  reports: ReportRow[],
  supervisor: SupervisorRow[],
  forms: FormRow[]
): LocalWorkItem[] {
  const items: LocalWorkItem[] = [];
  for (const report of reports) {
    const state = reportStates[report.syncState ?? 'local'] ?? reportStates.local;
    items.push({
      id: `daily-report:${report.localDraftId}`,
      kind: 'daily-report',
      title: 'Daily report draft',
      detail: state.detail,
      to: `/reports/daily?draft=${encodeURIComponent(report.localDraftId)}`,
      updatedAt: report.savedAt,
      attention: state.attention
    });
  }
  const working = supervisor.find((row) =>
    row.localDraftId === 'supervisor-update' || row.localDraftId === 'supervisor-update-recovery');
  const evidence = supervisor.find((row) => row.localDraftId === 'supervisor-update-evidence');
  if (working || evidence) {
    items.push({
      id: 'site-update',
      kind: 'site-update',
      title: 'Site update draft',
      detail: evidence
        ? 'Has photos waiting to upload'
        : 'Saved on this device and not yet submitted',
      to: '/reports/supervisor-update',
      attention: Boolean(evidence)
    });
  }
  for (const form of forms) {
    if (form.state === 'cleared') continue;
    const known = formTitles[form.formId];
    items.push({
      id: `form:${form.formId}:${form.localDraftId}`,
      kind: 'form',
      title: known?.title ?? 'Unsaved form',
      detail: form.state === 'conflict'
        ? 'Two versions were kept. Open it to choose one'
        : form.state === 'failed'
          ? 'The last save failed. Your inputs are kept'
          : 'Saved on this device and not yet submitted',
      to: known?.to ?? form.route,
      updatedAt: form.updatedAt,
      attention: form.state !== 'editing'
    });
  }
  return items.sort((left, right) =>
    Number(right.attention) - Number(left.attention) ||
    (right.updatedAt ?? '').localeCompare(left.updatedAt ?? '')
  );
}

/** Lists the owner's local drafts in one read-only transaction; undefined means the session changed. */
export async function listLocalWork(scope: OfflineScope): Promise<LocalWorkItem[] | undefined> {
  const rows = await withOwnedOfflineTransaction<{
    reports: ReportRow[];
    supervisor: SupervisorRow[];
    forms: FormRow[];
  }>(scope, [REPORT_DRAFTS, SUPERVISOR_DRAFTS, FORM_DRAFTS], 'readonly', (tx, result) => {
    const collected = { reports: [] as ReportRow[], supervisor: [] as SupervisorRow[], forms: [] as FormRow[] };
    const key = ownerKey(scope);
    const reports = tx.objectStore(REPORT_DRAFTS).index(OWNER_INDEX).getAll(key);
    reports.onsuccess = () => {
      collected.reports = reports.result as ReportRow[];
    };
    const forms = tx.objectStore(FORM_DRAFTS).index(OWNER_INDEX).getAll(key);
    forms.onsuccess = () => {
      collected.forms = forms.result as FormRow[];
    };
    const supervisorStore = tx.objectStore(SUPERVISOR_DRAFTS);
    for (const localDraftId of [
      'supervisor-update', 'supervisor-update-recovery', 'supervisor-update-evidence'
    ]) {
      const request = supervisorStore.get([...key, localDraftId]);
      request.onsuccess = () => {
        if (request.result) collected.supervisor.push(request.result as SupervisorRow);
      };
    }
    result(collected);
  });
  return rows && summarizeLocalWork(rows.reports, rows.supervisor, rows.forms);
}
