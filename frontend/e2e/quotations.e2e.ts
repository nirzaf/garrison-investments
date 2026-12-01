import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

const backend = fileURLToPath(new URL('../../backend/', import.meta.url));
const endpoint = '/api/v1/quotations';
const pdf = (name: string) => ({
  name,
  mimeType: 'application/pdf',
  buffer: Buffer.from(`%PDF-1.4\n1 0 obj<<>>endobj\n% ${name}\n%%EOF`)
});

async function signIn(page: Page, role: string) {
  const { email, password } = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed', '--role', role],
      { cwd: backend, encoding: 'utf8' }
    )
  ) as { email: string; password: string };
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  const verified = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/verify-otp') && response.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const { access_token } = (await (await verified).json()) as { access_token: string };
  await expect(page).toHaveURL(/\/dashboard$/);
  return { Authorization: `Bearer ${access_token}` };
}

async function fillQuotation(page: Page, quotationNumber: string) {
  await page.getByRole('button', { name: 'Add quotation', exact: true }).click();
  await page.getByLabel('Quotation number', { exact: true }).fill(quotationNumber);
  await page.getByLabel('Client name', { exact: true }).fill('Synthetic Client');
  await page.getByRole('textbox', { name: 'Description', exact: true }).fill('Synthetic scope');
  await page.getByLabel('Quotation date', { exact: true }).fill('2026-01-01');
  await page.getByLabel(/Quotation amount/).fill('123.45');
}

