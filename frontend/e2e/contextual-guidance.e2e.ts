import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Locator, type Page } from '@playwright/test';

import { seedOwner, setupOperator, supportOrigin } from './fixtures/supportOperator';

type Account = { email: string; password: string; projectId: string };
const backend = fileURLToPath(new URL('../../backend/', import.meta.url));

function seed(role = 'managing_director', projectId?: string): Account {
  return JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      [
        '-m',
        'tests.browser_fixtures',
        'seed',
        '--role',
        role,
        ...(projectId ? ['--project-id', projectId] : [])
      ],
      { cwd: backend, encoding: 'utf8' }
    )
  );
}

async function signIn(page: Page, account: Account) {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('No OTP from the disposable fixture.');
  await page.getByLabel('Verification code').fill(code);
  const verified = page.waitForResponse(
    (response) => response.url().endsWith('/auth/verify-otp') && response.ok()
  );
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const { access_token } = (await (await verified).json()) as { access_token: string };
  await expect(page).toHaveURL(/\/dashboard$/);
  return { Authorization: `Bearer ${access_token}` };
}

async function openProject(page: Page, account: Account, view: 'overview' | 'boq' | 'team') {
  await page.goto(`/projects?projectId=${account.projectId}&view=${view}`);
  await expect(
    page.getByRole('region', { name: 'Project details' }).getByRole('button', {
      name: 'Guide: Project details',
      exact: true
    })
  ).toBeVisible();
}

async function checkTopLayer(tooltip: Locator) {
  await expect(tooltip).toBeVisible();
  const position = await tooltip.evaluate((node) => {
    const rect = node.getBoundingClientRect();
    const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
    return {
      inViewport:
        rect.left >= 7 &&
        rect.top >= 7 &&
        rect.right <= document.documentElement.clientWidth - 7 &&
        rect.bottom <= window.innerHeight - 7,
      onTop: node.contains(hit),
      native: node.matches(':popover-open')
    };
  });
  expect(position).toEqual({ inViewport: true, onTop: true, native: true });
}

