import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

type TestAccount = { email: string; password: string };
const backendDirectory = fileURLToPath(new URL('../../backend/', import.meta.url));

function seedAdministrator(): TestAccount & { projectId: string } {
  return JSON.parse(
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', ['-m', 'tests.browser_fixtures', 'seed'], {
      cwd: backendDirectory,
      encoding: 'utf8'
    })
  );
}

async function signIn(page: Page, account: TestAccount, path = '/login'): Promise<string> {
  await page.goto(path);
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const developmentCode = page.getByText(/^Development code:/);
  await expect(developmentCode).toBeVisible();
  const code = (await developmentCode.innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  const verification = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/verify-otp') && response.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const { access_token } = (await (await verification).json()) as { access_token: string };
  return access_token;
}

test('a director opens a project after login and confirms or cancels team removal', async ({
  page, browser, request, baseURL
}) => {
  const director = seedAdministrator();
  const member: TestAccount = JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python',
    ['-m', 'tests.browser_fixtures', 'seed', '--role', 'group_project_manager', '--project-id', director.projectId],
    { cwd: backendDirectory, encoding: 'utf8' }
  ));
  const memberPage = await browser.newPage({ baseURL });
  try {
    const memberHeaders = { Authorization: `Bearer ${await signIn(memberPage, member)}` };
    const user = await (await request.get('/api/v1/auth/me', { headers: memberHeaders })).json();
    const path = `/projects?projectId=${director.projectId}`;
    const headers = { Authorization: `Bearer ${await signIn(page, director, path)}` };
    await expect(page).toHaveURL(new RegExp(`/projects\\?projectId=${director.projectId}$`));
    const apiPath = `/api/v1/projects/${director.projectId}`;
    const project = await (await request.get(apiPath, { headers })).json();
    const memberPath = `${apiPath}/members/${user.id}`;
    let writes = 0;
    page.on('request', (result) => {
      if (new URL(result.url()).pathname === memberPath && result.method() === 'DELETE') writes++;
    });
    await page.getByRole('button', { name: 'Team', exact: true }).click();
    const remove = page.getByRole('button', { name: `Remove ${user.full_name}`, exact: true });
    await remove.click();
    const confirm = page.getByRole('dialog', { name: 'Remove project access' });
    await expect(confirm.getByRole('button', { name: 'Cancel', exact: true })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(confirm).not.toBeVisible();
    expect(writes).toBe(0);
    await remove.click();
    const competing = await request.patch(apiPath, {
      headers, data: { expected_revision: project.revision, location: 'Updated during team review' }
    });
    expect(competing.status()).toBe(200);
    const current = await competing.json() as { revision: number };
    const conflict = page.waitForResponse((result) =>
      new URL(result.url()).pathname === memberPath && result.request().method() === 'DELETE'
    );
    await confirm.getByRole('button', { name: 'Remove access', exact: true }).click();
    expect((await conflict).status()).toBe(409);
    await expect(confirm.getByRole('alert')).toContainText('This record changed.');
    await expect(confirm.getByRole('button', { name: 'Remove access', exact: true })).toBeDisabled();
    expect((await request.get(apiPath, { headers: memberHeaders })).status()).toBe(200);
    expect(writes).toBe(1);
    await confirm.getByRole('button', { name: 'Review removal again', exact: true }).click();
    const response = page.waitForResponse((result) =>
      new URL(result.url()).pathname === memberPath && result.request().method() === 'DELETE'
    );
    const removeAccess = confirm.getByRole('button', { name: 'Remove access', exact: true });
    await expect(removeAccess).toBeEnabled();
    await removeAccess.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
    const revoked = await response;
    expect(new URL(revoked.url()).searchParams.get('expected_revision')).toBe(String(current.revision));
    expect(revoked.status()).toBe(200);
    expect(await revoked.json()).toMatchObject({ revision: current.revision + 1 });
    await expect(page.getByText('Project access removed.', { exact: true })).toBeVisible();
    expect(writes).toBe(2);
    await page.reload();
    await expect(remove).toHaveCount(0);
    expect((await request.get(apiPath, { headers: memberHeaders })).status()).toBe(404);
    expect((await request.get('/api/v1/auth/me', { headers: memberHeaders })).status()).toBe(200);
  } finally {
    await memberPage.close();
  }
});