test('itemized quotations require a preview and save one authenticated PDF version', async ({
  browser, page, request
}) => {
  const owner = await signIn(page, 'group_project_manager');
  await page.goto('/quotations');
  const number = `Print fixture ${randomUUID().slice(0, 8)}`;
  const calls: string[] = [];
  page.on('request', (entry) => {
    const url = new URL(entry.url());
    if (url.pathname.startsWith(endpoint) && /\/pdf\/|\/attachments/.test(url.pathname)) {
      calls.push(`${entry.method()} ${url.pathname}`);
    }
  });
  await fillQuotation(page, number);
  const created = page.waitForResponse((entry) =>
    entry.url().endsWith(endpoint) && entry.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  const record = await (await created).json();
  const row = page.getByRole('row').filter({ hasText: number });
  await expect(row).toBeVisible();
  expect(calls).toEqual([]);
  await row.getByRole('button', { name: /Compose PDF for/ }).click();
  const composer = page.getByRole('region', { name: /Compose PDF for/ });
  await expect(composer.getByRole('button', { name: 'Generate and save PDF' })).toBeDisabled();
  const item = composer.getByRole('group', { name: 'Item 1' });
  await item.getByLabel('Description', { exact: true }).fill('Synthetic filter valve');
  await item.getByLabel('Unit', { exact: true }).fill('Nos');
  await item.getByLabel('Quantity', { exact: true }).fill('1');
  await item.getByLabel('Unit rate', { exact: true }).fill('123.45');
  await item.getByLabel('Discount', { exact: true }).fill('0');
  await composer.getByLabel('Tax amount').fill('1');
  await composer.getByRole('button', { name: 'Preview itemized quotation PDF' }).click();
  await expect(composer.getByRole('alert')).toContainText('must match the saved quotation amount');
  await composer.getByLabel('Tax amount').fill('0');
  const previewTrigger = composer.getByRole('button', { name: 'Preview itemized quotation PDF' });
  await previewTrigger.focus();
  await previewTrigger.press('Enter');
  await expect(page.getByRole('dialog', { name: 'Preview itemized quotation PDF' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(previewTrigger).toBeFocused();
  await expect(composer.getByRole('button', { name: 'Generate and save PDF' })).toBeDisabled();
  await composer.getByRole('checkbox', { name: /I reviewed the preview/ }).check();
  await composer.getByRole('button', { name: 'Generate and save PDF' }).click();
  await expect(page.getByText('Saved quotation PDF version 1.')).toBeVisible();
  await row.getByRole('button', { name: /PDF history for/ }).click();
  const history = page.getByRole('region', { name: 'Quotation PDF history' });
  await expect(history.getByText(/Version 1 · Generated/)).toBeVisible();
  const download = page.waitForEvent('download');
  await history.getByRole('button', { name: 'Download version 1 PDF' }).click();
  const artifact = await download;
  const path = await artifact.path();
  expect(path).toBeTruthy();
  expect((await readFile(path!)).subarray(0, 5).toString()).toBe('%PDF-');
  expect(calls.filter((entry) => entry.endsWith('/pdf/generate'))).toHaveLength(1);

  const versions = await request.get(`${endpoint}/${record.id}/attachments`, { headers: owner });
  expect((await versions.json()).total).toBe(1);
  const desktop = page.viewportSize()!;
  for (const width of [320, 375, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(history.getByRole('button', { name: 'Download version 1 PDF' })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth))
      .toBeLessThanOrEqual(1);
    expect((await history.getByRole('button', { name: 'Download version 1 PDF' }).boundingBox())?.height)
      .toBeGreaterThanOrEqual(44);
  }
  await page.setViewportSize(desktop);
  const director = await browser.newPage();
  try {
    await signIn(director, 'operations_director');
    await director.goto('/quotations');
    const visible = director.getByRole('row').filter({ hasText: number });
    await expect(visible).toBeVisible();
    await expect(visible.getByRole('button', { name: /Compose PDF for/ })).toHaveCount(0);
    await expect(visible.getByRole('button', { name: /PDF history for/ })).toBeVisible();
  } finally {
    await director.close();
  }
});

for (const outcome of ['committed', 'uncommitted', 'access denied'] as const) {
  test(`quotation PDF save reconnects after an interrupted response (${outcome})`, async ({
    page, context, request
  }) => {
    const owner = await signIn(page, 'group_project_manager');
    await page.goto('/quotations');
    const number = `Reconnect print fixture ${randomUUID().slice(0, 8)}`;
    await fillQuotation(page, number);
    const created = page.waitForResponse((response) =>
      response.url().endsWith(endpoint) && response.request().method() === 'POST'
    );
    await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
    const record = await (await created).json();
    const quotationPath = `${endpoint}/${record.id}`;
    const generatePath = `**${quotationPath}/pdf/generate`;
    const detailPath = `**${quotationPath}`;

    const row = page.getByRole('row').filter({ hasText: number });
    await row.getByRole('button', { name: /Compose PDF for/ }).click();
    const composer = page.getByRole('region', { name: /Compose PDF for/ });
    const item = composer.getByRole('group', { name: 'Item 1' });
    const description = item.getByLabel('Description', { exact: true });
    await description.fill('Synthetic filter valve');
    await item.getByLabel('Unit', { exact: true }).fill('Nos');
    await item.getByLabel('Quantity', { exact: true }).fill('1');
    await item.getByLabel('Unit rate', { exact: true }).fill('123.45');
    await item.getByLabel('Discount', { exact: true }).fill('0');
    await composer.getByLabel('Tax amount').fill('0');
    await composer.getByRole('button', { name: 'Preview itemized quotation PDF' }).click();
    await expect(page.getByRole('dialog', { name: 'Preview itemized quotation PDF' })).toBeVisible();
    await page.keyboard.press('Escape');
    await composer.getByRole('checkbox', { name: /I reviewed the preview/ }).check();

    const writes: { key: string; body: string | null }[] = [];
    let historyReads = 0;
    page.on('request', (entry) => {
      if (new URL(entry.url()).pathname === `${quotationPath}/attachments`) historyReads += 1;
    });
    let captureSave!: () => void;
    const saveCaptured = new Promise<void>((resolve) => { captureSave = resolve; });
    let releaseSave!: () => void;
    const saveResponseHeld = new Promise<void>((resolve) => { releaseSave = resolve; });
    let captureAccess!: () => void;
    const accessCaptured = new Promise<void>((resolve) => { captureAccess = resolve; });
    let releaseAccess!: () => void;
    const accessResponseHeld = new Promise<void>((resolve) => { releaseAccess = resolve; });

    await page.route(generatePath, async (route) => {
      writes.push({ key: route.request().headers()['idempotency-key'], body: route.request().postData() });
      if (writes.length > 1) return route.continue();
      if (outcome === 'committed') expect((await route.fetch()).status()).toBe(200);
      captureSave();
      await saveResponseHeld;
      await route.abort('failed').catch(() => {});
    });
    try {
      await composer.getByRole('button', { name: 'Generate and save PDF' }).click();
      await saveCaptured;
      await context.setOffline(true);
      await expect(composer).toHaveCount(0);
      releaseSave();

      await page.route(detailPath, async (route) => {
        captureAccess();
        await accessResponseHeld;
        if (outcome === 'access denied') {
          return route.fulfill({ status: 404, json: { detail: 'Quotation unavailable' } });
        }
        await route.continue();
      });
      await context.setOffline(false);
      await accessCaptured;
      await expect(composer).toHaveCount(0);
      expect(historyReads).toBe(0);
      releaseAccess();

      switch (outcome) {
        case 'committed':
          await expect(page.getByText('Saved quotation PDF version 1.')).toBeVisible();
          expect(historyReads).toBe(1);
          expect(writes).toHaveLength(1);
          break;
        case 'uncommitted':
          await expect(composer.getByText(/The save outcome is unconfirmed/)).toBeVisible();
          await expect(description).toHaveValue('Synthetic filter valve');
          expect(historyReads).toBe(1);
          expect(writes).toHaveLength(1);
          await composer.getByRole('button', { name: 'Retry the same save' }).click();
          await expect(page.getByText('Saved quotation PDF version 1.')).toBeVisible();
          expect(writes).toHaveLength(2);
          expect(writes[0].key).toBeTruthy();
          expect(writes[1]).toEqual(writes[0]);
          break;
        case 'access denied':
          await expect(page.getByRole('button', { name: 'Close quotation documents' })).toBeVisible();
          await expect(composer).toHaveCount(0);
          expect(historyReads).toBe(0);
          expect(writes).toHaveLength(1);
          await page.getByRole('button', { name: 'Close quotation documents' }).click();
          await page.unroute(detailPath);
          await row.getByRole('button', { name: /Compose PDF for/ }).click();
          await expect(description).toHaveValue('');
          break;
      }

      const versions = await request.get(`${quotationPath}/attachments`, { headers: owner });
      expect((await versions.json()).total).toBe(outcome === 'access denied' ? 0 : 1);
    } finally {
      releaseSave();
      releaseAccess();
      await context.setOffline(false);
      await page.unroute(generatePath);
      await page.unroute(detailPath);
    }
  });
}

test('owners record, search, edit and replace quotation PDFs, and directors can download', async ({
  browser,
  page,
  request
}) => {
  const owner = await signIn(page, 'mep_project_manager');
  await page.getByRole('link', { name: 'Quotations', exact: true }).click();
  const number = `Quote/%_ ${randomUUID()}`;
  await fillQuotation(page, number);
  const created = page.waitForResponse(
    (response) => response.url().endsWith(endpoint) && response.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  const creation = await created;
  expect(creation.status()).toBe(201);
  const record = await creation.json();
  expect(record.attachment).toBeNull();
  const row = page.getByRole('row').filter({ hasText: number });
  await expect(row).toContainText('Pending');
  await expect(row).toContainText('No PDF');
  await expect(page.getByRole('button', { name: /Preview PDF/ })).toHaveCount(0);
  await page.getByLabel('Issued from').fill('2026-01-01');
  await page.getByLabel('Issued to').fill('2026-01-01');
  await page.getByRole('button', { name: 'Apply dates' }).click();
  await expect(row).toBeVisible();
  await expect(page.getByText('Matching search and date filters (all statuses)')).toBeVisible();
  await page.getByRole('button', { name: 'Clear dates' }).click();

  await row.getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByRole('combobox', { name: 'Status', exact: true }).selectOption('accepted');
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  await expect(row).toContainText('Accepted');
  await page.getByRole('combobox', { name: 'Filter by status' }).selectOption('rejected');
  await expect(page.getByText('No quotations match these filters.')).toBeVisible();
  await page.getByRole('combobox', { name: 'Filter by status' }).selectOption('accepted');
  await page.getByLabel('Search quotations').fill(number.toLowerCase());
  await expect(row).toBeVisible();

  await row.getByRole('button', { name: 'Attach PDF', exact: true }).click();
  await page.getByLabel('PDF', { exact: true }).setInputFiles(pdf('original.pdf'));
  await page.locator('form').getByRole('button', { name: 'Attach PDF', exact: true }).click();
  await expect(row.getByRole('button', { name: 'Download PDF', exact: false })).toBeVisible();
  await row.getByRole('button', { name: 'Replace PDF', exact: true }).click();
  await page.getByLabel('PDF', { exact: true }).setInputFiles(pdf('replacement.pdf'));
  const replace = page.locator('form').getByRole('button', { name: 'Replace PDF', exact: true });
  await expect(replace).toBeDisabled();
  await page.getByLabel('Replace the current PDF', { exact: true }).check();

  let staleCaptured!: () => void;
  let releaseStale!: () => void;
  const captured = new Promise<void>((resolve) => { staleCaptured = resolve; });
  const deferred = new Promise<void>((resolve) => { releaseStale = resolve; });
  let delayed = false;
  await page.route('**/api/v1/quotations?*', async (route) => {
    const search = new URL(route.request().url()).searchParams.get('search');
    if (search !== number.toUpperCase() || delayed) return route.fallback();
    delayed = true;
    const beforeReplacement = await route.fetch();
    const previous = await beforeReplacement.json();
    expect(previous.items[0].attachment.original_name).toBe('original.pdf');
    staleCaptured();
    await deferred;
    await route.fulfill({ response: beforeReplacement }).catch(() => {});
  });
  try {
    await page.getByLabel('Search quotations').fill(number.toUpperCase());
    await captured;
    const replaced = page.waitForResponse((response) =>
      response.url().endsWith(`${endpoint}/${record.id}/attachment`) &&
      response.request().method() === 'POST'
    );
    await replace.click();
    expect((await replaced).status()).toBe(201);
    await expect(row.getByRole('button', { name: 'Download PDF', exact: false })).toHaveAttribute(
      'title',
      'replacement.pdf'
    );
  } finally {
    releaseStale();
    await page.unroute('**/api/v1/quotations?*');
  }

  const directorPage = await browser.newPage();
  try {
    const director = await signIn(directorPage, 'managing_director');
    await directorPage.goto('/quotations');
    await directorPage.getByLabel('Search quotations').fill(number);
    const readOnly = directorPage.getByRole('row').filter({ hasText: number });
    await expect(readOnly).toBeVisible();
    await directorPage.setViewportSize({ width: 375, height: 812 });
    const card = directorPage.getByRole('listitem').filter({ hasText: number });
    await expect(card.getByRole('heading', { name: number })).toBeVisible();
    await expect(card).toContainText('123.45');
    await expect(card).toContainText('Accepted');
    expect(
      await directorPage.evaluate(() => document.documentElement.scrollWidth)
    ).toBeLessThanOrEqual(375);
    const preview = card.getByRole('button', { name: /Preview PDF/ });
    const previewBytes = directorPage.waitForResponse((response) =>
      response.url().endsWith(`${endpoint}/${record.id}/preview/content`) && response.ok()
    );
    await preview.focus();
    await directorPage.keyboard.press('Enter');
    const openPdf = directorPage.getByRole('link', { name: 'Open PDF preview' });
    await expect(openPdf).toBeVisible();
    const previewUrl = await openPdf.getAttribute('href');
    expect(previewUrl).toMatch(/^blob:/);
    const inline = await previewBytes;
    expect(await inline.body()).toEqual(pdf('replacement.pdf').buffer);
    await directorPage.getByRole('button', { name: 'Close preview' }).click();
    await expect(openPdf).toHaveCount(0);
    await directorPage.setViewportSize({ width: 1280, height: 720 });

    await expect(readOnly.getByRole('button', { name: 'Edit', exact: true })).toHaveCount(0);
    await expect(directorPage.getByRole('button', { name: 'Add quotation' })).toHaveCount(0);
    const issued = directorPage.waitForResponse(
      (response) => response.url().endsWith(`${endpoint}/${record.id}/download`) && response.ok()
    );
    await readOnly.getByRole('button', { name: 'Download PDF', exact: false }).click();
    const locator = await (await issued).json();
    expect(locator).toEqual({
      url: `${endpoint}/${record.id}/download/content`, expires_in_seconds: 0, requires_auth: true
    });
    expect((await request.get(locator.url)).status()).toBe(401);
    const bytes = await request.get(locator.url, { headers: director });
    expect(bytes.ok()).toBeTruthy();
    expect(await bytes.body()).toEqual(pdf('replacement.pdf').buffer);
    expect(
      (
        await request.patch(`${endpoint}/${record.id}`, {
          headers: director,
          data: { expected_revision: 1 }
        })
      ).status()
    ).toBe(403);
  } finally {
    await directorPage.close();
  }

  await page.getByRole('combobox', { name: 'Filter by status' }).selectOption('');
  await row.getByRole('button', { name: 'Edit', exact: true }).click();
  const description = page.getByRole('textbox', { name: 'Description', exact: true });
  await description.fill('Unsaved draft');
  const latest = await (await request.get(`${endpoint}/${record.id}`, { headers: owner })).json();
  expect(
    (
      await request.patch(`${endpoint}/${record.id}`, {
        headers: owner,
        data: {
          quotation_number: latest.quotation_number,
          client_name: latest.client_name,
          description: 'Newer server text',
          quotation_date: latest.quotation_date,
          amount: latest.amount,
          status: 'rejected',
          expected_revision: latest.record_revision
        }
      })
    ).ok()
  ).toBeTruthy();
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Reload it before saving');
  await expect(description).toHaveValue('Unsaved draft');
  await page.getByRole('button', { name: 'Reload latest quotation' }).click();
  await expect(description).toHaveValue('Newer server text');
});

test('optional PDF validation and account switching keep quotation data scoped', async ({
  page,
  context,
  request
}) => {
  await signIn(page, 'group_project_manager');
  await page.goto('/quotations');
  const number = `Quote ${randomUUID()}`;
  await fillQuotation(page, number);
  const file = page.getByLabel('PDF (optional)', { exact: true });
  await file.setInputFiles({ ...pdf('bad.pdf'), buffer: Buffer.from('invalid') });
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Unsupported file type');
  await expect(page.getByLabel('Quotation number', { exact: true })).toHaveValue(number);
  await file.setInputFiles(pdf('first.pdf'));
  const created = page.waitForResponse(
    (response) => response.url().endsWith(endpoint) && response.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Save quotation', exact: true }).click();
  const result = await created;
  expect(result.status()).toBe(201);
  const record = await result.json();
  expect(record.attachment.original_name).toBe('first.pdf');
  await expect(page.getByRole('row').filter({ hasText: number })).toBeVisible();
  await context.setOffline(true);
  await expect(
    page.getByText('Connect to the internet to use the Quotation Register.')
  ).toBeVisible();
  await expect(page.getByRole('row').filter({ hasText: number })).toHaveCount(0);
  await context.setOffline(false);

  await fillQuotation(page, 'Unsaved previous account');
  await page.getByRole('button', { name: 'Account menu', exact: true }).click();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  const other = await signIn(page, 'mep_project_manager');
  await page.goto('/quotations');
  await expect(page.getByText('No quotations have been recorded yet.')).toBeVisible();
  await expect(page.getByLabel('Quotation number', { exact: true })).toHaveCount(0);
  expect((await request.get(`${endpoint}/${record.id}`, { headers: other })).status()).toBe(404);

  await page.getByRole('button', { name: 'Account menu', exact: true }).click();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  const denied = await signIn(page, 'site_supervisor');
  await expect(page.getByRole('link', { name: 'Quotations', exact: true })).toHaveCount(0);
  const quotationRequests: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith(endpoint)) {
      quotationRequests.push(request.url());
    }
  });
  await page.goto('/quotations');
  await expect(page).toHaveURL(/\/quotations$/);
  await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible();
  expect(quotationRequests).toEqual([]);
  expect((await request.get(endpoint, { headers: denied })).status()).toBe(403);
});
