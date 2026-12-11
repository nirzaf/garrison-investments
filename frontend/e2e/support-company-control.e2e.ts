import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

const supportHost = 'superadmin.garrisons.lk';
const supportOrigin = `https://${supportHost}`;
const backend = fileURLToPath(new URL('../../backend/', import.meta.url));

test.use({ trace: 'off' });

type OperatorFixture = { operator: string; credential: string; handle: string; key: string };

async function setupOperator(page: Page, fixture: OperatorFixture) {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('WebAuthn.enable');
  const { authenticatorId } = await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: {
      protocol: 'ctap2',
      transport: 'internal',
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true
    }
  });
  await cdp.send('WebAuthn.addCredential', {
    authenticatorId,
    credential: {
      credentialId: fixture.credential,
      userHandle: fixture.handle,
      privateKey: fixture.key,
      rpId: supportHost,
      isResidentCredential: true,
      signCount: 0
    }
  });
  await page.route(`${supportOrigin}/**`, async (route) => {
    const request = route.request();
    const { pathname, search } = new URL(request.url());
    const isApi = pathname.startsWith('/api/v1/support/');
    const upstream = isApi ? 'http://127.0.0.1:8425' : 'http://127.0.0.1:4325';
    const fetchOptions = {
      url: upstream + pathname + search,
      headers: { ...(await request.allHeaders()), ...(isApi ? { host: supportHost } : {}) }
    };
    const isIdempotentRead = request.method() === 'GET' || request.method() === 'HEAD';
    let response;
    try {
      response = await route.fetch(fetchOptions);
    } catch (error) {
      if (!isIdempotentRead || !/ECONNRESET|socket hang up/i.test(String(error))) {
        throw error;
      }
      response = await route.fetch(fetchOptions);
    }
    await route.fulfill({ response });
  });
}

