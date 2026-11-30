import { execFileSync, spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout } from 'node:timers/promises';
import { chromium } from '@playwright/test';
import { preview } from 'vite';

const [baseline, candidate] = process.argv.slice(2).map((directory) => resolve(directory));
if (
  !baseline ||
  !candidate ||
  ![baseline, candidate].every((directory) => existsSync(resolve(directory, 'index.html')))
) {
  throw new Error('Supply two local production dist directories: baseline and candidate.');
}

const backend = fileURLToPath(new URL('../../backend/', import.meta.url));
const python = resolve(backend, '.venv/bin/python');
const api = 'http://127.0.0.1:9555';
const supportHost = 'superadmin.garrisons.lk';
const support = `https://${supportHost}`;
const env = { ...process.env, SUPPORT_PORTAL_ENABLED: 'true' };
const fixtureSetup = 'from tests.browser_fixtures import configure; configure(); ';
const worker = spawn(
  python,
  [
    '-c',
    fixtureSetup +
      'import uvicorn; uvicorn.run("app.main:app", host="127.0.0.1", port=9555, access_log=False)'
  ],
  { cwd: backend, env, stdio: ['ignore', 'ignore', 'inherit'] }
);

function fixture(code) {
  return JSON.parse(
    execFileSync(python, ['-c', fixtureSetup + '\n' + code], {
      cwd: backend,
      env,
      encoding: 'utf8'
    })
  );
}

function operator() {
  return fixture(`
import asyncio, json
from base64 import b64encode
from cryptography.hazmat.primitives import serialization
from tests.test_support_identity import seed_operator
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant
async def seed():
    operator, credential, key = await seed_operator()
    async with AsyncSessionLocal() as session:
        session.add(SupportOperatorGrant(operator_id=operator, capability="company.directory.read"))
        await session.commit()
    print(json.dumps({
        "id": str(operator),
        "credential": b64encode(credential).decode(),
        "handle": b64encode(operator.bytes).decode(),
        "key": b64encode(key.private_bytes(serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8, serialization.NoEncryption())).decode()
    }))
asyncio.run(seed())
`);
}

async function capture(page) {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  const scripts = new Set();
  let bytes = 0;
  let requests = 0;
  cdp.on('Network.responseReceived', ({ requestId, type }) => {
    if (type === 'Script') scripts.add(requestId);
  });
  cdp.on('Network.loadingFinished', ({ requestId, encodedDataLength }) => {
    if (scripts.delete(requestId)) bytes += encodedDataLength;
  });
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api/')) requests += 1;
  });
  return {
    cdp,
    current: (started) => ({
      ms: Math.round(performance.now() - started),
      encodedJavaScriptBytes: bytes,
      apiRequests: requests
    })
  };
}

async function technicalSample(browser, origin) {
  const account = operator();
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    await page.route(`${support}/**`, async (route) => {
      const request = route.request();
      const { pathname, search } = new URL(request.url());
      const isApi = pathname.startsWith('/api/v1/support/');
      try {
        const response = await route.fetch({
          url: (isApi ? api : origin) + pathname + search,
          headers: { ...(await request.allHeaders()), ...(isApi ? { host: supportHost } : {}) }
        });
        await route.fulfill({ response });
      } catch {
        await route.abort().catch(() => undefined);
      }
    });
    const network = await capture(page);
    await network.cdp.send('WebAuthn.enable');
    const { authenticatorId } = await network.cdp.send('WebAuthn.addVirtualAuthenticator', {
      options: {
        protocol: 'ctap2',
        transport: 'internal',
        hasResidentKey: true,
        hasUserVerification: true,
        isUserVerified: true,
        automaticPresenceSimulation: true
      }
    });
    await network.cdp.send('WebAuthn.addCredential', {
      authenticatorId,
      credential: {
        credentialId: account.credential,
        userHandle: account.handle,
        privateKey: account.key,
        rpId: supportHost,
        isResidentCredential: true,
        signCount: 0
      }
    });
    const start = performance.now();
    await page.goto(support);
    const signIn = page.getByRole('button', { name: 'Sign in with a passkey' });
    await page.waitForFunction(() =>
      Array.from(document.querySelectorAll('button')).some(
        (button) => !button.disabled && button.textContent.trim() === 'Sign in with a passkey'
      )
    );
    const login = network.current(start);
    await page.getByLabel('Operator reference').fill(account.id);
    const signInStart = performance.now();
    await signIn.click();
    await page.getByText(/Technical session active/).waitFor();
    await page.getByRole('heading', { name: 'Operations overview', exact: true }).waitFor();
    const overview = network.current(signInStart);
    const nav = page.getByRole('navigation', { name: 'Company control centre navigation' });
    const directoryHeading = page.getByRole('heading', { name: 'People & Access Directory' });
    const openDirectory = async () => {
      const start = performance.now();
      const loaded = page.waitForResponse(
        (result) =>
          new URL(result.url()).pathname === '/api/v1/support/company/users' && result.ok()
      );
      await nav.getByRole('button', { name: 'People & Access', exact: true }).click();
      await loaded;
      await directoryHeading.waitFor();
      return network.current(start);
    };
    const directory = await openDirectory();
    await nav.getByRole('button', { name: 'Overview', exact: true }).click();
    await directoryHeading.waitFor({ state: 'hidden' });
    const directoryReturn = await openDirectory();
    return { login, overview, directory, directoryReturn };
  } finally {
    for (const page of context.pages()) await page.unrouteAll({ behavior: 'ignoreErrors' });
    await context.close();
  }
}

