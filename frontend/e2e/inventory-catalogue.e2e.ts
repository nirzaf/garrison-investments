import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

type Account = { email: string; password: string };
type Session = { accessToken: string };
const backendDirectory = fileURLToPath(new URL('../../backend/', import.meta.url));

function seedCatalogueManager(): Account {
  return JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python',
    ['-m', 'tests.browser_fixtures', 'seed', '--role', 'inventory_catalogue_manager'],
    { cwd: backendDirectory, encoding: 'utf8' }
  )) as Account;
}

async function signIn(page: Page, account: Account): Promise<Session> {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The synthetic sign-in code was unavailable.');
  await page.getByLabel('Verification code').fill(code);
  const verified = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/auth/verify-otp' && response.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const response = await verified;
  expect(response.status()).toBe(200);
  return { accessToken: (await response.json()).access_token as string };
}

test('catalogue manager uses the dedicated workspace and cannot access broader inventory', async ({ page }) => {
  const notificationRequests: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api/v1/notifications')) {
      notificationRequests.push(request.url());
    }
  });
  const session = await signIn(page, seedCatalogueManager());
  const headers = { Authorization: `Bearer ${session.accessToken}` };
  await expect(page).toHaveURL(/\/inventory\/catalogue$/);
  await expect(page.getByRole('main')).toHaveCount(1);
  const desktop = page.viewportSize()!;
  await page.setViewportSize({ width: 320, height: 640 });
  const shortcuts = page.getByRole('navigation', { name: 'Quick navigation' });
  await expect(shortcuts.getByRole('button', { name: 'More' })).toHaveCount(0);
  await expect(shortcuts.getByRole('link', { name: 'Inventory Catalogue' })).toBeVisible();
  await page.setViewportSize(desktop);
  await expect(page.getByRole('heading', { name: 'Inventory Catalogue', exact: true })).toBeVisible();
  await page.waitForLoadState('networkidle');
  await expect(page.getByRole('link', { name: 'Garrisons Construction Internal Portal' }))
    .toHaveAttribute('href', '/inventory/catalogue');
  await expect(page.getByRole('link', { name: 'Inventory Catalogue', exact: true })).toBeVisible();
  for (const restrictedLink of ['Dashboard', 'Projects', 'Reports', 'Materials', 'Suppliers', 'Finance', 'Approvals', 'Users']) {
    await expect(page.getByRole('link', { name: restrictedLink, exact: true })).toHaveCount(0);
  }
  expect(notificationRequests).toEqual([]);
  await page.getByRole('button', { name: 'Account menu' }).click();
  await expect(page.getByRole('link', { name: 'User Manual', exact: true })).toHaveCount(0);

  await page.goto('/finance');
  const returnLink = page.getByRole('link', { name: 'Back to Inventory Catalogue', exact: true });
  await expect(returnLink).toBeVisible();
  await returnLink.click();
  await expect(page).toHaveURL(/\/inventory\/catalogue$/);
  await expect(page.getByRole('main')).toHaveCount(1);

  const marker = `CAT-${randomUUID().slice(0, 8)}`;
  await page.getByRole('button', { name: 'Add item', exact: true }).click();
  await page.getByRole('textbox', { name: 'Item name' }).fill(`Synthetic catalogue ${marker}`);
  await page.getByRole('textbox', { name: 'Item code' }).fill(marker);
  await page.getByRole('textbox', { name: 'Category' }).fill('Synthetic');
  await page.getByRole('combobox', { name: 'Unit' }).selectOption('Nos');
  const creation = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/inventory/catalogue/items' &&
    response.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Create item', exact: true }).click();
  const created = await creation;
  expect(created.status()).toBe(201);
  const body = await created.json() as { id: string; name: string; unit_cost?: unknown };
  expect(body.name).toBe(`Synthetic catalogue ${marker}`);
  expect(body).not.toHaveProperty('unit_cost');
  await expect(page.getByText(body.name, { exact: true })).toBeVisible();

  const editedName = `${body.name} edited`;
  await page.getByRole('row').filter({ hasText: body.name }).getByRole('button', { name: 'Edit' }).click();
  await page.getByRole('textbox', { name: 'Item name' }).fill(editedName);
  const update = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/inventory/catalogue/items/${body.id}` &&
    response.request().method() === 'PUT'
  );
  await page.getByRole('button', { name: 'Save changes', exact: true }).click();
  expect((await update).status()).toBe(200);
  await expect(page.getByText(editedName, { exact: true })).toBeVisible();

  const editedRow = page.getByRole('row').filter({ hasText: editedName });
  const deactivate = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/inventory/catalogue/items/${body.id}/lifecycle` &&
    response.request().method() === 'PATCH'
  );
  await editedRow.getByRole('button', { name: 'Deactivate' }).click();
  expect((await deactivate).status()).toBe(200);
  await expect(page.getByText(editedName, { exact: true })).toHaveCount(0);

  await page.getByRole('combobox', { name: 'Item status' }).selectOption('all');
  const inactiveRow = page.getByRole('row').filter({ hasText: editedName });
  await expect(inactiveRow.getByText('Inactive', { exact: true })).toBeVisible();
  const activate = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/inventory/catalogue/items/${body.id}/lifecycle` &&
    response.request().method() === 'PATCH'
  );
  let releaseRefresh!: () => void;
  const holdRefresh = new Promise<void>((resolve) => { releaseRefresh = resolve; });
  await page.route('**/api/v1/inventory/catalogue/items?*', async (route) => {
    await holdRefresh;
    await route.continue();
  }, { times: 1 });
  try {
    await inactiveRow.getByRole('button', { name: 'Activate' }).click();
    expect((await activate).status()).toBe(200);
    await expect(page.getByText('Refreshing catalogue…')).toBeVisible();
    await expect(inactiveRow.getByRole('button', { name: 'Archive' })).toBeDisabled();
    await expect(inactiveRow.getByRole('button', { name: 'Edit' })).toBeDisabled();
  } finally {
    releaseRefresh();
  }

  const activeRow = page.getByRole('row').filter({ hasText: editedName });
  await activeRow.getByRole('button', { name: 'Archive' }).click();
  const archive = page.waitForResponse((response) =>
    new URL(response.url()).pathname === `/api/v1/inventory/catalogue/items/${body.id}/lifecycle` &&
    response.request().method() === 'PATCH'
  );
  await page.getByRole('button', { name: 'Archive item', exact: true }).click();
  expect((await archive).status()).toBe(200);
  await expect(page.getByText(editedName, { exact: true })).toHaveCount(0);
  const archived = await page.request.get(`/api/v1/inventory/catalogue/items/${body.id}`, { headers });
  expect(archived.status()).toBe(404);

  for (const path of [
    '/api/v1/inventory/items', '/api/v1/inventory/locations', '/api/v1/inventory/movements',
    '/api/v1/suppliers', '/api/v1/projects', '/api/v1/users', '/api/v1/notifications',
    '/api/v1/notifications/unread-count', '/api/v1/approvals'
  ]) {
    const denied = await page.request.get(path, { headers });
    expect(denied.status(), path).toBe(403);
  }
});