test('sole recovery operator confirms backup and isolated restore with one passkey action each', async ({
  page
}) => {
  test.skip(
    env.SUPPORT_CUSTODY_MODE !== 'single_owner' ||
      !env.SUPPORT_RECOVERY_OPERATOR_ID ||
      !env.SUPPORT_RECOVERY_PORTAL_DIR,
    'Run against the dedicated recovery portal fixture.'
  );
  const python = env.BROWSER_TEST_PYTHON ?? 'python';
  const fixture = JSON.parse(
    execFileSync(
      python,
      [
        '-c',
        BACKUP_FIXTURE
      ],
      { cwd: backend, encoding: 'utf8' }
    )
  ) as OperatorFixture;
  const runner = (script: string, ...args: string[]) =>
    execFileSync(python, ['-c', script, ...args], { cwd: backend, encoding: 'utf8' });
  try {
    const setId = 'c'.repeat(32);
    await page.setViewportSize({ width: 390, height: 800 });
    await setupOperator(page, fixture);
    await page.goto(supportOrigin);
    await page.getByLabel('Operator reference').fill(fixture.operator);
    await page.getByRole('button', { name: 'Sign in with a passkey' }).click();
    await expect(page.getByText('Technical session active')).toBeVisible();
    const nav = page.getByRole('navigation', { name: 'Company control centre navigation' });
    await nav.getByRole('button', { name: 'Recovery', exact: true }).click();
    const panel = page.getByRole('region', { name: 'Backup & Restore' });
    const backup = panel.getByRole('button', { name: 'Back up now' });
    const restore = panel.getByRole('button', { name: 'Restore a backup' });
    let executions = 0;
    page.on('request', (request) => {
      if (request.method() === 'POST' && request.url().endsWith('/execute')) executions += 1;
    });

    await expect(panel.getByText('SharePoint Recovery Backups', { exact: false })).toBeVisible();
    await expect(restore).toBeDisabled();
    await panel.getByLabel('Verified SharePoint restore point').selectOption(setId);
    await restore.click();
    const restoreConfirmation = panel.getByRole('region', { name: 'Confirm isolated restore' });
    await restoreConfirmation.getByRole('button', { name: 'Review selection' }).click();
    await expect(restoreConfirmation.getByText(setId, { exact: true })).toBeVisible();
    await expect(restoreConfirmation.getByText('d'.repeat(64), { exact: true })).toBeVisible();
    await expect(restoreConfirmation.getByText('Synthetic isolated database and bucket')).toBeVisible();
    await restoreConfirmation.getByRole('button', { name: 'Cancel' }).click();
    await expect(restoreConfirmation).toHaveCount(0);
    expect(executions).toBe(0);
    expect(runner(RECOVERY_RUNNER_FIXTURE, 'canceled').trim()).toBe('canceled');

    async function confirm(title: string, action: 'backup' | 'failed-backup' | 'restore') {
      const region = panel.getByRole('region', { name: title });
      await region.getByRole('button', { name: 'Review selection' }).click();
      const confirmation = region.getByRole('button', { name: 'Confirm and execute with passkey' });
      const executed = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().endsWith('/execute')
      );
      await confirmation.evaluate((button: HTMLButtonElement) => {
        button.click();
        button.click();
      });
      expect((await executed).status()).toBe(200);
      await expect(panel.getByText('Waiting for the recovery runner.')).toBeVisible();
      await expect(backup).toBeDisabled();
      await expect(restore).toBeDisabled();
      expect(runner(RECOVERY_RUNNER_FIXTURE, action).trim()).toBe(action);
    }

    await backup.click();
    await confirm('Confirm backup', 'failed-backup');
    await expect(panel.getByRole('alert')).toContainText('Failed during upload');
    await backup.click();
    await confirm('Confirm backup', 'backup');
    await expect(panel.getByText('SharePoint publication signed and verified.')).toBeVisible();
    await restore.click();
    await confirm('Confirm isolated restore', 'restore');
    await expect(panel.getByText('Isolated restore verified.')).toBeVisible();
    expect(executions).toBe(3);
    expect(await panel.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  } finally {
    runner(RECOVERY_RUNNER_FIXTURE, 'cleanup');
  }
});

const BACKUP_FIXTURE = `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
import os
from base64 import b64encode
from pathlib import Path
from uuid import UUID
from cryptography.hazmat.primitives import serialization
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant
from app.models.support_registration import SupportBootstrap
from app.services.support_recovery_sets import RecoveryCatalog, RecoveryDestination, RecoveryPoint
from app.utils.security import utc_now
from tests.test_support_identity import seed_operator

async def seed():
    operator, credential, key = await seed_operator(UUID(os.environ["SUPPORT_RECOVERY_OPERATOR_ID"]))
    async with AsyncSessionLocal.begin() as db:
        await db.execute(delete(SupportBootstrap))
        db.add(SupportBootstrap(
            id=1, first_id=operator, custody_mode="single_owner",
            approval_digest="e" * 64, started_at=utc_now(), activated_at=utc_now(),
        ))
        db.add(SupportOperatorGrant(operator_id=operator, capability="backups.read"))
    root = Path(os.environ["SUPPORT_RECOVERY_PORTAL_DIR"])
    (root / "status").mkdir(parents=True, exist_ok=True)
    (root / "inbox").mkdir(exist_ok=True)
    catalog = RecoveryCatalog(
        checked_at=utc_now(),
        publication=RecoveryDestination(sha256="a" * 64, label="SharePoint Recovery Backups"),
        isolated_restore=RecoveryDestination(
            sha256="b" * 64, label="Synthetic isolated database and bucket"
        ),
        points=[RecoveryPoint(
            backup_set_id="c" * 32, manifest_sha256="d" * 64,
            snapshot_at=utc_now(), published_at=utc_now(),
        )],
    )
    (root / "status/catalog.json").write_text(catalog.model_dump_json())
    return {
        "operator": str(operator),
        "credential": b64encode(credential).decode(),
        "handle": b64encode(operator.bytes).decode(),
        "key": b64encode(key.private_bytes(
            serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )).decode(),
    }

print(json.dumps(asyncio.run(seed())))
`;

