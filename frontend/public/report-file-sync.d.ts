export type QueuedFileKind = 'photo' | 'attachment';
export type UploadIntent = {
  reportId: string;
  expectedRevision: number;
  kind: QueuedFileKind;
  classification?: 'unclassified' | 'operational' | 'financial';
};
export type UploadFailure =
  { state: 'blocked'; reason: string; conflict?: boolean } | { state: 'suspended' | 'retry' };

export function classifyQueuedReportFile(file: File, kind: QueuedFileKind): Promise<QueuedFileKind>;
export function uploadFailure(status?: number, code?: string, cancelled?: boolean): UploadFailure;
export function uploadRetry(
  attempts: number,
  force: boolean,
  now?: number,
  retryAfterHeader?: string
): { attempts: number; retryAfter: number; serverRetryAfter?: number };
export function waitingToRetry(
  item: { retryAfter?: number; serverRetryAfter?: number }, force: boolean, now?: number
): boolean;
export function reportSyncServerReady(signal?: AbortSignal): Promise<boolean>;
export function hasRetryableReportWork(
  drafts: { syncState?: string; attempts?: number }[] | undefined,
  files: { status: string; attempts?: number }[]
): boolean;
export function sameUploadIntent(left: UploadIntent | undefined, right: UploadIntent): boolean;
export function commitUploadReceipt(
  tx: IDBTransaction,
  queueStore: string,
  draftStore: string,
  file: {
    id: string;
    claimId?: string;
    claimGeneration?: string;
    namespace: string;
    ownerUserId: string;
    localDraftId: string;
  },
  intent: UploadIntent,
  revision: number | undefined,
  result: (value: boolean) => void
): void;
