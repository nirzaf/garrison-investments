import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import {
  expect,
  test,
  type APIRequestContext,
  type BrowserContext,
  type Page
} from '@playwright/test';

type TestAccount = { email: string; password: string; projectId: string };

const backend = fileURLToPath(new URL('../../backend/', import.meta.url));
const photo = readFileSync(
  new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url)
);

function seed(role: 'seed' | 'seed-supervisor' = 'seed'): TestAccount {
  return JSON.parse(
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', ['-m', 'tests.browser_fixtures', role], {
      cwd: backend,
      encoding: 'utf8'
    })
  );
}

async function signIn(page: Page, account: TestAccount): Promise<string> {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  const response = page.waitForResponse(
    (result) => result.url().endsWith('/auth/verify-otp') && result.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const { access_token }: { access_token: string } = await (await response).json();
  await expect(page).toHaveURL(/\/dashboard$/);
  return access_token;
}

async function signOut(page: Page, roleLabel = 'Managing Director') {
  await page.getByRole('button', { name: 'Account menu', exact: true })
    .filter({ hasText: `Browser Test ${roleLabel}` }).click();
  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toContain('Unsynced work will be lost.');
    await dialog.accept();
  });
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
}

async function fillReport(page: Page, projectId: string, text: string) {
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await fillOpenReport(page, projectId, text);
}

async function fillOpenReport(page: Page, projectId: string, text: string) {
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(projectId);
  await page.getByLabel('Work area / location').fill('East wing');
  await page.getByLabel('Work completed').fill(text);
  await page.getByLabel('Next-day plan').fill('Pour concrete.');
  await page.getByLabel('Weather').fill('Sunny');
  await page.getByLabel('Site visitors').fill('None');
  await page.getByLabel('Subcontractors').fill('None');
  await page.getByLabel('WIR number').fill('Not required');
  await page.getByRole('textbox', { name: 'Trade for Manpower row 1', exact: true }).fill('Carpenter');
}

async function queueReport(
  page: Page,
  context: BrowserContext,
  projectId: string,
  text: string,
  filename: string
) {
  await fillReport(page, projectId, text);
  await page.getByLabel('Evidence classification').selectOption('operational');
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await context.setOffline(true);
  await page.getByLabel('Upload photos').setInputFiles({
    name: filename,
    mimeType: 'image/jpeg',
    buffer: photo
  });
  await expect(page.getByText('1 file queued for upload.')).toBeVisible();
}

async function getReports(request: APIRequestContext, token: string, projectId: string) {
  const response = await request.get('/api/v1/reports', {
    headers: { Authorization: `Bearer ${token}` },
    params: { project_id: projectId }
  });
  expect(response.ok()).toBe(true);
  return (await response.json()).items as {
    id: string;
    work_completed: string;
    revision: number;
  }[];
}

async function ownedRecordCount(page: Page, store: string): Promise<number> {
  return page.evaluate(
    async (name) =>
      new Promise<number>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline');
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const db = open.result;
          const tx = db.transaction(name, 'readonly');
          const count = tx.objectStore(name).count();
          tx.oncomplete = () => {
            db.close();
            resolve(count.result);
          };
          tx.onabort = () => {
            db.close();
            reject(tx.error);
          };
        };
      }),
    store
  );
}

test('foreground sync retains a queued photo when its rules fail to load', async ({
  browser,
  baseURL
}) => {
  const context = await browser.newContext({ baseURL, serviceWorkers: 'block' });
  try {
    const page = await context.newPage();
    const account = seed();
    await signIn(page, account);
    await fillReport(page, account.projectId, 'Queued without a service worker');
    await page.getByLabel('Evidence classification').selectOption('operational');
    await context.setOffline(true);
    await page.getByLabel('Upload photos').setInputFiles({
      name: 'retained.jpg', mimeType: 'image/jpeg', buffer: photo
    });
    await expect(page.getByText('1 file queued for upload.')).toBeVisible();

    await page.route('**/report-file-sync.js', (route) => route.abort());
    const failed = page.waitForEvent('requestfailed', (request) =>
      new URL(request.url()).pathname === '/report-file-sync.js'
    );
    await context.setOffline(false);
    await failed;

    const queuedStatuses = await page.evaluate(() =>
      new Promise<string[]>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline');
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const db = open.result;
          const tx = db.transaction('ownedPhotoQueue', 'readonly');
          const rows = tx.objectStore('ownedPhotoQueue').getAll();
          tx.oncomplete = () => {
            db.close();
            resolve(rows.result.map(({ status }) => status));
          };
          tx.onabort = () => {
            db.close();
            reject(tx.error);
          };
        };
      })
    );
    expect(queuedStatuses).toEqual(['queued']);
  } finally {
    await context.close();
  }
});

