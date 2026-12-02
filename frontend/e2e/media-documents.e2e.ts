import { execFileSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page, type Route } from '@playwright/test';

type TestAccount = { email: string; password: string; projectId: string };
type ProtectedDocument = { url: string; expires_in_seconds: 0; requires_auth: true; superseded_warning: boolean };
const backendDirectory = fileURLToPath(new URL('../../backend/', import.meta.url));
const bearerSubject = (authorization: string | undefined) => {
  const token = authorization?.replace(/^Bearer\s+/, '').split('.')[1];
  return token ? JSON.parse(Buffer.from(token, 'base64url').toString('utf8')).sub as string : null;
};
const jpeg = readFileSync(
  new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url)
);
const pdfFile = (name: string) => ({
  name,
  mimeType: 'application/pdf',
  buffer: Buffer.from(`%PDF-1.4\n1 0 obj<<>>endobj\n% ${name}\n%%EOF`)
});

async function signIn(page: Page, ...seedArgs: string[]) {
  const args = seedArgs.length ? seedArgs : ['seed'];
  const account: TestAccount = JSON.parse(
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', ['-m', 'tests.browser_fixtures', ...args], {
      cwd: backendDirectory,
      encoding: 'utf8'
    })
  );
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const developmentCode = page.getByText(/^Development code:/);
  await expect(developmentCode).toBeVisible();
  const code = (await developmentCode.innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  const verified = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/verify-otp') && response.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const { access_token, user }: { access_token: string; user: { id: string } } =
    await (await verified).json();
  await expect(page.getByRole('link', { name: 'Documents', exact: true })).toBeVisible();
  return { account, headers: { Authorization: `Bearer ${access_token}` }, user };
}

