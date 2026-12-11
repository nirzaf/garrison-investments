import { expect, test } from '@playwright/test';
import { createServer, type ViteDevServer } from 'vite';

let server: ViteDevServer;
test.beforeAll(async () => {
  server = await createServer({ configFile: false, server: { host: '127.0.0.1', port: 0 } });
  await server.listen();
});
test.afterAll(async () => {
  await server?.close();
});

for (const opener of ['application', 'worker']) {
  for (const version of [0, 1, 2, 3]) {
    test(`${opener} upgrades v${version} and preserves draft isolation`, async ({ page }) => {
      await page.route('**/__draft_fixture', (route) =>
        route.fulfill({ contentType: 'text/html', body: '<title>Draft fixture</title>' })
      );
      await page.goto(`${server.resolvedUrls!.local[0]}__draft_fixture`);
      const result = await page.evaluate(
        async ({ opener, version }) => {
          if (version)
            await new Promise<void>((resolve, reject) => {
              const req = indexedDB.open('garrisons-offline', version);
              req.onupgradeneeded = () => {
                const db = req.result;
                db.createObjectStore('reportDrafts').put('retained', 'ownerless');
                if (version >= 2) {
                  for (const name of [
                    'ownedReportDrafts',
                    'ownedSupervisorDrafts',
                    'ownedPhotoQueue'
                  ]) {
                    const keyPath =
                      name === 'ownedPhotoQueue'
                        ? 'id'
                        : ['namespace', 'ownerUserId', 'localDraftId'];
                    const store = db.createObjectStore(name, { keyPath });
                    if (name !== 'ownedSupervisorDrafts')
                      store.createIndex('byOwner', ['namespace', 'ownerUserId']);
                    if (name === 'ownedPhotoQueue')
                      store.createIndex('byOwnerDraft', [
                        'namespace',
                        'ownerUserId',
                        'localDraftId'
                      ]);
                  }
                  db.createObjectStore('offlineSessions', { keyPath: 'namespace' });
                }
              };
              req.onerror = () => reject(req.error);
              req.onsuccess = () => {
                req.result.close();
                resolve();
              };
            });
          if (opener === 'worker') {
            await navigator.serviceWorker.register('/sw.js', { type: 'module' });
            await navigator.serviceWorker.ready;
            if (!navigator.serviceWorker.controller)
              await new Promise<void>((resolve) =>
                navigator.serviceWorker.addEventListener('controllerchange', () => resolve(), {
                  once: true
                })
              );
            if (
              !(await indexedDB.databases()).some(
                (db) => db.name === 'garrisons-offline' && db.version === 4
              )
            ) {
              throw new Error('Worker did not upgrade before the application opened storage.');
            }
          }
          const dbPath = '/src/api/offlineDb.ts';
          const draftPath = '/src/api/formDrafts.ts';
          const db: typeof import('../src/api/offlineDb') = await import(dbPath);
          const drafts: typeof import('../src/api/formDrafts') = await import(draftPath);
          const scope = { namespace: 'fixture', ownerUserId: 'first', generation: 'one' };
          const adapter = {
            route: '/fixture',
            formId: 'entry',
            schemaVersion: 1,
            parse: (v: unknown) => String(v)
          };
          const key = {
            namespace: scope.namespace,
            ownerUserId: scope.ownerUserId,
            route: adapter.route,
            formId: adapter.formId,
            contextId: 'create',
            localDraftId: crypto.randomUUID()
          };
          await db.writeOfflineSession({ ...scope, state: 'active' });
          const snapshot = {
            values: '  first  ',
            baseServerRevision: null,
            lastFailure: null,
            attachments: []
          };
          const save = await drafts.writeDraft(scope, adapter, key, 0, snapshot);
          const update = await drafts.writeDraft(scope, adapter, key, 1, {
            ...snapshot,
            values: ''
          });
          const staleAck = await drafts.acknowledgeDraft(scope, adapter, key, 1);
          const collision = await drafts.writeDraft(scope, adapter, key, 1, snapshot);
          const competing = await drafts.listDraftConflicts(scope, adapter, key);
          const current = await drafts.readDraft(scope, adapter, key);
          await drafts.discardDraft(scope, adapter, key, 2);
          const delayed = await drafts.writeDraft(scope, adapter, key, 2, snapshot);
          const visible = await drafts.listDrafts(scope, adapter, 'create');
          await db.writeOfflineSession(
            { ...scope, generation: 'two', state: 'signed-out' },
            scope.generation,
            scope
          );
          const stale = await drafts.writeDraft(scope, adapter, key, 2, snapshot);
          const inspect = await new Promise<{ legacy?: string; count: number }>(
            (resolve, reject) => {
              const open = indexedDB.open('garrisons-offline');
              open.onerror = () => reject(open.error);
              open.onsuccess = () => {
                const connection = open.result;
                const tx = connection.transaction(
                  version ? ['reportDrafts', db.FORM_DRAFTS] : [db.FORM_DRAFTS]
                );
                const legacy = version
                  ? tx.objectStore('reportDrafts').get('ownerless')
                  : undefined;
                const count = tx.objectStore(db.FORM_DRAFTS).count();
                tx.oncomplete = () => {
                  connection.close();
                  resolve({ legacy: legacy?.result, count: count.result });
                };
                tx.onabort = () => reject(tx.error);
              };
            }
          );
          return {
            save,
            update,
            staleAck,
            collision: collision.status,
            competing: competing.map((r) => r.values),
            current: current?.values,
            delayed: delayed.status,
            visible: visible.length,
            stale,
            ...inspect
          };
        },
        { opener, version }
      );
      expect(result).toEqual({
        save: { status: 'saved', revision: 1 },
        update: { status: 'saved', revision: 2 },
        staleAck: { status: 'conflict', revision: 2 },
        collision: 'conflict',
        competing: ['  first  '],
        current: '',
        delayed: 'conflict',
        visible: 1,
        stale: { status: 'stale_scope' },
        legacy: version ? 'retained' : undefined,
        count: 0
      });
    });
  }
}