test('table tooltip hover is stable and the header guide expands inline on request', async ({
  page,
  request
}, testInfo) => {
  const account = seed();
  const headers = await signIn(page, account);
  const created = await request.post(`/api/v1/projects/${account.projectId}/boq-items`, {
    headers,
    data: {
      item_code: 'HELP-BOQ',
      description: 'Synthetic material',
      unit: 'lot',
      planned_quantity: '1',
      unit_rate: '0'
    }
  });
  expect(created.status()).toBe(201);
  await openProject(page, account, 'boq');
  const addItem = page.getByRole('button', { name: 'Add BOQ Item', exact: true });
  const trigger = page.getByRole('button', { name: 'About Bill of quantities', exact: true });
  const tooltip = page.getByRole('tooltip');
  await expect(trigger).toHaveAccessibleDescription(/unit and quantity for each item/);
  await trigger.scrollIntoViewIfNeeded();
  await expect(tooltip).toBeHidden();
  const guide = page.getByRole('button', { name: 'Guide: Project details', exact: true });
  await expect(guide).toHaveAttribute('aria-expanded', 'false');
  await page.mouse.move(2, 2);
  await page.evaluate(() => {
    const evidence = { shifts: [] as { value: number; recent: boolean }[], hoverStarted: 0 };
    Object.assign(window, { helpEvidence: evidence });
    new PerformanceObserver((records) => {
      for (const entry of records.getEntries()) {
        const shift = entry as PerformanceEntry & { value: number; hadRecentInput: boolean };
        evidence.shifts.push({ value: shift.value, recent: shift.hadRecentInput });
      }
    }).observe({ type: 'layout-shift' });
  });
  await trigger.evaluate((node) => {
    node.addEventListener('pointerenter', () => {
      (
        window as typeof window & { helpEvidence: { hoverStarted: number } }
      ).helpEvidence.hoverStarted = performance.now();
    });
  });

  const position = await addItem.boundingBox();
  const times: number[] = [];
  const requests: string[] = [];
  const closedRequests: string[] = [];
  const observe = (r: { url: () => string; method: () => string }) => {
    const path = new URL(r.url()).pathname;
    if (path.startsWith('/api/') || path === '/health/readiness')
      requests.push(`${r.method()} ${path}`);
  };
  page.on('request', observe);
  await page.waitForTimeout(500); // Same-page idle control interval for help request attribution.
  closedRequests.push(...requests.splice(0));
  for (let run = 0; run < 5; run++) {
    await trigger.hover();
    await expect(tooltip).toBeHidden();
    await checkTopLayer(tooltip);
    const elapsed = await page.evaluate(
      () =>
        performance.now() -
        (window as typeof window & { helpEvidence: { hoverStarted: number } }).helpEvidence
          .hoverStarted
    );
    expect(elapsed).toBeGreaterThanOrEqual(190);
    times.push(Math.round(elapsed));
    expect(await addItem.boundingBox()).toEqual(position);
    await tooltip.hover();
    await expect(tooltip).toBeVisible();
    if (run === 0) await page.screenshot({ path: testInfo.outputPath('boq-tooltip.png') });
    await page.mouse.move(2, 2);
    await expect(tooltip).toBeHidden();
  }
  const unsolicited = await page.evaluate(
    () =>
      (window as typeof window & { helpEvidence: { shifts: { value: number; recent: boolean }[] } })
        .helpEvidence.shifts
  );
  expect(unsolicited).toEqual([]);

  await guide.focus();
  await page.keyboard.press('Enter');
  await expect(guide).toBeFocused();
  await expect(guide).toHaveAttribute('aria-expanded', 'true');
  const panel = page.getByRole('region', { name: 'What to do next' });
  await expect(panel).toContainText('Choose Add BOQ Item');
  expect(await panel.evaluate((node) => node.hasAttribute('popover'))).toBe(false);
  const duringDisclosure = await addItem.boundingBox();
  expect(duringDisclosure!.y).toBeGreaterThan(position!.y);
  await page.keyboard.press('Tab');
  await expect(panel.getByRole('button', { name: 'Close guide' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(guide).toBeFocused();
  await expect(panel).toBeHidden();
  expect((await addItem.boundingBox())?.y).toEqual(position!.y);
  expect(requests).toEqual([]);
  page.off('request', observe);

  writeFileSync(
    testInfo.outputPath('interactions.json'),
    JSON.stringify(
      {
        hoverMs: times,
        layoutShifts: unsolicited,
        requests,
        closedRequests,
        position,
        inlineReflowPx: duringDisclosure!.y - position!.y
      },
      null,
      2
    )
  );
});

test('Tab opens dialog help and the first Escape preserves the dialog and its controls', async ({
  page
}) => {
  const account = seed();
  seed('group_project_manager', account.projectId);
  await signIn(page, account);
  await openProject(page, account, 'team');
  const guide = page.getByRole('button', { name: 'Guide: Project details' });
  await guide.click();
  await expect(page.getByRole('region', { name: 'What to do next' })).toContainText(
    'Use Assign team member'
  );
  await guide.click();
  const remove = page.getByRole('button', { name: /^Remove Browser Test Group Project Manager/ });
  await remove.click();
  const dialog = page.getByRole('dialog', { name: 'Remove project access' });
  const cancel = dialog.getByRole('button', { name: 'Cancel', exact: true });
  const trigger = dialog.getByRole('button', { name: 'About Project access' });
  await expect(cancel).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(trigger).toBeFocused();
  await checkTopLayer(dialog.getByRole('tooltip'));
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
  await expect(dialog.getByRole('tooltip')).toBeHidden();
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Space');
  await expect(dialog.getByRole('tooltip')).toBeVisible();
  await page.keyboard.press('Shift+Tab');
  await expect(cancel).toBeFocused();
  await expect(dialog.getByRole('tooltip')).toBeHidden();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(remove).toBeFocused();
});

test.describe('touch navigation', () => {
  test.use({ viewport: { width: 320, height: 700 }, hasTouch: true });

  test('tap toggles help inside the native drawer and outside tap still navigates', async ({
    page
  }, testInfo) => {
    const account = seed();
    await signIn(page, account);
    await page.getByRole('button', { name: 'Open navigation' }).tap();
    const drawer = page.getByRole('dialog', { name: 'Navigation' });
    const trigger = drawer.getByRole('button', { name: 'About Offline access' });
    expect((await trigger.boundingBox())?.width).toBeGreaterThanOrEqual(44);
    await expect(drawer.getByRole('tooltip')).toBeHidden();
    await trigger.tap();
    await checkTopLayer(drawer.getByRole('tooltip'));
    await page.screenshot({ path: testInfo.outputPath('drawer-touch-tooltip.png') });
    await trigger.tap();
    await expect(drawer.getByRole('tooltip')).toBeHidden();
    await expect(drawer).toBeVisible();
    await trigger.tap();
    await expect(drawer.getByRole('tooltip')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(drawer.getByRole('tooltip')).toBeHidden();
    await expect(drawer).toBeVisible();
    await trigger.tap();
    await drawer.getByRole('link', { name: 'Projects', exact: true }).tap();
    await expect(page).toHaveURL(/\/projects$/);
    await expect(drawer).toBeHidden();
    await expect(page.getByRole('tooltip')).toBeHidden();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });
});

test('assigned project managers see BOQ context without director team instructions', async ({
  page
}) => {
  const director = seed();
  const manager = seed('group_project_manager', director.projectId);
  await signIn(page, manager);
  await openProject(page, manager, 'team');
  const panel = page.getByRole('region', { name: 'What to do next' });
  await page.getByRole('button', { name: 'Guide: Project details' }).click();
  await expect(panel).toContainText('current assignments');
  await expect(panel).not.toContainText(/use assign team member|choose remove/i);
  await expect(page.getByRole('button', { name: 'About Project access' })).toHaveCount(0);
  await page.getByRole('button', { name: 'BOQ', exact: true }).click();
  await expect(panel).toBeHidden();
  await expect(page.getByRole('button', { name: 'About Bill of quantities' })).toBeVisible();
  await page.goto('/approvals?tab=outbox');
  await page.getByRole('button', { name: 'Guide: Approvals' }).click();
  await expect(panel).toContainText('My submitted requests');
  await expect(panel).not.toContainText(/Use Approve|Delegate is available|Return for correction/);
});

test('dismissal is per view and owner, synchronizes tabs and leaves the offline guide available', async ({
  page,
  context
}) => {
  const first = seed();
  await signIn(page, first);
  await page.goto('/reports/daily');
  const dismiss = page.getByRole('button', { name: 'Dismiss tip', exact: true });
  const guide = page.getByRole('button', { name: 'Guide: Daily reports', exact: true });
  await expect(dismiss).toBeVisible();
  const select = page.getByRole('combobox', { name: 'Project', exact: true });
  const tab = await context.newPage();
  await tab.goto('/reports/daily');
  await expect(tab.getByRole('button', { name: 'Dismiss tip' })).toBeVisible();
  const otherSelect = tab.getByRole('combobox', { name: 'Project', exact: true });
  const otherBefore = await otherSelect.boundingBox();
  const before = await select.boundingBox();
  await dismiss.click();
  await expect(select).toBeFocused();
  await expect(tab.getByRole('button', { name: 'Dismiss tip' })).toBeHidden();
  expect(await select.boundingBox()).toEqual(before);
  expect(await otherSelect.boundingBox()).toEqual(otherBefore);
  await tab.close();

  await context.setOffline(true);
  await guide.click();
  await expect(page.getByRole('region', { name: 'What to do next' })).toContainText(
    'Recent Daily Reports'
  );
  await expect(page.getByRole('region', { name: 'What to do next' })).not.toContainText(
    'Submit report'
  );
  const tipTrigger = page.getByRole('button', { name: 'About Local and server drafts' });
  await tipTrigger.hover();
  await checkTopLayer(page.getByRole('tooltip'));
  await context.setOffline(false);
  await page.reload();
  await expect(
    select.getByRole('option').filter({ hasText: 'Browser Test' }).first()
  ).toBeAttached();
  await expect(dismiss).toBeHidden();
  await expect(guide).toHaveAttribute('aria-expanded', 'false');
  await guide.click();
  await expect(page.getByRole('region', { name: 'What to do next' })).toContainText(
    'Choose an eligible project'
  );

  await page.goto('/materials?view=requests');
  await expect(page.getByRole('button', { name: 'Dismiss tip' })).toBeVisible();
  await page.getByRole('button', { name: 'Account menu', exact: true }).click();
  page.once('dialog', (dialog) => void dialog.accept());
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  await signIn(page, seed());
  await page.goto('/reports/daily');
  await expect(dismiss).toBeVisible();
});

test('explicit tooltip fallback works without native popovers', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLElement.prototype, 'showPopover', {
      configurable: true,
      value: undefined
    });
  });
  const account = seed();
  await signIn(page, account);
  await openProject(page, account, 'boq');
  const trigger = page.getByRole('button', { name: 'About Bill of quantities' });
  await expect(trigger).toHaveAccessibleDescription(/lists planned work and materials/);
  await expect(page.getByRole('region', { name: 'Bill of quantities' })).toBeHidden();
  await trigger.click();
  await expect(page.getByRole('region', { name: 'Bill of quantities' })).toContainText(
    'unit and quantity'
  );
  await expect(trigger).toHaveAttribute('aria-expanded', 'true');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('region', { name: 'Bill of quantities' })).toBeHidden();
  await expect(trigger).toBeFocused();
});