test('sign-out clears only the departing account and invalidates another open tab', async ({
  page,
  context,
  request
}) => {
  const first = seed();
  const second = seed();
  await signIn(page, first);
  const otherTab = await context.newPage();
  await otherTab.goto('/reports/daily');
  await expect(otherTab.getByLabel('Work completed')).toBeVisible();

  await queueReport(page, context, first.projectId, 'First account offline draft', 'first.jpg');
  expect(await ownedRecordCount(page, 'ownedPhotoQueue')).toBe(1);
  expect(await ownedRecordCount(page, 'ownedReportDrafts')).toBe(1);
  await signOut(page);
  await expect(otherTab).toHaveURL(/\/login$/);
  expect(await ownedRecordCount(page, 'ownedPhotoQueue')).toBe(0);
  expect(await ownedRecordCount(page, 'ownedReportDrafts')).toBe(0);

  await context.setOffline(false);
  const token = await signIn(page, second);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue('');
  await expect(page.getByText(/1 upload queued/)).toHaveCount(0);
  expect(await getReports(request, token, first.projectId)).toEqual([]);
});

test('a supervisor draft survives session expiry for its owner and legacy data stays quarantined', async ({
  page,
  context
}) => {
  const first = seed('seed-supervisor');
  const second = seed('seed-supervisor');
  await context.route('**/__offline_fixture', (route) =>
    route.fulfill({
      contentType: 'text/html',
      body: '<title>Offline migration fixture</title>'
    })
  );
  await page.goto('/__offline_fixture');
  await page.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        localStorage.setItem(
          'garrisons.supervisor-update-draft',
          JSON.stringify({
            progress_notes: 'Unowned legacy update'
          })
        );
        const open = indexedDB.open('garrisons-offline', 1);
        open.onupgradeneeded = () => {
          open.result
            .createObjectStore('reportDrafts')
            .put({ payload: 'Unowned legacy report' }, 'daily-report');
          open.result.createObjectStore('photoQueue', { keyPath: 'id' }).put({ id: 'legacy-file' });
        };
        open.onsuccess = () => {
          open.result.close();
          resolve();
        };
        open.onerror = () => reject(open.error);
      })
  );

  await signIn(page, first);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(page.getByLabel('Progress notes')).toHaveValue('');
  await page.getByLabel('Progress notes').fill('First supervisor local notes');
  await expect.poll(() => ownedRecordCount(page, 'ownedSupervisorDrafts')).toBe(1);
  await context.clearCookies({ name: 'refresh_token' });

  const nextTab = await context.newPage();
  await signIn(nextTab, second);
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByText('Your session ended or your access changed. Sign in again to continue.')).toBeVisible();
  await nextTab.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(nextTab.getByLabel('Progress notes')).toHaveValue('');
  await expect.poll(() => ownedRecordCount(nextTab, 'ownedSupervisorDrafts')).toBe(1);
  await signOut(nextTab, 'Site Supervisor');
  await expect(nextTab.getByText('Your session ended or your access changed. Sign in again to continue.')).toHaveCount(0);
  await signIn(nextTab, first);
  await nextTab.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(nextTab.getByLabel('Progress notes')).toHaveValue('First supervisor local notes');
  expect(await ownedRecordCount(nextTab, 'reportDrafts')).toBe(1);
  expect(await ownedRecordCount(nextTab, 'photoQueue')).toBe(1);
});

test('a blocked offline storage upgrade leaves the verification code usable', async ({
  page,
  context
}) => {
  const account = seed();
  await context.route('**/__offline_fixture', (route) =>
    route.fulfill({ contentType: 'text/html', body: '<title>Older portal tab</title>' })
  );
  const olderTab = await context.newPage();
  await olderTab.goto('/__offline_fixture');
  await olderTab.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline', 1);
        open.onupgradeneeded = () => {
          open.result
            .createObjectStore('reportDrafts')
            .put({ payload: 'Unowned report in the older tab' }, 'daily-report');
        };
        open.onsuccess = () => {
          const db = open.result;
          // The old tab deliberately keeps the version 1 connection open.
          window.addEventListener('pagehide', () => db.close(), { once: true });
          resolve();
        };
        open.onerror = () => reject(open.error);
      })
  );

  const upgradingTab = await context.newPage();
  await upgradingTab.goto('/__offline_fixture');
  await upgradingTab.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline', 2);
        // Queue a request before the sign-in tab. Only the first request receives "blocked".
        open.onblocked = () => resolve();
        open.onupgradeneeded = () => open.transaction?.abort();
        open.onerror = () => {
          if (open.error?.name !== 'AbortError') reject(open.error);
        };
      })
  );

  await page.goto('/__offline_fixture');
  await page.evaluate(() => navigator.serviceWorker.register('/sw.js', { type: 'module' }));
  // The worker is behind the version 2 request, so it does not get its own blocked event.
  await expect.poll(() => page.evaluate(async () =>
    (await navigator.serviceWorker.getRegistration())?.active?.state
  ), { timeout: 10_000 }).toBe('activated');

  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  const input = page.getByLabel('Verification code');
  const verify = page.getByRole('button', { name: 'Verify and sign in' });
  const verificationRequests: string[] = [];
  page.on('request', (request) => {
    if (request.url().endsWith('/auth/verify-otp')) verificationRequests.push(request.url());
  });
  await input.fill(code);
  await verify.click();
  await expect(page.getByRole('alert')).toHaveText(
    'Close older portal tabs to upgrade offline storage, then try signing in again.'
  );
  await expect(input).toHaveValue(code);
  expect(verificationRequests).toHaveLength(0);

  await olderTab.close();
  await expect
    .poll(() =>
      page.evaluate(async () =>
        (await indexedDB.databases()).find(({ name }) => name === 'garrisons-offline')?.version
      )
    )
    .toBe(4);
  await verify.click();
  await expect(page).toHaveURL(/\/dashboard$/);
  expect(verificationRequests).toHaveLength(1);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue('');
  expect(await ownedRecordCount(page, 'reportDrafts')).toBe(1);
  expect(await ownedRecordCount(page, 'ownedReportDrafts')).toBe(0);
});

