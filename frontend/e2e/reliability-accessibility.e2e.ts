import { execFileSync } from 'node:child_process';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

type TestAccount = { email: string; password: string; projectId: string };

const backend = fileURLToPath(new URL('../../backend/', import.meta.url));
const python = env.BROWSER_TEST_PYTHON ?? 'python';

function seedRole(role = 'managing_director'): TestAccount {
  return JSON.parse(
    execFileSync(python, ['-m', 'tests.browser_fixtures', 'seed', '--role', role], {
      cwd: backend,
      encoding: 'utf8'
    })
  );
}

const seedDirector = () => seedRole('managing_director');

function runFixtureScript(script: string, extraEnv: Record<string, string> = {}) {
  return JSON.parse(
    execFileSync(python, ['-c', script], {
      cwd: backend,
      encoding: 'utf8',
      env: { ...env, ...extraEnv }
    })
  );
}

async function signIn(page: Page, account: TestAccount) {
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The test API did not expose the verification code.');
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
}

test('audit pager covers >=151 rows with filters and in-flight paging lock', async ({ page }) => {
  const account = seedDirector();
  const marker = `AUDIT151_${Date.now()}`;
  runFixtureScript(
    `
import asyncio, json, os
from uuid import uuid4
from sqlalchemy import select
from tests.browser_fixtures import configure
configure()
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.user import User

async def main():
    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(User).where(User.email == os.environ['TARGET_EMAIL']))).scalar_one()
        for i in range(155):
            session.add(ActivityLog(
                user_id=user.id,
                action='reports.approved',
                entity_type='daily_reports',
                entity_id=uuid4(),
                comments=f"{os.environ['MARKER']}-{i:03d}"
            ))
        await session.commit()
    await engine.dispose()
    print(json.dumps({"ok": True}))

asyncio.run(main())
`,
    { TARGET_EMAIL: account.email, MARKER: marker }
  );

  await signIn(page, account);
  await page.getByRole('link', { name: 'Audit', exact: true }).click();
  await expect(page).toHaveURL(/\/admin\/audit-logs$/);
  await page.getByPlaceholder('Action, entity, comment').fill(marker);

  await expect(page.getByText('1–50 of 155')).toBeVisible();
  await page.getByRole('button', { name: 'Next page' }).click();
  await expect(page.getByRole('status').filter({ hasText: '51–100 of 155' })).toBeVisible();
  await page.getByRole('button', { name: 'Next page' }).click();
  await expect(page.getByText('101–150 of 155')).toBeVisible();

  // Verify delayed page request disables repeated paging clicks while in-flight.
  let releaseDelay!: () => void;
  const gate = new Promise<void>((resolve) => {
    releaseDelay = resolve;
  });
  await page.route('**/api/v1/audit-logs?**', async (route) => {
    if (route.request().url().includes('offset=150')) {
      await gate;
    }
    await route.continue();
  });
  const nextBtn = page.getByRole('button', { name: 'Next page' });
  await nextBtn.click();
  await expect(nextBtn).toBeDisabled();
  releaseDelay();
  await expect(page.getByText('151–155 of 155')).toBeVisible();
  await page.unroute('**/api/v1/audit-logs?**');

  await page.getByRole('button', { name: 'Previous page' }).click();
  await expect(page.getByText('101–150 of 155')).toBeVisible();
});