test('tooltip bounds hold across phone, tablet and desktop sizes and contrast modes', async ({
  page
}, testInfo) => {
  const account = seed();
  await signIn(page, account);
  await openProject(page, account, 'boq');
  const trigger = page.getByRole('button', { name: 'About Bill of quantities' });
  const tooltip = page.getByRole('tooltip');
  for (const [width, height] of [
    [375, 720],
    [390, 780],
    [768, 830],
    [1024, 720],
    [1440, 900],
    [667, 375]
  ]) {
    await page.setViewportSize({ width, height });
    await trigger.scrollIntoViewIfNeeded();
    await trigger.hover();
    await checkTopLayer(tooltip);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    await page.keyboard.press('Escape');
    await expect(tooltip).toBeHidden();
    await page.mouse.move(2, 2);
  }
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await trigger.hover();
  await checkTopLayer(tooltip);
  await page.screenshot({ path: testInfo.outputPath('boq-dark-reduced-motion.png') });
  await page.keyboard.press('Escape');
  await page.mouse.move(2, 2);
  await page.emulateMedia({ forcedColors: 'active' });
  await trigger.hover();
  await checkTopLayer(tooltip);
  await page.keyboard.press('Escape');
  await page.mouse.move(2, 2);
  const chrome = await page.context().newCDPSession(page);
  await chrome.send('Emulation.setPageScaleFactor', { pageScaleFactor: 2 });
  await trigger.scrollIntoViewIfNeeded();
  await trigger.click();
  const fallback = page.getByRole('region', { name: 'Bill of quantities', exact: true });
  await expect(tooltip.or(fallback)).toBeVisible();
  const viewport = await page.evaluate(() => ({
    width: visualViewport!.width,
    height: visualViewport!.height
  }));
  if (await tooltip.isVisible()) {
    const box = await tooltip.boundingBox();
    expect(box?.width).toBeLessThanOrEqual(viewport.width - 16);
    expect(box?.height).toBeLessThanOrEqual(viewport.height - 16);
  } else {
    await expect(fallback).toContainText('unit and quantity for each item');
  }
});

