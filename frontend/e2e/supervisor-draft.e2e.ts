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
