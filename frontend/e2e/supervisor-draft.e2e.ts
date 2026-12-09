import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

function qatarDate(value = new Date()) {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Qatar' }).format(value);
}

async function signInSupervisor(page: Page, account: {
  email: string;
  password: string;
}) {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
}

async function clearLocalSupervisorRecovery(page: Page) {
  await page.evaluate(async () => {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open('garrisons-offline', 3);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const sessionTransaction = db.transaction('offlineSessions', 'readonly');
    const sessions = await new Promise<{ namespace: string; ownerUserId: string; state: string }[]>(
      (resolve, reject) => {
        const request = sessionTransaction.objectStore('offlineSessions').getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      }
    );
    const active = sessions.find((session) => session.state === 'active');
    if (!active) throw new Error('Synthetic browser session was not present in IndexedDB.');
    const transaction = db.transaction('ownedSupervisorDrafts', 'readwrite');
    const drafts = transaction.objectStore('ownedSupervisorDrafts');
    for (const localDraftId of [
      'supervisor-update', 'supervisor-update-recovery', 'supervisor-update-evidence'
    ]) {
      drafts.delete([active.namespace, active.ownerUserId, localDraftId]);
    }
    await new Promise<void>((resolve, reject) => {
      transaction.oncomplete = () => resolve();
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error);
    });
    db.close();
  });
}

test('a supervisor resumes a saved draft and submits the latest changes', async ({ page }) => {
  const [account]: { email: string; password: string; projectId: string }[] = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed-group',
        '--role', 'site_supervisor', '--role', 'mep_project_manager'],
      { cwd: fileURLToPath(new URL('../../backend/', import.meta.url)), encoding: 'utf8' }
    )
  );

  const today = qatarDate();
  await page.clock.setFixedTime(new Date(`${today}T12:00:00Z`));
  await signInSupervisor(page, account);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await expect(page.getByLabel('Update date')).toHaveValue(today);
  await page.reload();
  await page
    .getByRole('combobox', { name: 'Project', exact: true })
    .selectOption(account.projectId);
  await page.getByLabel('Work location').fill('North wing');
  await page.getByLabel('Activity and work scope').fill('Check handrail fasteners.');
  await page.getByLabel('Progress notes').fill('Completed initial inspection.');
  await page.getByLabel('Remaining work').fill('Confirm fastener placement.');
  await page.getByLabel('Required notes').fill('Check handrails.');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(page.getByText('Draft saved.', { exact: true })).toBeVisible();
  const record = page.getByRole('article').filter({ hasText: 'North wing' });
  await expect(record.getByText('draft', { exact: true })).toBeVisible();
  await page.getByLabel('Evidence classification').selectOption('operational');
  await page.locator('input[type="file"][capture="environment"]').setInputFiles({
    name: 'handrails.jpg',
    mimeType: 'image/jpeg',
    buffer: readFileSync(
      new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url)
    )
  });
  await expect(page.getByRole('listitem').filter({ hasText: 'handrails.jpg' })).toBeVisible();

  await page.reload();
  await record.getByRole('button', { name: 'Resume draft' }).click({ timeout: 5_000 });
  await expect(page.getByLabel('Progress notes')).toHaveValue('Completed initial inspection.');
  await expect(page.getByText('handrails.jpg', { exact: true })).toBeVisible();
  await page.getByLabel('Progress notes').fill('Started the handrail checks.');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(record.getByText('Started the handrail checks.', { exact: true })).toBeVisible();

  await page
    .getByLabel('Progress notes')
    .fill('Verified the handrails after the final inspection.');
  const submittedUpdate = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return /^\/api\/v1\/supervisor-updates\/[^/]+\/submit$/.test(url.pathname) &&
      response.request().method() === 'POST';
  });
  await page.getByRole('button', { name: 'Submit update' }).click();
  const submissionResponse = await submittedUpdate;
  expect(submissionResponse.ok(), `Site update submission returned ${submissionResponse.status()}`).toBeTruthy();
  await expect(page.getByText('Site update submitted.', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Update date')).toHaveValue(today);
  await page.reload();
  await expect(page.getByLabel('Update date')).toHaveValue(today);
  await expect(record).toHaveCount(1);
  await expect(record.getByText('pending_engineer', { exact: true })).toBeVisible();
  await expect(
    record.getByText('Verified the handrails after the final inspection.')
  ).toBeVisible();
});