test('standalone worker uploads only files owned by its verified account', async ({
  page,
  context,
  request,
  browserName
}) => {
  test.skip(browserName !== 'chromium', 'This check uses Chromium Background Sync dispatch.');
  const first = seed();
  const second = seed();
  await signIn(page, first);
  await queueReport(page, context, first.projectId, 'Retained offline report', 'retained.jpg');
  await context.clearCookies({ name: 'refresh_token' });
  await page.close();
  await context.setOffline(false);

  const nextTab = await context.newPage();
  const token = await signIn(nextTab, second);
  await queueReport(nextTab, context, first.projectId, 'Verified owner report', 'verified.jpg');

  // The about:blank page holds the CDP session without becoming an app window client.
  const observer = await context.newPage();
  const cdp = await context.newCDPSession(observer);
  const origin = new URL(nextTab.url()).origin;
  const registrationId = new Promise<string>((resolve) => {
    cdp.on('ServiceWorker.workerRegistrationUpdated', ({ registrations }) => {
      const registration = registrations.find(
        (entry) => entry.scopeURL === `${origin}/` && !entry.isDeleted
      );
      if (registration) resolve(registration.registrationId);
    });
  });
  await cdp.send('ServiceWorker.enable');
  const registration = await registrationId;
  await nextTab.close();
  const uploaded = context.waitForEvent('response', {
    predicate: (response) => new URL(response.url()).pathname === '/api/v1/photos/upload' &&
      response.request().method() === 'POST'
  });
  await context.setOffline(false);
  await cdp.send('ServiceWorker.dispatchSyncEvent', {
    origin,
    registrationId: registration,
    tag: 'flush-photo-queue',
    lastChance: false
  });
  expect((await uploaded).status()).toBe(201);

  await expect
    .poll(async () => {
      const reports = await getReports(request, token, first.projectId);
      const photos: string[] = [];
      for (const report of reports) {
        const result = await request.get('/api/v1/photos', {
          headers: { Authorization: `Bearer ${token}` },
          params: { entity_type: 'daily_report', entity_id: report.id }
        });
        expect(result.ok()).toBe(true);
        for (const file of (await result.json()).items) photos.push(file.original_name);
      }
      return { reports: reports.map((report) => report.work_completed), photos };
    })
    .toEqual({ reports: ['Verified owner report'], photos: ['verified.jpg'] });
});