test('document type filtering and replacement preserve the active version', async ({
  browser,
  page,
  request
}) => {
  const { account, headers, user: uploaderSessionUser } = await signIn(page);
  const uploader = await (await request.get('/api/v1/auth/me', { headers })).json();
  expect(uploaderSessionUser.id).toBe(uploader.id);
  await page.getByRole('link', { name: 'Documents', exact: true }).click();
  const typeFilter = page.getByRole('combobox', { name: 'Filter documents by type' });
  const uploadType = page.getByLabel('Upload document type');
  await typeFilter.fill('DRAWING');
  await expect(uploadType).toHaveValue('wir');
  await uploadType.selectOption('drawing');
  // Repeated browser runs share the disposable database; keep each document
  // title unique so the card locator cannot match an earlier run's document.
  const title = `Versioned plan StormwaterRoutingInspectionDrawing-${randomUUID()}`;
  await page.getByLabel('Document title').fill(title);
  await page.getByLabel('Upload document project').selectOption(account.projectId);
  await page.getByLabel('Evidence classification').selectOption('operational');
  await page.getByLabel('Document file', { exact: true }).setInputFiles(pdfFile('v1.pdf'));
  const created = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/documents') && response.status() === 201
  );
  await page.getByRole('button', { name: 'Upload', exact: true }).click();
  const document = await (await created).json();
  expect(document.uploaded_by).toBe(uploader.id);
  expect(document.versions[0].uploaded_by).toBe(uploader.id);
  // Other workers can create enough newer documents to move this card off page one.
  const findDocument = (documentPage: Page) =>
    documentPage.getByRole('textbox', { name: 'Search documents' }).fill(title);
  await findDocument(page);
  const card = page.getByRole('article').filter({ hasText: title });
  const approverPage = await browser.newPage();
  const { headers: approverHeaders, user: approverSessionUser } = await signIn(
    approverPage,
    'seed',
    '--role',
    'managing_director'
  );
  const approver = await (await request.get('/api/v1/auth/me', {
    headers: approverHeaders
  })).json();
  expect(approver.id).not.toBe(uploader.id);
  expect(approverSessionUser.id).toBe(approver.id);
  const approverList = approverPage.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/documents' &&
    new URL(response.url()).searchParams.get('search') === title &&
    response.request().method() === 'GET' && response.ok()
  );
  await approverPage.goto('/documents');
  await findDocument(approverPage);
  const firstApproverList = await approverList;
  expect(bearerSubject(firstApproverList.request().headers().authorization)).toBe(approver.id);
  const approve = async (version: number) => {
    const completed = approverPage.waitForResponse((response) => {
      const path = new URL(response.url()).pathname;
      return response.request().method() === 'POST' &&
        path.startsWith(`/api/v1/documents/${document.id}/versions/`) && path.endsWith('/approve');
    });
    const approverCard = approverPage.getByRole('article').filter({ hasText: title });
    await approverCard.getByRole('button', { name: `Approve v${version}`, exact: true }).click();
    const response = await completed;
    expect(response.status()).toBe(200);
    expect(await response.json()).toMatchObject({ active_version: version });
  };
  await expect(card.getByRole('button', { name: 'Approve v1', exact: true })).toHaveCount(0);
  await expect(card.getByText('Awaiting approval by another authorized user')).toBeVisible();
  await approve(1);
  await page.reload();
  await findDocument(page);
  await expect(card.getByText(/Active v1/)).toBeVisible();

  await card.getByRole('button', { name: 'Upload replacement' }).click();
  await page.locator(`#replacement-classification-${document.id}`).selectOption('operational');
  await card.getByLabel(/Replacement file/).setInputFiles(pdfFile('v2.pdf'));
  const replacement = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/documents/${document.id}/versions`) &&
    response.request().method() === 'POST' && response.status() === 200
  );
  await card.getByRole('button', { name: 'Upload for approval' }).click();
  const replacementResponse = await replacement;
  const updatedDocument = await replacementResponse.json();
  const uploadedReplacement = updatedDocument.versions.find(
    (version: { version: number }) => version.version === 2
  );
  expect(uploadedReplacement.uploaded_by).toBe(uploader.id);
  await expect(card.getByRole('button', { name: 'Approve v2', exact: true })).toHaveCount(0);
  await expect(card.getByText('Awaiting approval by another authorized user')).toBeVisible();
  await expect(card.getByText(/Active v1/)).toBeVisible();

  const active = await request.get(`/api/v1/documents/${document.id}/download`, { headers });
  expect(active.ok()).toBe(true);
  const pendingLink: ProtectedDocument = await active.json();
  expect(pendingLink.superseded_warning).toBe(false);
  expect(pendingLink).toMatchObject({ expires_in_seconds: 0, requires_auth: true });
  expect((await request.get(pendingLink.url)).status()).toBe(401);
  const activeFile = await request.get(pendingLink.url, { headers });
  expect(activeFile.ok()).toBe(true);
  expect(activeFile.headers()['cache-control']).toBe('private, no-store');
  expect(await activeFile.body()).toEqual(pdfFile('v1.pdf').buffer);

  // Approval returns the committed version. Keep the list refresh in flight so
  // the active card and toast have to use that response.
  let releaseRefresh!: () => void;
  const refreshBlocked = new Promise<void>((resolve) => { releaseRefresh = resolve; });
  const delayRefresh = async (route: Route) => {
    await refreshBlocked;
    await route.fallback();
  };
  const refreshedApproverList = approverPage.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/documents' &&
    new URL(response.url()).searchParams.get('search') === title &&
    response.request().method() === 'GET' && response.ok()
  );
  await approverPage.reload();
  await findDocument(approverPage);
  const approverListResponse = await refreshedApproverList;
  const approverDocuments = await approverListResponse.json();
  const approvedDocument = approverDocuments.items.find(
    (item: { id: string }) => item.id === document.id
  );
  const pendingVersion = approvedDocument.versions.find(
    (version: { version: number }) => version.version === 2
  );
  expect(pendingVersion.uploaded_by).toBe(uploader.id);
  expect(pendingVersion.uploaded_by).not.toBe(approver.id);
  expect(bearerSubject(approverListResponse.request().headers().authorization)).toBe(approver.id);
  await approverPage.route('**/api/v1/documents?*', delayRefresh);
  try {
    await approve(2);
    const approverCard = approverPage.getByRole('article').filter({ hasText: title });
    await expect(approverPage.getByText('Document version approved.')).toBeVisible();
    await expect(approverCard.getByText(/Active v2/)).toBeVisible();
  } finally {
    releaseRefresh();
  }
  await approverPage.unroute('**/api/v1/documents?*', delayRefresh);
  await page.reload();
  await findDocument(page);
  await expect(card.getByText(/Active v2/)).toBeVisible();
  await expect(card.getByText('superseded', { exact: true })).toBeVisible();

  await page.goto(`/documents?documentId=${document.id}`);
  await typeFilter.fill('wir');
  await expect(card.getByText('Linked document outside the current results')).toBeVisible();
  await expect(uploadType).toHaveValue('wir');

  const downloadPath = `/api/v1/documents/${document.id}/download`;
  const versions = await (await request.get(`/api/v1/documents/${document.id}/versions`, { headers })).json();
  const version = versions.find((item: { version: number }) => item.version === 2);
  expect(version).toBeDefined();
  const waitForLink = () => page.waitForResponse(
    (response) => new URL(response.url()).pathname === downloadPath && response.ok()
  );
  const initial = waitForLink();
  await card.getByRole('button', { name: 'View', exact: true }).click();
  const initialResponse = await initial;
  expect(initialResponse.headers()['cache-control']).toBe('no-store');
  expect(new URL(initialResponse.url()).searchParams.get('version_id')).toBe(version.id);
  const first: ProtectedDocument = await initialResponse.json();
  const dialog = page.getByRole('dialog', { name: title });
  const preview = dialog.getByRole('link', { name: 'Open PDF in a new tab' });
  await expect(preview).toHaveAttribute('href', /^blob:/);
  await expect(preview).toHaveAttribute('target', '_blank');
  await expect(preview).toHaveAttribute('rel', 'noopener noreferrer');
  expect(first).toMatchObject({
    url: `${downloadPath}/content?version_id=${version.id}`,
    expires_in_seconds: 0,
    requires_auth: true
  });

  const refresh = dialog.getByRole('button', { name: 'Refresh preview', exact: true });
  await expect(refresh).toBeVisible();
  await page.route(`**${downloadPath}?*`, (route) => route.fulfill({
    status: 404,
    json: { detail: 'Document version not found' }
  }), { times: 1 });
  await refresh.click();
  await expect(dialog.getByRole('alert').getByText('This page or record is unavailable.', { exact: true })).toBeVisible();
  await expect(preview).toHaveCount(0);

  const refreshed = waitForLink();
  await refresh.click();
  const response = await refreshed;
  const second: ProtectedDocument = await response.json();
  expect(new URL(response.url()).searchParams.get('version_id')).toBe(version.id);
  expect(second).toEqual(first);
  await expect(preview).toHaveAttribute('href', /^blob:/);
  const preparedContents = await preview.evaluate(async (element) => {
    const file = await fetch(element.getAttribute('href')!);
    return file.text();
  });
  expect(preparedContents).toBe(pdfFile('v2.pdf').buffer.toString());
  const file = await request.get(second.url, { headers });
  expect(file.status()).toBe(200);
  expect(await file.body()).toEqual(pdfFile('v2.pdf').buffer);
  const preparedUrl = (await preview.getAttribute('href'))!;
  const opened = page.context().waitForEvent('page');
  await preview.click();
  const pdfTab = await opened;
  await expect(pdfTab).toHaveURL(preparedUrl);
  await pdfTab.close();
  await dialog.getByRole('button', { name: 'Close preview' }).click();

  const oldVersion = versions.find((item: { version: number }) => item.version === 1);
  const oldResponse = await request.get(downloadPath, { headers, params: { version_id: oldVersion.id } });
  expect(oldResponse.ok()).toBe(true);
  const oldLink: ProtectedDocument = await oldResponse.json();
  expect(oldLink.superseded_warning).toBe(true);
  const oldFile = await request.get(oldLink.url, { headers });
  expect(oldFile.ok()).toBe(true);
  expect(await oldFile.body()).toEqual(pdfFile('v1.pdf').buffer);

  const seedAvailability = (state: 'reclaim_pending' | 'archived_only') => {
    const digest = createHash('sha256').update(pdfFile('v1.pdf').buffer).digest('hex');
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', [
      '-m', 'tests.browser_fixtures', 'seed-document-archive', '--version-id', oldVersion.id,
      '--digest', digest, '--archive-state', state
    ], { cwd: backendDirectory });
  };
  const historicDownload = card.getByRole('button', { name: 'Download v1', exact: true });
  await expect(historicDownload).toBeVisible();
  seedAvailability('reclaim_pending');
  await historicDownload.click();
  await expect(page.getByRole('alert').getByText('Recovery in progress — contact an administrator.')).toBeVisible();
  await expect(card.getByText('Recovery in progress — contact an administrator', { exact: true })).toBeVisible();
  await expect(historicDownload).toHaveCount(0);
  seedAvailability('archived_only');
  await page.reload();
  const archiveBadge = card.getByText('Archived — contact an administrator', { exact: true });
  for (const theme of ['light', 'dark']) {
    await page.evaluate((value) => window.document.documentElement.setAttribute('data-theme', value), theme);
    for (const width of [320, 375, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await expect(archiveBadge).toBeVisible();
      const badgeBounds = await archiveBadge.boundingBox();
      expect(badgeBounds).not.toBeNull();
      expect(badgeBounds!.x).toBeGreaterThanOrEqual(0);
      expect(badgeBounds!.x + badgeBounds!.width).toBeLessThanOrEqual(width);
    }
  }
  await expect(historicDownload).toHaveCount(0);
  const activePreview = card.getByRole('button', { name: 'View', exact: true });
  await activePreview.focus();
  await expect(activePreview).toBeFocused();
  await activePreview.press('Enter');
  await expect(preview).toHaveAttribute('href', /^blob:/);
  await expect(dialog.getByRole('button', { name: 'Close preview' })).toBeFocused();
  const previewUrl = (await preview.getAttribute('href'))!;
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(activePreview).toBeFocused();
  expect(await page.evaluate((url) => fetch(url).then(() => true, () => false), previewUrl)).toBe(false);
  await expect(card.getByRole('button', { name: 'Download v2', exact: true })).toBeVisible();
  const archivedFile = await request.get(oldLink.url, { headers });
  expect(archivedFile.status()).toBe(409);
  expect(await archivedFile.json()).toMatchObject({ error_code: 'DOCUMENT_VERSION_ARCHIVED' });

  const other = await browser.newPage();
  const { headers: unrelated } = await signIn(other, 'seed', '--role', 'group_project_manager');
  await other.goto(`/documents?documentId=${document.id}`);
  await expect(other.getByRole('alert')).toContainText('This page or record is unavailable.');
  await expect(other.getByRole('heading', { name: title, exact: true })).toHaveCount(0);
  expect((await request.get(downloadPath, { headers: unrelated })).status()).toBe(404);
  expect((await request.get(oldLink.url, { headers: unrelated })).status()).toBe(404);
  await approverPage.close();
  await other.close();
});

test('a document reader combines filters, navigates pages and clears the result count', async ({
  browser,
  page
}) => {
  const { account, headers } = await signIn(page);
  const secondAdmin = await browser.newPage();
  const second = await signIn(secondAdmin, 'seed', '--role', 'managing_director');
  const marker = `Library${randomUUID().replace(/-/g, '')}`;
  const titles = Array.from({ length: 26 }, (_, index) => `${marker} structural plan ${index}`);
  const fixtures = [
    ...titles.map((title) => ({ title, project_id: account.projectId, document_type: 'drawing' })),
    { title: `${marker} inspection plan`, project_id: account.projectId, document_type: 'wir' },
    { title: `${marker} electrical plan`, project_id: account.projectId, document_type: 'drawing' },
    { title: `${marker} structural remote`, project_id: second.account.projectId, document_type: 'drawing' }
  ];
  for (let offset = 0; offset < fixtures.length; offset += 5) {
    await Promise.all(fixtures.slice(offset, offset + 5).map(async (row) => {
      const inspection = row.document_type === 'wir';
      const file = inspection
        ? { name: 'inspection.jpg', mimeType: 'image/jpeg', buffer: jpeg }
        : pdfFile('library-fixture.pdf');
      const response = await page.request.post('/api/v1/documents', {
        headers,
        multipart: inspection ? { ...row, file, classification: 'operational' } : { ...row, file }
      });
      expect(response.status()).toBe(201);
      if (inspection) {
        const { id, versions } = await response.json();
        const approved = await secondAdmin.request.post(
          `/api/v1/documents/${id}/versions/${versions[0].id}/approve`,
          { headers: second.headers, data: { comments: 'Synthetic inspection image verified' } }
        );
        expect(approved.status()).toBe(200);
        expect(await approved.json()).toMatchObject({ active_version: 1 });
      }
    }));
  }
  await page.goto('/documents');

  const project = page.getByRole('combobox', { name: 'Filter documents by project' });
  const projectSearch = page.getByRole('textbox', { name: 'Find projects by name or code' });
  const type = page.getByRole('combobox', { name: 'Filter documents by type' });
  const search = page.getByRole('textbox', { name: 'Search documents' });
  const pagination = page.getByRole('navigation', { name: 'Document pages' });
  const resultCount = page.getByRole('status').filter({ hasText: /matching document/ });
  const cards = page.getByRole('article');
  const titlesOnPage = () => cards.getByRole('heading', { level: 3 }).allTextContents();

  const projectResponse = await page.request.get(`/api/v1/projects/${account.projectId}`, {
    headers
  });
  expect(projectResponse.ok()).toBe(true);
  const { code } = await projectResponse.json();
  await secondAdmin.close();
  await projectSearch.fill(code);
  await project.selectOption(account.projectId);
  await type.fill('DRAWING');
  await search.fill(`  ${marker.toUpperCase()} STRUCTURAL  `);
  await expect(resultCount).toHaveText('26 matching documents');
  await expect(pagination.getByText('Page 1 of 2')).toBeVisible();
  await expect(cards).toHaveCount(25);
  const first = await titlesOnPage();

  await pagination.getByRole('button', { name: 'Next' }).click();
  await expect(pagination.getByText('Page 2 of 2')).toBeVisible();
  await expect(cards).toHaveCount(1);
  await expect(pagination.getByRole('button', { name: 'Next' })).toBeDisabled();
  const secondPage = await titlesOnPage();
  expect([...first, ...secondPage].sort()).toEqual([...titles].sort());
  await pagination.getByRole('button', { name: 'Previous' }).click();
  await expect(cards).toHaveCount(25);
  expect(await titlesOnPage()).toEqual(first);

  await type.fill('WIR');
  await expect(resultCount).toHaveText('0 matching documents');
  await expect(page.getByText('No documents found')).toBeVisible();
  await search.fill(`${marker} INSPECTION`);
  await expect(resultCount).toHaveText('1 matching document');
  const inspectionTitle = `${marker} inspection plan`;
  await expect(cards.getByRole('heading', { name: inspectionTitle })).toBeVisible();
  const viewImage = cards.getByRole('button', { name: 'View', exact: true });
  await viewImage.click();
  const imageDialog = page.getByRole('dialog', { name: inspectionTitle });
  const image = imageDialog.getByRole('img', { name: inspectionTitle });
  await expect(image).toHaveAttribute('src', /^blob:/);
  await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.naturalWidth)).toBeGreaterThan(0);
  await page.keyboard.press('Escape');
  await expect(imageDialog).toBeHidden();
  await expect(viewImage).toBeFocused();

  const unfiltered = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/documents' &&
      !['document_type', 'project_id', 'search'].some((key) => url.searchParams.has(key)) &&
      url.searchParams.get('offset') === '0' && response.ok();
  });
  await page.getByRole('button', { name: 'Clear filters' }).click();
  const { total } = await (await unfiltered).json();
  await expect(resultCount).toHaveText(`${total} matching documents`);
  await expect(project).toHaveValue('');
  await expect(projectSearch).toHaveValue('');
  await expect(type).toHaveValue('');
  await expect(search).toHaveValue('');
  await expect(pagination.getByText(`Page 1 of ${Math.ceil(total / 25)}`)).toBeVisible();
});

test('supervisor selects supported photo formats and retrieves the original HEIC', async ({
  page,
  request
}) => {
  const { account, headers } = await signIn(page, 'seed-supervisor');
  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  await page.getByLabel('Work location').fill('Photo format verification');
  await page.getByLabel('Progress notes').fill('Verify uploaded site evidence.');
  await page.getByLabel('Required notes').fill('Retain the original HEIC file.');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(page.getByText('Draft saved.', { exact: true })).toBeVisible();
  await page.getByLabel('Evidence classification').selectOption('operational');

  const input = page.locator('input[type="file"][capture="environment"]');
  const limit = 10 * 1024 * 1024;
  const fixture = readFileSync(new URL('./fixtures/site.heic', import.meta.url));
  const atLimit = Buffer.alloc(limit);
  fixture.copy(atLimit);
  // A free-space ISO BMFF box pads the valid image to the exact upload limit.
  atLimit.writeUInt32BE(limit - fixture.length, fixture.length);
  atLimit.write('free', fixture.length + 4, 'ascii');
  const oversized = Buffer.concat([atLimit, Buffer.alloc(1)]);
  await input.setInputFiles({ name: 'oversized.heic', mimeType: 'image/heic', buffer: oversized });
  await expect(page.getByRole('alert')).toContainText('File exceeds the 10 MiB limit.');

  const png = readFileSync(new URL('../public/brand/icon-32.png', import.meta.url));
  const accepted = [
    { name: 'site.jpeg', mimeType: 'image/jpeg', buffer: jpeg },
    { name: 'site.png', mimeType: 'image/png', buffer: png },
    { name: 'site.heic', mimeType: 'image/heic', buffer: fixture }
  ];
  await input.setInputFiles(accepted);
  await expect(page.locator('main')).toContainText('3 of 5 photos saved.', {
    timeout: 30_000
  });

  await page.reload();
  await page.getByRole('article').filter({ hasText: 'Photo format verification' })
    .getByRole('button', { name: 'Resume draft' }).click();
  const card = (name: string) => page.getByRole('listitem').filter({ hasText: name });
  for (const name of ['site.jpeg', 'site.png']) {
    await expect(card(name).getByRole('button', { name: 'Preview', exact: true })).toBeVisible();
  }
  const heic = card('site.heic');
  await expect(heic.getByText('Original only', { exact: true })).toBeVisible();
  await expect(heic.getByRole('button', { name: 'Preview' })).toHaveCount(0);
  await expect(card('oversized.heic')).toHaveCount(0);

  await card('site.jpeg').getByRole('button', { name: 'Preview', exact: true }).click();
  const preview = page.getByRole('dialog', { name: 'Photo preview' });
  await expect(preview.getByRole('img')).toHaveAttribute('src', /^blob:/);
  await preview.getByRole('button', { name: 'Close preview' }).click();

  const contentResponse = page.waitForResponse(
    (response) => /\/api\/v1\/photos\/[^/]+\/download\/content$/.test(new URL(response.url()).pathname)
  );
  const downloadEvent = page.waitForEvent('download');
  await heic.getByRole('button', { name: 'Download original' }).click();
  const content = await contentResponse;
  expect(content.status()).toBe(200);
  expect(await content.body()).toEqual(fixture);
  expect((await downloadEvent).suggestedFilename()).toBe('site.heic');
  const photoUrl = new URL(content.url()).pathname.replace(/\/download\/content$/, '');
  const unauthorized = await request.get(`${photoUrl}/download/content`);
  expect(unauthorized.status()).toBe(401);
  const record = await request.get(photoUrl, { headers });
  expect(record.status()).toBe(200);
  const { entity_id } = await record.json();
  const rejected = await request.post('/api/v1/photos/upload', {
    headers,
    multipart: {
      entity_type: 'supervisor_update',
      entity_id,
      kind: 'photo',
      classification: 'operational',
      files: { name: 'oversized.heic', mimeType: 'image/heic', buffer: oversized }
    }
  });
  expect(rejected.status()).toBe(413);
});

test('media removal persists and deleted-media recovery remains unavailable', async ({ page, request }) => {
  const { account, headers } = await signIn(page);
  const report = await request.post('/api/v1/reports', {
    headers,
    data: {
      project_id: account.projectId,
      report_date: new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Qatar' }).format(new Date()),
      work_location: 'Test site',
      manpower_total: 1,
      work_completed: 'Test report evidence.',
      next_day_plan: 'Inspect evidence.',
      progress_percentage: '0',
      wir_status: 'pending',
      inspection_status: 'pending'
    }
  });
  expect(report.status()).toBe(201);
  const reportId = (await report.json()).id;
  const originalName = `evidence-${account.projectId.slice(0, 8)}.jpg`;
  const upload = await request.post('/api/v1/photos/upload', {
    headers,
    multipart: {
      entity_type: 'daily_report',
      entity_id: reportId,
      kind: 'photo',
      classification: 'operational',
      files: { name: originalName, mimeType: 'image/jpeg', buffer: jpeg }
    }
  });
  expect(upload.status()).toBe(201);
  const [photo] = await upload.json();

  await page.goto('/photos');
  const item = page.getByRole('article').filter({ hasText: originalName });
  await item.getByRole('button', { name: 'Remove', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText(reportId);
  await dialog.getByRole('button', { name: 'Remove file' }).click();
  await expect(item).toHaveCount(0);
  const deleted = await request.get(`/api/v1/photos/${photo.id}/download`, { headers });
  expect(deleted.status()).toBe(404);

  await expect(page.getByRole('checkbox', { name: 'Show deleted files' })).toHaveCount(0);
  const deletedList = await request.get('/api/v1/photos?deleted=true', { headers });
  expect(deletedList.status()).toBe(403);
  const recovery = await request.post(`/api/v1/photos/${photo.id}/recover`, { headers });
  expect(recovery.status()).toBe(403);
  await page.reload();
  await expect(page.getByRole('article').filter({ hasText: originalName })).toHaveCount(0);
});
