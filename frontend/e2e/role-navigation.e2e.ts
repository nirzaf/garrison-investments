import { execFileSync } from 'node:child_process';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

const backendDirectory = fileURLToPath(new URL('../../backend/', import.meta.url));
// Other workflows can leave pending reports in the shared browser fixture.
const approvalsLabel = /^Approvals( \d+\+? waiting)?$/;
const commonLinks = {
  'My HR': '/me/hr',
  Dashboard: '/dashboard',
  Approvals: '/approvals',
  'Roles & Permissions': '/roles'
};
const guardedLinks = {
  'HR & Workforce': '/hr',
  'Employee relations': '/hr/cases',
  Projects: '/projects',
  Reports: '/reports/daily',
  'Supervisor updates': '/reports/supervisor-update',
  'Site Progress Verification': '/reports/supervisor-update',
  Materials: '/materials',
  Suppliers: '/suppliers',
  Finance: '/finance',
  Analytics: '/analytics',
  Documents: '/documents',
  Quotations: '/quotations',
  Photos: '/photos',
  Security: '/security',
  'Launch readiness': '/delivery',
  Audit: '/admin/audit-logs',
  Imports: '/admin/imports',
  Users: '/admin/users'
};
type GuardedLink = keyof typeof guardedLinks;
type RoleCase = {
  role: string;
  label: string;
  links: GuardedLink[];
  inbox: boolean;
  feature: GuardedLink;
  heading: string;
  action: string;
  canAct: boolean;
  denied?: { route: string; api: string; landing?: string };
};

const companyLinks: GuardedLink[] = [
  'Projects',
  'Reports',
  'Supervisor updates',
  'Materials',
  'Suppliers',
  'Finance',
  'Analytics',
  'Documents',
  'Quotations',
  'Photos',
  'Launch readiness',
  'Users'
];
const cases: RoleCase[] = [
  {
    role: 'managing_director',
    label: 'Managing Director',
    links: [...companyLinks, 'Security', 'Audit', 'Imports', 'HR & Workforce'],
    inbox: true,
    feature: 'Users',
    heading: 'Users',
    action: 'Create user',
    canAct: true
  },
  {
    role: 'operations_director',
    label: 'Operations Director',
    links: [...companyLinks, 'Security', 'Audit', 'Imports', 'HR & Workforce'],
    inbox: true,
    feature: 'Users',
    heading: 'Users',
    action: 'Create user',
    canAct: true
  },
  {
    role: 'group_project_manager',
    label: 'Group Project Manager',
    links: [
      'Projects',
      'Reports',
      'Supervisor updates',
      'Materials',
      'Suppliers',
      'Finance',
      'Analytics',
      'Documents',
      'Quotations',
      'Photos',
      'Users'
    ],
    inbox: true,
    feature: 'Projects',
    heading: 'Projects',
    action: 'New project',
    canAct: true
  },
  {
    role: 'mep_project_manager',
    label: 'MEP Project Manager',
    links: [
      'Projects',
      'Reports',
      'Supervisor updates',
      'Materials',
      'Suppliers',
      'Analytics',
      'Documents',
      'Quotations',
      'Photos',
      'Users'
    ],
    inbox: true,
    feature: 'Suppliers',
    heading: 'Suppliers And Compliance',
    action: 'New supplier',
    canAct: true,
    denied: { route: '/finance', api: '/api/v1/finance/invoices' }
  },
  {
    role: 'quantity_surveyor',
    label: 'Quantity Surveyor',
    links: ['Reports', 'Site Progress Verification', 'Materials', 'Suppliers', 'Analytics', 'Documents', 'Users'],
    inbox: false,
    feature: 'Documents',
    heading: 'Document Library',
    action: 'Upload',
    canAct: false,
    denied: { route: '/projects', api: '/api/v1/projects' }
  },
  {
    role: 'senior_site_supervisor',
    label: 'Senior Site Supervisor',
    links: ['Projects', 'Reports', 'Materials', 'Analytics', 'Documents', 'Users'],
    inbox: false,
    feature: 'Materials',
    heading: 'Inventory And Stores',
    action: 'Add item',
    canAct: false,
    denied: { route: '/finance', api: '/api/v1/finance/invoices' }
  },
  {
    role: 'site_supervisor',
    label: 'Site Supervisor',
    links: ['Projects', 'Reports', 'Materials', 'Analytics', 'Documents', 'Users'],
    inbox: false,
    feature: 'Materials',
    heading: 'Inventory And Stores',
    action: 'Add item',
    canAct: false,
    denied: { route: '/finance', api: '/api/v1/finance/invoices' }
  },
  {
    role: 'hr_manager',
    label: 'HR Manager',
    links: [
      'Analytics',
      'Launch readiness',
      'Users',
      // Present only when playwright.config.ts starts browser_fixtures with --enable-fixture-hr-cases.
      'Employee relations',
      'HR & Workforce'
    ],
    inbox: false,
    feature: 'Users',
    heading: 'Users',
    action: 'Create user',
    canAct: false,
    denied: { route: '/reports/daily', api: '/api/v1/reports' }
  },
  {
    role: 'hr_executive_reader',
    label: 'HR Executive',
    links: ['Analytics', 'Documents', 'Users', 'HR & Workforce'],
    inbox: false,
    feature: 'Users',
    heading: 'Users',
    action: 'Create user',
    canAct: false,
    denied: { route: '/finance', api: '/api/v1/hr/employees' }
  },
  {
    role: 'administrative_executive',
    label: 'Administrative Executive',
    links: ['Materials', 'Suppliers', 'Analytics', 'Documents', 'Launch readiness', 'Imports', 'Users', 'HR & Workforce'],
    inbox: false,
    feature: 'Materials',
    heading: 'Inventory And Stores',
    action: 'Add item',
    canAct: true,
    denied: { route: '/finance', api: '/api/v1/finance/invoices' }
  }
];

