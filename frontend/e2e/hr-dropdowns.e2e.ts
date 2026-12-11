import { execFileSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

import type { components } from '../src/api/schema';

type AnniversaryPage = components['schemas']['AnniversaryPageResponse'];
type BirthdayPage = components['schemas']['BirthdayPageResponse'];
type DashboardSummary = components['schemas']['DashboardSummaryResponse'];

const BACKEND_DIR = fileURLToPath(new URL('../../backend/', import.meta.url));
const PYTHON_BIN = env.BROWSER_TEST_PYTHON ?? 'python';

interface SeededAccount {
  email: string;
  password: string;
  projectId: string;
  projectCode: string;
}

interface LoginResult {
  accessToken: string;
  userId: string;
}

function uniqueSuffix(): string {
  return randomBytes(4).toString('hex').toUpperCase();
}

function seedAccount(role: string): SeededAccount {
  return JSON.parse(
    execFileSync(PYTHON_BIN, ['-m', 'tests.browser_fixtures', 'seed', '--role', role], {
      cwd: BACKEND_DIR,
      encoding: 'utf8'
    })
  ) as SeededAccount;
}

async function signIn(page: Page, account: Pick<SeededAccount, 'email' | 'password'>, navigate = true): Promise<LoginResult> {
  if (navigate) await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Continue' }).click();
  const code = (await page.getByText(/^Development code:/).innerText()).match(/\d{6}/)?.[0];
  if (!code) throw new Error('The isolated test API did not expose its verification code.');

  const verified = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === '/api/v1/auth/verify-otp' &&
      response.request().method() === 'POST'
  );
  await page.getByLabel('Verification code').fill(code);
  await page.getByRole('button', { name: 'Verify and sign in' }).click();
  const response = await verified;
  expect(response.status()).toBe(200);
  const body = (await response.json()) as { access_token: string; user: { id: string } };
  await expect(page).not.toHaveURL(/\/login$/);
  return { accessToken: body.access_token, userId: body.user.id };
}

async function createEmployee(
  request: APIRequestContext,
  accessToken: string,
  values: {
    code: string;
    email?: string;
    departmentId?: string;
    positionId?: string;
    employmentStatus?: 'draft' | 'active';
  }
): Promise<{ id: string }> {
  const response = await request.post('/api/v1/hr/employees', {
    headers: { Authorization: `Bearer ${accessToken}` },
    data: {
      employee_code: values.code,
      first_name: 'Synthetic',
      last_name: 'Dropdown',
      work_email: values.email,
      employment_status: values.employmentStatus ?? 'draft',
      department_id: values.departmentId,
      position_id: values.positionId
    }
  });
  expect(response.status()).toBe(201);
  return (await response.json()) as { id: string };
}

function seedLegacyLeaveType(name: string): { id: string; code: string } {
  const seeded = execFileSync(
    PYTHON_BIN,
    [
      '-c',
      `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
from uuid import uuid4
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrLeaveType

async def seed():
    row = HrLeaveType(
        code=f"LEGACY-{uuid4().hex[:12]}",
        name=${JSON.stringify(name)},
        is_paid=True,
        is_active=True,
        policy_required=False,
    )
    async with AsyncSessionLocal() as session:
        session.add(row)
        await session.flush()
        result = {"id": str(row.id), "code": row.code}
        await session.commit()
    await engine.dispose()
    print(json.dumps(result))

asyncio.run(seed())
`
    ],
    { cwd: BACKEND_DIR, encoding: 'utf8' }
  );
  return JSON.parse(seeded) as { id: string; code: string };
}

function seedDirectReportLeave(
  supervisorEmail: string,
  workerEmail: string
): { id: string; employeeName: string; leaveDate: string; supervisorUserId: string } {
  const seeded = execFileSync(
    PYTHON_BIN,
    [
      '-c',
      `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
from datetime import timedelta
from decimal import Decimal
from sqlalchemy import select
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrEmployee, HrEmployeePrivate, HrLeaveRequest, HrLeaveType
from app.models.user import User
from app.utils.time import business_today
from uuid import uuid4

async def seed():
    async with AsyncSessionLocal() as session:
        supervisor = await session.scalar(select(User).where(User.email == ${JSON.stringify(supervisorEmail)}))
        worker = await session.scalar(select(User).where(User.email == ${JSON.stringify(workerEmail)}))
        if supervisor is None or worker is None:
            raise RuntimeError("Browser leave accounts were not seeded.")
        supervisor_employee = HrEmployee(
            user_id=supervisor.id,
            employee_code=f"LEAVE-MGR-{uuid4().hex[:10]}",
            first_name="Synthetic",
            last_name="Supervisor",
            full_name="Synthetic Leave Supervisor",
            work_email=supervisor.email,
            employment_status="active",
            join_date=business_today() - timedelta(days=400),
        )
        session.add(supervisor_employee)
        await session.flush()
        today = business_today()
        birthday = today + timedelta(days=3)
        anniversary = today + timedelta(days=6)
        try:
            date_of_birth = birthday.replace(year=1988)
        except ValueError:
            date_of_birth = birthday.replace(year=1988, day=28)
        worker_employee = HrEmployee(
            user_id=worker.id,
            employee_code=f"LEAVE-WRK-{uuid4().hex[:10]}",
            first_name="Browser",
            last_name=f"Leave Worker {uuid4().hex[:6]}",
            full_name=f"Browser Leave Worker {uuid4().hex[:6]}",
            work_email=worker.email,
            employment_status="active",
            join_date=anniversary.replace(year=anniversary.year - 3),
            manager_employee_id=supervisor_employee.id,
        )
        session.add(worker_employee)
        await session.flush()
        session.add(
            HrEmployeePrivate(employee_id=worker_employee.id, date_of_birth=date_of_birth)
        )
        leave_type = HrLeaveType(
            code=f"LEGACY-{uuid4().hex[:12]}",
            name="Synthetic configured leave",
            is_paid=True,
            is_active=True,
            policy_required=False,
        )
        session.add(leave_type)
        await session.flush()
        leave_date = business_today() + timedelta(days=3)
        request = HrLeaveRequest(
            employee_id=worker_employee.id,
            leave_type_id=leave_type.id,
            start_date=leave_date,
            end_date=leave_date,
            days_requested=Decimal("1.00"),
            scheduled_work_dates=[leave_date],
            reason="Synthetic browser routing fixture",
            status="submitted",
            requested_by_id=worker.id,
            approval_route="supervisor",
            assigned_supervisor_user_id=supervisor.id,
        )
        session.add(request)
        await session.flush()
        result = {
            "id": str(request.id),
            "employeeName": worker_employee.full_name,
            "leaveDate": leave_date.isoformat(),
            "supervisorUserId": str(supervisor.id),
        }
        await session.commit()
    await engine.dispose()
    print(json.dumps(result))

asyncio.run(seed())
`
    ],
    { cwd: BACKEND_DIR, encoding: 'utf8' }
  );
  return JSON.parse(seeded) as {
    id: string;
    employeeName: string;
    leaveDate: string;
    supervisorUserId: string;
  };
}

async function linkEmployee(
  browser: import('@playwright/test').Browser,
  request: APIRequestContext,
  employeeId: string,
  userId: string
): Promise<void> {
  const director = seedAccount('managing_director');
  const directorPage = await browser.newPage();
  try {
    const login = await signIn(directorPage, director);
    const response = await request.post(`/api/v1/hr/employees/${employeeId}/link-account`, {
      headers: { Authorization: `Bearer ${login.accessToken}` },
      data: { user_id: userId }
    });
    expect(response.status()).toBe(200);
  } finally {
    await directorPage.close();
  }
}

