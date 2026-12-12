import { execFileSync } from 'node:child_process';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

test.use({ serviceWorkers: 'block' });

async function signIn(page: Page, role = 'managing_director') {
  const account = JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python',
    ['-m', 'tests.browser_fixtures', 'seed', '--role', role],
    { cwd: fileURLToPath(new URL('../../backend/', import.meta.url)), encoding: 'utf8' }
  )) as { email: string; password: string };
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('Missing synthetic verification code.');
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  await expect(page.getByRole('heading', { level: 1, name: /^Good (morning|afternoon|evening)/ })).toBeVisible();
}

for (const role of ['managing_director', 'group_project_manager']) {
  test(`dashboard leads ${role} with what waits on them`, async ({ page }) => {
    await signIn(page, role);
    const main = page.getByRole('main');
    await expect(main.getByRole('heading', { name: 'Action needed' })).toBeVisible();
    await expect(main.getByRole('link', { name: /^Waiting on you \d+/ })).toHaveAttribute('href', '/approvals?tab=workflow');
    await expect(main.locator('details[data-testid="site-status"]')).not.toHaveAttribute('open', '');
    await expect(page.getByRole('navigation', { name: 'Portal navigation' }).getByRole('link', { name: /^Approvals( \d+\+? waiting)?$/ })).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(main.getByRole('link', { name: /^Waiting on you \d+/ })).toBeVisible();
    const feedback = await page.getByRole('button', { name: 'Send feedback', exact: true }).boundingBox();
    expect(feedback?.height).toBeGreaterThanOrEqual(44);
    expect(feedback?.width).toBeGreaterThanOrEqual(44);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  });
}

test('dashboard distinguishes missing summary and confirmed empty activity', async ({ page }) => {
  let available = false;
  await page.route('**/api/v1/dashboard/summary', (route) => available
    ? route.fulfill({
      json: {
        active_projects: 0, pending_reports: 2, approved_reports: 0, pending_documents: 0,
        unread_notifications: 0, recent_activity: []
      }
    })
    : route.fulfill({ status: 500, json: { detail: 'Synthetic failure' } }));
  await page.route('**/api/v1/dashboard/birthdays?*', (route) =>
    route.fulfill({ status: 403, json: { detail: 'Synthetic denial' } }));
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill({ status: 500, json: { detail: 'Synthetic failure' } }));

  await signIn(page);
  await expect(page.getByText('Could not load the operations overview.')).toBeVisible();
  await expect(page.getByText('No recent activity')).toHaveCount(0);
  await expect(page.getByText('Active projects', { exact: true })).toHaveCount(0);
  await expect(page.getByRole('region', { name: /Upcoming birthdays/ }).getByText('Access denied')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Notifications, unread count unavailable' })).toBeVisible();

  available = true;
  await page.getByRole('alert').filter({ hasText: 'Could not load the operations overview.' })
    .getByRole('button', { name: 'Retry' }).click();
  await expect(page.getByText('Active projects', { exact: true })).toBeVisible();
  await expect(page.getByText('No recent activity')).toBeVisible();
  const metric = page.getByRole('link', { name: /Active projects 0/ });
  await page.keyboard.press('Tab');
  await metric.focus();
  await expect(metric).toBeFocused();
  await expect(metric).toHaveCSS('outline-style', 'solid');
});

test('readiness requires the database field and verifies reconnect', async ({ page, context }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  let ready = false;
  await page.route('**/health/readiness', (route) => route.fulfill({
    json: ready ? { status: 'ready', database: 'connected' } : { status: 'ready' }
  }));
  await signIn(page);
  await expect(page.getByText('Portal temporarily unavailable')).toBeVisible();
  await context.setOffline(true);
  await expect(page.getByText(/Offline — eligible drafts/)).toBeVisible();
  ready = true;
  await context.setOffline(false);
  await expect(page.getByText('Portal temporarily unavailable')).toHaveCount(0);
  await expect(page.getByText('Checking connection…')).toHaveCount(0);
});

test('a successful connection check keeps the portal content in place', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  let confirmReady!: () => void;
  const ready = new Promise<void>((resolve) => { confirmReady = resolve; });
  await page.route('**/health/readiness', async (route) => {
    await ready;
    await route.fulfill({ json: { status: 'ready', database: 'connected' } });
  });

  try {
    await signIn(page);
    await expect(page.locator('header').getByRole('status').filter({
      hasText: 'Checking connection…'
    })).toHaveCount(1);
    const main = page.getByRole('main');
    const checking = await main.evaluate((element) => element.getBoundingClientRect().top);
    confirmReady();
    await expect(page.getByText('Checking connection…')).toHaveCount(0);
    const connected = await main.evaluate((element) => element.getBoundingClientRect().top);
    expect(connected).toBe(checking);
  } finally {
    confirmReady();
  }
});