async function businessSample(browser, origin, account, materialNumbers) {
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    const network = await capture(page);
    const start = performance.now();
    await page.goto(`${origin}/login`);
    const email = page.getByLabel('Email', { exact: true });
    await email.waitFor();
    const login = network.current(start);
    await email.fill(account.email);
    await page.getByLabel('Password', { exact: true }).fill(account.password);
    await page.getByRole('button', { name: 'Continue' }).click();
    const code = (await page.getByText(/^Development code:/).textContent()).match(/\d{6}/)[0];
    await page.getByLabel('Verification code').fill(code);
    const signInStart = performance.now();
    await page.getByRole('button', { name: 'Verify and sign in' }).click();
    await page.getByRole('heading', { name: 'Operations overview' }).waitFor();
    const dashboard = network.current(signInStart);
    if (!materialNumbers) return { login, dashboard };

    const histories = new Set();
    page.on('response', (response) => {
      const { pathname } = new URL(response.url());
      if (response.ok() && /^\/api\/v1\/inventory\/requests\/[^/]+\/submissions$/.test(pathname)) {
        histories.add(pathname);
      }
    });
    const materialStart = performance.now();
    await page.goto(`${origin}/materials?view=requests`);
    const first = page.getByRole('article').filter({ hasText: materialNumbers[0] });
    for (const number of materialNumbers) {
      await page.getByRole('article').filter({ hasText: number }).waitFor();
    }
    await page.waitForLoadState('networkidle');
    const collapsed = { ...network.current(materialStart), historyReads: histories.size };
    await first.getByText('Submission and decision history', { exact: true }).click();
    await first.getByRole('heading', { name: 'Submission 1', exact: true }).waitFor();
    const opened = { ...network.current(materialStart), historyReads: histories.size };
    return { collapsed, opened };
  } finally {
    await context.close();
  }
}

const servers = [];
let browser;
try {
  for (let attempt = 0; attempt < 45; attempt += 1) {
    if (worker.exitCode !== null) throw new Error('The guarded fixture API exited.');
    const ready = await fetch(`${api}/health/readiness`).catch(() => undefined);
    if (ready?.ok) break;
    if (attempt === 44) throw new Error('The guarded fixture API is unavailable.');
    await setTimeout(500);
  }
  const account = fixture(`
import asyncio, json
from tests.browser_fixtures import seed_accounts
print(json.dumps(asyncio.run(seed_accounts(["managing_director"], None))[0]))
`);
  const material = fixture(`
import asyncio, json
from uuid import uuid4
from sqlalchemy import select
from tests.browser_fixtures import seed_accounts
from app.database import AsyncSessionLocal
from app.models.inventory import InventoryItem, StorageLocation
from app.models.project_member import ProjectMember
from app.models.user import User
from app.schemas.inventory import MaterialRequestSubmitRequest
from app.services.inventory_service import InventoryService
from app.utils.time import business_today
async def seed():
    users = await seed_accounts(
        ["managing_director", "mep_project_manager", "group_project_manager",
         "administrative_executive"], None, shared_project=True
    )
    project_id = users[0]["projectId"]
    numbers = []
    async with AsyncSessionLocal() as session:
        owner = await session.scalar(select(User).where(User.email == users[0]["email"]))
        processor = await session.scalar(select(User).where(User.email == users[3]["email"]))
        session.add(ProjectMember(project_id=project_id, user_id=processor.id))
        item = InventoryItem(item_code="PARITY-" + uuid4().hex[:10],
                name="Synthetic benchmark material", category="Materials",
                item_type="consumable", unit="Nos", unit_cost=1)
        location = StorageLocation(code="PARITY-" + uuid4().hex[:10],
                name="Synthetic benchmark store", location_type="project_site",
                project_id=project_id)
        session.add_all([item, location])
        await session.commit()
        payload = MaterialRequestSubmitRequest.model_validate({
            "project_id": project_id, "from_location_id": location.id,
            "requirements": {
                "required_date": business_today().isoformat(), "urgency": "routine",
                "purpose": "Synthetic workforce benchmark", "specification": "Fixture"},
            "lines": [{"item_id": item.id, "quantity": "1"}],
        })
        for _ in range(5):
            row = await InventoryService(session).create_material_request(payload, owner)
            numbers.append(row.request_number)
    print(json.dumps({"account":users[3],"numbers":numbers}))
asyncio.run(seed())
`);
  for (const [directory, port] of [
    [baseline, 9556],
    [candidate, 9557]
  ]) {
    servers.push(
      await preview({
        configFile: false,
        build: { outDir: directory },
        preview: {
          host: '127.0.0.1',
          port,
          strictPort: true,
          proxy: { '/api': api, '/health': api }
        }
      })
    );
  }
  browser = await chromium.launch({ channel: 'chrome' });
  const samples = [];
  // Trial -1 warms the infrastructure. Each sample gets a fresh Chrome context.
  for (let trial = -1; trial < 5; trial += 1) {
    for (const build of trial % 2 === 0 ? ['baseline', 'candidate'] : ['candidate', 'baseline']) {
      const origin = `http://127.0.0.1:${build === 'baseline' ? 9556 : 9557}`;
      const business = await businessSample(browser, origin, account);
      const technical = await technicalSample(browser, origin);
      const materials = await businessSample(browser, origin, material.account, material.numbers);
      if (trial >= 0) samples.push({ trial, build, business, technical, materials });
    }
  }
  console.log(JSON.stringify(samples, null, 2));
} finally {
  await browser?.close();
  await Promise.all(servers.map((server) => server.close()));
  worker.kill('SIGTERM');
}