test('HR roster options load before search and keep selections usable on mobile', async ({ page, request }) => {
  const account = seedAccount('hr_manager');
  const login = await signIn(page, account);
  const suffix = uniqueSuffix();
  const code = `DROPDOWN-${suffix}`;
  const employee = await createEmployee(request, login.accessToken, { code });

  await page.getByRole('link', { name: 'HR & Workforce', exact: true }).click();
  await page.getByRole('button', { name: 'Attendance', exact: true }).click();

  const employeeSelect = page.getByLabel('Roster employee', { exact: true });
  const projectSelect = page.getByLabel('Roster project', { exact: true });
  await expect(employeeSelect.locator('option', { hasText: code })).toHaveCount(1);
  await expect.poll(() => projectSelect.locator('option').count()).toBeGreaterThan(1);

  await page.getByRole('searchbox', { name: 'Find roster employee' }).fill(code);
  await expect(employeeSelect.locator('option', { hasText: code })).toHaveCount(1);
  await employeeSelect.selectOption(employee.id);
  const projectSearch = page.getByLabel('Find roster project');
  await projectSearch.fill(account.projectCode);
  await expect(projectSelect.locator('option', { hasText: account.projectCode })).toHaveCount(1);
  await expect(projectSelect).toBeEnabled();
  await projectSelect.click();
  await projectSelect.press('b');
  await projectSelect.press('Enter');
  await expect(projectSelect).toHaveValue(account.projectId);

  await page.getByRole('searchbox', { name: 'Find roster employee' }).fill(`missing-${suffix}`);
  await expect(page.getByText('No matching employees.')).toBeVisible();
  await expect(employeeSelect).toHaveValue(employee.id);
  await expect(employeeSelect.locator('option', { hasText: code })).toHaveCount(1);

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(employeeSelect).toBeVisible();
  await expect(projectSelect).toBeVisible();
  const bounds = await projectSelect.boundingBox();
  expect(bounds).not.toBeNull();
  expect(bounds!.x).toBeGreaterThanOrEqual(0);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(391);
});

test('one workspace option failure does not block other options and retry restores selection', async ({
  page,
  request
}) => {
  const account = seedAccount('hr_manager');
  const login = await signIn(page, account);
  const suffix = uniqueSuffix();
  const firstDepartment = await request.post('/api/v1/hr/departments', {
    headers: { Authorization: `Bearer ${login.accessToken}` },
    data: { code: `D-${suffix}-1`, name: `Dropdown Department ${suffix}` }
  });
  expect(firstDepartment.status()).toBe(201);
  const departmentOne = (await firstDepartment.json()) as { id: string };
  const secondDepartment = await request.post('/api/v1/hr/departments', {
    headers: { Authorization: `Bearer ${login.accessToken}` },
    data: { code: `D-${suffix}-2`, name: `Dropdown Other ${suffix}` }
  });
  expect(secondDepartment.status()).toBe(201);
  const departmentTwo = (await secondDepartment.json()) as { id: string };
  const positionResponse = await request.post('/api/v1/hr/positions', {
    headers: { Authorization: `Bearer ${login.accessToken}` },
    data: {
      code: `P-${suffix}`,
      title: `Z${suffix} Dropdown Position`,
      department_id: departmentOne.id,
      employment_category: 'permanent',
      headcount_limit: 10,
      approved_count: 10
    }
  });
  expect(positionResponse.status()).toBe(201);
  const position = (await positionResponse.json()) as { id: string };
  const employee = await createEmployee(request, login.accessToken, { code: `EMP-${suffix}` });

  const initialPositions = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname.endsWith('/api/v1/hr/positions') &&
      response.request().method() === 'GET' &&
      response.status() === 200
  );
  await page.getByRole('link', { name: 'HR & Workforce', exact: true }).click();
  await page.getByRole('button', { name: 'Directory & Org' }).click();
  await initialPositions;
  await expect(page.getByText(/Employee Directory/)).toBeVisible();
  await page.getByLabel('Search employees').fill(`EMP-${suffix}`);
  const employeeRow = page.getByRole('row').filter({ hasText: `EMP-${suffix}` });
  await expect(employeeRow).toBeVisible();
  await employeeRow.getByRole('button', { name: 'Inspect' }).click();

  const employeeEditor = page.locator('form').filter({
    has: page.getByRole('button', { name: 'Save employee' })
  });
  const departmentSelect = employeeEditor.locator('select[name="department"]');
  const positionSelect = employeeEditor.locator('select[name="position"]');

  let failedOnce = false;
  await page.route('**/api/v1/hr/positions**', async (route) => {
    if (!failedOnce && route.request().method() === 'GET') {
      failedOnce = true;
      await route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Synthetic position lookup failure' })
      });
      return;
    }
    await route.continue();
  });
  await page.getByRole('button', { name: 'Refresh', exact: true }).click();
  await expect.poll(() => failedOnce).toBe(true);
  await expect(departmentSelect.locator('option', { hasText: `Dropdown Department ${suffix}` })).toHaveCount(1);
  await expect(page.getByText('Position options failed to load.')).toBeVisible();
  await departmentSelect.selectOption(departmentTwo.id);

  const positionError = page.locator('[role="alert"]').filter({ hasText: 'Position options failed to load.' });
  await positionError.getByRole('button', { name: 'Retry', exact: true }).click();
  await expect(positionSelect.locator(`option[value="${position.id}"]`)).toHaveCount(1);
  await expect(positionSelect).toBeEnabled();
  await positionSelect.focus();
  await positionSelect.pressSequentially(`Z${suffix}`);
  await positionSelect.press('Enter');
  await expect(positionSelect).toHaveValue(position.id);

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(departmentSelect).toBeVisible();
  await expect(positionSelect).toBeVisible();
  const saveResponse = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.pathname === `/api/v1/hr/employees/${employee.id}` &&
      response.request().method() === 'PATCH'
    );
  });
  await page.getByRole('button', { name: 'Save employee' }).click();
  expect((await saveResponse).status()).toBe(200);
  await expect(departmentSelect).toHaveValue(departmentTwo.id);
  await expect(positionSelect).toHaveValue(position.id);

  const detail = await request.get(`/api/v1/hr/employees/${employee.id}`, {
    headers: { Authorization: `Bearer ${login.accessToken}` }
  });
  expect(detail.status()).toBe(200);
  await expect(detail.json()).resolves.toMatchObject({
    department_id: departmentTwo.id,
    position_id: position.id
  });
});

test('project assignment picker loads its first page for an authorized linked employee', async ({
  page,
  browser,
  request
}) => {
  const hrAccount = seedAccount('hr_manager');
  const hrLogin = await signIn(page, hrAccount);
  const supervisorAccount = seedAccount('site_supervisor');
  const supervisorPage = await browser.newPage();
  let supervisorLogin: LoginResult;
  try {
    supervisorLogin = await signIn(supervisorPage, supervisorAccount);
  } finally {
    await supervisorPage.close();
  }

  const suffix = uniqueSuffix();
  const employee = await createEmployee(request, hrLogin.accessToken, {
    code: `LINK-${suffix}`,
    email: supervisorAccount.email
  });
  await linkEmployee(browser, request, employee.id, supervisorLogin.userId);

  await page.getByRole('link', { name: 'HR & Workforce', exact: true }).click();
  await page.getByRole('button', { name: 'Directory & Org' }).click();
  await page.getByLabel('Search employees').fill(`LINK-${suffix}`);
  const employeeRow = page.getByRole('row').filter({ hasText: `LINK-${suffix}` });
  await expect(employeeRow).toBeVisible();
  await employeeRow.getByRole('button', { name: 'Inspect' }).click();

  const projectSelect = page.getByLabel('Assignment project');
  await expect.poll(() => projectSelect.locator('option').count()).toBeGreaterThan(1);
  await page.getByLabel('Find project by name or code').fill(supervisorAccount.projectCode);
  await page.getByRole('button', { name: 'Find project', exact: true }).click();
  const targetOption = projectSelect.locator('option', { hasText: supervisorAccount.projectCode });
  await expect(targetOption).toHaveCount(1);
  const targetProjectId = await targetOption.getAttribute('value');
  expect(targetProjectId).not.toBeNull();
  await projectSelect.selectOption(targetProjectId!);
  const selected = await projectSelect.inputValue();
  expect(selected).not.toBe('');

  await page.getByLabel('Find project by name or code').fill(`missing-${suffix}`);
  await page.getByRole('button', { name: 'Find project', exact: true }).click();
  await expect(page.getByText('No editable projects are available for this search.')).toBeVisible();
  await expect(projectSelect).toHaveValue(selected);

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(projectSelect).toBeVisible();
});