test('director navigation surfaces reflow across phone, tablet, and desktop widths', async ({ page }) => {
  test.setTimeout(120_000);
  const director = cases.find(({ role }) => role === 'managing_director')!;
  const destinations = [
    ...Object.values(commonLinks),
    ...director.links.map((link) => guardedLinks[link]),
    '/hr/site-attendance',
    '/notifications'
  ];
  await signIn(page, director.role);
  for (const path of destinations) {
    await page.goto(path);
    await expect(page.getByRole('main')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Access denied', exact: true })).toHaveCount(0);
    await page.waitForLoadState('networkidle');
    const main = page.getByRole('main');
    await expect(main.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page).toHaveTitle(/ · Garrisons$/);
    for (const width of [320, 375, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 820 });
      const scrollWidth = await page.evaluate(async () => {
        await new Promise<void>((resolve) => requestAnimationFrame(() =>
          requestAnimationFrame(() => resolve())
        ));
        return document.documentElement.scrollWidth;
      });
      expect(scrollWidth, `${path} at ${width}px`).toBeLessThanOrEqual(width);
    }
  }
});

test.use({ trace: 'off' });

function browserFixture(...args: string[]) {
  return execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python',
    ['-m', 'tests.browser_fixtures', ...args],
    { cwd: backendDirectory, encoding: 'utf8' }
  );
}

function seedAccount(role: string) {
  return JSON.parse(browserFixture('seed', '--role', role)) as { email: string; password: string };
}

async function signIn(page: Page, role: string, initialPath = '/login') {
  const account = seedAccount(role);

  await page.goto(initialPath);
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  const verification = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/verify-otp') && response.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  return ((await (await verification).json()) as { access_token: string }).access_token;
}

test('an expired login code requires a new challenge before a session is restored', async ({
  page,
  context,
  request
}) => {
  const account = seedAccount('group_project_manager');
  const submitPassword = async () => {
    await page.getByLabel('Password', { exact: true }).fill(account.password);
    const login = page.waitForResponse(
      (response) => response.url().endsWith('/api/v1/auth/login') && response.ok()
    );
    await page.getByRole('button', { name: 'Continue' }).click();
    const result = (await (await login).json()) as { challenge_id: string; dev_otp: string };
    await expect(page.getByText(/^Development code:/)).toBeVisible();
    return result;
  };
  const submitCode = async (code: string, status: number) => {
    await page.getByLabel('Verification code').fill(code);
    const verification = page.waitForResponse((response) =>
      response.url().endsWith('/api/v1/auth/verify-otp')
    );
    await page.getByRole('button', { name: 'Verify and sign in' }).click();
    const response = await verification;
    expect(response.status()).toBe(status);
    return response;
  };

  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  const initial = await submitPassword();
  const wrong = initial.dev_otp === '000000' ? '000001' : '000000';
  expect((await (await submitCode(wrong, 401)).json()).error_code).toBe('OTP_FAILED');
  await expect(page).toHaveURL('/login');

  browserFixture('expire-login', '--challenge-id', initial.challenge_id);
  expect((await (await submitCode(initial.dev_otp, 401)).json()).error_code).toBe('OTP_FAILED');
  await expect(page.getByRole('alert')).toContainText('Check the code or request a new one.');
  expect((await context.cookies()).some((cookie) => cookie.name === 'refresh_token')).toBe(false);
  expect((await request.get('/api/v1/auth/me')).status()).toBe(401);

  const requestNew = page.getByRole('button', { name: 'Request a new code' });
  await expect(requestNew).toBeVisible();
  await requestNew.click();
  await expect(page.getByLabel('Email', { exact: true })).toHaveValue(account.email);
  await expect(page.getByLabel('Password', { exact: true })).toHaveValue('');
  await expect(page.getByLabel('Password', { exact: true })).toBeFocused();
  await expect(page.getByText(/^Development code:/)).toHaveCount(0);
  const fresh = await submitPassword();
  expect(fresh.challenge_id).not.toBe(initial.challenge_id);
  await expect(page.getByLabel('Verification code')).toHaveValue('');
  await expect(page.getByLabel('Verification code')).toBeFocused();
  const verified = await (await submitCode(fresh.dev_otp, 200)).json();
  expect(verified.user).toMatchObject({ email: account.email, role: 'group_project_manager' });
  await expect(page).toHaveURL('/dashboard');

  const refresh = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/refresh') && response.ok()
  );
  await page.reload();
  const restored = await (await refresh).json();
  expect(restored.user).toMatchObject({ id: verified.user.id, role: 'group_project_manager' });
  await expect(page).toHaveURL('/dashboard');
  await expect(
    (await sidebar(page)).getByRole('link', { name: 'Projects', exact: true })
  ).toBeVisible();
});

