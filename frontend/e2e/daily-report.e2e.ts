import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

import type { components } from '../src/api/schema';

type TestAccount = { email: string; password: string; projectId: string };
type Reports = components['schemas']['DailyReportListResponse'];
type Photos = components['schemas']['PhotoListResponse'];

const backendDirectory = fileURLToPath(new URL('../../backend/', import.meta.url));
const photo = readFileSync(
  new URL('../../backend/scripts/assets/blockwork_day5.jpg', import.meta.url)
);

function seed(...args: string[]): TestAccount {
  return JSON.parse(
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', ['-m', 'tests.browser_fixtures', ...args], {
      cwd: backendDirectory,
      encoding: 'utf8'
    })
  );
}

test('daily report project picker searches, paginates, and retains a selected project', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const options = Array.from({ length: 135 }, (_, index) => ({
    id: randomUUID(),
    code: `SYN-${String(index + 1).padStart(4, '0')}`,
    name: `Synthetic project ${String(index + 1).padStart(3, '0')}`
  }));
  const requests: string[] = [];
  let revokedSelectedId: string | null = null;
  let releaseSlowSearch!: () => void;
  const slowSearchGate = new Promise<void>((resolve) => { releaseSlowSearch = resolve; });
  let signalSlowSearchStarted!: () => void;
  const slowSearchStarted = new Promise<void>((resolve) => { signalSlowSearchStarted = resolve; });
  await page.route('**/api/v1/reports/project-options**', async (route) => {
    const url = new URL(route.request().url());
    requests.push(url.search);
    const selectedId = url.searchParams.get('selected_id');
    if (selectedId) {
      if (selectedId === revokedSelectedId) {
        await route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ detail: 'Not Found' }) });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [], total: options.length,
          selected: options.find((option) => option.id === selectedId) ?? null
        })
      });
      return;
    }
    const search = (url.searchParams.get('search') ?? '').toLowerCase();
    if (search === 'slow') {
      signalSlowSearchStarted();
      await slowSearchGate;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [options[0]], total: 1 })
      });
      return;
    }
    if (search === 'fast') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [options[67]], total: 1 })
      });
      return;
    }
    const matches = options.filter((option) =>
      `${option.code} ${option.name}`.toLowerCase().includes(search)
    );
    const limit = Number(url.searchParams.get('limit') ?? 30);
    const offset = Number(url.searchParams.get('offset') ?? 0);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: matches.slice(offset, offset + limit), total: matches.length })
    });
  });
  const account = seed('seed');
  await signIn(page, account);
  await page.goto('/reports/daily');

  const search = page.getByLabel('Search eligible projects', { exact: true });
  const project = page.getByRole('combobox', { name: 'Project', exact: true });
  await expect(page.getByText('Showing 1–30 of 135 projects')).toBeVisible();
  await expect(project.locator('option')).toHaveCount(31);
  for (const range of ['31–60', '61–90', '91–120', '121–135']) {
    await page.getByRole('button', { name: 'Next', exact: true }).click();
    await expect(page.getByText(`Showing ${range} of 135 projects`)).toBeVisible();
  }
  await expect(project.locator('option')).toHaveCount(16);

  await search.fill('slow');
  await slowSearchStarted;
  await search.fill('fast');
  await expect(project.locator('option').filter({ hasText: 'SYN-0068' })).toHaveCount(1);
  await project.selectOption(options[67].id);
  releaseSlowSearch();
  await expect(project).toHaveValue(options[67].id);
  await expect(project.locator('option').filter({ hasText: 'SYN-0001' })).toHaveCount(0);

  for (const code of ['SYN-0001', 'SYN-0068', 'SYN-0135']) {
    await search.fill(code);
    await expect(project.locator('option').filter({ hasText: code })).toHaveCount(1);
    const option = options.find((candidate) => candidate.code === code)!;
    await project.selectOption(option.id);
    await expect(project).toHaveValue(option.id);
  }

  await search.fill('no-project-matches-this-search');
  await expect(page.getByText('No eligible projects match this search.')).toBeVisible();
  await expect(project).toHaveValue(options[134].id);
  await expect(project.locator(`option[value="${options[134].id}"]`)).toContainText('SYN-0135');
  expect(requests.some((query) => query.includes('selected_id='))).toBe(true);
  expect(requests.some((query) => query.includes('offset=120'))).toBe(true);

  for (const width of [320, 375, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(search).toBeVisible();
    await expect(project).toBeVisible();
    const searchBox = await search.boundingBox();
    const projectBox = await project.boundingBox();
    expect(searchBox).not.toBeNull();
    expect(projectBox).not.toBeNull();
    expect(searchBox!.x).toBeGreaterThanOrEqual(0);
    expect(searchBox!.x + searchBox!.width).toBeLessThanOrEqual(width);
    expect(projectBox!.x).toBeGreaterThanOrEqual(0);
    expect(projectBox!.x + projectBox!.width).toBeLessThanOrEqual(width);
  }

  revokedSelectedId = options[134].id;
  await search.fill('revalidate-saved-selection');
  await expect(page.getByText('The saved project is no longer available to this account.')).toBeVisible();
  await expect(project.locator(`option[value="${options[134].id}"]`)).toHaveText('Saved project is unavailable');
});