test('My HR leave options load when the separate attendance request fails', async ({
  page,
  browser,
  request
}) => {
  const hrAccount = seedAccount('hr_manager');
  const hrLogin = await signIn(page, hrAccount);
  const supervisorAccount = seedAccount('site_supervisor');
  const supervisorPage = await browser.newPage();
  let supervisorLogin: LoginResult;
  try {
    supervisorLogin = await signIn(supervisorPage, supervisorAccount);
  } finally {
    await supervisorPage.close();
  }

  const suffix = uniqueSuffix();
  const employee = await createEmployee(request, hrLogin.accessToken, {
    code: `SELF-${suffix}`,
    email: supervisorAccount.email,
    employmentStatus: 'active'
  });
  await linkEmployee(browser, request, employee.id, supervisorLogin.userId);

  const leaveTypeResponse = await request.post('/api/v1/hr/leave/types', {
    headers: { Authorization: `Bearer ${hrLogin.accessToken}` },
    data: {
      code: `LT-${suffix}`,
      name: `Unconfigured Leave ${suffix}`,
      is_paid: true,
      requires_attachment: false,
      allow_half_day: true
    }
  });
  expect(leaveTypeResponse.status()).toBe(201);
  const inactiveLeaveType = (await leaveTypeResponse.json()) as { id: string; is_active: boolean };
  expect(inactiveLeaveType.is_active).toBe(false);
  const leaveType = seedLegacyLeaveType(`Dropdown Leave ${suffix}`);

  const employeePage = await browser.newPage();
  try {
    const employeeLogin = await signIn(employeePage, supervisorAccount);
    const staffHeaders = { Authorization: `Bearer ${employeeLogin.accessToken}` };
    const adminTypes = await request.get('/api/v1/hr/leave/types', {
      headers: { Authorization: `Bearer ${hrLogin.accessToken}` }
    });
    expect(adminTypes.status()).toBe(200);
    expect((await adminTypes.json()).items).toContainEqual(
      expect.objectContaining({ id: inactiveLeaveType.id, is_active: false })
    );
    const selfTypes = await request.get('/api/v1/hr/me/leave-types', { headers: staffHeaders });
    expect(selfTypes.status()).toBe(200);
    const selfTypeItems = (await selfTypes.json()).items;
    expect(selfTypeItems).not.toContainEqual(
      expect.objectContaining({ id: inactiveLeaveType.id })
    );
    expect(selfTypeItems).toContainEqual(
      expect.objectContaining({
        id: leaveType.id,
        availability_state: 'requestable_for_current_business_date'
      })
    );
    const selectedDateTypes = await request.get('/api/v1/hr/me/leave-types', {
      headers: staffHeaders,
      params: { start_date: '2027-01-05', end_date: '2027-01-06' }
    });
    expect(selectedDateTypes.status()).toBe(200);
    expect((await selectedDateTypes.json()).items).toContainEqual(
      expect.objectContaining({
        id: leaveType.id,
        availability_state: 'requestable_for_selected_dates'
      })
    );
    const inactiveQuote = await request.get('/api/v1/hr/me/leave-units', {
      headers: staffHeaders,
      params: {
        leave_type_id: inactiveLeaveType.id,
        start_date: '2027-01-05',
        end_date: '2027-01-05'
      }
    });
    expect(inactiveQuote.status()).toBe(404);
    const inactiveSubmission = await request.post('/api/v1/hr/me/leave-requests', {
      headers: staffHeaders,
      data: {
        leave_type_id: inactiveLeaveType.id,
        start_date: '2027-01-05',
        end_date: '2027-01-05',
        submit_immediately: true
      }
    });
    expect(inactiveSubmission.status()).toBe(404);

    const historicalLeaveRequest = {
      id: `00000000-0000-4000-8000-${suffix.padStart(12, '0')}`,
      employee_id: employee.id,
      leave_type_id: inactiveLeaveType.id,
      leave_type_name: `Unconfigured Leave ${suffix}`,
      start_date: '2027-01-04',
      end_date: '2027-01-04',
      days_requested: '1.00',
      is_half_day: false,
      half_day_period: null,
      reason: 'Synthetic historical correction reason',
      attachment_document_id: null,
      status: 'rejected',
      requested_by_id: employeeLogin.userId,
      decided_by_id: null,
      decided_at: null,
      decision_notes: 'Please correct this request.',
      created_at: '2026-11-27T00:00:00Z',
      updated_at: '2026-11-27T00:00:00Z',
      record_revision: 1,
      requires_manager_recommendation: false,
      manager_recommendation: null,
      manager_recommended_at: null,
      approval_route: null,
      assigned_supervisor_user_id: null,
      fallback_reason_code: null,
      fallback_until: null,
      setup_error_code: null,
      allowed_actions: [],
      route_status: 'final'
    };
    const dateScopedLeaveType = {
      id: `11111111-1111-4111-8111-${suffix.padStart(12, '0')}`,
      code: `WINDOW-${suffix}`,
      name: `Date-window leave ${suffix}`,
      is_paid: true,
      requires_attachment: false,
      allow_half_day: true,
      availability_state: 'requestable_for_selected_dates'
    };
    const dateScopedLeaveRequest = {
      ...historicalLeaveRequest,
      id: `33333333-3333-4333-8333-${suffix.padStart(12, '0')}`,
      leave_type_id: dateScopedLeaveType.id,
      leave_type_name: dateScopedLeaveType.name,
      start_date: '2027-01-05',
      end_date: '2027-01-05',
      status: 'rejected',
      reason: 'Synthetic date-scoped leave correction'
    };
    let attendanceFailed = true;
    let noTypesForSelectedDates = false;
    let resubmitAttempts = 0;
    let createAttempts = 0;
    await employeePage.route('**/api/v1/hr/me/attendance', async (route) => {
      if (attendanceFailed) {
        await route.fulfill({
          status: 422,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Synthetic attendance service failure' })
        });
      } else {
        await route.continue();
      }
    });
    await employeePage.route('**/api/v1/hr/me/leave-requests', async (route) => {
      if (route.request().method() === 'GET') {
        await route.fulfill({
          contentType: 'application/json',
          json: { items: [dateScopedLeaveRequest, historicalLeaveRequest], total: 2 }
        });
      } else if (route.request().method() === 'POST') {
        createAttempts += 1;
        await route.fulfill({ status: 500, body: 'Unexpected new leave request' });
      } else {
        await route.continue();
      }
    });
    await employeePage.route('**/api/v1/hr/me/leave-units**', async (route) => {
      await route.fulfill({
        contentType: 'application/json',
        json: { days_requested: '1.00' }
      });
    });
    await employeePage.route('**/api/v1/hr/me/leave-requests/*/submission', async (route) => {
      resubmitAttempts += 1;
      if (resubmitAttempts === 1) {
        await route.fulfill({
          status: 409,
          contentType: 'application/json',
          json: { error_code: 'LEAVE_OVERLAP', detail: 'Synthetic overlap conflict' }
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        json: { ...dateScopedLeaveRequest, status: 'submitted', record_revision: 2 }
      });
    });
    await employeePage.route('**/api/v1/hr/me/leave-types**', async (route) => {
      const params = new URL(route.request().url()).searchParams;
      if (noTypesForSelectedDates && (params.has('start_date') || params.has('end_date'))) {
        await route.fulfill({
          contentType: 'application/json',
          json: { items: [], total: 0 }
        });
        return;
      }
      if (params.get('start_date') === dateScopedLeaveRequest.start_date) {
        await new Promise((resolve) => setTimeout(resolve, 700));
        await route.fulfill({ contentType: 'application/json', json: { items: [dateScopedLeaveType], total: 1 } });
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 700));
      await route.continue();
    });

    await employeePage.getByRole('link', { name: 'My HR', exact: true }).click();
    await employeePage.getByRole('navigation', { name: 'HR self-service sections' })
      .getByRole('button', { name: 'Leave', exact: true }).click();
    const leaveSelect = employeePage.getByLabel('Leave type');
    await expect(leaveSelect.locator('option').first()).toHaveText('Loading leave types…');
    await expect(leaveSelect.locator('option', { hasText: `Dropdown Leave ${suffix}` })).toHaveCount(1);
    await leaveSelect.selectOption(leaveType.id);
    await expect(leaveSelect).toHaveValue(leaveType.id);
    await employeePage.getByRole('navigation', { name: 'HR self-service sections' })
      .getByRole('button', { name: 'Attendance', exact: true }).click();
    await expect(
      employeePage.locator('[role="alert"]').filter({ hasText: 'Attendance' })
    ).toBeVisible();

    attendanceFailed = false;
    await employeePage.getByRole('button', { name: 'Retry Attendance', exact: true }).click();
    await expect(
      employeePage.locator('[role="alert"]').filter({ hasText: 'Attendance' })
    ).toHaveCount(0);
    await expect(employeePage.getByRole('heading', { name: 'My HR Profile' })).toBeVisible();
    await employeePage.getByRole('navigation', { name: 'HR self-service sections' })
      .getByRole('button', { name: 'Leave', exact: true }).click();
    await expect(leaveSelect).toHaveValue(leaveType.id);

    await employeePage.setViewportSize({ width: 390, height: 844 });
    await expect(leaveSelect).toBeVisible();
    const bounds = await leaveSelect.boundingBox();
    expect(bounds).not.toBeNull();
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(391);

    await expect(
      employeePage.getByText(new RegExp(`Unconfigured Leave ${suffix}: 2027-01-04`))
    ).toBeVisible();
    await employeePage.getByRole('button', { name: 'Edit leave request' }).nth(0).click();
    await expect(leaveSelect).toHaveValue(dateScopedLeaveType.id);
    await expect(leaveSelect).toBeEnabled();
    await expect(
      employeePage.getByText(/This leave type is unavailable for the selected dates/)
    ).toHaveCount(0);
    await expect(employeePage.getByLabel('Leave starts')).toHaveValue('2027-01-05');
    await expect(employeePage.getByRole('button', { name: 'Resubmit leave request' })).toBeEnabled();
    await employeePage.getByRole('button', { name: 'Resubmit leave request' }).click();
    await expect(employeePage.getByRole('button', { name: 'Resubmit leave request' })).toBeVisible();
    await expect.poll(() => resubmitAttempts).toBe(1);
    expect(createAttempts).toBe(0);
    await employeePage.getByRole('button', { name: 'Resubmit leave request' }).click();
    await expect(employeePage.getByText('Leave request resubmitted.')).toBeVisible();
    expect(resubmitAttempts).toBe(2);
    expect(createAttempts).toBe(0);

    await expect(leaveSelect.locator('option', { hasText: `Dropdown Leave ${suffix}` })).toHaveCount(1);
    await employeePage.getByRole('button', { name: 'Edit leave request' }).click();
    await expect(leaveSelect).toHaveValue('');
    await expect(
      leaveSelect.getByRole('option', {
        name: new RegExp(`Unconfigured Leave ${suffix}.*unavailable for`)
      })
    ).toBeDisabled();
    await expect(employeePage.getByLabel('Leave starts')).toHaveValue('2027-01-04');
    await expect(employeePage.getByPlaceholder('Reason (optional)')).toHaveValue(
      'Synthetic historical correction reason'
    );
    await expect(employeePage.getByRole('button', { name: 'Resubmit leave request' })).toBeDisabled();
    await employeePage.getByRole('button', { name: 'Cancel editing' }).click();
    await expect(leaveSelect).toBeEnabled();
    await leaveSelect.selectOption(leaveType.id);
    await employeePage.getByLabel('Leave ends').fill('2027-01-06');
    await employeePage.getByLabel('Leave starts').fill('2027-01-05');
    await expect(employeePage.getByText('Scheduled leave days: 1.00')).toBeVisible();

    noTypesForSelectedDates = true;
    await employeePage.getByLabel('Leave ends').fill('2027-01-07');
    await employeePage.getByLabel('Leave starts').fill('2027-01-07');
    await expect(leaveSelect).toHaveValue('');
    await expect(
      employeePage.getByText(
        'No leave types are available for these dates. Check HR setup or select another period.'
      )
    ).toBeVisible();
    await expect(employeePage.getByText('Scheduled leave days: 1.00')).toHaveCount(0);
    await expect(employeePage.getByRole('button', { name: 'Submit leave request' })).toBeDisabled();
  } finally {
    await employeePage.close();
  }
});