test('blocked preference storage keeps the hint dismissed for this document and the guide reopens', async ({
  page
}) => {
  await page.addInitScript(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith('garrisons:guidance:'))
        throw new DOMException('Synthetic quota error', 'QuotaExceededError');
      original.call(this, key, value);
    };
  });
  await signIn(page, seed());
  await page.goto('/reports/daily');
  const dismiss = page.getByRole('button', { name: 'Dismiss tip' });
  await dismiss.click();
  await expect(dismiss).toBeHidden();
  await page.getByRole('button', { name: 'Guide: Daily reports' }).click();
  await expect(page.getByRole('region', { name: 'What to do next' })).toContainText(
    'last until you leave this page'
  );
  await page.reload();
  await expect(dismiss).toBeVisible();
});

test('supervisor reporting, finance and quotations guide only their authorized roles', async ({
  page,
  browser,
  baseURL
}) => {
  const supervisor = seed('site_supervisor');
  await signIn(page, supervisor);
  await page.goto('/reports/supervisor-update');
  const guide = page.getByRole('button', { name: 'Guide: Supervisor site update' });
  const panel = page.getByRole('region', { name: 'What to do next' });
  await page
    .getByRole('combobox', { name: 'Project', exact: true })
    .selectOption(supervisor.projectId);
  await guide.click();
  await expect(panel).toContainText('Submit update');
  await expect(panel).not.toContainText(/QS decision|engineer decision/);
  await page.goto('/finance');
  await expect(page.getByRole('button', { name: 'Guide: Finance' })).toHaveCount(0);

  const director = await browser.newPage({ baseURL });
  try {
    const account = seed();
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      ['-m', 'tests.browser_fixtures', 'seed-analytics-finance', '--project-id', account.projectId],
      { cwd: backend }
    );
    await signIn(director, account);
    // Exercise a slow register that adds eligible guide steps after the user opens it.
    let showInvoices!: () => void;
    const ready = new Promise<void>((resolve) => {
      showInvoices = resolve;
    });
    await director.route('**/api/v1/finance/invoices?*', async (route) => {
      await ready;
      await route.continue();
    });
    await director.goto('/finance');
    await director.getByRole('button', { name: 'Guide: Finance' }).click();
    const finance = director.getByRole('region', { name: 'What to do next' });
    await expect(finance).toContainText('Filter by project or status');
    await expect(finance).not.toContainText('Open an invoice');
    showInvoices();
    await expect(director.getByRole('region', { name: 'Invoice register' })).toBeVisible();
    await expect(finance).toContainText('Open an invoice');
    await expect(finance).not.toContainText(/create invoice|pay an invoice|approve an invoice/i);
    await director.goto('/quotations');
    await director.getByRole('button', { name: 'Guide: Quotations' }).click();
    const quotations = director.getByRole('region', { name: 'What to do next' });
    await expect(quotations).toContainText('Search by quotation number or client');
    await expect(quotations).not.toContainText(/add quotation|use edit/i);
  } finally {
    await director.close();
  }
});