test('text-only drafts recover a lost create response and preserve concurrent local and server edits', async ({
  page,
  context,
  request
}) => {
  const account = seed();
  const token = await signIn(page, account);
  await fillReport(page, account.projectId, 'Original offline text');
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect(page.getByText('Daily report draft saved on this device.')).toBeVisible();
  expect(await getReports(request, token, account.projectId)).toEqual([]);

  let afterCreate!: () => void;
  let releaseResponse!: () => void;
  const committed = new Promise<void>((resolve) => {
    afterCreate = resolve;
  });
  const delayed = new Promise<void>((resolve) => {
    releaseResponse = resolve;
  });
  let firstCreate = true;
  await page.route('**/api/v1/reports', async (route) => {
    if (route.request().method() !== 'POST' || !firstCreate) {
      await route.continue();
      return;
    }
    firstCreate = false;
    const result = await route.fetch();
    expect(result.status()).toBe(201);
    afterCreate();
    await delayed;
    await route.abort();
  });

  await context.setOffline(false);
  await committed;
  await page.getByLabel('Work completed').fill('Edited while the first sync was in flight');
  await expect
    .poll(() =>
      page.evaluate(
        async () =>
          new Promise<string>((resolve, reject) => {
            const open = indexedDB.open('garrisons-offline');
            open.onerror = () => reject(open.error);
            open.onsuccess = () => {
              const db = open.result;
              const tx = db.transaction('ownedReportDrafts', 'readonly');
              const drafts = tx.objectStore('ownedReportDrafts').getAll();
              tx.oncomplete = () => {
                db.close();
                resolve(drafts.result[0]?.payload.work_completed);
              };
              tx.onabort = () => {
                db.close();
                reject(tx.error);
              };
            };
          })
      )
    )
    .toBe('Edited while the first sync was in flight');
  releaseResponse();
  await page.getByRole('button', { name: 'Retry sync' }).click();

  await expect
    .poll(async () => {
      const reports = await getReports(request, token, account.projectId);
      return reports.map(({ work_completed, revision }) => ({ work_completed, revision }));
    })
    .toEqual([{ work_completed: 'Edited while the first sync was in flight', revision: 2 }]);
  await page.reload();
  await expect(page.getByLabel('Work completed')).toHaveValue(
    'Edited while the first sync was in flight'
  );

  const [saved] = await getReports(request, token, account.projectId);
  await context.setOffline(true);
  await page.getByLabel('Work completed').fill('Stale device edit');
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect(page.getByText('Daily report draft saved on this device.')).toBeVisible();
  const endpoint = `/api/v1/reports/${saved.id}`;
  const headers = { Authorization: `Bearer ${token}` };
  const prior = await (await request.get(endpoint, { headers })).json();
  const changed = await request.put(endpoint, {
    headers,
    data: { ...prior, expected_revision: 2, work_completed: 'Current server edit' }
  });
  expect(changed.ok()).toBe(true);
  await context.setOffline(false);
  await expect(
    page.getByText(
      'The server could not accept this draft version. Your local draft and queued uploads are still saved on this device. Reload the server draft to compare before retrying.'
    )
  ).toBeVisible();
  await expect(page.getByLabel('Work completed')).toHaveValue('Stale device edit');
  expect(await getReports(request, token, account.projectId)).toEqual([
    expect.objectContaining({ id: saved.id, revision: 3, work_completed: 'Current server edit' })
  ]);
});

test('a revoked member cannot reopen a persisted daily report or replay its queued file', async ({
  page, browser, context, request, baseURL
}) => {
  const director = seed();
  const member: TestAccount = JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python', [
      '-m', 'tests.browser_fixtures', 'seed', '--role', 'group_project_manager',
      '--project-id', director.projectId
    ], { cwd: backend, encoding: 'utf8' }
  ));
  const directorPage = await browser.newPage({ baseURL });
  try {
    const directorToken = await signIn(directorPage, director);
    const memberToken = await signIn(page, member);
    const memberHeaders = { Authorization: `Bearer ${memberToken}` };
    const directorHeaders = { Authorization: `Bearer ${directorToken}` };
    const user = await (await request.get('/api/v1/auth/me', { headers: memberHeaders })).json();
    await fillReport(page, director.projectId, 'Synthetic protected linked draft');
    await page.getByRole('button', { name: 'Save draft', exact: true }).click();
    await expect(page.getByText('Daily report draft saved.', { exact: true })).toBeVisible();
    const [report] = await getReports(request, directorToken, director.projectId);
    const path = `/api/v1/projects/${director.projectId}`;
    const project = await (await request.get(path, { headers: directorHeaders })).json();
    await page.getByLabel('Evidence classification').selectOption('operational');
    await context.setOffline(true);
    await page.getByLabel('Upload photos').setInputFiles({
      name: 'protected-local.jpg', mimeType: 'image/jpeg', buffer: photo
    });
    await expect(page.getByText('1 file queued for upload.')).toBeVisible();
    const revoked = await request.delete(`${path}/members/${user.id}`, {
      headers: directorHeaders, params: { expected_revision: project.revision }
    });
    expect(revoked.status()).toBe(200);
    expect((await request.get(`/api/v1/reports/${report.id}`, { headers: memberHeaders })).status())
      .toBe(404);
    let uploads = 0;
    page.on('request', (outbound) => {
      if (outbound.url().endsWith('/api/v1/photos/upload') && outbound.method() === 'POST') uploads++;
    });
    await page.getByRole('link', { name: 'Dashboard', exact: true }).click();
    await context.setOffline(false);
    await page.getByRole('link', { name: 'Reports', exact: true }).click();
    await expect(page.getByLabel('Work completed')).not.toBeVisible();
    await expect(page.getByText(/draft is unavailable/i)).toBeVisible();
    await expect.poll(() => ownedRecordCount(page, 'ownedReportDrafts')).toBe(0);
    await expect.poll(() => ownedRecordCount(page, 'ownedPhotoQueue')).toBe(0);
    expect(uploads).toBe(0);
    await expect(page.getByRole('button', { name: 'Recover saved draft' })).toHaveCount(0);
    await page.getByRole('button', { name: 'Start new report' }).click();
    await expect(page.getByLabel('Work completed')).toHaveValue('');
    await expect(page.getByRole('combobox', { name: 'Project', exact: true })
      .locator(`option[value="${director.projectId}"]`)).toHaveCount(0);
    const evidence = await request.get('/api/v1/photos', {
      headers: directorHeaders, params: { entity_type: 'daily_report', entity_id: report.id }
    });
    expect(evidence.ok()).toBe(true);
    expect((await evidence.json()).items).toEqual([]);
  } finally {
    await context.setOffline(false);
    await directorPage.close();
  }
});