test('a direct supervisor makes the final leave decision in My HR while HR retains visibility', async ({
  page,
  browser,
  request
}) => {
  const hrAccount = seedAccount('hr_manager');
  const supervisorAccount = seedAccount('group_project_manager');
  const workerAccount = seedAccount('quantity_surveyor');
  const seeded = seedDirectReportLeave(supervisorAccount.email, workerAccount.email);
  const hrLogin = await signIn(page, hrAccount);
  const supervisorPage = await browser.newPage();
  try {
    await signIn(supervisorPage, supervisorAccount);
    await supervisorPage.goto('/dashboard');
    const birthdays = supervisorPage.getByRole('region', { name: 'Upcoming birthdays — 7 days' });
    const anniversaries = supervisorPage.getByRole('region', {
      name: 'Work anniversaries — 30 days'
    });
    await expect(birthdays.getByText(seeded.employeeName, { exact: true })).toBeVisible();
    expect(await birthdays.innerText()).not.toContain('1988');
    await expect(anniversaries.getByText(seeded.employeeName, { exact: true })).toBeVisible();
    await expect(anniversaries).toContainText('3 years');

    const hrHeaders = { Authorization: `Bearer ${hrLogin.accessToken}` };
    const visibleToHr = await request.get('/api/v1/hr/leave/requests', {
      headers: hrHeaders,
      params: { req_status: 'submitted' }
    });
    expect(visibleToHr.status()).toBe(200);
    const visibleItems = (await visibleToHr.json()).items as Array<{
      id: string;
      approval_route: string | null;
      assigned_supervisor_user_id: string | null;
    }>;
    expect(visibleItems).toContainEqual(expect.objectContaining({
      id: seeded.id,
      approval_route: 'supervisor',
      assigned_supervisor_user_id: seeded.supervisorUserId
    }));

    await supervisorPage.goto('/me/hr');
    await expect(
      supervisorPage.getByRole('heading', { name: 'Direct-report leave approvals', exact: true })
    ).toBeVisible();
    const review = supervisorPage.getByRole('listitem').filter({ hasText: seeded.employeeName });
    await expect(review).toContainText(seeded.leaveDate);
    await review
      .getByRole('textbox', { name: 'Decision note (required for rejection)' })
      .fill('Synthetic browser rejection reason');
    await review.getByRole('button', { name: 'Reject', exact: true }).click();
    await expect(
      supervisorPage.getByText('Leave request rejected.', { exact: true })
    ).toBeVisible();
    await expect(review).toHaveCount(0);

    const rejectedForHr = await request.get('/api/v1/hr/leave/requests', {
      headers: hrHeaders,
      params: { req_status: 'rejected' }
    });
    expect(rejectedForHr.status()).toBe(200);
    const rejectedItems = (await rejectedForHr.json()).items as Array<{
      id: string;
      status: string;
      decided_by_id: string | null;
      decided_by_name: string | null;
      decided_at: string | null;
    }>;
    const rejectedForDisplay = rejectedItems.find((item) => item.id === seeded.id);
    expect(rejectedForDisplay).toMatchObject({
      status: 'rejected',
      decided_by_id: seeded.supervisorUserId
    });
    expect(rejectedForDisplay?.decided_by_name).toBeTruthy();
    expect(rejectedForDisplay?.decided_at).toBeTruthy();

    await page.goto('/hr');
    await page.getByRole('button', { name: 'Leave', exact: true }).click();
    await page.getByRole('combobox', { name: 'Request status', exact: true }).selectOption('rejected');
    const requestRow = page.getByTestId(`leave-request-${seeded.id}`);
    await expect(requestRow).toContainText(`Final decision by ${rejectedForDisplay?.decided_by_name}`);
    await page.getByRole('button', { name: 'Guide: Leave requests', exact: true }).click();
    const guide = page.getByRole('region', { name: 'What to do next' });
    await expect(guide).toContainText('Filter the leave queue by status');
    await expect(guide).not.toContainText(/deciding an assigned request|current route before changing/);
  } finally {
    await supervisorPage.close();
  }
});