async function sidebar(page: Page) {
  const menu = page.getByRole('button', { name: 'Open navigation' });
  const nav = page.getByRole('navigation', { name: 'Portal navigation' });
  if ((await menu.isVisible()) && !(await nav.isVisible())) await menu.click();
  await expect(nav).toBeVisible();
  return nav;
}

test('mobile navigation contains focus and restores it on Escape', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await signIn(page, 'site_supervisor');
  const more = page.getByRole('button', { name: 'More', exact: true });
  await page.keyboard.press('Tab');
  await more.focus();
  const outline = await more.evaluate((button) => getComputedStyle(button).outlineWidth);
  expect(outline).toBe('2px');
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('dialog', { name: 'Navigation' });
  await expect(drawer).toBeVisible();
  await page.keyboard.press('Tab');
  expect(await drawer.evaluate((element) => element.contains(document.activeElement))).toBe(true);
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await expect(more).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.setViewportSize({ width: 768, height: 1024 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Collapse sidebar' }).click();
  await expect(page.getByRole('button', { name: 'Expand sidebar' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1440);
});

test('invalid portal readiness stays unavailable until a confirmed recovery', async ({ page, context }) => {
  let ready = false;
  await page.route('**/health/readiness', (route) =>
    route.fulfill({ status: 200, json: { status: ready ? 'ready' : 'not_ready' } }));
  await signIn(page, 'managing_director');
  await expect(page.getByText('Portal temporarily unavailable', { exact: true })).toBeVisible();
  ready = true;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.getByText('Portal temporarily unavailable', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Checking connection…', { exact: true })).toHaveCount(0);
  await context.setOffline(true);
  await expect(page.getByText('Offline — eligible drafts can be saved on this device')).toBeVisible();
  await context.setOffline(false);
  await expect(page.getByText('Offline — eligible drafts can be saved on this device')).toHaveCount(0);
});

test('OTP sign-in returns to an authorized internal destination', async ({ page }) => {
  await signIn(page, 'managing_director', '/notifications?token=discard');
  await expect(page).toHaveURL('/notifications');
  await expect(page.getByRole('heading', { name: 'Notification History' })).toBeVisible();
});

test('OTP return to a denied destination never loads its protected data', async ({ page }) => {
  const protectedRequests: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api/v1/finance/')) protectedRequests.push(request.url());
  });
  await signIn(page, 'site_supervisor', '/finance');
  await expect(page).toHaveURL('/finance');
  await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible();
  expect(protectedRequests).toHaveLength(0);
});

async function signInWithOldAdminMenu(page: Page) {
  // Simulate a tab signed in before site-worker access was introduced.
  await page.route('**/api/v1/auth/verify-otp', async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.user.permissions = body.user.permissions.filter(
      (grant: string) => !grant.startsWith('hr:site_workers:')
    );
    await route.fulfill({ response, json: body });
  });
  await signIn(page, 'administrative_executive');
  await expect(page).toHaveURL('/dashboard');
}

test('admin menu recovers the worker register from a current server profile', async ({ page }) => {
  const checked = page.waitForResponse((r) => r.url().endsWith('/auth/me') && r.ok());
  await signInWithOldAdminMenu(page);
  await checked;
  const nav = await sidebar(page);
  await nav.getByRole('link', { name: 'HR & Workforce', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Register worker', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Salary register' })).toHaveCount(0);
});

