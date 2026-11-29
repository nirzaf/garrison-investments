import { execFileSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

const backendDir = fileURLToPath(new URL('../../backend/', import.meta.url));

async function signIn(page: Page): Promise<Record<string, string>> {
  const account = JSON.parse(execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', [
    '-m', 'tests.browser_fixtures', 'seed', '--role', 'hr_manager'
  ], { cwd: backendDir, encoding: 'utf8' })) as { email: string; password: string };
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The synthetic API did not expose its verification code.');
  const verified = page.waitForResponse('**/auth/verify-otp');
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const login = await (await verified).json() as { access_token: string };
  await expect(page).not.toHaveURL(/\/login$/);
  return { Authorization: `Bearer ${login.access_token}` };
}

for (const width of [1280, 390]) {
  test(`CFG-01 displays exact synthetic brackets before independent rejection at ${width}px`, async ({
    page, browser, request
  }) => {
    const pageErrors: string[] = [];
    const failedPolicyRequests: string[] = [];
    function observe(target: Page) {
      target.on('pageerror', error => pageErrors.push(error.message));
      target.on('requestfailed', failed => {
        if (failed.url().includes('/hr/leave/policies') &&
            failed.failure()?.errorText !== 'net::ERR_ABORTED') {
          failedPolicyRequests.push(failed.failure()?.errorText ?? 'Unknown request failure');
        }
      });
    }
    observe(page);
    await page.setViewportSize({ width, height: 900 });
    const maker = await signIn(page);
    const suffix = randomBytes(4).toString('hex');
    const policyCode = `SYNTHETIC-CFG01-${suffix}`;
    const source = `SYNTHETIC-CFG01/rev-${suffix}; test only, not HR policy evidence`;
    const typeResponse = await request.post('/api/v1/hr/leave/types', {
      headers: maker, data: { code: policyCode, name: policyCode }
    });
    expect(typeResponse.status()).toBe(201);
    const leaveType = await typeResponse.json() as { id: string; is_active: boolean };
    expect(leaveType.is_active).toBe(false);
    await page.goto('/hr');
    await page.getByRole('button', { name: 'Leave', exact: true }).click();
    await page.getByText('Leave policy proposals', { exact: true }).click();
    await page.getByLabel('Policy code', { exact: true }).fill(policyCode);
    await page.getByLabel('Policy name', { exact: true }).fill('Synthetic CFG-01 proposal');
    await page.getByRole('combobox', { name: 'Policy leave type', exact: true })
      .selectOption(leaveType.id);
    await page.getByRole('combobox', { name: 'Garrisons managed entitlement profile', exact: true })
      .selectOption('garrisons_annual_v1');
    const profile = {
      profile: 'garrisons_annual_v1', source_reference: source,
      calendar_year_basis: 'calendar_join_year',
      service_start_rule: 'current_continuous_employment_only', rehire_rule: 'current_period_only',
      completed_month_rule: 'clamp_from_original_start', seven_day_block_basis: 'calendar_days',
      second_year_brackets: [
        { from_month: 1, from_day: 1, through_month: 2, through_day: 28, days: '4.00' },
        { from_month: 2, from_day: 29, through_month: 2, through_day: 29, days: '8.25' },
        { from_month: 3, from_day: 1, through_month: 12, through_day: 31, days: '14.00' }
      ]
    };
    const profileField = page.getByLabel('Approved rule profile JSON (optional for generic policies)');
    await profileField.fill(JSON.stringify({
      ...profile, second_year_brackets: profile.second_year_brackets.filter(b => b.from_day !== 29)
    }));
    await page.getByLabel('Effective from', { exact: true }).fill('2026-01-01');
    await page.getByLabel('Effective through', { exact: true }).fill('2026-12-31');
    await page.getByLabel('Annual entitlement', { exact: true }).fill('14.00');
    await page.getByRole('combobox', { name: 'Accrual frequency', exact: true })
      .selectOption('annual');
    await page.getByLabel('Expire days above the carry-forward cap at year-end').check();
    let proposed = page.waitForResponse(response =>
      response.url().endsWith('/hr/leave/policies') && response.request().method() === 'POST'
    );
    await page.getByRole('button', { name: 'Propose leave policy', exact: true }).click();
    expect((await proposed).status()).toBe(422);
    await expect(profileField).not.toHaveValue('');
    await expect(page.getByRole('alert')).toBeVisible();
    await profileField.fill(JSON.stringify(profile));
    proposed = page.waitForResponse(response =>
      response.url().endsWith('/hr/leave/policies') && response.request().method() === 'POST'
    );
    await page.getByRole('button', { name: 'Propose leave policy', exact: true }).click();
    const response = await proposed;
    expect(response.status()).toBe(201);
    const draft = await response.json() as { id: string; status: string; is_active: boolean };
    expect(draft.status).toBe('draft');
    expect(draft.is_active).toBe(false);
    const ownDraft = page.getByRole('article').filter({ hasText: policyCode });
    await expect(ownDraft).toContainText(source);
    await expect(ownDraft.getByRole('button', { name: 'Approve leave policy' })).toHaveCount(0);

    const reviewerContext = await browser.newContext({ viewport: { width, height: 900 } });
    try {
      const reviewerPage = await reviewerContext.newPage();
      observe(reviewerPage);
      await signIn(reviewerPage);
      await reviewerPage.goto('/hr');
      await reviewerPage.getByRole('button', { name: 'Leave', exact: true }).click();
      await reviewerPage.getByText('Leave policy proposals', { exact: true }).click();
      const review = reviewerPage.getByRole('article').filter({ hasText: policyCode });
      await expect(review).toContainText(source);
      await expect(review).toContainText('2026-01-01 through 2026-12-31');
      const table = review.getByRole('table', { name: 'Second-year annual entitlement brackets' });
      await expect(table.getByRole('row')).toHaveCount(4);
      await expect(table.getByRole('row').nth(1)).toHaveText('01-0102-284.00');
      await expect(table.getByRole('row').nth(2)).toHaveText('02-2902-298.25');
      await expect(table.getByRole('row').nth(3)).toHaveText('03-0112-3114.00');
      await expect(review.getByRole('button', { name: 'Approve leave policy' })).toBeVisible();
      await expect(review).toContainText('Seven-day block basis: calendar days');
      await review.screenshot({ path: test.info().outputPath(`garr51-cfg01-review-${width}.png`) });
      const layout = await reviewerPage.evaluate(() => ({
        width: window.innerWidth,
        scroll: document.documentElement.scrollWidth
      }));
      expect(layout.scroll, JSON.stringify(layout)).toBeLessThanOrEqual(layout.width);
      await review.getByLabel('Rejection reason', { exact: true })
        .fill('Synthetic regression only; approved HR source is absent');
      const decided = reviewerPage.waitForResponse(`**/leave/policies/${draft.id}/decision`);
      await review.getByRole('button', { name: 'Reject leave policy', exact: true }).click();
      expect((await decided).status()).toBe(200);
      await expect(review).toContainText('rejected');
      const types = await request.get('/api/v1/hr/leave/types', { headers: maker });
      const body = await types.json() as { items: { id: string; is_active: boolean }[] };
      expect(body.items.find(type => type.id === leaveType.id)?.is_active).toBe(false);
      expect(pageErrors).toEqual([]);
      expect(failedPolicyRequests).toEqual([]);
    } finally {
      await reviewerContext.close();
    }
  });
}