test('notifications invalidate header and dashboard summary and recover safely on retry', async ({ page }) => {
  const account = seedDirector();
  const prefix = `NTF_${Date.now()}`;
  const seeded = runFixtureScript(
    `
import asyncio, json, os
from datetime import UTC, datetime
from sqlalchemy import select
from tests.browser_fixtures import configure
configure()
from app.database import AsyncSessionLocal, engine
from app.models.notification import Notification
from app.models.user import User

async def main():
    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(User).where(User.email == os.environ['TARGET_EMAIL']))).scalar_one()
        n1 = Notification(user_id=user.id, title=f"{os.environ['PREFIX']} One", body="Body 1", notification_type="info", is_read=False, muted=False, created_at=datetime.now(UTC))
        n2 = Notification(user_id=user.id, title=f"{os.environ['PREFIX']} Two", body="Body 2", notification_type="info", is_read=False, muted=False, created_at=datetime.now(UTC))
        session.add_all([n1, n2])
        await session.commit()
        print(json.dumps({"id1": str(n1.id), "id2": str(n2.id)}))
    await engine.dispose()

asyncio.run(main())
`,
    { TARGET_EMAIL: account.email, PREFIX: prefix }
  ) as { id1: string; id2: string };

  await signIn(page, account);
  const bell = page.getByRole('banner').getByRole('link', { name: /Notifications/i });
  await expect(bell).toHaveAttribute('aria-label', /2 unread/);

  await bell.click();
  await expect(page).toHaveURL(/\/notifications$/);

  await page.getByRole('button', { name: `Mark "${prefix} One" read` }).click();
  await expect(bell).toHaveAttribute('aria-label', /1 unread/);

  // Inject ambiguous failure where backend committed or failure happened before retry check.
  let readPosts = 0;
  await page.route(`**/api/v1/notifications/${seeded.id2}/read`, async (route) => {
    readPosts += 1;
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'Temporary outage' })
    });
  });
  await page.getByRole('button', { name: `Mark "${prefix} Two" read` }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  expect(readPosts).toBe(1);

  // Simulate state already persisted on server before user clicks Retry update:
  runFixtureScript(
    `
import asyncio, os
from uuid import UUID
from sqlalchemy import update
from tests.browser_fixtures import configure
configure()
from app.database import AsyncSessionLocal, engine
from app.models.notification import Notification

async def main():
    async with AsyncSessionLocal() as session:
        await session.execute(update(Notification).where(Notification.id == UUID(os.environ['NID'])).values(is_read=True))
        await session.commit()
    await engine.dispose()
    print('{"ok":true}')

asyncio.run(main())
`,
    { NID: seeded.id2 }
  );

  await page.unroute(`**/api/v1/notifications/${seeded.id2}/read`);
  let retryPosts = 0;
  await page.route(`**/api/v1/notifications/${seeded.id2}/read`, async (route) => {
    retryPosts += 1;
    await route.continue();
  });
  await page.getByRole('button', { name: 'Retry update' }).click();
  await expect(page.getByText(`"${prefix} Two" is already marked read.`)).toBeVisible();
  expect(retryPosts).toBe(0);
  await expect(bell).toHaveAttribute('aria-label', 'Notifications');

  await page.getByRole('link', { name: 'Portal', exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByText('Unread alerts').locator('..')).toContainText('0');
});