const RECOVERY_RUNNER_FIXTURE = `
from tests.browser_fixtures import configure
configure()
import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models.support_registration import SupportBootstrap
from scripts.recovery_operation import claim, finish

async def run():
    action = sys.argv[1]
    operator = UUID(os.environ["SUPPORT_RECOVERY_OPERATOR_ID"])
    if action == "cleanup":
        async with AsyncSessionLocal.begin() as db:
            await db.execute(delete(SupportBootstrap).where(SupportBootstrap.first_id == operator))
        return
    wake = Path(os.environ["SUPPORT_RECOVERY_PORTAL_DIR"]) / "inbox/wake"
    selection = await claim(operator)
    if action == "canceled":
        assert selection is None and not wake.exists()
    else:
        assert selection is not None and wake.is_file()
        wake.unlink()
        command, request = selection
        assert request.operation == action.removeprefix("failed-")
        if action == "restore":
            assert request.backup_set_id == "c" * 32
            assert request.manifest_sha256 == "d" * 64
            assert request.destination_sha256 == "b" * 64
        stage = {"backup": "published", "failed-backup": "upload", "restore": "verified"}[action]
        await finish(command, stage, action == "failed-backup", request_id=str(command))
    print(action)

asyncio.run(run())
`;

test('single owner uses Company Control Centre People & Access, User 360, Settings, and Security', async ({
  page
}) => {
  const fixture = JSON.parse(
    execFileSync(
      env.BROWSER_TEST_PYTHON ?? 'python',
      [
        '-c',
        `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
from base64 import b64encode
from datetime import date
from uuid import uuid4
from cryptography.hazmat.primitives import serialization
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models.project import Project
from app.models.support_cases import SupportOperatorGrant
from app.models.support_oversight import COMPANY_CONTROL_CAPABILITIES
from app.models.support_registration import SupportBootstrap
from app.models.user import User
from app.utils.permissions import ROLE_SITE_SUPERVISOR
from app.utils.security import utc_now
from tests.test_support_identity import seed_operator

async def seed():
    operator, credential, key = await seed_operator()
    suffix = uuid4().hex[:6]
    user_id, project_id = uuid4(), uuid4()
    async with AsyncSessionLocal() as session:
        await session.execute(delete(SupportBootstrap))
        session.add(SupportBootstrap(
            id=1, first_id=operator, custody_mode="single_owner",
            approval_digest="e" * 64, started_at=utc_now(), activated_at=utc_now(),
        ))
        for cap in (*COMPANY_CONTROL_CAPABILITIES, "config.read", "simulation.start", "cases.manage"):
            session.add(SupportOperatorGrant(operator_id=operator, capability=cap))
        session.add(User(
            id=user_id,
            full_name=f"E2E Supervisor {suffix}",
            email=f"e2e.sup.{suffix}@garrisons.lk",
            employee_code=f"E2E-{suffix}",
            phone="0774445555",
            role=ROLE_SITE_SUPERVISOR,
            is_active=True,
        ))
        session.add(Project(
            id=project_id,
            code=f"E2P-{suffix}",
            name=f"E2E Tower {suffix} — Synthetic access review with a long project name",
            status="active",
            scope_of_work="E2E verification tower",
            target_end_date=date(2029, 12, 31),
        ))
        await session.commit()
    return {
        "operator": str(operator),
        "credential": b64encode(credential).decode(),
        "handle": b64encode(operator.bytes).decode(),
        "key": b64encode(key.private_bytes(
            serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )).decode(),
        "userName": f"E2E Supervisor {suffix}",
        "projectCode": f"E2P-{suffix}",
    }

print(json.dumps(asyncio.run(seed())))
`
      ],
      { cwd: backend, encoding: 'utf8' }
    )
  ) as OperatorFixture & { userName: string; projectCode: string };

  await setupOperator(page, fixture);
  await page.goto(supportOrigin);
  await page.getByLabel('Operator reference').fill(fixture.operator);
  await page.getByRole('button', { name: 'Sign in with a passkey' }).click();
  await expect(page.getByText('Technical session active')).toBeVisible();

  // The previous People & Access bookmark opens the real directory with a technical session.
  const nav = page.getByRole('navigation', { name: 'Company control centre navigation' });
  await page.goto(supportOrigin + '/people');
  await expect(nav.getByRole('button', { name: 'People & Access' })).toHaveAttribute('aria-current', 'page');
  const directory = page.getByRole('region', { name: 'People and access directory' });
  await directory.getByLabel('Search accounts').fill(fixture.userName);
  await directory.getByRole('button', { name: 'Search directory' }).click();
  await expect(directory.getByText(fixture.userName)).toBeVisible();

  let userDetailRequests = 0;
  await page.route('**/assets/SupportUserDetailPage-*.js', async (route) => {
    userDetailRequests += 1;
    if (userDetailRequests === 1) {
      await route.abort('failed');
      return;
    }
    await route.fallback();
  });
  await directory.getByRole('button', { name: 'Open User 360' }).first().click();
  const sectionError = page.getByRole('alert').filter({ hasText: 'This screen could not be loaded.' });
  await expect(sectionError).toBeVisible();
  await expect(page.getByText('Technical session active')).toBeVisible();
  await sectionError.getByRole('button', { name: 'Try again' }).click();
  const profile = page.getByRole('region', { name: 'User 360 profile' });
  await expect(profile).toBeVisible();
  expect(userDetailRequests).toBe(2);
  await expect(profile.getByText(fixture.userName)).toBeVisible();
  await expect(profile.getByText('***-5555')).toBeVisible();
  await expect(profile.getByText('0774445555')).toHaveCount(0);

  if (env.SUPPORT_CUSTODY_MODE === 'single_owner') {
    await profile.getByRole('button', { name: 'View as User', exact: true }).click();
    const previewRequest = profile.getByRole('region', { name: 'Request read-only portal preview' });
    await previewRequest.getByLabel('Investigation reason').fill('Inspect the supervisor’s available project navigation.');
    await previewRequest.getByRole('button', { name: 'Request reviewed preview' }).click();
    await expect(previewRequest.getByRole('status')).toContainText('Awaiting your passkey confirmation');
    await previewRequest.getByRole('button', { name: 'Load account action' }).click();
    await previewRequest.getByRole('button', { name: 'Execute account action with passkey' }).click();
    const banner = page.getByRole('banner', { name: 'Read-only support session' });
    await expect(banner).toContainText(fixture.userName);
    await page.getByRole('navigation', { name: 'Preview navigation' }).getByRole('button', { name: 'Projects' }).click();
    await expect(page.getByText(/No projects match the account/)).toBeVisible();
    await banner.getByRole('button', { name: 'Exit User View' }).click();
    await expect(profile.getByText(fixture.userName)).toBeVisible();
  }

  // Switch to Access tab and confirm effective access explanations
  await profile.getByRole('tab', { name: 'Access' }).click();
  await expect(profile.getByText(/Self-approval prohibited/i)).toBeVisible();
  const desktop = page.viewportSize()!;
  await page.setViewportSize({ width: 320, height: 820 });
  await profile.getByRole('searchbox', { name: 'Search projects by code or name' })
    .fill(fixture.projectCode);
  await profile.getByRole('button', { name: 'Search projects' }).click();
  await expect(
    profile.getByRole('status').filter({ hasText: '2 project options shown.' })
  ).toBeVisible();
  const projectPicker = profile.getByRole('combobox', { name: 'Select project to diagnose' });
  await expect(projectPicker.locator('option').filter({ hasText: fixture.projectCode })).toHaveCount(1);
  const right = await projectPicker.evaluate((picker) => picker.getBoundingClientRect().right);
  expect(right).toBeLessThanOrEqual(320);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.setViewportSize(desktop);
  const roleSelect = profile.getByLabel('Target business role');
  await expect(roleSelect.locator('option[value="site_supervisor"]')).toHaveCount(0);
  await roleSelect.selectOption('quantity_surveyor');
  await profile.getByRole('button', { name: 'Prepare role change' }).click();
  await expect(profile.getByRole('button', { name: 'Preview administrative change' })).toBeVisible();

  // Revoke the real directory capability in the disposable database while the
  // selected profile and its action preview are open.
  execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', [
    '-c', `
from tests.browser_fixtures import configure
configure()
import asyncio
import sys
from uuid import UUID
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant

async def revoke():
    async with AsyncSessionLocal.begin() as db:
        await db.execute(delete(SupportOperatorGrant).where(
            SupportOperatorGrant.operator_id == UUID(sys.argv[1]),
            SupportOperatorGrant.capability == "company.directory.read",
        ))

asyncio.run(revoke())
`, fixture.operator
  ], { cwd: backend });
  const deniedProfile = page.waitForResponse((response) =>
    /\/api\/v1\/support\/company\/users\/[^/]+$/.test(new URL(response.url()).pathname)
  );
  await profile.getByRole('button', { name: 'Refresh profile' }).click();
  expect((await deniedProfile).status()).toBe(403);
  await expect(profile.getByRole('alert')).toContainText('The business user profile could not be loaded.');
  await expect(profile.getByText(fixture.userName)).toHaveCount(0);
  await expect(profile.getByRole('button', { name: 'Prepare role change' })).toHaveCount(0);

  // Switch to Projects & Operations and inspect non-sensitive projects
  await nav.getByRole('button', { name: 'Projects & Operations' }).click();
  const inspector = page.getByRole('region', {
    name: 'Registered non-sensitive data inspector'
  });
  await inspector.getByLabel('Inspector search').fill(fixture.projectCode);
  await inspector.getByRole('button', { name: 'Inspect entity' }).click();
  await expect(inspector.getByText(fixture.projectCode)).toBeVisible();

  // Switch to Settings and verify locked controls & allowlisted setting editor
  await nav.getByRole('button', { name: 'Settings' }).click();
  const safeSettings = page.getByRole('region', { name: 'Allowlisted operational settings' });
  await expect(safeSettings.getByText(/LOG_PURGE_ENABLED/)).toBeVisible();

  // Switch to Owner Security and confirm loaded passkey session assurance & recovery guidance
  await nav.getByRole('button', { name: 'Owner Security' }).click();
  const sec = page.getByRole('region', { name: 'Owner security posture' });
  await expect(sec.getByText('Owner custody & recovery guardrails')).toBeVisible();
  await expect(sec.getByText('passkey', { exact: true }).first()).toBeVisible();
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('a site supervisor sends a redacted failure report and Super Admin triages it', async ({
  page, browser
}) => {
  const fixture = JSON.parse(execFileSync(
    env.BROWSER_TEST_PYTHON ?? 'python', ['-c', `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
from base64 import b64encode
from cryptography.hazmat.primitives import serialization
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant
from tests.browser_fixtures import seed_accounts
from tests.test_support_identity import seed_operator

async def seed():
    reporter, = await seed_accounts(["site_supervisor"])
    operator, credential, key = await seed_operator()
    async with AsyncSessionLocal() as session:
        session.add(SupportOperatorGrant(operator_id=operator, capability="operator.manage"))
        await session.commit()
    return {
        "reporter": reporter, "operator": str(operator),
        "credential": b64encode(credential).decode(), "handle": b64encode(operator.bytes).decode(),
        "key": b64encode(key.private_bytes(
            serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )).decode()
    }
print(json.dumps(asyncio.run(seed())))
`], { cwd: backend, encoding: 'utf8' }
  )) as OperatorFixture & { reporter: {email: string; password: string} };

  // Feed an actual authenticated validation failure to the business HTTP client.
  await page.route('**/api/v1/notifications/unread-count', async (route) => {
    const url = new URL('/api/v1/projects/not-a-uuid', route.request().url()).href;
    await route.fulfill({ response: await route.fetch({ url }) });
  }, { times: 1 });
  const failedRequest = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/notifications/unread-count') && response.status() === 422
  );
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(fixture.reporter.email);
  await page.getByLabel('Password', { exact: true }).fill(fixture.reporter.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).textContent())?.match(/\d{6}/)?.[0];
  if (!code) throw new Error('Expected disposable test OTP');
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const requestId = (await failedRequest).headers()['x-request-id'];
  expect(requestId).toBeTruthy();

  let firstSubmission: string | undefined;
  await page.route('**/api/v1/feedback', async (route) => {
    const payload = route.request().postDataJSON() as { submission_id: string; request_ids: string[] };
    expect(payload.request_ids).toContain(requestId);
    if (!firstSubmission) {
      firstSubmission = payload.submission_id;
      await route.fulfill({ status: 503, json: { detail: 'Synthetic temporary submission failure.' } });
    } else {
      expect(payload.submission_id).toBe(firstSubmission);
      await route.continue();
    }
  });

  await page.setViewportSize({ width: 390, height: 844 });
  const trigger = page.getByRole('button', { name: 'Send feedback' });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Send feedback' });
  const title = 'Project screen did not load · ' + randomUUID();
  const description = 'I expected the project to open. Link: https://example.com/?secret=fixture';
  await dialog.getByLabel('Summary').fill(title);
  await dialog.getByLabel('Details').fill(description);
  const include = dialog.getByRole('checkbox', { name: /Include recent failed request summaries/ });
  await expect(include).not.toBeChecked();
  await include.check();
  await dialog.getByRole('button', { name: 'Send report' }).click();
  await expect(dialog.getByRole('alert')).toContainText('The portal could not complete the request.');
  await expect(dialog.getByRole('alert')).not.toContainText('temporary submission failure');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(dialog.getByLabel('Details')).toHaveValue(description);
  await expect(include).toBeChecked();
  await dialog.getByRole('button', { name: 'Send report' }).click();
  await expect(dialog.getByRole('status')).toContainText('1 failed request summary attached');
  await dialog.getByRole('button', { name: 'Done' }).click();
  await expect(trigger).toBeFocused();

  const operator = await browser.newPage();
  try {
    await setupOperator(operator, fixture);
    await operator.goto(supportOrigin);
    await operator.getByLabel('Operator reference').fill(fixture.operator);
    await operator.getByRole('button', { name: 'Sign in with a passkey' }).click();
    await operator.getByRole('button', { name: 'Triage user feedback' }).click();
    const inbox = operator.getByRole('region', { name: 'Feedback inbox' });
    await inbox.getByText(title, { exact: true }).click();
    const row = inbox.locator('details').filter({ hasText: title });
    await expect(row.getByRole('region', { name: 'Attached request summaries' })).toContainText(requestId);
    await expect(row).toContainText('GET projects · HTTP 422');
    await expect(row).toContainText('[link removed]');
    await expect(row).not.toContainText('secret=fixture');
    await row.getByLabel('Report status').selectOption('investigating');
    await row.getByRole('button', { name: 'Save status' }).click();
    await expect(row).toHaveCount(0);
    await operator.reload();
    await inbox.getByLabel('Status filter').selectOption('investigating');
    await expect(row).toContainText('Investigating');
  } finally {
    await operator.close();
  }
});