test('an invalid legacy queued file stays local with a removable reason', async ({
  page,
  context,
  request
}) => {
  const account = seed();
  const token = await signIn(page, account);
  await queueReport(page, context, account.projectId, 'Valid offline site report', 'valid.jpg');

  // Simulate a queue entry written before byte validation was introduced.
  await page.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline');
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const db = open.result;
          const tx = db.transaction('ownedPhotoQueue', 'readwrite');
          const queue = tx.objectStore('ownedPhotoQueue');
          const files = queue.getAll();
          files.onsuccess = () =>
            queue.add({
              ...files.result[0],
              id: crypto.randomUUID(),
              file: new File(['not an image'], 'invalid.jpg', { type: 'image/jpeg' })
            });
          tx.oncomplete = () => {
            db.close();
            resolve();
          };
          tx.onabort = () => {
            db.close();
            reject(tx.error);
          };
        };
      })
  );

  await context.setOffline(false);
  const issues = page.getByRole('region', { name: 'Queued uploads needing attention' });
  await expect(issues).toContainText('invalid.jpg. Unsupported file type.');
  await expect.poll(() => ownedRecordCount(page, 'ownedPhotoQueue')).toBe(1);
  const [report] = await getReports(request, token, account.projectId);
  const photos = await request.get('/api/v1/photos', {
    headers: { Authorization: `Bearer ${token}` },
    params: { entity_type: 'daily_report', entity_id: report.id }
  });
  expect(photos.ok()).toBe(true);
  expect(
    (await photos.json()).items.map((item: { original_name: string }) => item.original_name)
  ).toEqual(['valid.jpg']);

  page.once('dialog', (dialog) => dialog.accept());
  await issues.getByRole('button', { name: 'Remove queued file invalid.jpg' }).click();
  await expect(issues).toHaveCount(0);
  expect(await ownedRecordCount(page, 'ownedPhotoQueue')).toBe(0);
});

test('a replaced upload claim cannot mark the draft as conflicted', async ({ page, context, request }) => {
  await page.addInitScript(() => {
    Reflect.deleteProperty(window, 'SyncManager');
    Object.defineProperty(Navigator.prototype, 'locks', { value: undefined });
  });
  const account = seed();
  const token = await signIn(page, account);
  await queueReport(page, context, account.projectId, 'Original draft', 'claim.jpg');

  let markUpload!: () => void;
  let releaseUpload!: () => void;
  const uploadStarted = new Promise<void>((resolve) => { markUpload = resolve; });
  const held = new Promise<void>((resolve) => { releaseUpload = resolve; });
  await page.route('**/api/v1/photos/upload', async (route) => {
    markUpload();
    await held;
    const response = await route.fetch();
    expect(response.status()).toBe(409);
    expect((await response.json()).error_code).toBe('DAILY_REPORT_REVISION_CONFLICT');
    await route.fulfill({ response });
  });
  await context.setOffline(false);
  try {
    await uploadStarted;
    const [report] = await getReports(request, token, account.projectId);
    const endpoint = `/api/v1/reports/${report.id}`;
    const headers = { Authorization: `Bearer ${token}` };
    const saved = await (await request.get(endpoint, { headers })).json();
    const updated = await request.put(endpoint, {
      headers, data: { ...saved, expected_revision: report.revision, work_completed: 'Current server draft' }
    });
    expect(updated.ok()).toBe(true);

    const replacementId = await page.evaluate(() => new Promise<string>((resolve, reject) => {
      const opening = indexedDB.open('garrisons-offline');
      opening.onerror = () => reject(opening.error);
      opening.onsuccess = () => {
        const db = opening.result;
        const tx = db.transaction('ownedPhotoQueue', 'readwrite');
        const store = tx.objectStore('ownedPhotoQueue');
        const rows = store.getAll();
        const claimId = crypto.randomUUID();
        rows.onsuccess = () => {
          const [row] = rows.result;
          if (row?.status !== 'syncing' || !row.claimId) { tx.abort(); return; }
          store.put({ ...row, claimId, claimedAt: new Date().toISOString() });
        };
        tx.oncomplete = () => { db.close(); resolve(claimId); };
        tx.onabort = () => { db.close(); reject(tx.error ?? new Error('No active upload claim')); };
      };
    }));
    await page.evaluate(() => {
      window.addEventListener('photo-queue-sync-complete', () => {
        document.documentElement.dataset.syncObserved = 'yes';
      }, { once: true });
    });
    releaseUpload();
    await expect(page.locator('html')).toHaveAttribute('data-sync-observed', 'yes');
    const state = await page.evaluate(() => new Promise<{
      claimId: string; fileName: string; state: string;
    }>((resolve, reject) => {
      const opening = indexedDB.open('garrisons-offline');
      opening.onerror = () => reject(opening.error);
      opening.onsuccess = () => {
        const db = opening.result;
        const tx = db.transaction(['ownedPhotoQueue', 'ownedReportDrafts'], 'readonly');
        const files = tx.objectStore('ownedPhotoQueue').getAll();
        const drafts = tx.objectStore('ownedReportDrafts').getAll();
        tx.oncomplete = () => {
          db.close();
          resolve({ claimId: files.result[0].claimId, fileName: files.result[0].file.name,
            state: drafts.result[0].syncState });
        };
        tx.onabort = () => { db.close(); reject(tx.error); };
      };
    }));
    expect(state).toEqual({ claimId: replacementId, fileName: 'claim.jpg', state: 'saved' });
    const photos = await request.get('/api/v1/photos', {
      headers, params: { entity_type: 'daily_report', entity_id: report.id }
    });
    expect(photos.ok()).toBe(true);
    expect((await photos.json()).items).toEqual([]);
  } finally {
    releaseUpload();
  }
});