test('a rejected old date is actionable, does not overwrite saved evidence, and saves after correction', async ({ page }) => {
  const [account]: { email: string; password: string; projectId: string }[] = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed-group',
        '--role', 'site_supervisor', '--role', 'mep_project_manager'],
      { cwd: fileURLToPath(new URL('../../backend/', import.meta.url)), encoding: 'utf8' }
    )
  );
  const today = qatarDate();
  await page.clock.setFixedTime(new Date(`${today}T12:00:00Z`));
  await signInSupervisor(page, account);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  await page.getByLabel('Work location').fill('Date validation area');
  await page.getByLabel('Activity and work scope').fill('Inspect the north wall.');
  await page.getByLabel('Progress notes').fill('North wall work complete.');
  await page.getByLabel('Remaining work').fill('Review final measurements.');
  await page.getByLabel('Required notes').fill('No incidents.');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(page.getByText('Draft saved.', { exact: true })).toBeVisible();

  await page.getByLabel('Evidence classification').selectOption('operational');
  await page.locator('input[type="file"][capture="environment"]').setInputFiles({
    name: 'date-check.jpg',
    mimeType: 'image/jpeg',
    buffer: readFileSync(
      new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url)
    )
  });
  await expect(page.getByText('date-check.jpg', { exact: true })).toBeVisible();

  const updateDate = page.getByLabel('Update date');
  const oldDate = new Date(`${today}T00:00:00Z`);
  oldDate.setUTCDate(oldDate.getUTCDate() - 3);
  const unsupportedDate = oldDate.toISOString().slice(0, 10);
  const dateUpdates: number[] = [];
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (/^\/api\/v1\/supervisor-updates\/[^/]+$/.test(url.pathname) &&
        response.request().method() === 'PUT') dateUpdates.push(response.status());
  });
  await updateDate.fill(unsupportedDate);
  const rejectedSave = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return /^\/api\/v1\/supervisor-updates\/[^/]+$/.test(url.pathname) &&
      response.request().method() === 'PUT' && response.status() === 409;
  });
  await page.getByRole('button', { name: 'Save draft' }).click();
  const rejectedResponse = await rejectedSave;
  expect((await rejectedResponse.json()).error_code).toBe('PREVIOUS_DATE_UPDATE_UNSUPPORTED');
  await expect(updateDate).toHaveAttribute('aria-invalid', 'true');
  await expect(updateDate).toBeFocused();
  const describedBy = await updateDate.getAttribute('aria-describedby');
  expect(describedBy).toBeTruthy();
  await expect(page.locator(`#${describedBy}`)).toContainText('Server business date');
  await expect(page.locator(`#${describedBy}`)).toContainText('Contact Operations');
  await expect(page.getByText('date-check.jpg', { exact: true })).toBeVisible();
  expect(dateUpdates).toEqual([409]);

  await page.getByRole('button', { name: 'Save draft' }).click();
  expect(dateUpdates).toEqual([409]);
  await updateDate.fill(today);
  await expect(updateDate).toHaveAttribute('aria-invalid', 'false');
  const correctedSave = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return /^\/api\/v1\/supervisor-updates\/[^/]+$/.test(url.pathname) &&
      response.request().method() === 'PUT' && response.status() === 200;
  });
  await page.getByRole('button', { name: 'Save draft' }).click();
  await correctedSave;
  await expect(page.getByText('date-check.jpg', { exact: true })).toBeVisible();

  const submittedUpdate = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return /^\/api\/v1\/supervisor-updates\/[^/]+\/submit$/.test(url.pathname) &&
      response.request().method() === 'POST' && response.ok();
  });
  await page.getByRole('button', { name: 'Submit update' }).click();
  await submittedUpdate;
  await expect(page.getByText('Site update submitted.', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Update date')).toHaveValue(today);
});