const guideName = /^Guide: /;
const panelName = 'What to do next';

/** Opens a guide, checks it is readable on this screen, and closes it with Escape. */
async function readGuide(page: Page, name: string) {
  const trigger = page.getByRole('button', { name: `Guide: ${name}`, exact: true });
  await expect(trigger).toHaveAttribute('aria-expanded', 'false');
  await trigger.focus();
  await page.keyboard.press('Enter');
  const panel = page.getByRole('region', { name: panelName });
  await expect(panel).toBeVisible();
  const text = await panel.innerText();
  const fits = await panel.evaluate((node) => {
    const box = node.getBoundingClientRect();
    return box.left >= 0 && box.right <= document.documentElement.clientWidth;
  });
  expect(fits, `${name} guide stays inside the screen`).toBe(true);
  await page.keyboard.press('Escape');
  await expect(panel).toBeHidden();
  await expect(trigger).toBeFocused();
  return text;
}

test('every director page offers one closed guide that explains the page', async ({ page }) => {
  test.setTimeout(120_000);
  await signIn(page, seed());
  for (const [path, label] of [
    ['/dashboard', 'Dashboard'],
    ['/projects', 'Projects'],
    ['/reports/daily', 'Daily reports'],
    ['/reports/supervisor-update', 'Supervisor update review'],
    ['/materials', 'Inventory and stores'],
    ['/suppliers', 'Suppliers'],
    ['/finance', 'Finance'],
    ['/analytics', 'Analytics and exports'],
    ['/documents', 'Document library'],
    ['/quotations', 'Quotations'],
    ['/photos', 'Photos and attachments'],
    ['/approvals', 'Approvals'],
    ['/hr/site-attendance', 'Site attendance'],
    ['/admin/users', 'Users'],
    ['/roles', 'Roles and permissions'],
    ['/profile', 'My profile'],
    ['/change-password', 'Change password'],
    ['/notifications', 'Notifications'],
    ['/delivery', 'Launch readiness']
  ] as const) {
    await page.goto(path);
    await expect(
      page.getByRole('button', { name: `Guide: ${label}`, exact: true }),
      `${path} has a guide`
    ).toBeVisible();
    // Nothing opens, floats or takes focus until the person asks.
    await expect(page.getByRole('region', { name: panelName })).toHaveCount(0);
    await expect(page.getByRole('tooltip')).toHaveCount(0);
    expect(await readGuide(page, label)).toMatch(/\S+ \S+ \S+/);
  }
});