test('HR restores a temporary leave fallback through the advertised reasoned action', async ({
  page,
  request
}) => {
  const hrAccount = seedAccount('hr_manager');
  const supervisorAccount = seedAccount('group_project_manager');
  const workerAccount = seedAccount('quantity_surveyor');
  const seeded = seedDirectReportLeave(supervisorAccount.email, workerAccount.email);
  const hrLogin = await signIn(page, hrAccount);
  const headers = { Authorization: `Bearer ${hrLogin.accessToken}` };
  const leaveRequestPath = `/api/v1/hr/leave/requests/${seeded.id}`;
  const restorePath = `${leaveRequestPath}/route-refresh`;
  const fallbackDetails = {
    reason_code: 'manager_temporarily_unavailable',
    reason: 'Synthetic browser fixture temporary absence',
    until: seeded.leaveDate
  };

  const pending = await request.get('/api/v1/hr/leave/requests', {
    headers,
    params: { req_status: 'submitted' }
  });
  expect(pending.status()).toBe(200);
  const pendingItems = (await pending.json()).items as Array<{
    id: string;
    record_revision: number;
  }>;
  const current = pendingItems.find((item) => item.id === seeded.id);
  expect(current).toBeDefined();

  const fallback = await request.post(`${leaveRequestPath}/fallback`, {
    headers,
    data: {
      ...fallbackDetails,
      expected_revision: current!.record_revision
    }
  });
  expect(fallback.status()).toBe(200);
  const fallbackBody = (await fallback.json()) as {
    allowed_actions: string[];
    record_revision: number;
  };
  expect(fallbackBody.allowed_actions).toContain('restore_supervisor');

  await page.goto('/hr');
  await page.getByRole('button', { name: 'Leave', exact: true }).click();
  const requestRow = page.getByTestId(`leave-request-${seeded.id}`);
  await expect(requestRow).toContainText('Pending decision: HR fallback');
  const guide = page.getByRole('button', { name: 'Guide: Leave requests', exact: true });
  await guide.click();
  await expect(page.getByRole('region', { name: 'What to do next' }))
    .toContainText('Check the current route before changing it.');
  await guide.click();
  await requestRow.getByRole('button', { name: 'Restore current supervisor' }).click();

  const dialog = page.getByRole('dialog', { name: 'Restore the current supervisor' });
  const reason = dialog.getByRole('textbox', { name: 'Restoration reason' });
  const restoreButton = dialog.getByRole('button', { name: 'Restore supervisor', exact: true });
  let browserRestorations = 0;
  page.on('request', (event) => {
    if (new URL(event.url()).pathname === restorePath && event.method() === 'POST') {
      browserRestorations++;
    }
  });
  await expect(restoreButton).toBeDisabled();
  await reason.fill('Synthetic reviewed restoration reason');

  await page.context().setOffline(true);
  await expect.poll(() => page.evaluate(() => navigator.onLine)).toBe(false);
  let markRefreshing!: () => void;
  const refreshing = new Promise<void>((resolve) => { markRefreshing = resolve; });
  let releaseRefresh!: () => void;
  const heldRefresh = new Promise<void>((resolve) => { releaseRefresh = resolve; });
  await page.route(/\/api\/v1\/hr\/leave\/requests\?/, async (route) => {
    markRefreshing();
    await heldRefresh;
    await route.continue();
  }, { times: 1 });
  try {
    await page.context().setOffline(false);
    await refreshing;
    await expect(restoreButton).toBeDisabled();
    await expect(reason).toHaveValue('Synthetic reviewed restoration reason');
    expect(browserRestorations).toBe(0);
  } finally {
    releaseRefresh();
  }
  await expect(restoreButton).toBeEnabled();

  const routeRefresh = page.waitForResponse((response) =>
    new URL(response.url()).pathname === restorePath &&
    response.request().method() === 'POST'
  );
  await restoreButton.click();
  expect((await routeRefresh).status()).toBe(200);
  await expect(dialog).toHaveCount(0);

  const refreshed = await request.get('/api/v1/hr/leave/requests', {
    headers,
    params: { req_status: 'submitted' }
  });
  expect(refreshed.status()).toBe(200);
  expect((await refreshed.json()).items).toContainEqual(expect.objectContaining({
    id: seeded.id,
    approval_route: 'supervisor',
    assigned_supervisor_user_id: seeded.supervisorUserId,
    record_revision: fallbackBody.record_revision + 1
  }));

  const nextFallback = await request.post(`${leaveRequestPath}/fallback`, {
    headers,
    data: { ...fallbackDetails, expected_revision: fallbackBody.record_revision + 1 }
  });
  expect(nextFallback.status()).toBe(200);
  const openRevision = (await nextFallback.json()).record_revision as number;
  await page.reload();
  const openRestore = requestRow.getByRole('button', { name: 'Restore current supervisor' });
  await openRestore.click();
  await reason.fill('Reason reviewed against the previous revision');
  await page.context().setOffline(true);
  await expect.poll(() => page.evaluate(() => navigator.onLine)).toBe(false);

  const restoredElsewhere = await request.post(restorePath, {
    headers,
    data: { expected_revision: openRevision, restoration_reason: 'Synthetic independent action' }
  });
  expect(restoredElsewhere.status()).toBe(200);
  const latestFallback = await request.post(`${leaveRequestPath}/fallback`, {
    headers,
    data: { ...fallbackDetails, expected_revision: openRevision + 1 }
  });
  expect(latestFallback.status()).toBe(200);
  expect(await latestFallback.json()).toMatchObject({
    record_revision: openRevision + 2,
    allowed_actions: expect.arrayContaining(['restore_supervisor'])
  });

  await page.context().setOffline(false);
  await expect(dialog).toHaveCount(0);
  await openRestore.click();
  await expect(reason).toHaveValue('');
  await expect(reason).toBeFocused();
  await expect(restoreButton).toBeDisabled();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(openRestore).toBeFocused();
  expect(browserRestorations).toBe(1);
});

test('HR reviews private employee data-quality findings and opens the existing record', async ({
  page,
  request
}) => {
  const account = seedAccount('hr_manager');
  const login = await signIn(page, account);
  const code = `DQ-${uniqueSuffix()}`;
  await createEmployee(request, login.accessToken, { code });

  await page.goto('/hr');
  await page.getByRole('button', { name: 'Directory & Org', exact: true }).click();
  const heading = page.getByRole('heading', { name: 'Employee data quality review' });
  const panel = heading.locator('xpath=../../..');
  const issue = panel.locator('article').filter({ hasText: code });
  await expect(issue).toContainText('missing birth date');
  await expect(issue).toContainText('employment start unverified');
  expect(await issue.innerText()).not.toMatch(/\b\d{4}-\d{2}-\d{2}\b/);
  await issue.getByRole('button', { name: 'Inspect employee' }).click();
  const selected = page.getByRole('heading', { name: 'Selected Employee' }).locator('..');
  await expect(selected).toContainText(code);
});