async function openSetup(page: Page, name: string) {
  await page.getByRole('link', { name: 'Projects', exact: true }).click();
  await page.getByRole('button', { name: 'New project', exact: true }).click();
  await page.getByLabel('Project name', { exact: true }).fill(name);
  await page
    .getByLabel('Scope of work')
    .fill('Browser verification of the project setup workflow.');
  await page.getByLabel('Target end date').fill('2027-12-31');
}

test('project setup restores intermediate BOQ values and discards only the selected draft', async ({ page }) => {
  await signIn(page, seedAdministrator());
  await openSetup(page, 'First draft');
  await page.getByRole('button', { name: 'Add BOQ item', exact: true }).click();
  await page.getByLabel('Planned quantity', { exact: true }).fill('0.');
  await page.getByLabel('BOQ description').fill('  unfinished  ');
  await expect(page.getByText(/Saved on this device/)).toBeVisible();
  await page.reload();
  const open = page.getByRole('button', { name: 'New project', exact: true });
  await open.click();
  await page.getByRole('button', { name: 'Start new project draft' }).click();
  await page.getByLabel('Project name', { exact: true }).fill('Second draft');
  await page.getByRole('button', { name: 'Cancel project setup' }).click();
  await open.click();
  await page.getByRole('button', { name: /Resume First draft/ }).click();
  await expect(page.getByLabel('Planned quantity', { exact: true })).toHaveValue('0.');
  await expect(page.getByLabel('BOQ description')).toHaveValue('  unfinished  ');
  page.once('dialog', dialog => dialog.accept());
  await page.getByRole('button', { name: 'Discard draft' }).click();
  await expect(page.getByLabel('Project name', { exact: true })).toHaveValue('');
  await page.reload();
  await open.click();
  await expect(page.getByRole('button', { name: /Resume Second draft/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /Resume First draft/ })).toHaveCount(0);
});