async function signIn(page: Page, account: TestAccount) {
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
  const { access_token }: { access_token: string } = await (await verified).json();
  return { Authorization: `Bearer ${access_token}` };
}

test('report resource labels keep row identity, validation focus, and submitted values', async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const account = seed('seed');
  const headers = await signIn(page, account);
  await page.goto('/reports/daily');
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  for (const [label, value] of [
    ['Work area / location', 'East wing'], ['Work completed', 'Installed formwork.'],
    ['Next-day plan', 'Inspect formwork.'], ['Weather', 'Sunny'], ['Site visitors', 'None'],
    ['Subcontractors', 'None'], ['WIR number', 'Not required']
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value);
  }

  await page.getByLabel('Trade for Manpower row 1').fill('Temporary row');
  await page.getByRole('button', { name: 'Add manpower', exact: true }).click();
  const secondTrade = page.getByLabel('Trade for Manpower row 2');
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  await expect(secondTrade).toHaveAttribute('aria-invalid', 'true');
  await expect(secondTrade).toBeFocused();
  await secondTrade.fill('Carpenter');
  const retainedInput = await secondTrade.elementHandle();
  await page.getByLabel('Count for Manpower row 2').fill('3');
  await page.getByLabel('Overtime hours for Manpower row 2').fill('2.00');
  await page.getByRole('button', { name: 'Remove Manpower row 1' }).click();
  await expect(page.getByLabel('Trade for Manpower row 1')).toHaveValue('Carpenter');
  expect(await retainedInput?.evaluate((input) => input === document.activeElement)).toBe(true);

  await page.getByRole('button', { name: 'Add equipment', exact: true }).click();
  await page.getByLabel('Equipment for Equipment row 1').fill('Lift');
  await page.getByLabel('Quantity for Equipment row 1').fill('2');
  await page.getByLabel('Hours used for Equipment row 1').fill('4.00');
  await page.getByLabel('Remarks for Equipment row 1').fill('Inspection complete');
  await page.getByRole('button', { name: 'Add material', exact: true }).click();
  await page.getByLabel('Material for Material row 1').fill('Cement');
  await page.getByLabel('Unit for Material row 1').fill('bag');
  await page.getByLabel('Quantity for Material row 1').fill('6.00');
  await page.getByLabel('Remarks for Material row 1').fill('East wing');
  const draftWrite = page.waitForRequest((request) => new URL(request.url()).pathname === '/api/v1/reports' && request.method() === 'POST');
  const submit = page.waitForResponse((reply) => /\/api\/v1\/reports\/[^/]+\/submit$/.test(reply.url()) && reply.request().method() === 'POST');
  await page.getByRole('button', { name: 'Submit report', exact: true }).click();
  expect((await draftWrite).postDataJSON()).toMatchObject({
    manpower_entries: [{ trade: 'Carpenter', count: 3, overtime_hours: '2.00' }],
    equipment_entries: [{ equipment_name: 'Lift', quantity: 2, hours_used: '4.00', remarks: 'Inspection complete' }],
    material_consumption: [{ material_name: 'Cement', unit: 'bag', quantity: '6.00', remarks: 'East wing' }]
  });
  expect((await submit).status()).toBe(200);
  const result = await request.get('/api/v1/reports', { headers, params: { project_id: account.projectId } });
  expect(result.ok()).toBe(true);
  const reports: Reports = await result.json();
  expect(reports.total).toBe(1);
  expect(reports.items[0]).toMatchObject({
    status: 'submitted',
    manpower_entries: [{ trade: 'Carpenter', count: 3, overtime_hours: '2.00' }],
    equipment_entries: [{ equipment_name: 'Lift', quantity: 2, hours_used: '4.00', remarks: 'Inspection complete' }],
    material_consumption: [{ material_name: 'Cement', unit: 'bag', quantity: '6.000', remarks: 'East wing' }]
  });
});