function updateLm12Fixture(id: string, operation: 'advisory' | 'expire_fallback') {
  execFileSync(PYTHON_BIN, ['-c', `
from tests.browser_fixtures import configure
configure()
import asyncio
from datetime import timedelta
from uuid import UUID
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrLeaveRequest
from app.utils.time import business_today

async def update():
    async with AsyncSessionLocal() as session:
        row = await session.get(HrLeaveRequest, UUID(${JSON.stringify(id)}))
        if row is None or row.reason != "Synthetic browser routing fixture":
            raise RuntimeError("LM-12 updates only its synthetic browser leave fixture.")
        if ${JSON.stringify(operation)} == "advisory":
            row.requires_manager_recommendation = True
            row.manager_recommendation = "support"
        else:
            row.fallback_until = business_today() - timedelta(days=1)
            row.record_revision += 1
        await session.commit()
    await engine.dispose()

asyncio.run(update())
`], { cwd: BACKEND_DIR, encoding: 'utf8' });
}

function watchLm12BrowserErrors(page: Page) {
  const failures: string[] = [];
  page.on('pageerror', (error) => failures.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.text().startsWith('Failed to load resource:')) {
      failures.push(message.text());
    }
  });
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (url.pathname.startsWith('/api/') && response.status() >= 500) {
      failures.push(`${response.status()} ${url.pathname}`);
    }
  });
  page.on('requestfailed', (request) => {
    const failure = request.failure()?.errorText;
    if (new URL(request.url()).pathname.startsWith('/api/') && failure !== 'net::ERR_ABORTED') {
      failures.push(failure ?? 'Request failed');
    }
  });
  return () => expect(failures).toEqual([]);
}

