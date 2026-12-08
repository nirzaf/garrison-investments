import type { DailyReportPayload, DailyReportRecord } from '../src/api/reports';

export type CreateAttempt = { revision: number; payload: DailyReportPayload };
export type DraftSyncState = 'local' | 'saved' | 'conflict' | 'blocked' | 'retry' | 'suspended';
export type SyncDraft = {
  localDraftId: string;
  localRevision: number;
  lastSyncedLocalRevision: number;
  baseServerRevision?: number;
  serverReport?: { id: string; engineerId: string };
  pendingCreate?: CreateAttempt;
  payload: DailyReportPayload;
};
export type DraftSyncAdapter = {
  authorize?: (draft: SyncDraft) => Promise<boolean>;
  update: (
    reportId: string,
    payload: DailyReportPayload,
    revision: number
  ) => Promise<DailyReportRecord>;
  create: (payload: DailyReportPayload, localDraftId: string) => Promise<DailyReportRecord>;
  rememberCreate: (attempt: CreateAttempt) => Promise<boolean>;
  acknowledge: (sentRevision: number, report: DailyReportRecord) => Promise<void>;
  status: (error: unknown) => number | undefined;
  cancelled: (error: unknown) => boolean;
  validationCode?: (error: unknown) => string | null | undefined;
  recordValidation?: (
    error: unknown,
    submittedPayload?: DailyReportPayload
  ) => void | Promise<void>;
  recordRetry?: (error: unknown) => void;
};

export function sanitizeReportDraftFailure(
  status: number | undefined,
  body: unknown,
  requestId?: string | null
): {
  status?: number;
  code: string | null;
  fieldIssues: Array<{ field: string; message: string }>;
  requestId?: string;
};

export function reportPayload(payload: DailyReportPayload): DailyReportPayload;
export function reportDraftErrors(payload: DailyReportPayload): Record<string, string>;
export function checkQueuedUploadAccess(
  intent: { reportId: string; expectedRevision: number },
  adapter: { ownerUserId: string; getReport: (id: string) => Promise<DailyReportRecord> }
): Promise<boolean>;
export function checkDraftAccess(draft: SyncDraft, adapter: {
  ownerUserId: string;
  checkProject: (id: string) => Promise<void>;
  getReport: (id: string) => Promise<DailyReportRecord>;
}): Promise<boolean>;
export function persistOwnedDraft(
  draft: SyncDraft,
  adapter: DraftSyncAdapter
): Promise<DraftSyncState>;