test('daily report material validation retains queued photos until save succeeds', async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const account = seed('seed');
  const headers = await signIn(page, account);
  await page.goto('/reports/daily');
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  for (const [label, value] of [
    ['Work area / location', 'East wing'], ['Work completed', 'Installed formwork.'],
    ['Next-day plan', 'Inspect formwork.'], ['Weather', 'Sunny'], ['Site visitors', 'None'],
    ['Subcontractors', 'None'], ['WIR number', 'Not required']
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value);
  }
  await page.getByLabel('Trade for Manpower row 1').fill('Carpenter');
  await page.getByRole('button', { name: 'Add material', exact: true }).click();
  await page.getByRole('button', { name: 'Add material', exact: true }).click();
  await page.getByLabel('Material for Material row 2').fill('Grinding Disc');
  await page.getByLabel('Unit for Material row 2').fill('   ');
  await page.getByLabel('Quantity for Material row 2').fill('3');
  await page.getByLabel('Evidence classification').selectOption('operational');

  let reportPosts = 0;
  const uploadedPaths: string[] = [];
  await page.route('**/api/v1/reports', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    reportPosts += 1;
    if (reportPosts === 1) {
      return route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: 'One or more request fields are invalid.',
          error_code: 'VALIDATION_ERROR',
          errors: [{
            loc: ['body', 'material_consumption', 0, 'unit'],
            msg: 'Value error, Enter a unit for this material.',
            type: 'value_error'
          }]
        })
      });
    }
    return route.continue();
  });
  page.on('request', (browserRequest) => {
    const url = new URL(browserRequest.url());
    if (browserRequest.method() === 'POST' && url.pathname === '/api/v1/photos/upload') {
      uploadedPaths.push(url.pathname);
    }
  });
  const file = {
    name: 'grinding-disc-evidence.jpg',
    mimeType: 'image/jpeg',
    buffer: photo
  };
  await page.getByLabel('Upload photos').setInputFiles(file);
  const unit = page.getByLabel('Unit for Material row 2');
  await expect(unit).toHaveAttribute('aria-invalid', 'true');
  await expect(unit).toBeFocused();
  await expect(page.getByText('Enter a unit for this material', { exact: true })).toBeVisible();
  await expect(page.getByText('1 photos queued for this draft')).toBeVisible();
  expect(reportPosts).toBe(0);
  expect(uploadedPaths).toEqual([]);

  await page.reload();
  const restoredUnit = page.getByLabel('Unit for Material row 2');
  await expect(restoredUnit).toHaveValue('   ');
  await expect(page.getByText('1 photos queued for this draft')).toBeVisible();
  await restoredUnit.fill('box');
  const rejectedSave = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/reports'
  );
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  expect((await rejectedSave).status()).toBe(422);
  await expect(restoredUnit).toHaveAttribute('aria-invalid', 'true');
  await expect(restoredUnit).toBeFocused();
  await expect(page.getByText('Enter a unit for this material', { exact: true })).toBeVisible();
  await expect(page.getByText('1 photos queued for this draft')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Retry sync', exact: true })).toHaveCount(0);
  await expect(page.getByText(/Draft was not synchronized\./)).toBeVisible();
  expect(reportPosts).toBe(1);
  expect(uploadedPaths).toEqual([]);

  await restoredUnit.fill('piece');
  const acceptedSave = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/reports'
  );
  const acceptedUpload = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/photos/upload'
  );
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  const savedResponse = await acceptedSave;
  expect(savedResponse.status()).toBe(201);
  expect(savedResponse.request().postDataJSON()).toMatchObject({
    material_consumption: [{ material_name: 'Grinding Disc', unit: 'piece', quantity: '3' }]
  });
  const uploadResponse = await acceptedUpload;
  expect(uploadResponse.status()).toBe(201);
  const report = await savedResponse.json();
  const filesResponse = await request.get('/api/v1/photos', {
    headers,
    params: { entity_type: 'daily_report', entity_id: report.id }
  });
  expect(filesResponse.ok()).toBe(true);
  const files: Photos = await filesResponse.json();
  expect(files.items.map((item) => item.original_name)).toContain('grinding-disc-evidence.jpg');
  expect(reportPosts).toBe(2);
  expect(uploadedPaths).toEqual(['/api/v1/photos/upload']);
});