test('LM-12 HR is read-only on supervisor leave and employee sees own final result after account switch', async ({
  page, browser
}) => {
  const checkErrors = watchLm12BrowserErrors(page);
  const hrAccount = seedAccount('hr_manager');
  const supervisorAccount = seedAccount('group_project_manager');
  const workerAccount = seedAccount('quantity_surveyor');
  const seeded = seedDirectReportLeave(supervisorAccount.email, workerAccount.email);
  updateLm12Fixture(seeded.id, 'advisory');
  await signIn(page, hrAccount);
  await page.goto('/hr');
  await page.getByRole('button', { name: 'Leave', exact: true }).click();
  const row = page.getByTestId(`leave-request-${seeded.id}`);
  await expect(row).toContainText('Pending decision: direct supervisor');
  await expect(row).toContainText('Current reviewer: Browser Test Group Project Manager');
  await expect(row.getByRole('button', { name: 'Approve', exact: true })).toHaveCount(0);
  await expect(row.getByRole('button', { name: 'Reject', exact: true })).toHaveCount(0);
  await expect(row).not.toContainText('Pending manager recommendation');
  const supervisorPage = await browser.newPage();
  const checkSupervisorErrors = watchLm12BrowserErrors(supervisorPage);
  try {
    await signIn(supervisorPage, supervisorAccount);
    await supervisorPage.goto('/me/hr');
    const review = supervisorPage.getByRole('listitem').filter({ hasText: seeded.employeeName });
    await expect(review).toContainText('Revision 1');
    await expect(review).not.toContainText('Synthetic configured leave');
    await expect(review).not.toContainText('Synthetic browser routing fixture');
    await expect(review.getByRole('button', { name: 'Reject', exact: true })).toBeDisabled();
    await review.getByLabel('Decision note (required for rejection)').fill('Synthetic LM-12 final rejection');
    await review.getByRole('button', { name: 'Reject', exact: true }).click();
    await expect(supervisorPage.getByText('Leave request rejected.', { exact: true })).toBeVisible();
    await expect(review).toHaveCount(0);
    await page.reload();
    await page.getByRole('button', { name: 'Leave', exact: true }).click();
    await expect(row).toContainText('Final decision by Browser Test Group Project Manager');
    await expect(row).not.toContainText('Pending manager recommendation');
    await row.getByText('Historical manager advisory', { exact: true }).click();
    await expect(row).toContainText('support');
    await page.getByRole('button', { name: 'Account menu', exact: true }).click();
    page.once('dialog', (dialog) => dialog.accept());
    await page.getByRole('button', { name: 'Sign out', exact: true }).click();
    await expect(page).toHaveURL(/\/login$/);
    await signIn(page, workerAccount);
    await page.goto('/me/hr?tab=leave');
    await expect(page.getByText('Final result: rejected', { exact: false })).toBeVisible();
    await expect(page.getByText('Synthetic LM-12 final rejection', { exact: true })).toBeVisible();
    await expect(page.getByText('Final decision by Browser Test Group Project Manager', { exact: false })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Cancel leave', exact: true })).toHaveCount(0);
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByText('Final result: rejected', { exact: false })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    checkErrors();
    checkSupervisorErrors();
  } finally {
    await supervisorPage.close();
  }
});

test('LM-12 stale HR action reloads once without replay and needs-attention filter uses current route', async ({
  page, request
}) => {
  const checkErrors = watchLm12BrowserErrors(page);
  const hrAccount = seedAccount('hr_manager');
  const supervisorAccount = seedAccount('group_project_manager');
  const workerAccount = seedAccount('quantity_surveyor');
  const seeded = seedDirectReportLeave(supervisorAccount.email, workerAccount.email);
  const login = await signIn(page, hrAccount);
  const fallback = await request.post(`/api/v1/hr/leave/requests/${seeded.id}/fallback`, {
    headers: { Authorization: `Bearer ${login.accessToken}` },
    data: {
      expected_revision: 1, reason_code: 'manager_temporarily_unavailable',
      reason: 'Synthetic temporary route for LM-12', until: seeded.leaveDate
    }
  });
  expect(fallback.status()).toBe(200);
  await page.goto('/hr');
  await page.getByRole('button', { name: 'Leave', exact: true }).click();
  const row = page.getByTestId(`leave-request-${seeded.id}`);
  await expect(row.getByRole('button', { name: 'Approve', exact: true })).toBeVisible();
  await expect(row.getByRole('button', { name: 'Reject', exact: true })).toBeDisabled();
  await row.getByLabel('Rejection reason').fill('Synthetic stale decision');
  let writes = 0;
  page.on('request', (event) => {
    if (new URL(event.url()).pathname === `/api/v1/hr/leave/requests/${seeded.id}/decision` && event.method() === 'POST') writes += 1;
  });
  updateLm12Fixture(seeded.id, 'expire_fallback');
  const conflict = page.waitForResponse((event) =>
    new URL(event.url()).pathname === `/api/v1/hr/leave/requests/${seeded.id}/decision` && event.request().method() === 'POST'
  );
  const reload = page.waitForResponse((event) =>
    new URL(event.url()).pathname === '/api/v1/hr/leave/requests' && event.request().method() === 'GET'
  );
  await row.getByRole('button', { name: 'Reject', exact: true }).click();
  expect((await conflict).status()).toBe(409);
  expect((await reload).status()).toBe(200);
  await expect(row).toContainText('Review assignment needs refreshing.');
  await expect(row.getByRole('button', { name: 'Approve', exact: true })).toHaveCount(0);
  await expect(row.getByRole('button', { name: 'Refresh review assignment', exact: true })).toBeEnabled();
  expect(writes).toBe(1);
  const filtered = page.waitForResponse((event) => {
    const url = new URL(event.url());
    return url.pathname === '/api/v1/hr/leave/requests' && url.searchParams.get('needs_attention') === 'true';
  });
  await page.getByLabel('Needs rerouting or setup').check();
  expect((await filtered).status()).toBe(200);
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Refresh review assignment', exact: true }).click();
  await expect(row).toHaveCount(0);
  await page.getByLabel('Needs rerouting or setup').uncheck();
  await expect(row).toContainText('Pending decision: direct supervisor');
  expect(writes).toBe(1);
  await row.getByText('Record HR fallback', { exact: true }).click();
  await row.getByLabel('Temporary fallback through').fill(seeded.leaveDate);
  await row.getByLabel('Reason (recorded in the audit trail)').fill('Synthetic reviewed fallback');
  await row.getByRole('button', { name: 'Route to HR', exact: true }).click();
  await expect(row).toContainText('Pending decision: HR fallback');
  await row.getByLabel('Rejection reason').fill('Synthetic HR final rejection');
  const finalDecision = page.waitForResponse((event) =>
    new URL(event.url()).pathname === `/api/v1/hr/leave/requests/${seeded.id}/decision` &&
    event.request().method() === 'POST'
  );
  await row.getByRole('button', { name: 'Reject', exact: true }).click();
  expect((await finalDecision).status()).toBe(200);
  await expect(row).toContainText('Final decision by Browser Test Hr Manager');
  await expect(row.getByRole('button', { name: 'Approve', exact: true })).toHaveCount(0);
  await expect(row.getByRole('button', { name: 'Reject', exact: true })).toHaveCount(0);
  expect(writes).toBe(2); // The second write was a new, explicit decision on the refreshed route.
  checkErrors();
});

function seedCelebrations(): string[] {
  return JSON.parse(
    execFileSync(
      PYTHON_BIN,
      [
        '-c',
        `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
from datetime import timedelta
from uuid import uuid4
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrEmployee, HrEmployeePrivate
from app.utils.time import business_today

async def seed():
    today = business_today()
    occurrence = today + timedelta(days=1)
    if (occurrence.month, occurrence.day) == (2, 29):
        occurrence += timedelta(days=1)
    suffix = uuid4().hex[:6]
    ids = []
    async with AsyncSessionLocal() as session:
        for index in range(27):
            years = 1 if index == 0 else 3
            # Keep both source dates valid in every year; leap-day rules have frozen API tests.
            joined = occurrence.replace(year=occurrence.year - years)
            employee = HrEmployee(
                employee_code=f"CE02-{suffix}-{index}",
                first_name="Synthetic", last_name=f"Celebration {index:02d}",
                full_name=f"CE02 {suffix} Person {index:02d}",
                employment_status="active", join_date=joined,
            )
            session.add(employee)
            await session.flush()
            ids.append(str(employee.id))
            session.add(HrEmployeePrivate(
                employee_id=employee.id, date_of_birth=occurrence.replace(year=1988),
            ))
        await session.commit()
    await engine.dispose()
    print(json.dumps(ids))

asyncio.run(seed())
`
      ],
      { cwd: BACKEND_DIR, encoding: 'utf8' }
    )
  ) as string[];
}

function retireCelebrationFixture(ids: string[]): void {
  execFileSync(
    PYTHON_BIN,
    [
      '-c',
      `
from tests.browser_fixtures import configure
configure()
import asyncio
import json
import sys
from uuid import UUID
from sqlalchemy import update
from app.database import AsyncSessionLocal, engine
from app.models.hr import HrEmployee
from app.utils.security import utc_now

async def retire():
    async with AsyncSessionLocal() as session:
        await session.execute(update(HrEmployee).where(
            HrEmployee.id.in_([UUID(value) for value in json.loads(sys.argv[1])]),
            HrEmployee.employee_code.like("CE02-%"),
        ).values(deleted_at=utc_now()))
        await session.commit()
    await engine.dispose()

asyncio.run(retire())
`,
      JSON.stringify(ids)
    ],
    { cwd: BACKEND_DIR, encoding: 'utf8' }
  );
}

const celebrationTitles = {
  birthdays: 'Upcoming birthdays — 7 days',
  anniversaries: 'Work anniversaries — 30 days'
} as const;
const celebrationRoute = /\/api\/v1\/dashboard\/(birthdays|anniversaries)(\?|$)/;

test('CE-02 real celebration cards preserve summary and paginate on desktop and mobile', async ({
  page,
  request
}, testInfo) => {
  const fixtureIds = seedCelebrations();
  try {
    const account = seedAccount('group_project_manager');
    const login = await signIn(page, account);
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    const headers = { Authorization: `Bearer ${login.accessToken}` };
    const summaryResponse = await request.get('/api/v1/dashboard/summary', { headers });
    expect(summaryResponse.status()).toBe(200);
    const summary = (await summaryResponse.json()) as DashboardSummary;
    // Waiting and overdue lead for approvers; everything else sits under Site status.
    const counts: Record<string, number> = {
      ...(summary.approvals_waiting != null
        ? { 'Waiting on you': summary.approvals_waiting, Overdue: summary.approvals_overdue ?? 0 }
        : {}),
      'Active projects': summary.active_projects,
      'Reports awaiting approval': summary.pending_reports,
      'Documents awaiting approval': summary.pending_documents,
      'Unread alerts': summary.unread_notifications,
      'Confirmed site updates': summary.site_operations!.confirmed_progress,
      'Site updates awaiting review': summary.site_operations!.progress_awaiting_review,
      'Material requests awaiting review':
        summary.site_operations!.material_requests_awaiting_review,
      'Registrations awaiting engineer review':
        summary.site_operations!.registrations_awaiting_review,
      'Site workers confirmed present today': summary.site_operations!.confirmed_present_today
    };

    for (const viewport of [
      { width: 1440, height: 1000 },
      { width: 390, height: 844 }
    ]) {
      await page.setViewportSize(viewport);
      await page.goto('/dashboard');
      for (const [kind, title] of Object.entries(celebrationTitles)) {
        const card = page.getByRole('region', { name: title, exact: true });
        for (const offset of [0, 25, 0]) {
          if (offset === 25) await card.getByRole('button', { name: 'Next', exact: true }).click();
          else if (await card.getByRole('button', { name: 'Previous', exact: true }).isEnabled()) {
            await card.getByRole('button', { name: 'Previous', exact: true }).click();
          }
          const response = await request.get(`/api/v1/dashboard/${kind}`, {
            headers,
            params: { offset, limit: 25 }
          });
          expect(response.status()).toBe(200);
          expect(response.headers()['cache-control']).toBe('private, no-store');
          const data = (await response.json()) as BirthdayPage | AnniversaryPage;
          expect(Object.keys(data).sort()).toEqual(['items', 'limit', 'offset', 'total']);
          expect(data.total).toBeGreaterThan(25);
          expect(
            data.items.every(
              (item) =>
                Object.keys(item).sort().join(',') ===
                (kind === 'birthdays' ? 'day,month,name' : 'completed_years,day,month,name')
            )
          ).toBe(true);
          await expect(card.getByRole('listitem').locator('span:first-child')).toHaveText(
            data.items.map((item) => item.name)
          );
          const pagination = card.getByRole('navigation', { name: `${title} pages` });
          await expect(pagination).toContainText(
            `${offset + 1}–${Math.min(offset + 25, data.total)} of ${data.total}`
          );
          if (offset === 0)
            await expect(pagination.getByRole('button', { name: 'Previous' })).toBeDisabled();
          if (offset + 25 >= data.total)
            await expect(pagination.getByRole('button', { name: 'Next' })).toBeDisabled();
          for (const person of data.items) {
            const row = card.getByRole('listitem').filter({ hasText: person.name });
            const dateLabel = new Intl.DateTimeFormat('en-US', {
              month: 'short',
              day: 'numeric',
              timeZone: 'UTC'
            }).format(new Date(Date.UTC(2000, person.month - 1, person.day, 12)));
            if ('completed_years' in person) {
              await expect(row.locator('span').last()).toHaveText(
                `${dateLabel} · ${person.completed_years} ${person.completed_years === 1 ? 'year' : 'years'}`
              );
            } else {
              await expect(row.locator('time')).toHaveText(dateLabel);
              await expect(row.locator('time')).toHaveAttribute(
                'datetime',
                `--${String(person.month).padStart(2, '0')}-${String(person.day).padStart(2, '0')}`
              );
            }
          }
        }
        const bounds = await card.boundingBox();
        expect(bounds).not.toBeNull();
        expect(bounds!.x).toBeGreaterThanOrEqual(0);
        expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(viewport.width);
      }
      const siteStatus = page.locator('details[data-testid="site-status"]');
      if ((await siteStatus.getAttribute('open')) === null) await siteStatus.locator('summary').click();
      for (const [label, count] of Object.entries(counts)) {
        await expect(
          page
            .getByText(label, { exact: true })
            .locator('..')
            .getByText(String(count), { exact: true })
        ).toBeVisible();
      }
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)
      ).toBe(true);
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: testInfo.outputPath(`ce02-${viewport.width}.png`),
        fullPage: true
      });
      // Exercise client navigation so this also checks remounting the cards.
      await page.getByRole('link', { name: /^Notifications(?:, \d+ unread)?$/ }).first().click();
      await expect(
        page.getByRole('heading', { name: 'Notification History', exact: true })
      ).toBeVisible();
      await page.getByRole('link', { name: viewport.width < 1024 ? 'Home' : 'Dashboard', exact: true }).click();
      await expect(page.getByRole('region', { name: celebrationTitles.birthdays })).toContainText(
        'CE02'
      );
    }
    const finalSummary = await request.get('/api/v1/dashboard/summary', { headers });
    expect(finalSummary.status()).toBe(200);
    expect(await finalSummary.json()).toEqual(summary);
    expect(errors).toEqual([]);
  } finally {
    // Retain fixture history without allowing our rows to fill later tests' first page.
    retireCelebrationFixture(fixtureIds);
  }
});

