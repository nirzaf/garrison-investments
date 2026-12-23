import { execFileSync } from 'node:child_process';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

export const supportHost = 'superadmin.garrisons.lk';
export const supportOrigin = `https://${supportHost}`;
const backend = fileURLToPath(new URL('../../../backend/', import.meta.url));

export type OperatorFixture = { operator: string; credential: string; handle: string; key: string };

export async function setupOperator(page: Page, fixture: OperatorFixture) {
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

/** Seeds one signed-in-ready owner with exactly these capabilities, plus one business account. */
export function seedOwner(capabilities: string[]) {
  return JSON.parse(
    execFileSync(env.BROWSER_TEST_PYTHON ?? 'python', ['-c', OWNER_FIXTURE, ...capabilities], {
      cwd: backend,
      encoding: 'utf8'
    })
  ) as OperatorFixture & { userName: string };
}

const OWNER_FIXTURE = `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
import sys
from base64 import b64encode
from uuid import uuid4
from cryptography.hazmat.primitives import serialization
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant
from app.models.support_registration import SupportBootstrap
from app.models.user import User
from app.utils.permissions import ROLE_SITE_SUPERVISOR
from app.utils.security import utc_now
from tests.test_support_identity import seed_operator

async def seed():
    operator, credential, key = await seed_operator()
    suffix = uuid4().hex[:6]
    async with AsyncSessionLocal.begin() as session:
        await session.execute(delete(SupportBootstrap))
        session.add(SupportBootstrap(
            id=1, first_id=operator, custody_mode="single_owner",
            approval_digest="e" * 64, started_at=utc_now(), activated_at=utc_now(),
        ))
        for cap in sys.argv[1:]:
            session.add(SupportOperatorGrant(operator_id=operator, capability=cap))
        session.add(User(
            id=uuid4(), full_name=f"Guidance Person {suffix}",
            email=f"guidance.{suffix}@example.test", employee_code=f"GDE-{suffix}",
            phone="0770000000", role=ROLE_SITE_SUPERVISOR, is_active=True,
        ))
    return {
        "operator": str(operator),
        "credential": b64encode(credential).decode(),
        "handle": b64encode(operator.bytes).decode(),
        "key": b64encode(key.private_bytes(
            serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )).decode(),
        "userName": f"Guidance Person {suffix}",
    }

print(json.dumps(asyncio.run(seed())))
`;