test('evidence for a saved report uploads directly without saving later form edits', async ({ page, request }) => {
  const account = seed('seed');
  const headers = await signIn(page, account);
  await page.goto('/reports/daily');
  await page.getByRole('combobox', { name: 'Project', exact: true }).selectOption(account.projectId);
  for (const [label, value] of [
    ['Work area / location', 'East wing'], ['Work completed', 'Saved report content.'],
    ['Next-day plan', 'Inspect the work.'], ['Weather', 'Sunny'], ['Site visitors', 'None'],
    ['Subcontractors', 'None'], ['WIR number', 'Not required']
  ]) {
    await page.getByLabel(label, { exact: true }).fill(value);
  }
  await page.getByLabel('Trade for Manpower row 1').fill('Carpenter');

  const createResponse = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/reports'
  );
  await page.getByRole('button', { name: 'Save draft', exact: true }).click();
  const saved = await createResponse;
  expect(saved.status()).toBe(201);
  const report = await saved.json() as { id: string; revision: number };

  const reportWrites: string[] = [];
  const uploadAttempts: Array<{
    entityId: string | undefined;
    revision: string | undefined;
    filename: string | undefined;
    key: string | undefined;
    containsSelectedFile: boolean;
  }> = [];
  page.on('request', (browserRequest) => {
    const url = new URL(browserRequest.url());
    if (url.pathname === '/api/v1/reports' && browserRequest.method() !== 'GET') {
      reportWrites.push(`${browserRequest.method()} ${url.pathname}`);
    }
    if (url.pathname === `/api/v1/reports/${report.id}` && ['PUT', 'PATCH'].includes(browserRequest.method())) {
      reportWrites.push(`${browserRequest.method()} ${url.pathname}`);
    }
    if (url.pathname === '/api/v1/photos/upload' && browserRequest.method() === 'POST') {
      const body = browserRequest.postData() ?? '';
      uploadAttempts.push({
        entityId: body.match(/name="entity_id"\r\n\r\n([^\r\n]+)/)?.[1],
        revision: body.match(/name="expected_report_revision"\r\n\r\n([^\r\n]+)/)?.[1],
        filename: body.match(/name="files"; filename="([^"]+)"/)?.[1],
        key: browserRequest.headers()['idempotency-key'],
        containsSelectedFile: browserRequest.postDataBuffer()?.includes(photo) ?? false
      });
    }
  });

  await page.getByLabel('Work completed').fill('Unsaved text must not be sent with evidence.');
  await page.getByLabel('Evidence classification').selectOption('operational');
  let failFirstUpload = true;
  await page.route('**/api/v1/photos/upload', async (route) => {
    if (failFirstUpload) {
      failFirstUpload = false;
      await route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: 'One or more request fields are invalid.', error_code: 'VALIDATION_ERROR', errors: []
        })
      });
      return;
    }
    await route.continue();
  });
  const file = { name: 'saved-report-evidence.jpg', mimeType: 'image/jpeg', buffer: photo };
  const rejectedUpload = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/photos/upload'
  );
  await page.getByLabel('Upload photos').setInputFiles(file);
  expect((await rejectedUpload).status()).toBe(422);
  await expect(page.getByRole('button', { name: 'Retry 1 failed file(s)' })).toBeVisible();
  await expect(page.getByText(/Reselect them if you leave or reload/)).toBeVisible();
  expect(reportWrites).toEqual([]);
  await expect(page.getByLabel('Work completed')).toHaveValue('Unsaved text must not be sent with evidence.');

  const acceptedUpload = page.waitForResponse((response) =>
    response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/photos/upload'
  );
  await page.getByRole('button', { name: 'Retry 1 failed file(s)' }).click();
  expect((await acceptedUpload).status()).toBe(201);
  expect(uploadAttempts).toHaveLength(2);
  expect(uploadAttempts[0]).toEqual({
    entityId: report.id,
    revision: String(report.revision),
    filename: file.name,
    key: expect.any(String),
    containsSelectedFile: true
  });
  expect(uploadAttempts[1]).toEqual(uploadAttempts[0]);
  expect(reportWrites).toEqual([]);
  await expect(page.getByLabel('Work completed')).toHaveValue('Unsaved text must not be sent with evidence.');

  const reportsResponse = await request.get('/api/v1/reports', {
    headers,
    params: { project_id: account.projectId }
  });
  expect(reportsResponse.ok()).toBe(true);
  const reports = await reportsResponse.json() as Reports;
  expect(reports.items).toContainEqual(expect.objectContaining({
    id: report.id,
    work_completed: 'Saved report content.'
  }));
});