test('HR hub guides follow the open tab and match the manager’s permissions', async ({ page }) => {
  test.setTimeout(120_000);
  await signIn(page, seed('hr_manager'));
  await page.goto('/hr');
  const openTab = async (tab: string) => {
    const before = page.url();
    const button = page.getByRole('button', { name: tab, exact: true });
    await button.click();
    // A guide belongs to one address, so wait for this tab's own address before opening it.
    await expect(page).not.toHaveURL(before);
    await expect(page).toHaveURL(/[?&]tab=/);
    await expect(button).toHaveAttribute('aria-pressed', 'true');
    await page.waitForLoadState('networkidle');
  };
  for (const [tab, workspace, panels] of [
    ['Overview', /workforce and attendance summaries/, []],
    ['Directory & Org', /then create the employee/, []],
    ['Access & Workbook', /request, review or fulfill/, ['Portal access requests', 'Workbook reconciliation']],
    ['Recruitment', /Start with a requisition/, ['Recruitment']],
    ['Docs & Compliance', /documents about to expire/, []],
    ['Attendance', /Publish a work calendar first/, ['Attendance and time', 'Workforce roster']],
    ['Leave', /Set up leave types and policies first/, ['Leave requests']],
    ['Training', /set who must take them/, ['Training']],
    ['Performance', /Open a review cycle/, ['Review setup']],
    ['Policies & Requests', /letters, company policies/, ['HR letters', 'HR policies', 'Service requests', 'Offboarding']]
  ] as const) {
    await openTab(tab);
    expect(await readGuide(page, 'HR workspace')).toMatch(workspace);
    for (const panel of panels) await readGuide(page, panel);
  }
  // Completing an access request belongs to a director.
  await openTab('Access & Workbook');
  expect(await readGuide(page, 'Portal access requests')).not.toMatch(/Fulfill access request/);
});

test('site attendance explains marking to supervisors and review to HR', async ({
  page,
  browser,
  baseURL
}) => {
  await signIn(page, seed('site_supervisor'));
  await page.goto('/hr/site-attendance');
  const supervisor = await readGuide(page, 'Site attendance');
  expect(supervisor).toContain('mark the workers you checked');
  expect(supervisor).not.toMatch(/then decide|Add worker to roster/);
  await page.getByRole('checkbox', { name: /Record historical attendance/ }).check();
  const historical = await readGuide(page, 'Site attendance');
  expect(historical).toContain('only for past dates');
  expect(historical).not.toContain('mark the workers you checked');

  const hr = await browser.newPage({ baseURL });
  try {
    await signIn(hr, seed('hr_manager'));
    await hr.goto('/hr/site-attendance');
    const review = await readGuide(hr, 'Site attendance');
    expect(review).toContain('Add worker to roster');
    expect(review).not.toContain('mark the workers you checked');
  } finally {
    await hr.close();
  }
});