test('admin menu picks up server permissions on renewal and keeps personal HR separate', async ({ page }) => {
  await page.route('**/api/v1/auth/me', (route) => route.fulfill({ status: 403, json: {} }));
  const denied = page.waitForResponse((r) => r.url().endsWith('/auth/me') && r.status() === 403);
  await signInWithOldAdminMenu(page);
  await denied;
  const nav = await sidebar(page);
  const workforce = nav.getByRole('link', { name: 'HR & Workforce', exact: true });
  await expect(workforce).toHaveCount(0);

  // Only the first profile request expires. The server handles the real renewal and retry.
  await page.route('**/api/v1/hr/me', (route) => route.fulfill({ status: 401 }), { times: 1 });
  const renewed = page.waitForResponse((r) => r.url().endsWith('/auth/refresh') && r.ok());
  await nav.getByRole('link', { name: 'My HR', exact: true }).click();
  await renewed;
  await expect(page.getByRole('heading', { name: 'My HR Self-Service' })).toBeVisible();
  await expect(workforce).toBeVisible();
  const shortcut = page.getByRole('main').getByRole('link', { name: 'Open Site Workforce' });
  await expect(shortcut).toHaveAttribute('href', '/hr?tab=site');
  await shortcut.click();
  await expect(page).toHaveURL('/hr?tab=site');
  await page.getByRole('button', { name: 'Register worker', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Register site worker' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Salary register' })).toHaveCount(0);
  await page.setViewportSize({ width: 375, height: 812 });
  const quick = page.getByRole('navigation', { name: 'Quick navigation' });
  await expect(quick.getByRole('link', { name: 'HR & Workforce' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});

test('personal HR without worker permissions offers no workforce shortcut', async ({ page }) => {
  await signIn(page, 'site_supervisor');
  const nav = await sidebar(page);
  await expect(nav.getByRole('link', { name: 'HR & Workforce' })).toHaveCount(0);
  await nav.getByRole('link', { name: 'My HR', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'My HR Self-Service' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Open Site Workforce' })).toHaveCount(0);
});

for (const roleCase of cases) {
  test(`${roleCase.label} navigation, manual and action gates match its role`, async ({
    page,
    request
  }) => {
    if (roleCase.role === 'site_supervisor')
      await page.setViewportSize({ width: 390, height: 844 });
    const token = await signIn(page, roleCase.role);
    await expect(page).toHaveURL('/dashboard');
    const originalSize = page.viewportSize()!;
    await page.setViewportSize({ width: 320, height: 640 });
    const quick = page.getByRole('navigation', { name: 'Quick navigation' });
    await expect(quick.getByRole('link', { name: 'Home', exact: true })).toHaveAttribute('aria-current', 'page');
    const account = page.getByRole('button', { name: 'Account menu' });
    await account.click();
    await page.keyboard.press('Escape');
    await expect(account).toBeFocused();
    await account.click();
    await account.press('Shift+Tab');
    await expect(account).toHaveAttribute('aria-expanded', 'false');
    if (roleCase.role === 'quantity_surveyor') {
      await quick.getByRole('link', { name: 'Site Progress Verification' }).click();
      await expect(page.getByRole('navigation', { name: 'Breadcrumb' })).toHaveText(/Site Progress Verification/);
      await expect(page).toHaveTitle('Site Progress Verification · Garrisons');
      await expect(page.getByRole('main')).toBeFocused();
      await quick.getByRole('link', { name: 'Home', exact: true }).click();
    }
    await page.setViewportSize(originalSize);

    const roleOptions = await request.get('/api/v1/users/roles', {
      headers: { Authorization: `Bearer ${token}` }
    });
    expect(roleOptions.ok()).toBe(true);
    expect((await roleOptions.json()).items.map((item: { role: string }) => item.role)).toEqual([
      'administrative_executive',
      'group_project_manager',
      'hr_executive_reader',
      'hr_manager',
      'inventory_catalogue_manager',
      'managing_director',
      'mep_project_manager',
      'operations_director',
      'quantity_surveyor',
      'senior_site_supervisor',
      'site_supervisor'
    ]);

    const nav = await sidebar(page);
    const hasAttendance = [
      'managing_director', 'operations_director', 'group_project_manager', 'mep_project_manager',
      'senior_site_supervisor', 'site_supervisor', 'hr_manager'
    ].includes(roleCase.role);
    await expect(nav.getByRole('link')).toHaveCount(
      Object.keys(commonLinks).length + roleCase.links.length + Number(hasAttendance)
    );
    if (hasAttendance) {
      await expect(nav.getByRole('link', { name: 'Site attendance', exact: true })).toHaveAttribute('href', '/hr/site-attendance');
    } else {
      await expect(nav.getByRole('link', { name: 'Site attendance', exact: true })).toHaveCount(0);
    }
    for (const [label, path] of Object.entries(commonLinks)) {
      const name = label === 'Approvals' ? approvalsLabel : label;
      await expect(nav.getByRole('link', { name, exact: true })).toHaveAttribute(
        'href',
        path
      );
    }
    for (const label of roleCase.links) {
      const path =
        label === 'Reports' && ['senior_site_supervisor', 'site_supervisor'].includes(roleCase.role)
          ? guardedLinks['Supervisor updates']
          : guardedLinks[label];
      await expect(nav.getByRole('link', { name: label, exact: true })).toHaveAttribute(
        'href',
        path
      );
    }

    const drawer = page.getByRole('dialog', { name: 'Navigation' });
    if (await drawer.isVisible()) await page.keyboard.press('Escape');
    await page.getByRole('button', { name: 'Account menu' }).click();
    await page.getByRole('link', { name: 'User Manual', exact: true }).click();
    await expect(
      page.getByRole('heading', { name: `${roleCase.label} Manual`, exact: true })
    ).toBeVisible();

    await page.getByRole('button', { name: 'Common Features', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Approval Views', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Permissions & Limits', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'What you can do', exact: true })).toBeVisible();
    await page.getByRole('link', { name: /View the full permissions matrix/ }).click();
    await expect(page).toHaveURL('/roles');

    await (await sidebar(page)).getByRole('link', { name: approvalsLabel }).click();
    await expect(page.getByRole('button', { name: 'My submitted requests' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Inbox', exact: true })).toHaveCount(
      roleCase.inbox ? 1 : 0
    );
    await expect(page.getByRole('button', { name: 'Report approvals', exact: true })).toHaveCount(
      roleCase.inbox ? 1 : 0
    );

    await (await sidebar(page)).getByRole('link', { name: roleCase.feature, exact: true }).click();
    const content = page.getByRole('main');
    await expect(
      content.getByRole('heading', { name: roleCase.heading, exact: true })
    ).toBeVisible();
    const desktop = page.viewportSize()!;
    for (const width of [320, 1440]) {
      await page.setViewportSize({ width, height: 820 });
      await expect(content.getByRole('heading', { level: 1 })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
    await page.setViewportSize(desktop);
    const action = content.getByRole('button', { name: roleCase.action, exact: true });
    if (roleCase.canAct) await expect(action).toBeVisible();
    else await expect(action).toHaveCount(0);

    if (roleCase.denied) {
      const denied = await request.get(roleCase.denied.api, {
        headers: { Authorization: `Bearer ${token}` }
      });
      expect(denied.status()).toBe(403);
      const protectedReads: string[] = [];
      const capture = (request: import('@playwright/test').Request) => {
        if (new URL(request.url()).pathname === roleCase.denied?.api) protectedReads.push(request.url());
      };
      page.on('request', capture);
      await page.goto(roleCase.denied.route);
      await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible();
      page.off('request', capture);
      expect(protectedReads).toHaveLength(0);
    }

    await page.goto('/delivery');
    if (roleCase.links.some((label) => label === 'Launch readiness')) {
      await expect(
        page.getByRole('heading', { name: 'Launch readiness', exact: true, level: 1 })
      ).toBeVisible();
    } else {
      await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible();
    }

    const projectReads: string[] = [];
    page.on('request', (result) => {
      if (new URL(result.url()).pathname === '/api/v1/projects') projectReads.push(result.url());
    });
    const analytics = page.waitForResponse((result) =>
      new URL(result.url()).pathname === '/api/v1/analytics/summary'
    );
    await page.goto('/analytics');
    expect((await analytics).status()).toBe(200);
    await expect(page.getByRole('heading', { name: 'Analytics And Exports' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Project XLSX' })).toBeEnabled();
    await expect(page.getByRole('button', { name: 'Summary PDF' })).toBeEnabled();
    await expect(page.getByRole('button', { name: 'Material XLSX' }))
      .toHaveCount(roleCase.links.includes('Materials') ? 1 : 0);
    if (!roleCase.links.includes('Projects')) {
      await expect(page.getByLabel('Search projects')).toHaveCount(0);
      expect(projectReads).toHaveLength(0);
    }
  });
}