test('offline report photos and verified supervisor evidence survive rejection and resubmission', async ({
  browser,
  page,
  context,
  request
}) => {
  const account = seed('seed');
  const supervisor = seed('seed-supervisor', '--project-id', account.projectId);
  const [engineer, projectManager]: TestAccount[] = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed-group', '--project-id', account.projectId,
        '--role', 'mep_project_manager', '--role', 'group_project_manager'],
      { cwd: backendDirectory, encoding: 'utf8' }
    )
  );
  const surveyor = seed('seed', '--role', 'quantity_surveyor', '--project-id', account.projectId);
  const headers = await signIn(page, account);
  const surveyorResponse = await request.get('/api/v1/users', {
    headers,
    params: { search: surveyor.email, limit: 1 }
  });
  expect(surveyorResponse.ok()).toBe(true);
  const { items }: { items: Array<{ id: string }> } = await surveyorResponse.json();
  expect(items).toHaveLength(1);
  const secondProject = seed('seed');
  const foreignProject = seed('seed');
  for (const projectId of [account.projectId, secondProject.projectId]) {
    const assignedProject = await request.get(`/api/v1/projects/${projectId}`, { headers });
    expect(assignedProject.ok()).toBe(true);
    const assignment = await request.post(`/api/v1/projects/${projectId}/members`, {
      headers, data: { user_id: items[0].id, role_in_project: 'quantity_surveyor',
        expected_revision: (await assignedProject.json()).revision }
    });
    expect(assignment.status()).toBe(201);
  }

  const supervisorPage = await browser.newPage();
  await signIn(supervisorPage, supervisor);
  await supervisorPage.getByRole('link', { name: 'Reports', exact: true }).click();
  await supervisorPage
    .getByRole('combobox', { name: 'Project', exact: true })
    .selectOption(account.projectId);
  await supervisorPage.getByLabel('Work location').fill('Linked supervisor evidence');
  await supervisorPage.getByLabel('Activity and work scope').fill('Inspect formwork at the east wing.');
  await supervisorPage.getByLabel('Progress notes').fill('Checked the formwork before handover.');
  await supervisorPage.getByLabel('Remaining work').fill('Confirm the pour sequence.');
  await supervisorPage.getByLabel('Completed area', { exact: true }).fill('East wing slab');
  await supervisorPage.getByLabel('Completed quantity', { exact: true }).fill('12.5');
  await supervisorPage.getByLabel('Quantity unit').fill('m²');
  await supervisorPage.getByLabel('Required notes').fill('Inspect again before concrete.');
  await supervisorPage.getByLabel('Evidence classification').selectOption('operational');
  const supervisorUpload = supervisorPage.waitForResponse(
    (response) => new URL(response.url()).pathname === '/api/v1/photos/upload' &&
      response.request().method() === 'POST'
  );
  await supervisorPage.getByLabel(/Drop photos here or tap to use camera/).setInputFiles({
    name: 'supervisor-evidence.jpg', mimeType: 'image/jpeg', buffer: photo
  });
  expect((await supervisorUpload).status()).toBe(201);
  await expect(supervisorPage.getByRole('listitem').filter({ hasText: 'supervisor-evidence.jpg' }))
    .toBeVisible();
  await supervisorPage.getByRole('button', { name: 'Submit update' }).click();
  await expect(supervisorPage.getByText('Site update submitted.', { exact: true })).toBeVisible();
  await supervisorPage.close();

  const engineerPage = await browser.newPage();
  await signIn(engineerPage, engineer);
  await engineerPage.goto('/reports/supervisor-update');
  const pending = engineerPage.locator('summary').filter({ hasText: 'Linked supervisor evidence' });
  await expect(pending).toContainText('Pending QS verification');
  await pending.click();
  await expect(engineerPage.getByRole('button', { name: 'Confirm technical progress' })).toHaveCount(0);

  const surveyorPage = await browser.newPage();
  const qsHeaders = await signIn(surveyorPage, surveyor);
  const requestedProjects: Array<string | null> = [];
  surveyorPage.on('request', (req) => {
    const url = new URL(req.url());
    if (url.pathname === '/api/v1/supervisor-updates') {
      requestedProjects.push(url.searchParams.get('project_id'));
    }
  });
  try {
    await surveyorPage.getByRole('link', { name: 'Site Progress Verification', exact: true }).click();
    await expect(surveyorPage.getByRole('heading', { name: 'Site Progress Verification' })).toBeVisible();
    const picker = surveyorPage.getByLabel('Project', { exact: true });
    // Project visibility is broader than review eligibility: an unassigned project
    // is available as a filter, but its review queue stays empty for this QS.
    await expect(picker.locator(`option[value="${account.projectId}"]`)).toHaveCount(1);
    await expect(picker.locator(`option[value="${secondProject.projectId}"]`)).toHaveCount(1);
    await expect(picker.locator(`option[value="${foreignProject.projectId}"]`)).toHaveCount(1);
    await expect(picker).toHaveValue('');
    await expect(surveyorPage.getByLabel('Status', { exact: true })).toHaveValue('pending_qs');
    expect(requestedProjects).toEqual([]);

    await picker.selectOption(foreignProject.projectId);
    await expect(picker).toHaveValue(foreignProject.projectId);
    await expect.poll(() => requestedProjects).toContain(foreignProject.projectId);
    await expect(surveyorPage.getByText('No matching updates.', { exact: true })).toBeVisible();
    await expect(
      surveyorPage.getByRole('button', { name: 'Verify & Forward to Group Project Manager' })
    ).toHaveCount(0);

    await picker.selectOption(account.projectId);
    const update = surveyorPage.locator('summary').filter({ hasText: 'Linked supervisor evidence' });
    await expect(update).toContainText('Pending QS verification');
    await expect(surveyorPage.getByText('Pending QS verification: 1', { exact: true })).toBeVisible();
    await surveyorPage.getByLabel('Supervisor name').fill('No matching supervisor');
    await expect(surveyorPage.getByText('No matching updates.')).toBeVisible();
    await expect(surveyorPage.getByText('Pending QS verification: 1', { exact: true })).toBeVisible();
    await surveyorPage.getByLabel('Supervisor name').clear();
    await expect(update).toBeVisible();
    let releaseSecond!: () => void;
    const waitForSecond = new Promise<void>((resolve) => { releaseSecond = resolve; });
    await surveyorPage.route('**/api/v1/supervisor-updates?*', async (route) => {
      if (new URL(route.request().url()).searchParams.get('project_id') === secondProject.projectId) {
        await waitForSecond;
      }
      await route.continue();
    });
    try {
      await picker.selectOption(secondProject.projectId);
      await expect(update).toHaveCount(0);
      await expect(surveyorPage.getByText('Loading site updates…')).toBeVisible();
    } finally {
      releaseSecond();
    }
    await expect(surveyorPage.getByText('No matching updates.')).toBeVisible();
    const unassignedReviewQueue = await request.get('/api/v1/supervisor-updates', {
      headers: qsHeaders, params: { review_only: true, project_id: foreignProject.projectId }
    });
    expect(unassignedReviewQueue.status()).toBe(200);
    expect(await unassignedReviewQueue.json()).toEqual({ items: [], total: 0 });

    for (const width of [390, 768, 1280]) {
      await surveyorPage.setViewportSize({ width, height: 900 });
      await expect(picker).toBeVisible();
      expect(await surveyorPage.evaluate(() =>
        document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    }
    await picker.selectOption(account.projectId);
    await update.click();
    await expect(surveyorPage.getByRole('button', { name: 'Return for Correction' })).toBeDisabled();
    await expect(surveyorPage.getByRole('button', { name: 'Reject Submission' })).toBeDisabled();
    await surveyorPage.getByLabel('QS verification comments').fill('Measured the east wing slab.');
    const decision = surveyorPage.waitForResponse((response) =>
      /\/api\/v1\/supervisor-updates\/[^/]+\/review$/.test(response.url()) && response.ok());
    await surveyorPage.getByRole('button', { name: 'Verify & Forward to Group Project Manager' }).click();
    const { id: updateId } = await (await decision).json();
    await expect(update).toHaveCount(0);
    expect(requestedProjects.every((id) =>
      id === account.projectId || id === secondProject.projectId ||
      id === foreignProject.projectId)).toBe(true);

    await engineerPage.reload();
    await expect(pending).toContainText('Pending Group Project Manager confirmation');
    await pending.click();
    await expect(engineerPage.getByRole('button', { name: 'Confirm site progress' })).toHaveCount(0);

    const managerPage = await browser.newPage();
    try {
      await signIn(managerPage, projectManager);
      await managerPage.goto('/notifications');
      const handoff = managerPage.getByText('Site progress awaiting GPM confirmation', { exact: true });
      await expect(handoff).toBeVisible();
      await managerPage.getByRole('link', { name: 'Open site progress' }).click();
      await expect(managerPage).toHaveURL(new RegExp(`updateId=${updateId}$`));
      await expect(managerPage.getByText(/^Project · /)).toBeVisible();
      await managerPage.getByRole('button', { name: 'Confirm site progress' }).click();
      await expect(managerPage.locator('summary').filter({ hasText: 'Linked supervisor evidence' }))
        .toContainText('Confirmed');
    } finally {
      await managerPage.close();
    }

    await surveyorPage.goto('/notifications');
    const qsNotice = surveyorPage.locator('article').filter({ hasText: 'Site progress confirmed' });
    await qsNotice.getByRole('link', { name: 'Open site progress' }).click();
    await expect(surveyorPage).toHaveURL(new RegExp(`updateId=${updateId}$`));
    await expect(surveyorPage.getByText(/^Project · /)).toBeVisible();
    await expect(update).toContainText('Confirmed');
    await expect(surveyorPage.getByText(/Group Project Manager — approved/)).toBeVisible();

    const outsider = await browser.newPage();
    try {
      await signIn(outsider, seed('seed', '--role', 'quantity_surveyor'));
      await outsider.goto(`/reports/supervisor-update?projectId=${account.projectId}&updateId=${updateId}`);
      await expect(outsider.getByRole('alert').filter({ hasText: 'This submission is unavailable.' }))
        .toBeVisible();
      await expect(outsider.getByText('Linked supervisor evidence')).toHaveCount(0);
    } finally {
      await outsider.close();
    }
  } finally {
    await surveyorPage.close();
    await engineerPage.close();
  }

  const getReports = async () => {
    const response = await request.get('/api/v1/reports', {
      headers,
      params: { project_id: account.projectId }
    });
    expect(response.ok()).toBe(true);
    return (await response.json()) as Reports;
  };

  await page.getByRole('link', { name: 'Reports', exact: true }).click();
  await page
    .getByRole('combobox', { name: 'Project', exact: true })
    .selectOption(account.projectId);
  await page.getByLabel('Work area / location').fill('East wing');
  await page.getByLabel('Work completed').fill('Set the formwork.');
  await page.getByLabel('Next-day plan').fill('Pour concrete.');
  await page.getByLabel('Weather').fill('Sunny');
  await page.getByLabel('Site visitors').fill('None');
  await page.getByLabel('Subcontractors').fill('None');
  await page.getByLabel('WIR number').fill('Not required');
  await page.getByRole('textbox', { name: 'Trade for Manpower row 1', exact: true }).fill('Carpenter');
  await page.getByLabel('Attachment file names').fill('inspection-notes.pdf');
  await page.getByRole('checkbox', { name: /Linked supervisor evidence/ }).check();
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));

  const photosInput = page.getByLabel('Upload photos');
  const file = (name: string) => ({ name, mimeType: 'image/jpeg', buffer: photo });
  await page.getByLabel('Evidence classification').selectOption('operational');
  await context.setOffline(true);
  try {
    await photosInput.setInputFiles([file('formwork.jpg'), file('site.jpg')]);
    await expect(page.getByText('2 files queued for upload.')).toBeVisible();
    await photosInput.setInputFiles(file('inspection.jpg'));
    await expect(page.getByText('1 file queued for upload.')).toBeVisible();
    expect((await getReports()).total).toBe(0);
  } finally {
    await context.setOffline(false);
  }

  await expect
    .poll(
      async () => {
        const reports = await getReports();
        if (reports.total !== 1) return { reports: reports.total, photos: [] };
        const response = await request.get('/api/v1/photos', {
          headers,
          params: { entity_type: 'daily_report', entity_id: reports.items[0].id }
        });
        expect(response.ok()).toBe(true);
        const data: Photos = await response.json();
        return {
          reports: reports.total,
          photos: data.items.map((item) => item.original_name).sort()
        };
      },
      { timeout: 20_000 }
    )
    .toEqual({ reports: 1, photos: ['formwork.jpg', 'inspection.jpg', 'site.jpg'] });

  const original = (await getReports()).items[0];
  await page.reload();
  await expect(page.getByLabel('Work completed')).toHaveValue('Set the formwork.');
  await expect(page.getByLabel('Attachment file names')).toHaveValue('inspection-notes.pdf');
  await page.getByLabel('Work completed').fill('Set and inspected the formwork.');
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(page.getByText('Daily report draft saved.')).toBeVisible();
  const saved = await getReports();
  expect(saved.total).toBe(1);
  expect(saved.items[0]).toMatchObject({
    id: original.id,
    status: 'draft',
    work_completed: 'Set and inspected the formwork.',
    attachment_refs: [{ name: 'inspection-notes.pdf', kind: 'file' }]
  });

  await page.reload();
  const reportCard = page.getByRole('article').filter({ hasText: 'East wing' });
  await expect(reportCard.getByRole('button', { name: 'Editing this report' })).toBeDisabled();
  await expect(page.getByLabel('Work completed')).toHaveValue('Set and inspected the formwork.');
  await expect(page.getByText('inspection.jpg', { exact: true })).toBeVisible();
  await page.getByLabel('Next-day plan').fill('Pour concrete after inspection.');
  await context.setOffline(true);
  try {
    await expect(page.getByText(/^Local draft active\./)).toBeVisible();
  } finally {
    await context.setOffline(false);
  }
  await page.reload();
  await expect(page.getByLabel('Next-day plan')).toHaveValue('Pour concrete after inspection.');
  const submittedReport = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return /^\/api\/v1\/reports\/[^/]+\/submit$/.test(url.pathname) &&
      response.request().method() === 'POST';
  });
  await page.getByRole('button', { name: 'Submit report' }).click();
  const submissionResponse = await submittedReport;
  expect(submissionResponse.ok(), `Daily report submission returned ${submissionResponse.status()}`).toBeTruthy();
  await expect(page.getByText(/^Daily report .* submitted\.$/)).toBeVisible();
  const submitted = await getReports();
  expect(submitted.total).toBe(1);
  expect(submitted.items[0]).toMatchObject({
    id: original.id,
    status: 'submitted',
    next_day_plan: 'Pour concrete after inspection.'
  });
  expect(submitted.items[0].supervisor_update_ids).toHaveLength(1);
  const number = submitted.items[0].report_number;
  if (!number) throw new Error('The submitted report has no report number.');
  const evidencePath = `/api/v1/reports/${original.id}/supervisor-updates`;
  const evidence = await request.get(evidencePath, { headers });
  expect(evidence.ok()).toBe(true);
  const before = (await evidence.json())[0];
  expect(before).toMatchObject({ status: 'verified', verified_report_id: original.id });

  const reviewer = await browser.newPage();
  await signIn(reviewer, projectManager);
  const inbox = `/approvals?tab=reports&reportId=${original.id}`;
  // Reproduce a notification target outside the API's first page.
  async function omitLinkedReport(target: Page) {
    await target.route(/\/api\/v1\/reports(?:\?.*)?$/, async (route) => {
      if (route.request().method() !== 'GET') {
        await route.continue();
        return;
      }
      const response = await route.fetch();
      const result: Reports = await response.json();
      await route.fulfill({
        response,
        json: { ...result, items: result.items.filter((report) => report.id !== original.id) }
      });
    });
  }
  await omitLinkedReport(reviewer);
  await reviewer.getByRole('link', { name: /^Notifications(?:, \d+ unread)?$/ }).click();
  const reviewNotice = reviewer.getByRole('article').filter({
    hasText: `${number} is ready for approval.`
  });
  const approvalLink = reviewNotice.getByRole('link', { name: 'Open approval', exact: true });
  await expect(approvalLink).toHaveAttribute('href', inbox);
  await approvalLink.click();
  await expect(reviewer).toHaveURL(inbox);
  const submittedCard = reviewer.getByRole('article').filter({ hasText: number ?? '' });
  await submittedCard.getByText('Supervisor evidence', { exact: true }).click();
  await submittedCard.getByText(/Linked supervisor evidence/).click();
  await expect(submittedCard.getByText('Checked the formwork before handover.')).toBeVisible();
  await submittedCard
    .getByLabel('Approval or rejection comments')
    .fill('Clarify the inspection results.');
  await submittedCard.getByRole('button', { name: 'Reject', exact: true }).click();
  await expect(reviewer.getByText('Report rejected and returned to draft.')).toBeVisible();
  await page.reload();
  await reportCard.getByRole('button', { name: 'Resume report' }).click();
  await expect(page.getByText('Review feedback: Clarify the inspection results.')).toBeVisible();
  const retained = page.getByRole('checkbox', { name: /Linked supervisor evidence/ });
  await expect(retained).toBeChecked();
  await expect(retained).toBeDisabled();
  await page.getByLabel('Work completed').fill('Set the formwork and verified all bracing.');
  await page.getByRole('button', { name: 'Submit report' }).click();
  await expect(page.getByText(/^Daily report .* submitted\.$/)).toBeVisible();
  const resubmitted = await getReports();
  expect(resubmitted.total).toBe(1);
  expect(resubmitted.items[0]).toMatchObject({
    id: original.id,
    report_number: number,
    status: 'submitted',
    work_completed: 'Set the formwork and verified all bracing.',
    supervisor_update_ids: submitted.items[0].supervisor_update_ids
  });
  const retainedResponse = await request.get(evidencePath, { headers });
  expect((await retainedResponse.json())[0]).toMatchObject({
    verified_at: before.verified_at,
    verified_report_id: original.id
  });
  await reviewer.goto(inbox);
  const approvePath = new RegExp(`/api/v1/reports/${original.id}/approve$`);
  await reviewer.route(approvePath, async (route) => {
    if (route.request().method() !== 'POST') {
      await route.continue();
      return;
    }
    await route.fulfill({
      status: 409,
      contentType: 'application/json',
      body: JSON.stringify({
        detail: 'Daily report material consumption could not be fulfilled.',
        error_code: 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED',
        errors: [{ field: 'material_consumption[0]', message: 'insufficient_project_stock' }]
      })
    });
  });
  await submittedCard.getByRole('checkbox', { name: /Target covered confirmation/ }).check();
  await submittedCard.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(reviewer.getByRole('alert')).toContainText(
    'Material line 1: exceeds the available project stock.'
  );
  await expect(reviewer.getByRole('alert')).toContainText('Report approval was not recorded.');
  await expect(reviewer.getByRole('alert')).toContainText(
    'Ask the inventory team to check active stock for this project.'
  );
  await expect(reviewer.getByRole('alert')).not.toContainText('approval changed');
  await expect(reviewer.getByRole('link', { name: 'Open the report' })).toHaveAttribute(
    'href', `/reports/daily?reportId=${original.id}`
  );
  expect((await getReports()).items[0].status).toBe('submitted');
  await reviewer.unroute(approvePath);

  let staleDecision = true;
  await reviewer.route(approvePath, async (route) => {
    if (route.request().method() !== 'POST' || !staleDecision) {
      await route.continue();
      return;
    }
    staleDecision = false;
    await route.fulfill({
      status: 409,
      contentType: 'application/json',
      body: JSON.stringify({
        detail: 'Private stale revision details',
        error_code: 'SUBMISSION_REVISION_CONFLICT'
      })
    });
  });
  await submittedCard.getByRole('checkbox', { name: /Target covered confirmation/ }).check();
  await submittedCard.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(reviewer.getByRole('alert')).toContainText('submission changed since you opened it');
  await expect(reviewer.getByRole('alert')).not.toContainText('Private stale revision details');
  await reviewer.unroute(approvePath);

  await submittedCard.getByRole('checkbox', { name: /Target covered confirmation/ }).check();
  await submittedCard.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(reviewer.getByText(`Approved ${number}.`, { exact: true })).toBeVisible();
  const approved = await getReports();
  expect(approved.items[0].status).toBe('approved');
  await omitLinkedReport(page);
  await page.getByRole('link', { name: /^Notifications(?:, \d+ unread)?$/ }).click();
  const decisionNotice = page.getByRole('article').filter({
    hasText: `${number} has been approved.`
  });
  await decisionNotice.getByRole('link', { name: 'Open report', exact: true }).click();
  await expect(page).toHaveURL(`/reports/daily?reportId=${original.id}`);
  const approvedCard = page.getByRole('article').filter({
    has: page.getByText(number, { exact: true })
  });
  await expect(approvedCard).toHaveCount(1);
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    approvedCard.getByRole('button', { name: 'Download PDF', exact: true }).click()
  ]);
  expect(download.suggestedFilename()).toBe(`${number}.pdf`);
  const pdf = readFileSync(await download.path());
  expect(pdf.subarray(0, 5).toString()).toBe('%PDF-');
  expect(pdf.subarray(-128).toString()).toContain('%%EOF');

  // Reopening an old approval link never offers another decision.
  await reviewer.goto(inbox);
  await expect(reviewer.getByRole('heading', { name: number, exact: true })).toHaveCount(0);
  const unrelated = await browser.newPage();
  const unrelatedHeaders = await signIn(unrelated, seed('seed', '--role', 'group_project_manager'));
  await unrelated.goto(`/reports/daily?reportId=${original.id}`);
  await expect(unrelated.getByRole('alert')).toContainText('This page or record is unavailable.');
  await expect(unrelated.getByRole('heading', { name: number, exact: true })).toHaveCount(0);
  expect((await request.get(`/api/v1/reports/${original.id}/pdf`, {
    headers: unrelatedHeaders
  })).status()).toBe(404);
  await unrelated.close();
  await reviewer.close();
});