test('people without a permission are not told about its actions', async ({ page }) => {
  await signIn(page, seed('site_supervisor'));
  await page.goto('/admin/users');
  expect(await readGuide(page, 'Users')).not.toMatch(/Create user|Deactivate|Reset password/);
  await page.goto('/documents');
  expect(await readGuide(page, 'Document library')).not.toMatch(/Upload|approve/i);
  await page.goto('/materials');
  await expect(page.getByRole('button', { name: 'Guide: Inventory and stores' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Guide: Receive and move stock' })).toHaveCount(0);
  await page.goto('/hr');
  await expect(page.getByRole('button', { name: guideName })).toHaveCount(0);
});

test('guides keep reading help and drop server actions while offline', async ({ page, context }) => {
  await signIn(page, seed());
  await page.goto('/suppliers');
  expect(await readGuide(page, 'Suppliers')).toContain('New supplier');
  await context.setOffline(true);
  await expect(page.getByText(/^Offline — /)).toBeVisible();
  const offline = await readGuide(page, 'Suppliers');
  expect(offline).toContain('Search by name');
  expect(offline).not.toContain('New supplier');
  expect(offline).toContain('Connect to check which server actions are available');
  await context.setOffline(false);
});

test.describe('guides on a small touch screen', () => {
  test.use({ viewport: { width: 320, height: 700 }, hasTouch: true });

  test('open with a tap, wrap inside the page and keep a full-size target', async ({ page }) => {
    await signIn(page, seed('hr_manager'));
    for (const [path, label] of [
      ['/hr', 'HR workspace'],
      ['/hr/site-attendance', 'Site attendance'],
      ['/admin/users', 'Users'],
      ['/notifications', 'Notifications']
    ] as const) {
      await page.goto(path);
      const trigger = page.getByRole('button', { name: `Guide: ${label}`, exact: true });
      await trigger.tap();
      const panel = page.getByRole('region', { name: panelName });
      await expect(panel).toBeVisible();
      expect((await trigger.boundingBox())?.height).toBeGreaterThanOrEqual(44);
      expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBe(320);
      await panel.getByRole('button', { name: 'Close guide' }).tap();
      await expect(panel).toBeHidden();
    }
  });
});

test('technical portal guides match the operator’s capabilities', async ({ page }) => {
  test.setTimeout(90_000);
  const operator = seedOwner([
    'company.directory.read',
    'cases.manage',
    'jobs.read',
    'backups.read',
    'config.read'
  ]);
  await setupOperator(page, operator);
  const requests: string[] = [];
  await page.goto(supportOrigin);
  await page.getByLabel('Operator reference').fill(operator.operator);
  await page.getByRole('button', { name: 'Sign in with a passkey' }).click();
  await expect(page.getByText('Technical session active')).toBeVisible();
  const nav = page.getByRole('navigation', { name: 'Company control centre navigation' });
  const open = (name: string) => nav.getByRole('button', { name, exact: true }).click();

  expect(await readGuide(page, 'Overview')).toContain('Unavailable');
  await open('People & Access');
  const people = await readGuide(page, 'People & Access');
  expect(people).toContain('Open User 360');
  expect(people).not.toMatch(/Create or invite|lifecycle/);
  await open('Projects & Operations');
  const operations = await readGuide(page, 'Projects & Operations');
  expect(operations).toContain('failed or stale work');
  expect(operations).not.toMatch(/re-queue|data inspector/);
  await open('Support & Audit');
  const support = await readGuide(page, 'Support & Audit');
  expect(support).toContain('Create or open a case first');
  expect(support).not.toMatch(/case audit|request evidence|approving an action/);
  await readGuide(page, 'Support cases');
  await open('Recovery');
  expect(await readGuide(page, 'Recovery')).not.toMatch(/Back up now|restore point/);
  await open('Settings');
  const settings = await readGuide(page, 'Settings');
  expect(settings).toContain('stay locked');
  expect(settings).not.toContain('Edit setting');

  page.on('request', (request) => requests.push(request.url()));
  await open('Owner Security');
  await readGuide(page, 'Owner Security');
  const custody = page.getByRole('button', { name: 'About Custody mode' });
  if (await custody.count()) {
    await custody.focus();
    await checkTopLayer(page.getByRole('tooltip'));
    await page.keyboard.press('Escape');
  }
  // The technical portal never loads business guidance or business sessions.
  expect(requests.filter((url) => /BusinessPortal|\/api\/v1\/(?!support)/.test(url))).toEqual([]);
});

test('site workforce guidance respects entry-only and independent review roles',async({page,browser,baseURL})=>{
  await signIn(page,seed('hr_executive_reader'));
  await page.goto('/hr?tab=site');
  const instructions=await readGuide(page,'Site workforce');
  expect(instructions).toContain('Check the register first');
  expect(instructions).not.toMatch(/salary register|Enter the new amount|Open private identity/);
  const director=await browser.newPage({baseURL});
  try{
    await signIn(director,seed('managing_director'));
    await director.goto('/hr?tab=site');
    expect(await readGuide(director,'Site salary decisions')).toContain('Reject discrepancies');
    await expect(director.getByRole('button',{name:'Guide: Site workforce',exact:true})).toHaveCount(0);
  } finally {await director.close()}
});
