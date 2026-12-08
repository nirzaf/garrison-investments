import { execFileSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test } from '@playwright/test';

import type { components } from '../src/api/schema';

type Profile = components['schemas']['EmployeeSensitiveResponse'];
type Findings = components['schemas']['HrEmployeeDataQualityPage'];
const backendDir = fileURLToPath(new URL('../../backend/', import.meta.url));

for (const width of [1280, 390]) {
  test(`CE-03 HR corrects a source DOB privately and handles a real revision conflict at ${width}px`, async ({
    page,
    request
  }) => {
    const pageErrors: string[] = [];
    const failedPrivateRequests: string[] = [];
    page.on('pageerror', error => pageErrors.push(error.message));
    page.on('requestfailed', failed => {
      if (/\/hr\/(employee-data-quality|employees\/[^/]+\/private)$/.test(new URL(failed.url()).pathname) &&
          failed.failure()?.errorText !== 'net::ERR_ABORTED') {
        failedPrivateRequests.push(failed.failure()?.errorText ?? 'Unknown private request failure');
      }
    });
    await page.setViewportSize({ width, height: 900 });
    const account = JSON.parse(
      execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', [
        '-m', 'tests.browser_fixtures', 'seed', '--role', 'hr_manager'
      ], { cwd: backendDir, encoding: 'utf8' })
    ) as { email: string; password: string };
    await page.goto('/login');
    await page.getByLabel('Email', { exact: true }).fill(account.email);
    await page.getByLabel('Password', { exact: true }).fill(account.password);
    await page.getByRole('button', { name: 'Continue' }).click();
    const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
    if (!code) throw new Error('The synthetic test API did not expose its verification code.');
    const verified = page.waitForResponse('**/auth/verify-otp');
    await page.getByLabel('Verification code').fill(code);
    await page.getByRole('button', { name: 'Verify and sign in' }).click();
    const login = await (await verified).json() as { access_token: string };
    await expect(page).not.toHaveURL(/\/login$/);
    const headers = { Authorization: `Bearer ${login.access_token}` };
    const codePrefix = `CE03-${randomBytes(16).toString('hex')}`;
    const created = await request.post('/api/v1/hr/employees', {
      headers,
      data: {
        employee_code: codePrefix,
        first_name: 'Synthetic',
        last_name: 'Source DOB',
        employment_status: 'active',
        join_date: '2025-01-01'
      }
    });
    expect(created.status()).toBe(201);
    const employee = await created.json() as { id: string };
    const privateUrl = `/api/v1/hr/employees/${employee.id}/private`;

    await page.goto('/hr');
    await page.getByRole('button', { name: 'Directory & Org', exact: true }).click();
    const panel = page.getByRole('heading', { name: 'Employee data quality review' }).locator('xpath=../../..');
    const finding = panel.locator('article').filter({ hasText: codePrefix });
    await expect(finding).toContainText('missing birth date');
    expect(await finding.innerText()).not.toMatch(/\b\d{4}-\d{2}-\d{2}\b/);
    await expect(panel).toContainText('Employees requiring review:');
    await finding.getByRole('button', { name: 'Inspect employee' }).click();
    const selected = page.getByRole('heading', { name: 'Selected Employee' }).locator('..');
    const birthDate = selected.getByLabel('Verified date of birth');
    await expect(birthDate).toBeEnabled();
    await expect(birthDate).toHaveValue('');

    await birthDate.fill('2099-01-01');
    let saved = page.waitForResponse(response =>
      response.url().endsWith(privateUrl) && response.request().method() === 'PUT'
    );
    await selected.getByRole('button', { name: 'Encrypt & Save', exact: true }).click();
    expect((await saved).status()).toBe(422);
    const validationNotice = page.getByText(/The birth date cannot be in the future\./);
    await expect(validationNotice).toContainText(
      'Review the affected record or field and correct the issue before trying again.'
    );
    await expect(birthDate).toHaveValue('2099-01-01');

    await birthDate.fill('1996-02-29');
    saved = page.waitForResponse(response =>
      response.url().endsWith(privateUrl) && response.request().method() === 'PUT'
    );
    await selected.getByRole('button', { name: 'Encrypt & Save', exact: true }).click();
    expect((await saved).status()).toBe(200);
    await expect(finding).toHaveCount(0); // Successful correction refreshes the issue projection.
    await expect(birthDate).toHaveValue('1996-02-29');
    const current = await request.get(privateUrl, { headers });
    expect(current.headers()['cache-control']).toBe('no-store');
    const profile = await current.json() as Profile;
    expect(profile.date_of_birth).toBe('1996-02-29');

    // A real concurrent private edit makes the browser's original revision stale.
    const competing = await request.put(privateUrl, {
      headers,
      data: { expected_revision: profile.record_revision, personal_phone: '000-CE03-SYNTHETIC' }
    });
    expect(competing.status()).toBe(200);
    await birthDate.fill('1995-01-01');
    saved = page.waitForResponse(response =>
      response.url().endsWith(privateUrl) && response.request().method() === 'PUT'
    );
    await selected.getByRole('button', { name: 'Encrypt & Save', exact: true }).click();
    expect((await saved).status()).toBe(409);
    await expect(birthDate).toHaveValue('1995-01-01');
    await selected.getByRole('button', { name: 'Reload private vault', exact: true }).click();
    await expect(birthDate).toHaveValue('1996-02-29');

    const issues = await request.get('/api/v1/hr/employee-data-quality', { headers });
    const body = await issues.json() as Findings;
    expect(body.items.every(item => !('date_of_birth' in item) && !('join_date' in item))).toBe(true);
    expect(body.items.some(item => item.employee_id === employee.id)).toBe(false);
    await page.reload();
    await page.getByRole('button', { name: 'Directory & Org', exact: true }).click();
    await page.getByRole('row').filter({ hasText: codePrefix }).getByRole('button', { name: 'Inspect', exact: true }).click();
    await expect(page.getByLabel('Verified date of birth')).toHaveValue('1996-02-29');
    expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)).toBe(false);
    const directory = page.getByRole('region', { name: 'Employee directory', exact: true });
    await directory.focus();
    await expect(directory).toBeFocused();
    if (width === 390) {
      expect(await directory.evaluate(element => element.scrollWidth > element.clientWidth)).toBe(true);
      await directory.evaluate(element => { element.scrollLeft = 0; });
      await directory.press('ArrowRight');
      await expect.poll(() => directory.evaluate(element => element.scrollLeft)).toBeGreaterThan(0);
    }
    expect(pageErrors).toEqual([]);
    expect(failedPrivateRequests).toEqual([]);
  });
}