test('lazy chunk failure retries once locally and preserves draft warning', async ({ browser }) => {
  const account = seedDirector();
  const context = await browser.newContext({ serviceWorkers: 'block' });
  const page = await context.newPage();
  await signIn(page, account);

  let roleChunkHits = 0;
  await page.route('**/*RolesPermissionsPage*.js', async (route) => {
    roleChunkHits += 1;
    if (roleChunkHits === 1) {
      await route.abort('failed');
      return;
    }
    await route.continue();
  });

  await page.getByRole('link', { name: 'Roles & Permissions', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('This screen could not be loaded.');
  await expect(page.getByRole('alert')).toContainText('discards any unsaved form edits');
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByText('Access control')).toBeVisible();
  expect(roleChunkHits).toBe(2);

  // Permanent missing deployment artifact exhausts local retry and leaves Reload portal.
  await page.route('**/*SecurityPage*.js', async (route) => {
    await route.abort('failed');
  });
  await page.getByRole('link', { name: 'Security', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('This screen could not be loaded.');
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Reload portal' })).toBeVisible();
  await context.close();
});

test('HR tabs avoid redundant employee loads and support >50 employees via picker', async ({ page }) => {
  const account = seedRole('hr_manager');
  const suffix = String(Date.now()).slice(-6);
  const seeded = runFixtureScript(
    `
import asyncio, json, os
from datetime import date
from uuid import uuid4
from sqlalchemy import select
from tests.browser_fixtures import configure
configure()
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrEmployee, HrLeaveType
from app.models.user import User

async def main():
    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(User).where(User.email == os.environ['TARGET_EMAIL']))).scalar_one()
        lt = (await session.execute(select(HrLeaveType).limit(1))).scalar_one_or_none()
        if lt is None:
            lt = HrLeaveType(id=uuid4(), code=f"AL{os.environ['SFX']}", name="Annual Leave", is_active=True)
            session.add(lt)
        last_name = None
        for i in range(55):
            full = f"EmployeeZebra {i:03d} {os.environ['SFX']}"
            if i == 54:
                last_name = full
            session.add(HrEmployee(
                id=uuid4(),
                employee_code=f"EMP{os.environ['SFX']}{i:03d}",
                first_name="EmployeeZebra",
                last_name=f"{i:03d} {os.environ['SFX']}",
                full_name=full,
                employment_status="active",
                employment_category="permanent",
                join_date=date(2025, 1, 1),
                created_by_id=user.id,
            ))
        await session.commit()
        print(json.dumps({"targetName": last_name}))
    await engine.dispose()

asyncio.run(main())
`,
    { TARGET_EMAIL: account.email, SFX: suffix }
  ) as { targetName: string };

  await signIn(page, account);
  const employeeUrls: string[] = [];
  page.on('request', (req) => {
    if (req.url().includes('/api/v1/hr/employees')) {
      employeeUrls.push(req.url());
    }
  });

  await page.getByRole('link', { name: 'HR & Workforce', exact: true }).click();
  await expect(page.getByRole('heading', { name: /HR & Workforce/i })).toBeVisible();
  expect(employeeUrls.length).toBe(0);

  // Directory rapid typing issues only the debounced directory request (no per-keystroke flood).
  await page.getByRole('button', { name: 'Directory & Org', exact: true }).click();
  await page.getByLabel('Search employees').type(`054 ${suffix}`, { delay: 10 });
  await expect(page.getByText(seeded.targetName)).toBeVisible();
  const searchRequests = employeeUrls.filter((u) => u.includes(`search=`));
  expect(searchRequests.length).toBe(1);

  await page.getByRole('button', { name: 'Leave', exact: true }).click();
  const openingDetails = page.locator('details', { hasText: 'Record opening leave balance' });
  await openingDetails.locator('summary').click();
  await openingDetails.getByPlaceholder('Filter by name or code').fill(`054 ${suffix}`);
  await expect(
    openingDetails.getByRole('combobox', { name: 'Employee', exact: true }).locator('option', {
      hasText: seeded.targetName
    })
  ).toHaveCount(1);
});

test('document upload controls stay inside the viewport at narrow and desktop widths', async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 820 });
  await signIn(page, seedDirector());
  await page.getByRole('link', { name: 'Documents', exact: true }).click();
  const uploadFile = page.getByLabel('Document file', { exact: true });
  const upload = page.getByRole('button', { name: 'Upload', exact: true });
  await expect(uploadFile).toBeVisible();
  for (const width of [1024, 320, 375, 768, 1440]) {
    await page.setViewportSize({ width, height: 820 });
    for (const control of [uploadFile, upload]) {
      const bounds = await control.boundingBox();
      expect(bounds).not.toBeNull();
      expect(bounds!.x).toBeGreaterThanOrEqual(0);
      expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
});

test('responsive viewports, themes, reduced motion, modal keyboard flow, and startup medians', async ({ page, browser }) => {
  const account = seedDirector();
  await signIn(page, account);

  // Drawer keyboard navigation + focus restoration on mobile width
  await page.setViewportSize({ width: 375, height: 812 });
  const navBtn = page.getByRole('button', { name: 'Open navigation' });
  await navBtn.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Navigation' });
  await expect(dialog).toBeVisible();
  const box = await dialog.boundingBox();
  expect(box?.height).toBeGreaterThanOrEqual(810);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(navBtn).toBeFocused();

  for (const theme of ['light', 'dark'] as const) {
    await page.evaluate((t) => {
      document.documentElement.setAttribute('data-theme', t);
    }, theme);
    for (const width of [320, 375, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 800 });
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth
      }));
      expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.innerWidth);
    }
  }

  // Reduced motion check
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const transitionSeconds = await page.evaluate(() => {
    const btn = document.querySelector('button');
    return btn ? Number.parseFloat(getComputedStyle(btn).transitionDuration) : 0;
  });
  expect(transitionSeconds).toBeLessThanOrEqual(0.001);

  // Measure 5 cold + 5 warm navigation timings
  const coldMs: number[] = [];
  const warmMs: number[] = [];
  for (let i = 0; i < 5; i++) {
    const ctx = await browser.newContext();
    const coldPage = await ctx.newPage();
    const t0 = Date.now();
    await coldPage.goto('/login');
    await coldPage.getByLabel('Email', { exact: true }).waitFor();
    coldMs.push(Date.now() - t0);
    await ctx.close();
  }
  for (let i = 0; i < 5; i++) {
    const t0 = Date.now();
    await page.goto('/dashboard');
    await page.getByRole('heading', { level: 1, name: /^Good (morning|afternoon|evening)/ }).waitFor();
    warmMs.push(Date.now() - t0);
  }
  console.log('PERF_TIMINGS', JSON.stringify({ coldMs, warmMs }));
});

test('project register keeps comparable progress values aligned in both themes', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page, seedDirector());
  await page.getByRole('link', { name: 'Projects', exact: true }).first().click();
  const register = page.getByRole('region', { name: 'Projects', exact: true });
  const progress = register.getByRole('columnheader', { name: 'Progress', exact: true });
  const value = register.getByRole('cell', { name: /^\d+(\.\d+)?%$/ }).first();
  await expect(value).toBeVisible();
  for (const theme of ['light', 'dark']) {
    await page.evaluate((value) => { document.documentElement.dataset.theme = value; }, theme);
    for (const width of [768, 1024, 1440, 1920]) {
      await page.setViewportSize({ width, height: 900 });
      await expect(progress).toHaveCSS('text-align', 'right');
      await expect(value).toHaveCSS('text-align', 'right');
      await expect(value).toHaveCSS('white-space', 'nowrap');
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    }
  }
});