test('a duplicate date recovers the same-owner draft without repeating creation or losing selected evidence', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const [account]: { email: string; password: string; projectId: string }[] = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed-group',
        '--role', 'site_supervisor', '--role', 'mep_project_manager'],
      { cwd: fileURLToPath(new URL('../../backend/', import.meta.url)), encoding: 'utf8' }
    )
  );
  const today = qatarDate();
  await page.clock.setFixedTime(new Date(`${today}T12:00:00Z`));
  await signInSupervisor(page, account);
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  await page.getByLabel('Work location').fill('Original server draft');
  await page.getByLabel('Activity and work scope').fill('Original saved scope.');
  await page.getByLabel('Progress notes').fill('Original server notes.');
  await page.getByLabel('Remaining work').fill('Original remaining work.');
  await page.getByLabel('Required notes').fill('Original required notes.');
  const initialCreate = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/supervisor-updates' &&
      response.request().method() === 'POST' && response.ok();
  });
  await page.getByRole('button', { name: 'Save draft' }).click();
  const original = await (await initialCreate).json() as { id: string; update_date: string };
  expect(original.update_date).toBe(today);
  await expect(page.getByText('Draft saved.', { exact: true })).toBeVisible();

  // Simulate a browser restart with a server draft present but no local record binding.
  await clearLocalSupervisorRecovery(page);
  await page.reload();
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  await page.getByLabel('Work location').fill('Local recovery entries');
  await page.getByLabel('Activity and work scope').fill('Local scope must remain separate.');
  await page.getByLabel('Progress notes').fill('Local notes to preserve.');
  await page.getByLabel('Remaining work').fill('Local remaining work.');
  await page.getByLabel('Required notes').fill('Local required notes.');
  await page.getByLabel('Evidence classification').selectOption('operational');

  let createAttempts = 1;
  const photoUploads: string[] = [];
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (url.pathname === '/api/v1/supervisor-updates' && response.request().method() === 'POST') {
      createAttempts += 1;
    }
    if (url.pathname === '/api/v1/photos/upload' && response.request().method() === 'POST') {
      photoUploads.push(response.request().postData() ?? '');
    }
  });
  const duplicateCreate = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/supervisor-updates' &&
      response.request().method() === 'POST' && response.status() === 409;
  });
  await page.locator('input[type="file"][capture="environment"]').setInputFiles({
    name: 'retained-evidence.jpg',
    mimeType: 'image/jpeg',
    buffer: readFileSync(new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url))
  });
  const duplicateResponse = await duplicateCreate;
  expect((await duplicateResponse.json()).error_code).toBe('SUPERVISOR_UPDATE_EXISTS');
  await expect(page.getByRole('heading', { name: `An update already exists for ${today}` })).toBeVisible();
  await expect(page.getByLabel('Work location')).toHaveValue('Local recovery entries');
  await expect(page.getByText('retained-evidence.jpg', { exact: true })).toBeVisible();
  expect(photoUploads).toHaveLength(0);

  // Invalid duplicate recovery is durable across refresh and manual Save does not POST again.
  await page.reload();
  await expect(page.getByLabel('Work location')).toHaveValue('Local recovery entries');
  await expect(page.getByText('retained-evidence.jpg', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: `An update already exists for ${today}` })).toBeVisible();
  await page.getByRole('button', { name: 'Save draft' }).click();
  expect(createAttempts).toBe(2);
  expect(photoUploads).toHaveLength(0);

  await page.getByRole('button', { name: 'Load saved draft' }).click();
  await expect(page.getByLabel('Work location')).toHaveValue('Original server draft');
  await page.getByRole('button', { name: 'Restore previous local entries' }).click();
  await expect(page.getByLabel('Work location')).toHaveValue('Local recovery entries');
  const recoverAndUpload = page.getByRole('button', { name: 'Save current entries and upload 1 retained file' });
  let releaseUpdate!: () => void;
  let signalUpdateStarted!: () => void;
  const updateBarrier = new Promise<void>((resolve) => { releaseUpdate = resolve; });
  const updateStarted = new Promise<void>((resolve) => { signalUpdateStarted = resolve; });
  let heldFirstUpdate = false;
  const recoverySequence: string[] = [];
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (url.pathname === `/api/v1/supervisor-updates/${original.id}` &&
        response.request().method() === 'PUT' && response.ok()) recoverySequence.push('draft-saved');
  });
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.pathname === '/api/v1/photos/upload' && request.method() === 'POST') {
      recoverySequence.push('evidence-upload-started');
    }
  });
  await page.route(`**/api/v1/supervisor-updates/${original.id}`, async (route) => {
    if (route.request().method() === 'PUT' && !heldFirstUpdate) {
      heldFirstUpdate = true;
      signalUpdateStarted();
      await updateBarrier;
    }
    await route.continue();
  });
  const updatedDraft = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === `/api/v1/supervisor-updates/${original.id}` &&
      response.request().method() === 'PUT' && response.ok();
  });
  const uploadedPhoto = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/photos/upload' &&
      response.request().method() === 'POST' && response.ok();
  });
  await recoverAndUpload.click();
  await updateStarted;
  await page.getByLabel('Progress notes').fill('Typed while the save was pending.');
  releaseUpdate();
  const saved = await (await updatedDraft).json() as { id: string; progress_notes: string };
  const photoResponse = await uploadedPhoto;
  const uploadedRecords = await photoResponse.json() as { entity_id: string }[];
  expect(saved.id).toBe(original.id);
  expect(saved.progress_notes).toBe('Local notes to preserve.');
  expect(uploadedRecords).toHaveLength(1);
  expect(uploadedRecords[0]?.entity_id).toBe(original.id);
  expect(photoUploads).toHaveLength(1);
  expect(recoverySequence).toEqual(['draft-saved', 'evidence-upload-started']);
  await expect(page.getByText('1 file saved.', { exact: true })).toBeVisible();
  await page.unroute(`**/api/v1/supervisor-updates/${original.id}`);
  await expect(page.getByLabel('Progress notes')).toHaveValue('Typed while the save was pending.');
  const latestSave = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === `/api/v1/supervisor-updates/${original.id}` &&
      response.request().method() === 'PUT' && response.ok();
  });
  await page.getByRole('button', { name: 'Save draft' }).click();
  const latest = await (await latestSave).json() as { progress_notes: string };
  expect(latest.progress_notes).toBe('Typed while the save was pending.');
});