test('dashboard keeps independently fetched dates below the first summary layout', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  let finishSummary!: () => void;
  const pending = new Promise<void>((resolve) => { finishSummary = resolve; });
  await page.route('**/api/v1/dashboard/summary', async (route) => {
    await pending;
    await route.continue();
  });
  const birthdayRequest = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/dashboard/birthdays' && response.ok()
  );
  const anniversaryRequest = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/dashboard/anniversaries' && response.ok()
  );
  const birthdays = page.getByRole('region', { name: /Upcoming birthdays/ });
  const anniversaries = page.getByRole('region', { name: /Work anniversaries/ });

  try {
    await signIn(page);
    await Promise.all([birthdayRequest, anniversaryRequest]);
    await expect(page.getByRole('heading', { name: 'Action needed' })).toBeVisible();
    expect(await birthdays.count()).toBe(0);
    expect(await anniversaries.count()).toBe(0);
    finishSummary();
    await expect(page.getByText(/^(Waiting on you|Active projects)$/).first()).toBeVisible();
    await expect(birthdays).toBeVisible();
    await expect(anniversaries).toBeVisible();
  } finally {
    finishSummary();
  }
});

test('overdue leads to the filtered inbox and the filter can be cleared', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await signIn(page);
  const overdue = page.getByRole('link', { name: /^Overdue \d+/ });
  await expect(overdue).toHaveAttribute('href', '/approvals?tab=workflow&overdue=true');
  await expect(page.getByRole('region', { name: 'Quick create' })).toHaveCSS('position', 'static');
  const loaded = (filtered: boolean) => page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/approvals' && url.searchParams.get('box') === 'inbox' &&
      url.searchParams.get('status_group') === 'open' &&
      url.searchParams.get('overdue') === (filtered ? 'true' : null) && response.ok();
  });
  const filtered = loaded(true);
  await overdue.click();
  const body = (await (await filtered).json()) as { total: number };
  const status = page.getByRole('combobox', { name: 'Approval status' });
  await expect(status).toHaveValue('overdue');
  await expect(page.getByText(`${body.total} overdue`, { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Inbox', exact: true })).toHaveAttribute('aria-pressed', 'true');
  const all = loaded(false);
  await status.selectOption('open');
  await all;
  await expect(page).toHaveURL('/approvals?tab=workflow');
  await page.goBack();
  await expect(status).toHaveValue('overdue');
});

for (const role of ['group_project_manager', 'managing_director', 'operations_director']) {
  test(`finance supplier filter follows company scope for ${role}`, async ({ page }) => {
    const reads: number[] = [];
    page.on('response', (response) => {
      if (new URL(response.url()).pathname === '/api/v1/finance/supplier-options') {
        reads.push(response.status());
      }
    });
    await signIn(page, role);
    await page.getByRole('navigation', { name: 'Portal navigation' }).getByRole('link', { name: 'Finance' }).click();
    await expect(page.getByRole('heading', { name: 'Invoices and payments' })).toBeVisible();
    await page.waitForLoadState('networkidle');
    const supplier = page.getByRole('combobox', { name: 'Supplier filter', exact: true });
    if (role === 'group_project_manager') {
      await expect(supplier).toHaveCount(0);
      await expect(page.getByRole('combobox', { name: 'Project filter', exact: true })).toBeVisible();
      expect(reads).toEqual([]);
    } else {
      await expect(supplier).toBeVisible();
      await expect.poll(() => reads).toEqual([200]);
    }
  });
}

test('action list expands without leaving the dashboard', async ({ page }) => {
  await page.route('**/api/v1/notifications?*', async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get('unread') !== 'true') return route.continue();
    const items = Array.from({ length: 7 }, (_, index) => ({
      id: String(index), title: `Work item ${index}`, is_read: false,
      body: `Review assigned work.\n\nOpen approvals: ${url.origin}/approvals`,
      created_at: `2026-12-0${index + 1}T12:00:00Z`
    }));
    await route.fulfill({ json: { items, total: items.length } });
  });
  await signIn(page);
  const work = page.getByRole('region', { name: 'Action needed' });
  await expect(work.getByRole('listitem')).toHaveCount(5);
  await work.getByRole('button', { name: 'Show 2 more' }).click();
  await expect(work.getByRole('listitem')).toHaveCount(7);
  await expect(work.getByRole('link', { name: 'View unread notifications' }))
    .toHaveAttribute('href', '/notifications?show=unread');
  await work.getByRole('button', { name: 'Show fewer' }).click();
  await expect(work.getByRole('listitem')).toHaveCount(5);
});