for (const locking of ['Web Locks', 'IndexedDB claims'] as const) {
  test(`foreground sync recovers a lost upload receipt using ${locking}`, async ({
    page,
    context,
    request
  }) => {
    await page.addInitScript((useWebLocks) => {
      Reflect.deleteProperty(window, 'SyncManager');
      if (!useWebLocks) Object.defineProperty(Navigator.prototype, 'locks', { value: undefined });
    }, locking === 'Web Locks');
    const account = seed();
    const token = await signIn(page, account);
    expect(await page.evaluate(() => 'SyncManager' in window)).toBe(false);
    expect(await page.evaluate(() => Boolean(navigator.locks))).toBe(locking === 'Web Locks');
    await queueReport(page, context, account.projectId, 'Original report text', 'receipt.jpg');

    let afterUpload!: () => void;
    let releaseResponse!: () => void;
    const committed = new Promise<void>((resolve) => {
      afterUpload = resolve;
    });
    const delayed = new Promise<void>((resolve) => {
      releaseResponse = resolve;
    });
    let originalKey: string | undefined;
    let attempts = 0;
    await page.route('**/api/v1/photos/upload', async (route) => {
      attempts += 1;
      const key = route.request().headers()['idempotency-key'];
      const response = await route.fetch();
      expect(response.ok()).toBe(true);
      expect(response.headers()['x-report-revision']).toBe('2');
      if (attempts === 1) {
        originalKey = key;
        afterUpload();
        await delayed;
        await route.abort();
      } else {
        expect(key).toBe(originalKey);
        await route.fulfill({ response });
      }
    });

    await context.setOffline(false);
    await committed;
    await page.getByLabel('Work completed').fill('Edited while waiting for the upload receipt');
    await expect
      .poll(() =>
        page.evaluate(
          async () =>
            new Promise<string>((resolve, reject) => {
              const open = indexedDB.open('garrisons-offline');
              open.onerror = () => reject(open.error);
              open.onsuccess = () => {
                const db = open.result;
                const tx = db.transaction('ownedReportDrafts', 'readonly');
                const drafts = tx.objectStore('ownedReportDrafts').getAll();
                tx.oncomplete = () => {
                  db.close();
                  resolve(drafts.result[0]?.payload.work_completed);
                };
                tx.onabort = () => {
                  db.close();
                  reject(tx.error);
                };
              };
            })
        )
      )
      .toBe('Edited while waiting for the upload receipt');
    releaseResponse();

    await expect
      .poll(async () => {
        const reports = await getReports(request, token, account.projectId);
        return reports.map(({ work_completed, revision }) => ({ work_completed, revision }));
      })
      .toEqual([{ work_completed: 'Edited while waiting for the upload receipt', revision: 3 }]);
    expect(attempts).toBe(2);
    const [report] = await getReports(request, token, account.projectId);
    const photos = await request.get('/api/v1/photos', {
      headers: { Authorization: `Bearer ${token}` },
      params: { entity_type: 'daily_report', entity_id: report.id }
    });
    expect(photos.ok()).toBe(true);
    expect(
      (await photos.json()).items.map((item: { original_name: string }) => item.original_name)
    ).toEqual(['receipt.jpg']);
    expect(await ownedRecordCount(page, 'ownedPhotoQueue')).toBe(0);
  });
}

