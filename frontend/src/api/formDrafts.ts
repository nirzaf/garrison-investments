import {
  FORM_CONTEXT_INDEX,
  FORM_DRAFTS,
  ownerKey,
  withOwnedOfflineTransaction,
  type OfflineScope
} from './offlineDb';

export type FormDraftKey = Pick<OfflineScope, 'namespace' | 'ownerUserId'> & {
  route: string;
  formId: string;
  contextId: string;
  localDraftId: string;
};

// Each adapter projects editable fields explicitly, including individual fields of child rows.
export type FormAdapter<T> = {
  route: string;
  formId: string;
  schemaVersion: number;
  parse: (values: unknown) => T;
  parseAttachments?: (files: DraftAttachment[]) => DraftAttachment[];
};

export type DraftAttachment = {
  intentId: string;
  filename: string;
  mimeType: string;
  size: number;
  classification: string;
  blob: Blob;
  serverReference: string | null;
};

export type FormDraftRecord<T> = FormDraftKey & {
  schemaVersion: number;
  revision: number;
  baseServerRevision: number | null;
  createdAt: string;
  updatedAt: string;
  values: T;
  attachments: DraftAttachment[];
  state: 'editing' | 'failed' | 'conflict';
  conflictOf: string | null;
  lastFailure: { code: string; at: string } | null;
};

type Cleared = FormDraftKey & { revision: number; state: 'cleared' };
type Row<T> = FormDraftRecord<T> | Cleared;
type DraftSnapshot<T> = Pick<
  FormDraftRecord<T>,
  'values' | 'attachments' | 'baseServerRevision' | 'lastFailure'
>;
type WriteResult =
  | { status: 'saved'; revision: number }
  | { status: 'conflict'; revision: number; competingId?: string }
  | { status: 'unavailable'; reason: string }
  | { status: 'stale_scope' };

function keyParts(key: FormDraftKey) {
  return [key.namespace, key.ownerUserId, key.route, key.formId, key.contextId, key.localDraftId];
}

function checkKey<T>(scope: OfflineScope, adapter: FormAdapter<T>, key: FormDraftKey) {
  if (
    key.namespace !== scope.namespace ||
    key.ownerUserId !== scope.ownerUserId ||
    key.route !== adapter.route ||
    key.formId !== adapter.formId ||
    !key.contextId ||
    !key.localDraftId
  ) {
    throw new Error('Draft identity does not match this form and owner.');
  }
}

function restored<T>(row: FormDraftRecord<T>, adapter: FormAdapter<T>): FormDraftRecord<T> {
  if (row.schemaVersion !== adapter.schemaVersion) throw new Error('Unsupported draft version.');
  return {
    ...row,
    values: adapter.parse(row.values),
    attachments: checkedAttachments(adapter, row.attachments)
  };
}

function checkedAttachments<T>(adapter: FormAdapter<T>, files: DraftAttachment[]) {
  if (!files.length) return [];
  if (!adapter.parseAttachments) throw new Error('This form does not retain attachments.');
  return adapter.parseAttachments(files);
}

export async function readDraft<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  key: FormDraftKey
) {
  checkKey(scope, adapter, key);
  const row = await withOwnedOfflineTransaction<Row<T> | null>(
    scope,
    [FORM_DRAFTS],
    'readonly',
    (tx, result) => {
      const req = tx.objectStore(FORM_DRAFTS).get(keyParts(key));
      req.onsuccess = () => result(req.result ?? null);
    }
  );
  if (row === undefined) throw new Error('Draft session changed.');
  return row && row.state !== 'cleared' ? restored(row, adapter) : null;
}

export async function listDrafts<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  contextId: string
) {
  const rows = await withOwnedOfflineTransaction<Row<T>[]>(
    scope,
    [FORM_DRAFTS],
    'readonly',
    (tx, result) => {
      const req = tx
        .objectStore(FORM_DRAFTS)
        .index(FORM_CONTEXT_INDEX)
        .getAll([...ownerKey(scope), adapter.route, adapter.formId, contextId]);
      req.onsuccess = () => result(req.result);
    }
  );
  if (!rows) throw new Error('Draft session changed.');
  return rows.flatMap((row) => (row.state === 'cleared' ? [] : [restored(row, adapter)]));
}

export async function listDraftConflicts<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  key: FormDraftKey
) {
  checkKey(scope, adapter, key);
  return (await listDrafts(scope, adapter, key.contextId)).filter(
    (row) => row.conflictOf === key.localDraftId
  );
}

async function mutate<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  key: FormDraftKey,
  expectedRevision: number,
  input: DraftSnapshot<T> | null
): Promise<WriteResult> {
  checkKey(scope, adapter, key);
  try {
    const snapshot =
      input &&
      structuredClone({
        values: adapter.parse(input.values),
        attachments: checkedAttachments(adapter, input.attachments),
        baseServerRevision: input.baseServerRevision,
        lastFailure: input.lastFailure && { code: input.lastFailure.code, at: input.lastFailure.at }
      });
    return (
      (await withOwnedOfflineTransaction<WriteResult>(
        scope,
        [FORM_DRAFTS],
        'readwrite',
        (tx, result) => {
          const store = tx.objectStore(FORM_DRAFTS);
          const req = store.get(keyParts(key));
          req.onsuccess = () => {
            const prior: Row<T> | undefined = req.result;
            const revision = prior?.revision ?? 0;
            if (prior?.state === 'cleared') {
              result({ status: 'conflict', revision });
              return;
            }
            if (prior && prior.schemaVersion !== adapter.schemaVersion) {
              result({ status: 'unavailable', reason: 'Unsupported draft version.' });
              return;
            }
            const conflict = revision !== expectedRevision;
            if (!snapshot) {
              if (!conflict)
                store.put({ ...key, revision: revision + 1, state: 'cleared' } satisfies Cleared);
              result(
                conflict
                  ? { status: 'conflict', revision }
                  : { status: 'saved', revision: revision + 1 }
              );
              return;
            }
            const localDraftId = conflict ? crypto.randomUUID() : key.localDraftId;
            const now = new Date().toISOString();
            const row: FormDraftRecord<T> = {
              ...key,
              ...snapshot,
              localDraftId,
              schemaVersion: adapter.schemaVersion,
              revision: conflict ? 1 : revision + 1,
              createdAt: (!conflict && prior?.createdAt) || now,
              updatedAt: now,
              state: conflict ? 'conflict' : snapshot.lastFailure ? 'failed' : 'editing',
              conflictOf: conflict ? key.localDraftId : (prior?.conflictOf ?? null)
            };
            store.put(row);
            result(
              conflict
                ? { status: 'conflict', revision, competingId: localDraftId }
                : { status: 'saved', revision: row.revision }
            );
          };
        }
      )) ?? { status: 'stale_scope' }
    );
  } catch (error) {
    return {
      status: 'unavailable',
      reason: error instanceof Error ? error.message : 'Offline storage unavailable.'
    };
  }
}

export function writeDraft<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  key: FormDraftKey,
  expectedRevision: number,
  snapshot: DraftSnapshot<T>
) {
  return mutate(scope, adapter, key, expectedRevision, snapshot);
}

export function acknowledgeDraft<T>(
  scope: OfflineScope,
  adapter: FormAdapter<T>,
  key: FormDraftKey,
  submittedRevision: number
) {
  return mutate(scope, adapter, key, submittedRevision, null);
}

export const discardDraft = acknowledgeDraft;