for (const width of [1440, 390]) {
  test(`CE-02 celebration loading, error, retry and empty states at ${width}px`, async ({
    page
  }) => {
    await page.setViewportSize({ width, height: 900 });
    const account = seedAccount('site_supervisor');
    let release!: () => void;
    const delayed = new Promise<void>((resolve) => {
      release = resolve;
    });
    let empty = false;
    await page.route(celebrationRoute, async (route) => {
      await delayed;
      await route.fulfill(
        empty
          ? { json: { items: [], total: 0, offset: 0, limit: 25 } }
          : {
              status: 400,
              json: { detail: 'Synthetic list failure', error_code: 'VALIDATION_ERROR' }
            }
      );
    });
    await signIn(page, account);
    for (const title of Object.values(celebrationTitles)) {
      const card = page.getByRole('region', { name: title });
      await expect(card.getByRole('status')).toHaveText('Loading…');
      await expect(card.getByText('No upcoming dates.')).toHaveCount(0);
    }
    release();
    for (const title of Object.values(celebrationTitles)) {
      const card = page.getByRole('region', { name: title });
      await expect(card.getByRole('alert')).toContainText('Could not load this list.');
      await expect(card.getByRole('button', { name: 'Retry', exact: true })).toBeVisible();
      await expect(card.getByText('No upcoming dates.')).toHaveCount(0);
    }
    empty = true;
    for (const title of Object.values(celebrationTitles)) {
      const card = page.getByRole('region', { name: title });
      await card.getByRole('button', { name: 'Retry', exact: true }).click();
      await expect(card.getByText('No upcoming dates.', { exact: true })).toBeVisible();
      await expect(card.getByRole('alert')).toHaveCount(0);
      await expect(card.getByRole('listitem')).toHaveCount(0);
      await expect(card.getByRole('navigation')).toHaveCount(0);
    }
  });
}

test('CE-02 account switching clears celebration data and keeps it out of offline storage', async ({
  page
}) => {
  const accountA = seedAccount('group_project_manager');
  const accountB = seedAccount('site_supervisor');
  const priorName = 'CE02 Prior Account Synthetic';
  const currentName = 'CE02 Current Account Synthetic';
  let account = 'A';
  let releasePrior!: () => void;
  let releaseCurrent!: () => void;
  const priorDelayed = new Promise<void>((resolve) => {
    releasePrior = resolve;
  });
  const currentDelayed = new Promise<void>((resolve) => {
    releaseCurrent = resolve;
  });
  const currentOffsets: number[] = [];
  await page.route(celebrationRoute, async (route) => {
    const departing = account === 'A';
    const url = new URL(route.request().url());
    const offset = Number(url.searchParams.get('offset'));
    if (departing && offset > 0) await priorDelayed;
    if (!departing) {
      currentOffsets.push(offset);
      await currentDelayed;
    }
    const anniversary = url.pathname.endsWith('/anniversaries');
    await route.fulfill({
      json: {
        items: [
          {
            name: departing ? priorName : currentName,
            day: 29,
            month: 2,
            ...(anniversary ? { completed_years: 1 } : {})
          }
        ],
        total: departing ? 26 : 1,
        offset,
        limit: 25
      }
    });
  });
  await signIn(page, accountA);
  for (const title of Object.values(celebrationTitles)) {
    await expect(
      page.getByRole('region', { name: title }).getByText(priorName, { exact: true })
    ).toBeVisible();
  }
  await expect(
    page.getByRole('region', { name: celebrationTitles.birthdays }).locator('time')
  ).toHaveAttribute('datetime', '--02-29');
  await expect(page.getByRole('region', { name: celebrationTitles.anniversaries })).toContainText(
    '1 year'
  );
  const nextRequest = page.waitForRequest(
    (request) =>
      request.url().includes('/dashboard/birthdays?') &&
      new URL(request.url()).searchParams.get('offset') === '25'
  );
  await page
    .getByRole('region', { name: celebrationTitles.birthdays })
    .getByRole('button', { name: 'Next' })
    .click();
  await nextRequest;
  await page.getByRole('button', { name: 'Account menu', exact: true }).click();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByText(priorName, { exact: true })).toHaveCount(0);
  account = 'B';
  // Preserve the same document and QueryClient while signing into the second identity.
  const documentMarker = await page.evaluate(() => {
    const marker = crypto.randomUUID();
    document.documentElement.dataset.ce02Document = marker;
    return marker;
  });
  await signIn(page, accountB, false);
  expect(await page.evaluate(() => document.documentElement.dataset.ce02Document)).toBe(
    documentMarker
  );
  releasePrior();
  for (const title of Object.values(celebrationTitles)) {
    const card = page.getByRole('region', { name: title });
    await expect(card.getByRole('status')).toHaveText('Loading…');
    await expect(card.getByText(priorName, { exact: true })).toHaveCount(0);
  }
  releaseCurrent();
  for (const title of Object.values(celebrationTitles)) {
    const card = page.getByRole('region', { name: title });
    await expect(card.getByText(currentName, { exact: true })).toBeVisible();
    await expect(card.getByText(priorName, { exact: true })).toHaveCount(0);
    await expect(card.getByRole('navigation')).toHaveCount(0);
  }
  expect(currentOffsets.length).toBeGreaterThanOrEqual(2);
  expect(currentOffsets.every((offset) => offset === 0)).toBe(true);
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  const storage = await page.evaluate(
    async (markers) => {
      const cacheRequests = (
        await Promise.all(
          (await caches.keys()).map(async (key) =>
            (await (await caches.open(key)).keys()).map((request) => request.url)
          )
        )
      ).flat();
      const containsCelebration = markers.some((marker) =>
        JSON.stringify({ ...localStorage, ...sessionStorage }).includes(marker)
      );
      const offlineContainsCelebration = await new Promise<boolean>((resolve, reject) => {
        const open = indexedDB.open('garrisons-offline');
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const db = open.result;
          const names = Array.from(db.objectStoreNames);
          const tx = db.transaction(names, 'readonly');
          let found = false;
          for (const name of names) {
            const rows = tx.objectStore(name).getAll();
            rows.onsuccess = () => {
              found ||= markers.some((marker) => JSON.stringify(rows.result).includes(marker));
            };
          }
          tx.oncomplete = () => {
            db.close();
            resolve(found);
          };
          tx.onabort = () => {
            db.close();
            reject(tx.error);
          };
        };
      });
      return { cacheRequests, containsCelebration, offlineContainsCelebration };
    },
    [priorName, currentName]
  );
  expect(storage.cacheRequests.some((url) => url.includes('/api/'))).toBe(false);
  expect(storage.containsCelebration).toBe(false);
  expect(storage.offlineContainsCelebration).toBe(false);
});