test('a browser storage failure preserves the server draft and lets the user retry the retained text', async ({
  page,
  context,
  request,
  browserName
}) => {
  test.skip(browserName !== 'chromium', 'The recovery check uses Chromium network throttling.');
  const account = seed();
  const token = await signIn(page, account);
  const confirmedText = 'Confirmed report before browser storage pressure';
  await fillReport(page, account.projectId, confirmedText);
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect(page.getByText('Daily report draft saved.')).toBeVisible();
  const [confirmed] = await getReports(request, token, account.projectId);
  expect(confirmed).toMatchObject({ revision: 1, work_completed: confirmedText });

  const cdp = await context.newCDPSession(page);
  const work = page.getByLabel('Work completed');
  const retainedText = 'Edit retained in the form after the browser refused to save it locally';
  const restoreDraftStorage = () =>
    page.evaluate(() => window.dispatchEvent(new Event('test-restore-draft-storage')));
  try {
    await context.setOffline(true);
    // Chromium may keep a previously reserved IndexedDB quota after an origin override.
    // Abort only this page's owned-draft writes to exercise the real transaction failure.
    await page.evaluate(() => {
      const originalPut = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function (value: unknown, key?: IDBValidKey) {
        const request = originalPut.call(this, value, key);
        if (this.name === 'ownedReportDrafts') {
          Object.defineProperty(this.transaction, 'error', {
            value: new DOMException('The storage quota was exceeded.', 'QuotaExceededError')
          });
          this.transaction.abort();
        }
        return request;
      };
      window.addEventListener(
        'test-restore-draft-storage',
        () => {
          IDBObjectStore.prototype.put = originalPut;
        },
        { once: true }
      );
    });

    await work.fill(retainedText);
    await page.getByRole('button', { name: 'Save draft', exact: true }).click();
    await expect(page.getByText(/Browser storage is full/)).toBeVisible();
    await expect(page.getByText('Draft saved to server.', { exact: true })).toHaveCount(0);
    await expect(work).toHaveValue(retainedText);
    expect(await getReports(request, token, account.projectId)).toEqual([confirmed]);
    const durableText = await page.evaluate(
      async () =>
        new Promise<string>((resolve, reject) => {
          const open = indexedDB.open('garrisons-offline');
          open.onerror = () => reject(open.error);
          open.onsuccess = () => {
            const db = open.result;
            const tx = db.transaction('ownedReportDrafts', 'readonly');
            const drafts = tx.objectStore('ownedReportDrafts').getAll();
            tx.oncomplete = () => {
              db.close();
              resolve(drafts.result[0]?.payload.work_completed);
            };
            tx.onabort = () => {
              db.close();
              reject(tx.error);
            };
          };
        })
    );
    expect(durableText).toBe(confirmedText);

    await restoreDraftStorage();
    await context.setOffline(false);
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false,
      latency: 350,
      downloadThroughput: 128 * 1024,
      uploadThroughput: 64 * 1024
    });
    await page.getByRole('button', { name: 'Save draft', exact: true }).click();
    await expect(page.getByText('Daily report draft saved.')).toBeVisible();
    const recovered = await getReports(request, token, account.projectId);
    expect(recovered).toHaveLength(1);
    expect(recovered[0]).toMatchObject({
      id: confirmed.id,
      revision: 2,
      work_completed: retainedText
    });
  } finally {
    await restoreDraftStorage();
    await context.setOffline(false);
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false,
      latency: 0,
      downloadThroughput: -1,
      uploadThroughput: -1
    });
    await cdp.detach();
  }
});