test('a lost project-create response retries the exact committed attempt', async ({ page, request }) => {
  const headers = { Authorization: `Bearer ${await signIn(page, seedAdministrator())}` };
  const name = `Recover project ${randomUUID().slice(0, 12)}`;
  await openSetup(page, name);
  const attempts: Array<{ key: string | undefined; payload: unknown }> = [];
  let committedId = '';
  await page.route('**/api/v1/projects', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback();
    attempts.push({
      key: route.request().headers()['idempotency-key'],
      payload: route.request().postDataJSON()
    });
    const response = await route.fetch();
    expect(response.status()).toBe(201);
    const project = await response.json();
    if (attempts.length === 1) {
      committedId = project.id;
      await route.abort('failed');
      return;
    }
    expect(project.id).toBe(committedId);
    await route.fulfill({ response });
  });
  await page.getByRole('button', { name: 'Create project', exact: true }).click();
  await expect(page.getByText(/Save not confirmed/)).toBeVisible();
  await expect(page.getByLabel('Project name', { exact: true })).toBeDisabled();
  await page.reload();
  await page.getByRole('button', { name: 'New project', exact: true }).click();
  await page.getByRole('button', { name: `Resume ${name}`, exact: false }).click();
  await expect(page.getByLabel('Project name', { exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Retry project save', exact: true }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  expect(attempts).toHaveLength(2);
  expect(attempts[0].key).toMatch(/^[a-f0-9-]{36}$/);
  expect(attempts[0]).toEqual(attempts[1]);
  const register = await request.get('/api/v1/projects', { headers, params: { search: name } });
  expect(register.status()).toBe(200);
  const records = await register.json();
  expect(records.items.map((project: { id: string }) => project.id)).toEqual([committedId]);
});

test('project setup focuses validation and retains unrelated field issues until corrected', async ({ page }) => {
  await signIn(page, seedAdministrator());
  const name = `Validation ${randomUUID().slice(0, 8)}`;
  await openSetup(page, name);
  await page.route('**/api/v1/projects', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback();
    await route.fulfill({ status: 422, json: {
      error_code: 'VALIDATION_ERROR', detail: 'SECRET-FIXTURE',
      errors: [
        { loc: ['body', 'name'], msg: 'SECRET-FIXTURE', type: 'string_too_short' },
        { loc: ['body', 'location'], msg: 'SECRET-FIXTURE', type: 'string_too_long' }
      ]
    } });
  });
  await page.getByRole('button', { name: 'Create project', exact: true }).click();
  const nameInput = page.getByLabel('Project name', { exact: true });
  const location = page.getByLabel('Location', { exact: true });
  await expect(nameInput).toBeFocused();
  await expect(nameInput).toHaveValue(name);
  await expect(location).toHaveAccessibleDescription('Shorten this value.');
  await expect(page.getByText('SECRET-FIXTURE')).toHaveCount(0);
  await nameInput.fill(`${name} corrected`);
  await expect(nameInput).not.toHaveAttribute('aria-invalid', 'true');
  await expect(location).toHaveAttribute('aria-invalid', 'true');
  await location.fill('Fixture site');
  await expect(location).not.toHaveAttribute('aria-invalid', 'true');
});

test('project save-key conflict retains the attempt and offers reconciliation only', async ({ page }) => {
  await signIn(page, seedAdministrator());
  await openSetup(page, `Conflict ${randomUUID().slice(0, 8)}`);
  let requests = 0;
  await page.route('**/api/v1/projects', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback();
    requests += 1;
    await route.fulfill({ status: 409, json: { error_code: 'PROJECT_CREATE_KEY_CONFLICT' } });
  });
  await page.getByRole('button', { name: 'Create project', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Review the project register');
  await expect(page.getByRole('button', { name: 'Retry project save' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Review project register' })).toBeVisible();
  await page.getByLabel('Project name', { exact: true }).evaluate((input: HTMLInputElement) => input.form?.requestSubmit());
  expect(requests).toBe(1);
});

test('minimal project setup recovers validation, persists a renamed milestone, and sends one create', async ({
  page
}) => {
  const errors: Error[] = [];
  page.on('pageerror', (error) => errors.push(error));
  await signIn(page, seedAdministrator());
  const name = `Minimal project ${randomUUID().slice(0, 8)}`;
  await openSetup(page, name);
  await page.getByLabel('Milestone name').fill('Renamed site preparation');
  await page.getByLabel('Planned start').fill('2027-03-12');
  await page.getByLabel('Planned end').fill('2027-03-11');
  const create = page.getByRole('button', { name: 'Create project', exact: true });
  await create.click();
  await expect(page.getByText('End date precedes the start date.')).toBeVisible();
  await expect(page.getByLabel('Project name')).toHaveValue(name);
  await page.getByLabel('Planned start').fill('');
  await page.getByLabel('Planned end').fill('');

  let creates = 0;
  page.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/api/v1/projects')) creates += 1;
  });
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/projects') && response.request().method() === 'POST'
  );
  await create.evaluate((button: HTMLButtonElement) => {
    button.click();
    button.click();
  });
  const createdResponse = await created;
  expect(createdResponse.status()).toBe(201);
  const project = (await createdResponse.json()) as { id: string };
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  const detail = page.getByRole('region', { name: 'Project details', exact: true });
  await detail.getByRole('button', { name: 'BOQ', exact: true }).click();
  await expect(detail.getByText('No BOQ items added yet.')).toBeVisible();
  await detail.getByRole('button', { name: 'Add BOQ Item', exact: true }).click();
  await detail.getByLabel('Item code', { exact: true }).fill('LATER-001');
  await detail.getByLabel('BOQ description', { exact: true }).fill('Prepare the site');
  await detail
    .getByLabel('Linked milestone', { exact: true })
    .selectOption({ label: 'Renamed site preparation' });
  await detail.getByLabel('Unit', { exact: true }).fill('lot');
  await detail.getByLabel('Planned quantity', { exact: true }).fill('1');
  await detail.getByLabel('Unit rate', { exact: true }).fill('1500');
  const added = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/projects/${project.id}/boq-items`) &&
      response.request().method() === 'POST'
  );
  await detail.getByRole('button', { name: 'Save BOQ item', exact: true }).click();
  expect((await added).status()).toBe(201);
  await expect(detail.getByRole('row').filter({ hasText: 'LATER-001' })).toContainText(
    'Renamed site preparation'
  );
  await page.reload();
  await expect(page).toHaveURL(/view=boq/);
  const boq = page.getByRole('table', { name: 'Bill of quantities' });
  await expect(boq.getByRole('row').filter({ hasText: 'LATER-001' })).toContainText(
    'Renamed site preparation'
  );
  expect(creates).toBe(1);
  expect(errors).toEqual([]);
});

test('project teams and task dates persist through reload at narrow and desktop widths', async ({
  browser,
  page,
  request,
  baseURL
}) => {
  test.setTimeout(70_000);
  const errors: Error[] = [];
  page.on('pageerror', (error) => errors.push(error));
  const admin = seedAdministrator();
  const token = await signIn(page, admin);
  const headers = { Authorization: `Bearer ${token}` };
  const suffix = randomUUID().slice(0, 8);
  const name = `Project workflow ${suffix}`;
  await openSetup(page, name);

  for (const milestone of ['Structure', 'Finishes']) {
    await page.getByRole('button', { name: 'Add milestone' }).click();
    await page.getByLabel('Milestone name').last().fill(milestone);
  }
  for (let index = 0; index < 6; index += 1) {
    await page.getByRole('button', { name: 'Add BOQ item' }).click();
    const row = page.getByRole('group', { name: `BOQ item ${index + 1}`, exact: true });
    await row.getByLabel('Item code').fill(`ROW-${index}`);
    await row.getByLabel('BOQ description').fill(`Work item ${index}`);
    await row.getByLabel('Planned quantity').fill('1.105');
    await row.getByLabel('Unit rate').fill('4.60');
    await row
      .getByLabel('Linked milestone')
      .selectOption({ label: ['Mobilization', 'Structure', 'Finishes'][Math.floor(index / 2)] });
  }
  await page
    .getByRole('group', { name: 'BOQ item 6', exact: true })
    .getByRole('button', { name: 'Move up' })
    .click();
  await expect(
    page.getByRole('group', { name: 'BOQ item 5', exact: true }).getByLabel('BOQ description')
  ).toHaveValue('Work item 5');

  const created = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/projects') && response.status() === 201
  );
  await page.getByRole('button', { name: 'Create project', exact: true }).click();
  const project = (await (await created).json()) as { id: string; revision: number };
  const detail = page.getByRole('region', { name: 'Project details', exact: true });
  await detail.getByRole('button', { name: 'BOQ', exact: true }).click();
  const boq = detail.getByRole('table', { name: 'Bill of quantities' });
  await expect(boq.getByRole('row')).toHaveCount(7);
  await expect(boq.getByRole('row').filter({ hasText: 'Work item 5' })).toContainText('Finishes');
  await expect(boq.getByRole('row').filter({ hasText: 'Work item 5' })).toContainText('5.08');

  const projectUrl = `/api/v1/projects/${project.id}`;
  await detail.getByRole('button', { name: 'Overview', exact: true }).click();
  const secondEditor = await browser.newPage({ baseURL });
  try {
    await signIn(secondEditor, seedAdministrator());
    await secondEditor.goto('/projects');
    await secondEditor.getByRole('button', { name, exact: true }).click();
    const editors = [page, secondEditor].map((editorPage, index) => ({
      page: editorPage,
      detail: editorPage.getByRole('region', { name: 'Project details', exact: true }),
      location: `Site office ${index + 1}`
    }));
    let releaseSaves!: () => void;
    const bothSavesReady = new Promise<void>((resolve) => {
      releaseSaves = resolve;
    });
    const revisions: number[] = [];
    for (const editor of editors) {
      await editor.detail.getByRole('button', { name: 'Edit project', exact: true }).click();
      await editor.detail.getByLabel('Location', { exact: true }).fill(editor.location);
      await editor.page.route(`**${projectUrl}`, async (route) => {
        if (route.request().method() !== 'PATCH') return route.continue();
        revisions.push(route.request().postDataJSON().expected_revision);
        if (revisions.length === editors.length) releaseSaves();
        await bothSavesReady;
        await route.continue();
      });
    }
    const saves = await Promise.all(
      editors.map(async (editor) => {
        const [response] = await Promise.all([
          editor.page.waitForResponse(
            (reply) =>
              reply.request().method() === 'PATCH' && new URL(reply.url()).pathname === projectUrl
          ),
          editor.detail.getByRole('button', { name: 'Save project', exact: true }).click()
        ]);
        await editor.page.unroute(`**${projectUrl}`);
        return { ...editor, response };
      })
    );
    expect(revisions).toEqual([project.revision, project.revision]);
    expect(saves.map(({ response }) => response.status()).sort()).toEqual([200, 409]);
    const winner = saves.find(({ response }) => response.status() === 200)!;
    const loser = saves.find(({ response }) => response.status() === 409)!;
    expect(await loser.response.json()).toMatchObject({ error_code: 'PROJECT_REVISION_CONFLICT' });
    await expect(loser.detail.getByRole('alert')).toContainText('This record changed.');
    await expect(loser.detail.getByLabel('Location', { exact: true })).toHaveValue(loser.location);
    await loser.detail.getByRole('button', { name: 'Compare saved details' }).click();
    await expect(loser.detail.getByText(winner.location, { exact: true })).toBeVisible();
    await expect(
      loser.detail.getByRole('button', { name: 'Save project', exact: true })
    ).toBeDisabled();
    const saved = await request.get(projectUrl, { headers });
    expect(saved.ok()).toBe(true);
    expect(await saved.json()).toMatchObject({
      location: winner.location,
      revision: project.revision + 1
    });
  } finally {
    await secondEditor.close();
  }
  await page.reload();
  await page.getByRole('button', { name, exact: true }).click();
  await detail.getByRole('button', { name: 'Edit project', exact: true }).click();
  await detail.getByLabel('Location', { exact: true }).fill('Site office');
  await detail.getByRole('button', { name: 'Save project', exact: true }).click();
  await expect(detail.getByText('Site office', { exact: true })).toBeVisible();

  const engineer = { email: `engineer-${suffix}@example.com`, password: 'BrowserFixture!2027' };
  const invited = await request.post('/api/v1/users', {
    headers,
    data: {
      email: engineer.email,
      temporary_password: engineer.password,
      full_name: `Assigned engineer ${suffix}`,
      role: 'site_supervisor',
      employee_code: `ENG-${suffix}`,
      phone: '5550123'
    }
  });
  expect(invited.status()).toBe(201);
  const engineerId = ((await invited.json()) as { id: string }).id;
  await detail.getByRole('button', { name: 'Team', exact: true }).click();
  await detail.getByLabel('Search team member options').fill(engineer.email);
  await expect(detail.getByRole('option', { name: new RegExp(engineer.email) })).toHaveCount(1);
  await detail.getByLabel('Team member', { exact: true }).selectOption(engineerId);
  await detail.getByLabel('Role in project').fill('Site engineer');
  await detail.getByRole('button', { name: 'Assign member', exact: true }).click();
  await expect(detail.getByText('Site engineer', { exact: false })).toBeVisible();

  await detail.getByRole('button', { name: 'Timeline', exact: true }).click();
  const tasksUrl = `${projectUrl}/tasks`;
  const otherTaskResponse = await request.post(`/api/v1/projects/${admin.projectId}/tasks`, {
    headers,
    data: { name: 'Other project task' }
  });
  expect(otherTaskResponse.status()).toBe(201);
  const otherTask = await otherTaskResponse.json();
  await detail.getByRole('button', { name: 'New task', exact: true }).click();
  await detail.getByLabel('Task name').fill('Confirm site access');
  const predecessorCreated = page.waitForResponse(
    (reply) => reply.request().method() === 'POST' && new URL(reply.url()).pathname === tasksUrl
  );
  await detail.getByRole('button', { name: 'Add task', exact: true }).click();
  const predecessorResponse = await predecessorCreated;
  expect(predecessorResponse.status()).toBe(201);
  const predecessor = await predecessorResponse.json();
  await expect(detail.getByRole('button', { name: 'Edit task Confirm site access' })).toBeVisible();

  await detail.getByRole('button', { name: 'New task', exact: true }).click();
  await detail.getByLabel('Task name').fill('Prepare site');
  await expect(detail.getByRole('option', { name: 'Other project task', exact: true })).toHaveCount(
    0
  );
  await detail.getByLabel('Depends on').selectOption(predecessor.id);
  await detail.getByLabel('Baseline start').fill('2027-02-10');
  await detail.getByLabel('Baseline end').fill('2027-02-12');
  await detail.getByLabel('Planned start').fill('2027-02-11');
  await detail.getByLabel('Planned end').fill('2027-02-13');
  await detail.getByRole('button', { name: 'Add task', exact: true }).click();
  const editTask = detail.getByRole('button', { name: 'Edit task Prepare site' });
  await expect(editTask).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await editTask.focus();
  await page.keyboard.press('Enter');
  await detail.getByLabel('Actual start').fill('2027-02-14');
  await detail.getByLabel('Actual end').fill('2027-02-15');
  await detail.getByLabel('Progress %').fill('25');
  await detail.getByRole('button', { name: 'Save task', exact: true }).click();
  const chart = detail.getByRole('region', { name: 'Scrollable task Gantt chart' });
  await expect(chart.getByRole('img', { name: 'Actual 2027-02-14 to 2027-02-15' })).toBeVisible();
  expect(await chart.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(true);
  await detail.getByRole('button', { name: 'Edit task Confirm site access' }).click();
  const dependency = detail.getByLabel('Depends on');
  await expect(
    dependency.getByRole('option', { name: 'Confirm site access', exact: true })
  ).toHaveCount(0);
  await dependency.selectOption({ label: 'Prepare site' });
  const cycleResponse = page.waitForResponse(
    (reply) =>
      reply.request().method() === 'PATCH' &&
      new URL(reply.url()).pathname === `${tasksUrl}/${predecessor.id}`
  );
  await detail.getByRole('button', { name: 'Save task', exact: true }).click();
  const cycle = await cycleResponse;
  expect(cycle.status()).toBe(422);
  expect(await cycle.json()).toMatchObject({ error_code: 'PROJECT_TASK_DEPENDENCY_CYCLE' });
  await expect(detail.getByRole('alert')).toContainText('The dependency would create a cycle.');
  await expect(dependency.locator('option:checked')).toHaveText('Prepare site');

  await page.reload();
  await expect(page).toHaveURL(/view=timeline/);
  await detail.getByRole('button', { name: 'Overview', exact: true }).click();
  await expect(detail.getByText('Site office', { exact: true })).toBeVisible();
  await detail.getByRole('button', { name: 'Team', exact: true }).click();
  await expect(detail.getByText('Site engineer', { exact: false })).toBeVisible();
  await detail.getByRole('button', { name: 'Timeline', exact: true }).click();
  const schedule = detail.getByRole('table', { name: 'Project tasks' });
  const taskRow = schedule.getByRole('row').filter({
    has: page.getByRole('rowheader', { name: 'Prepare site', exact: true })
  });
  await expect(
    taskRow.getByRole('cell', { name: 'Confirm site access', exact: true })
  ).toBeVisible();
  for (const [label, range] of [
    ['Baseline', '2027-02-10 to 2027-02-12'],
    ['Planned', '2027-02-11 to 2027-02-13'],
    ['Actual', '2027-02-14 to 2027-02-15']
  ]) {
    await expect(taskRow.getByRole('cell', { name: range, exact: true })).toBeVisible();
    await expect(chart.getByRole('img', { name: `${label} ${range}`, exact: true })).toBeVisible();
  }

  const engineerPage = await browser.newPage({ baseURL });
  try {
    await signIn(engineerPage, engineer);
    await engineerPage.getByRole('link', { name: 'Projects', exact: true }).click();
    await engineerPage.getByRole('button', { name, exact: true }).click();
    const engineerDetails = engineerPage.getByRole('region', { name: 'Project details' });
    await expect(engineerDetails.getByRole('heading', { name, exact: true })).toBeVisible();
    await expect(
      engineerDetails.getByRole('button', { name: 'Edit project', exact: true })
    ).toHaveCount(0);
    await engineerDetails.getByRole('button', { name: 'Timeline', exact: true }).click();
    await expect(engineerDetails.getByRole('table', { name: 'Project tasks' })).toContainText(
      'Prepare site'
    );
    await expect(
      engineerDetails.getByRole('button', { name: 'Edit task Prepare site' })
    ).toHaveCount(0);
  } finally {
    await engineerPage.close();
  }
  const persisted = await request.get(`/api/v1/projects/${project.id}/timeline`, { headers });
  expect(persisted.status()).toBe(200);
  const { tasks } = await persisted.json();
  const savedTask = tasks.find((task: { name: string }) => task.name === 'Prepare site');
  expect(savedTask).toMatchObject({
    dependency_task_id: predecessor.id,
    baseline_end_date: '2027-02-12',
    planned_end_date: '2027-02-13',
    actual_end_date: '2027-02-15',
    revision: 2
  });
  expect(tasks.find((task: { id: string }) => task.id === predecessor.id)).toMatchObject({
    dependency_task_id: null,
    revision: predecessor.revision
  });
  for (const [dependencyId, errorCode] of [
    [savedTask.id, 'PROJECT_TASK_DEPENDENCY_CYCLE'],
    [otherTask.id, 'PROJECT_TASK_INVALID_DEPENDENCY']
  ]) {
    const invalid = await request.patch(`${tasksUrl}/${savedTask.id}`, {
      headers,
      data: { dependency_task_id: dependencyId, expected_revision: savedTask.revision }
    });
    expect(invalid.status()).toBe(422);
    expect(await invalid.json()).toMatchObject({ error_code: errorCode });
  }
  const afterInvalidDependencies = await request.get(`${projectUrl}/timeline`, { headers });
  expect(afterInvalidDependencies.ok()).toBe(true);
  expect((await afterInvalidDependencies.json()).tasks).toEqual(tasks);
  await detail.getByRole('button', { name: 'Overview', exact: true }).click();
  await detail.getByRole('button', { name: 'Edit project', exact: true }).click();
  await detail.getByLabel('Location', { exact: true }).fill('');
  await detail.getByLabel('Status', { exact: true }).selectOption('completed');
  const completed = page.waitForResponse(
    (reply) => reply.request().method() === 'PATCH' && new URL(reply.url()).pathname === projectUrl
  );
  await detail.getByRole('button', { name: 'Save project', exact: true }).click();
  const completion = await completed;
  expect(completion.status()).toBe(200);
  const closed = await completion.json();
  expect(closed).toMatchObject({ location: null, status: 'completed' });
  await page.reload();
  await page.getByRole('button', { name, exact: true }).click();
  await expect(detail.getByText('This project is finalized and cannot be edited.', { exact: false })).toBeVisible();
  await expect(detail.getByRole('button', { name: 'Edit project', exact: true })).toHaveCount(0);
  const denied = await request.patch(projectUrl, {
    headers,
    data: { expected_revision: closed.revision, location: 'Unauthorized change to closed project' }
  });
  expect(denied.status()).toBe(409);
  expect(await denied.json()).toMatchObject({ error_code: 'PROJECT_READ_ONLY' });
  const reloaded = await request.get(projectUrl, { headers });
  expect(reloaded.ok()).toBe(true);
  expect(await reloaded.json()).toMatchObject({
    location: null,
    status: 'completed',
    is_read_only: true,
    revision: closed.revision
  });
  expect(errors).toEqual([]);
});

for (const [role, status, label] of [
  ['mep_project_manager', 'planning', 'Planning'],
  ['group_project_manager', 'planning', 'Planning'],
  ['group_project_manager', 'active', 'Active'],
  ['group_project_manager', 'on_hold', 'On hold'],
] as const) {
  test(`${role} can create and find an unpriced ${label} project before assignment`, async ({ page, request }) => {
    const account: TestAccount = JSON.parse(execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed', '--role', role],
      { cwd: backendDirectory, encoding: 'utf8' }
    ));
    const token = await signIn(page, account);
    const name = `MEP unpriced ${randomUUID().slice(0, 8)}`;
    await openSetup(page, name);
    const initialStatus = page.getByLabel('Initial status');
    if (role === 'mep_project_manager') {
      await expect(initialStatus).toBeDisabled();
      await expect(initialStatus).toHaveAccessibleDescription(
        'New projects start in Planning for MEP Project Managers. Save the project and ask a director to assign your access.'
      );
    } else {
      await expect(initialStatus).toBeEnabled();
      await initialStatus.selectOption(status);
    }
    await expect(page.getByLabel('Budget', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Add BOQ item' })).toHaveCount(0);
    const rejected = await request.post('/api/v1/projects', {
      headers: { Authorization: `Bearer ${token}` },
      data: { name, scope_of_work: 'MEP test scope', target_end_date: '2027-12-31', budget_amount: '0' }
    });
    expect(rejected.status()).toBe(403);
    const response = page.waitForResponse((result) =>
      new URL(result.url()).pathname === '/api/v1/projects' && result.request().method() === 'POST'
    );
    await page.getByRole('button', { name: 'Create project', exact: true }).click();
    const accepted = await response;
    expect(accepted.status()).toBe(201);
    expect(await accepted.json()).toMatchObject({ name, status, budget_amount: null });
    await page.reload();
    const row = page.getByRole('row').filter({ hasText: name });
    await expect(row).toContainText('Awaiting project assignment');
    await expect(row.getByRole('button', { name })).toHaveCount(0);

    await page.goto('/dashboard');
    const dashboardProjects = page.getByRole('region', { name: 'Recent projects' });
    const dashboardProject = dashboardProjects.getByRole('listitem').filter({ hasText: name });
    await expect(dashboardProject).toContainText(`${label} · Awaiting project assignment`);
    await expect(dashboardProject.getByRole('link')).toHaveCount(0);
  });
}

for (const [role, budget, roleLabel] of [
  ['group_project_manager', null, 'GPM'],
  ['group_project_manager', '1000.00', 'GPM'],
  ['mep_project_manager', '1000.00', 'MEP']
] as const) {
  test(`${roleLabel} can change an assigned ${budget === null ? 'unpriced' : 'priced'} project status without a budget write`, async ({
    page, browser, baseURL, request
  }) => {
    const administrator = seedAdministrator();
    const account: TestAccount & { projectId: string } = JSON.parse(execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed', '--role', role, '--project-id', administrator.projectId],
      { cwd: backendDirectory, encoding: 'utf8' }
    ));
    const path = `/api/v1/projects/${account.projectId}`;
    const director = await browser.newPage({ baseURL });
    try {
      const headers = { Authorization: `Bearer ${await signIn(director, administrator)}` };
      const project = await (await request.get(path, { headers })).json();
      const configured = await request.patch(path, {
        headers, data: { expected_revision: project.revision, status: 'active', budget_amount: budget }
      });
      expect(configured.status()).toBe(200);
      if (role === 'mep_project_manager') {
        const users = await request.get('/api/v1/users', { headers, params: { email: account.email } });
        expect(users.status()).toBe(200);
        const [member] = (await users.json()).items;
        const assigned = await request.post(`${path}/members`, {
          headers, data: { user_id: member.id, expected_revision: (await configured.json()).revision }
        });
        expect(assigned.status()).toBe(201);
      }
    } finally {
      await director.close();
    }

    await signIn(page, account);
    // Approvers see their decisions first; project counts sit in the collapsed site status section.
    await page.locator('details[data-testid="site-status"] > summary').click();
    const activeProjects = page.getByRole('link', { name: /Active projects/ });
    await expect(activeProjects).toContainText('1');
    const recent = page.getByRole('region', { name: 'Recent projects' });
    const projectLink = recent.getByRole('link', { name: /^Browser Test / });
    await projectLink.click();
    const detail = page.getByRole('region', { name: 'Project details' });
    await detail.getByRole('button', { name: 'Edit project', exact: true }).click();
    await expect(detail.getByLabel('Budget', { exact: true })).toHaveCount(0);
    await detail.getByLabel('Status', { exact: true }).selectOption('on_hold');
    const updated = page.waitForResponse((response) =>
      new URL(response.url()).pathname === path && response.request().method() === 'PATCH'
    );
    await detail.getByRole('button', { name: 'Save project', exact: true }).click();
    const response = await updated;
    expect(response.status()).toBe(200);
    expect(response.request().postDataJSON()).not.toHaveProperty('budget_amount');
    const saved = await response.json();
    expect(saved).toMatchObject({
      status: 'on_hold', budget_amount: role === 'group_project_manager' ? budget : null
    });
    await expect(detail.getByText('on hold', { exact: true })).toBeVisible();

    await page.getByRole('link', { name: 'Dashboard', exact: true }).click();
    await page.locator('details[data-testid="site-status"] > summary').click();
    await expect(activeProjects).toContainText('0');
    await expect(recent.getByRole('listitem').filter({ hasText: saved.name })).toContainText('on hold');
    await projectLink.click();
    await page.reload();
    await expect(detail.getByText('on hold', { exact: true })).toBeVisible();
  });
}
