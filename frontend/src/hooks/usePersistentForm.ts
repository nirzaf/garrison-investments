import { useEffect, useMemo, useSyncExternalStore } from 'react';
import { getBrowserSession } from '../api/browserSession';
import { sameScope } from '../api/offlineDb';
import {
  acknowledgeDraft,
  listDrafts,
  writeDraft,
  type FormAdapter,
  type FormDraftKey,
  type FormDraftRecord
} from '../api/formDrafts';

const unavailable = 'Storage unavailable — changes are not saved on this device';
type State<T> = {
  message: string;
  ready: boolean;
  candidates: FormDraftRecord<T>[];
  savedAt?: string;
  warning?: boolean;
};

function controller<T>(adapter: FormAdapter<T>, contextId: string) {
  const scope = getBrowserSession()?.scope;
  const makeKey = (): FormDraftKey => ({
    namespace: scope?.namespace ?? '',
    ownerUserId: scope?.ownerUserId ?? '',
    formId: adapter.formId,
    route: adapter.route,
    contextId,
    localDraftId: crypto.randomUUID()
  });
  let key = makeKey();
  let revision = 0;
  let dirty: { values: T; lastFailure: { code: string; at: string } | null } | undefined;
  let trailing: number | undefined;
  let maximum: number | undefined;
  let fenced = false;
  let chain = Promise.resolve();
  let state: State<T> = { message: 'Checking for drafts…', ready: false, candidates: [] };
  const listeners = new Set<() => void>();
  function update(change: Partial<State<T>>) {
    state = { ...state, ...change };
    for (const notify of listeners) notify();
  }
  function stopTimers() {
    window.clearTimeout(trailing);
    window.clearTimeout(maximum);
    maximum = undefined;
  }
  function flush() {
    stopTimers();
    chain = chain.then(async () => {
      const writing = dirty;
      if (!writing || !state.ready) return;
      if (!scope) {
        update({ message: unavailable, warning: true });
        return;
      }
      update({ message: 'Saving locally', warning: false });
      const write = await writeDraft(scope, adapter, key, revision, {
        ...writing,
        attachments: [],
        baseServerRevision: null
      });
      if (write.status === 'saved' || (write.status === 'conflict' && write.competingId)) {
        if (write.status === 'conflict' && write.competingId) {
          key = { ...key, localDraftId: write.competingId };
          fenced = true;
        }
        revision = write.status === 'saved' ? write.revision : 1;
        if (dirty === writing) dirty = undefined;
        update({
          message: fenced
            ? 'Conflict — both versions are retained. Close and reopen the form to choose a version before submitting.'
            : dirty
              ? 'Editing'
              : writing.lastFailure
                ? 'Failed — inputs retained'
                : 'Saved on this device',
          warning: fenced || !!writing.lastFailure,
          savedAt: new Date().toISOString()
        });
      } else {
        fenced = write.status === 'conflict' || write.status === 'stale_scope';
        update({
          message:
            write.status === 'conflict'
              ? 'Draft was cleared in another tab. Changes are not saved.'
              : unavailable,
          warning: true
        });
      }
    });
    return chain;
  }
  function edit(values: T, code?: string) {
    dirty = { values, lastFailure: code ? { code, at: new Date().toISOString() } : null };
    update({ message: state.message === unavailable ? unavailable : 'Editing' });
    window.clearTimeout(trailing);
    trailing = window.setTimeout(() => void flush(), 350);
    maximum ??= window.setTimeout(() => void flush(), 1000);
  }
  const markEditing = () =>
    update({ ready: true, candidates: [], warning: false, message: 'Editing' });
  return {
    subscribe(notify: () => void) {
      listeners.add(notify);
      return () => {
        listeners.delete(notify);
      };
    },
    snapshot: () => state,
    async initialize(active: () => boolean) {
      try {
        if (!scope) throw new Error('No verified session');
        const candidates = await listDrafts(scope, adapter, contextId);
        if (active())
          update({
            candidates,
            ready: !candidates.length,
            message: candidates.length ? 'Resume a draft or start a new one.' : 'Editing'
          });
      } catch {
        if (active()) update({ ready: true, message: unavailable, warning: true });
      }
    },
    resume(row: FormDraftRecord<T>) {
      key = { ...key, localDraftId: row.localDraftId };
      revision = row.revision;
      update({
        ready: true,
        candidates: [],
        message: 'Draft restored',
        savedAt: row.updatedAt,
        warning: false
      });
      return row.values;
    },
    startNew: markEditing,
    edit,
    flush,
    isDirty: () => !!dirty,
    async captureSubmission(values: T) {
      edit(values);
      await flush();
      if (
        !scope ||
        !sameScope(getBrowserSession()?.scope, scope) ||
        fenced ||
        (revision > 0 && dirty)
      ) {
        update({
          message: 'Save not sent. Reopen the form or retry local storage before submitting.',
          warning: true
        });
        return null;
      }
      update({ message: dirty ? unavailable : 'Submitting', warning: !!dirty });
      return { key, revision };
    },
    async acknowledgeSuccess(receipt: { key: FormDraftKey; revision: number }) {
      await flush();
      if (
        !scope ||
        dirty ||
        receipt.revision !== revision ||
        receipt.key.localDraftId !== key.localDraftId
      )
        return false;
      const result = await acknowledgeDraft(scope, adapter, receipt.key, receipt.revision);
      update({
        message:
          result.status === 'saved'
            ? 'Saved to server'
            : 'Saved to server; local draft was not cleared.',
        warning: result.status !== 'saved'
      });
      return result.status === 'saved';
    },
    recordFailure(values: T, code: string) {
      edit(values, code);
      return flush();
    },
    async discard() {
      if (!window.confirm('Discard this draft and its unsaved changes?')) return false;
      stopTimers();
      await chain;
      if (scope && (revision || dirty)) {
        const result = await acknowledgeDraft(scope, adapter, key, revision);
        if (result.status !== 'saved') {
          update({
            warning: true,
            message: 'Could not discard this draft. Reopen it to review the current version.'
          });
          return false;
        }
      }
      dirty = undefined;
      revision = 0;
      fenced = false;
      key = makeKey();
      update({ savedAt: undefined });
      markEditing();
      return true;
    }
  };
}

export function usePersistentForm<T>(adapter: FormAdapter<T>, contextId: string) {
  const form = useMemo(() => controller(adapter, contextId), [adapter, contextId]);
  const state = useSyncExternalStore(form.subscribe, form.snapshot, form.snapshot);
  const dirty = form.isDirty();
  useEffect(() => {
    let active = true;
    void form.initialize(() => active);
    const flush = () => {
      void form.flush();
    };
    const hidden = () => {
      if (document.hidden) flush();
    };
    document.addEventListener('visibilitychange', hidden);
    window.addEventListener('pagehide', flush);
    return () => {
      active = false;
      document.removeEventListener('visibilitychange', hidden);
      window.removeEventListener('pagehide', flush);
      flush();
    };
  }, [form]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      if (form.isDirty()) event.preventDefault();
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [form, dirty]);
  return { ...form, state };
}