test('a projectless draft from a previous session can be recovered without mixing new work or photos', async ({
  page, context, request
}) => {
  await page.addInitScript(() => Reflect.deleteProperty(window, 'SyncManager'));
  const account: TestAccount = JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python', ['-m', 'tests.browser_fixtures', 'seed', '--role', 'quantity_surveyor'],
    { cwd: backend, encoding: 'utf8' }
  ));
  const token = await signIn(page, account);
  await queueReport(page, context, account.projectId, 'Original local work', 'original.jpg');
  await page.getByLabel('Upload attachments').setInputFiles({
    name: 'drawing.jpg', mimeType: 'image/jpeg', buffer: photo
  });
  await expect.poll(() => ownedRecordCount(page, 'ownedPhotoQueue')).toBe(2);
  // Model an older, incomplete device draft. Keep the real owner, local ID and queued bytes.
  const id = await page.evaluate(() => new Promise<string>((resolve, reject) => {
    const open = indexedDB.open('garrisons-offline');
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      const tx = db.transaction('ownedReportDrafts', 'readwrite');
      const store = tx.objectStore('ownedReportDrafts');
      const rows = store.getAll();
      rows.onsuccess = () => {
        const [draft] = rows.result;
        draft.payload.project_id = '';
        draft.authoredGeneration = 'previous';
        store.put(draft);
      };
      tx.oncomplete = () => {
        db.close();
        resolve(rows.result[0].localDraftId);
      };
      tx.onabort = () => reject(tx.error);
    };
  }));
  await page.goto('about:blank');
  await context.setOffline(false);
  const diagnostics: string[] = [];
  const uploads: string[] = [];
  page.on('console', (msg) => {
    if (msg.text().startsWith('Daily report recovery:')) diagnostics.push(msg.text());
  });
  page.on('request', (req) => {
    if (req.url().includes('/photos/upload')) uploads.push(req.method());
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/reports/daily');
  await expect(page.getByRole('button', { name: 'Start new report' })).toBeVisible();
  await expect(page.getByText(/no project selected/i)).toBeVisible();
  await expect(page.getByLabel('Work completed')).toHaveCount(0);
  expect(diagnostics).toEqual(['Daily report recovery: PROJECT_MISSING']);
  await page.getByRole('button', { name: 'Start new report' }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue('');
  await context.setOffline(true);
  await context.setOffline(false);
  await page.getByLabel('Work completed').fill('Separate work');
  await expect.poll(() => ownedRecordCount(page, 'ownedReportDrafts')).toBe(2);
  expect(await ownedRecordCount(page, 'ownedPhotoQueue')).toBe(2);
  expect(uploads).toEqual([]);
  const newDraft = new URL(page.url()).searchParams.get('draft');
  expect(newDraft).toMatch(/^local-/);
  expect(newDraft).not.toBe(id);
  await page.reload();
  await expect(page.getByLabel('Work completed')).toHaveValue('Separate work');
  await page.goto('/dashboard');
  const work = page.getByRole('region', { name: 'Action needed' });
  await expect(work.getByRole('link', { name: /Daily report draft/ })).toHaveCount(2);
  const original = work.locator(`a[href="/reports/daily?draft=${encodeURIComponent(id)}"]`);
  await expect(original.getByText('Resume')).toBeVisible();
  await original.click();
  await page.getByRole('button', { name: 'Recover saved draft' }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue('Original local work');
  const project = page.getByRole('combobox', { name: 'Project', exact: true });
  await expect(project).toHaveValue('');
  expect(uploads).toEqual([]);
  await project.selectOption(account.projectId);
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect.poll(async () => (await getReports(request, token, account.projectId))
    .map(({ work_completed, revision }) => [work_completed, revision]))
    .toEqual([['Original local work', 3]]);
  expect(uploads).toEqual(['POST', 'POST']);
  const [report] = await getReports(request, token, account.projectId);
  const photos = await request.get('/api/v1/photos', {
    headers: { Authorization: `Bearer ${token}` },
    params: { entity_type: 'daily_report', entity_id: report.id }
  });
  expect(photos.ok()).toBe(true);
  expect((await photos.json()).items.map((item: { original_name: string }) => item.original_name).sort())
    .toEqual(['drawing.jpg', 'original.jpg']);
  await expect.poll(() => ownedRecordCount(page, 'ownedPhotoQueue')).toBe(0);
});

test('a failed connection can recover but a submitted report stays sealed when starting again', async ({
  page, request
}) => {
  const account = seed();
  const token = await signIn(page, account);
  await fillReport(page, account.projectId, 'Retained draft after a temporary outage');
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect(page.getByText('Daily report draft saved.', { exact: true })).toBeVisible();
  const [report] = await getReports(request, token, account.projectId);
  const check = '**/api/v1/reports/project-options/' + account.projectId;
  await page.route(check, (route) => route.abort());
  await page.reload();
  await expect(page.getByText('Reference: CHECK_FAILED')).toBeVisible();
  await expect(page.getByLabel('Work completed')).toHaveCount(0);
  expect(await ownedRecordCount(page, 'ownedReportDrafts')).toBe(1);
  await page.unroute(check);
  await page.getByRole('button', { name: 'Retry connection' }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue(report.work_completed);
  const submission = await request.post('/api/v1/reports/' + report.id + '/submit', {
    headers: { Authorization: 'Bearer ' + token }
  });
  expect(submission.status()).toBe(200);
  const submitted = await submission.json();
  expect(submitted.status).toBe('submitted');
  await page.reload();
  await expect(page.getByText('Reference: REPORT_LOCKED')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Recover saved draft' })).toHaveCount(0);
  await expect(page.getByLabel('Work completed')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start new report' }).click();
  await expect(page.getByLabel('Work completed')).toHaveValue('');
  expect(await ownedRecordCount(page, 'ownedReportDrafts')).toBe(1);
  expect(await getReports(request, token, account.projectId)).toMatchObject([
    { id: report.id, status: 'submitted', revision: submitted.revision }
  ]);

  const freshId = new URL(page.url()).searchParams.get('draft');
  await fillOpenReport(page, account.projectId, 'Separate report after recovery');
  await page.getByRole('button', { name: 'Submit report', exact: true }).click();
  await expect(page.getByText(/^Daily report .* submitted\.$/)).toBeVisible();
  await page.context().setOffline(true);
  await page.context().setOffline(false);
  await fillOpenReport(page, account.projectId, 'Further work after reconnect');
  const nextCreate = page.waitForRequest((req) =>
    req.method() === 'POST' && new URL(req.url()).pathname === '/api/v1/reports');
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  const key = await (await nextCreate).headerValue('idempotency-key');
  expect(key).toBeTruthy();
  expect(key).not.toBe(freshId);
  await expect(page.getByText('Daily report draft saved.', { exact: true })).toBeVisible();
  expect(await getReports(request, token, account.projectId)).toHaveLength(3);
});
