import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderToReadableStream } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { beforeAll, describe, expect, it, vi } from 'vitest';

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>();

  return {
    ...actual,
    Navigate: ({ to }: { to: string | { pathname?: string } }) => (
      <div
        data-navigate-to={typeof to === 'string' ? to : (to.pathname ?? '')}
        data-testid="navigate"
      />
    )
  };
});

import { App } from './App';
import { AuthContext, type AuthContextValue } from './context/auth-context';

vi.mock('./api/analytics', () => ({
  downloadExport: vi.fn(),
  getAnalyticsSummary: vi.fn(async () => ({ projects: [], material_usage: [] }))
}));

vi.mock('./api/dashboard', () => ({
  getDashboardSummary: vi.fn(async () => ({
    active_projects: 0,
    pending_reports: 0,
    approved_reports: 0,
    pending_documents: 0,
    unread_notifications: 0,
    recent_activity: []
  }))
}));

vi.mock('./api/inventory', () => ({
  cancelMaterialRequest: vi.fn(),
  createAsset: vi.fn(),
  createInventoryItem: vi.fn(),
  createLocation: vi.fn(),
  createMaterialRequest: vi.fn(),
  createMovement: vi.fn(),
  createSupplier: vi.fn(),
  getSupplierTdsDocument: vi.fn(),
  issueMaterialRequest: vi.fn(),
  listAssets: vi.fn(async () => []),
  listInventoryItemPage: vi.fn(async () => ({ items: [], total: 0 })),
  listInventoryItems: vi.fn(async () => []),
  listLocations: vi.fn(async () => []),
  listLowStock: vi.fn(async () => []),
  listMaterialRequests: vi.fn(async () => []),
  listMovements: vi.fn(async () => []),
  listSuppliers: vi.fn(async () => []),
  receiveStock: vi.fn(),
  reserveMaterialRequest: vi.fn(),
  uploadSupplierTdsDocument: vi.fn()
}));

vi.mock('./api/notifications', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./api/notifications')>()),
  getUnreadCount: vi.fn(async () => 0)
}));

vi.mock('./api/photos', () => ({
  usePhotoDownload: vi.fn(() => vi.fn()),
  listPhotos: vi.fn(async () => ({ items: [], total: 0 })),
  uploadEntityFiles: vi.fn()
}));

vi.mock('./api/projects', () => ({
  createProject: vi.fn(),
  listProjects: vi.fn(async () => ({ items: [], total: 0 })),
  getReportProjectOption: vi.fn(async (id: string) => ({ id, code: 'SYN-001', name: 'Synthetic project' })),
  listReportProjectOptions: vi.fn(async () => ({ items: [], total: 0 }))
}));

const baseAuthValue: Omit<AuthContextValue, 'user'> = {
  isAuthenticated: true,
  isLoading: false,
  changePassword: vi.fn(async () => {}),
  login: vi.fn(async () => ({
    challengeId: 'challenge-id',
    expiresAt: '2026-01-01T00:00:00Z',
    devOtp: '000000'
  })),
  logout: vi.fn(async () => {}),
  verifyOtp: vi.fn(async () => {})
};

beforeAll(() => {
  Object.defineProperty(globalThis, 'navigator', {
    value: { onLine: true },
    configurable: true
  });
});

async function renderApp({
  route,
  permissions = [],
  isAuthenticated = true,
  role = 'operations_director'
}: {
  route: string;
  permissions?: string[];
  isAuthenticated?: boolean;
  role?: string;
}) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        gcTime: 0,
        retry: false
      }
    }
  });

  const authValue: AuthContextValue = {
    ...baseAuthValue,
    isAuthenticated,
    user: isAuthenticated
      ? {
          id: 'user-1',
          email: 'manager@example.com',
          full_name: 'Manager User',
          role,
          employee_code: 'MGR-001',
          phone: '+97450000000',
          designation: 'Manager',
          is_active: true,
          must_change_password: false,
          permissions
        }
      : null
  };

  const stream = await renderToReadableStream(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={authValue}>
        <MemoryRouter initialEntries={[route]}>
          <App />
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>
  );
  await stream.allReady;
  return new Response(stream).text();
}

describe('App route smoke tests', () => {
  it('renders analytics route for management users', async () => {
    const html = await renderApp({ route: '/analytics', permissions: ['dashboard:company'] });

    expect(html).toContain('Analytics And Exports');
  });

  it('exposes scoped analytics without offering unavailable exports or project filters', async () => {
    const html = await renderApp({
      route: '/analytics', role: 'hr_executive_reader', permissions: ['dashboard:scoped']
    });
    expect(html).toContain('Analytics And Exports');
    expect(html).toContain('Project XLSX');
    expect(html).not.toContain('Material XLSX');
    expect(html).not.toContain('Search projects');
  });

  it('routes submit-only surveyors to their own reports from the unavailable gallery', async () => {
    const html = await renderApp({
      route: '/photos', role: 'quantity_surveyor', permissions: ['reports:submit']
    });
    expect(html).toContain('The recent photo gallery requires report viewing access.');
    expect(html).toContain('Open daily reports');
    expect(html).not.toContain('Photos and attachments');
  });

  it('renders inventory route for materials users', async () => {
    const html = await renderApp({ route: '/materials', permissions: ['inventory:view'] });

    expect(html).toContain('Inventory And Stores');
  });

  it('renders suppliers route for supplier managers', async () => {
    const html = await renderApp({ route: '/suppliers', permissions: ['suppliers:manage'] });

    expect(html).toContain('Suppliers And Compliance');
  });

  it('offers project creation to directors and both project-manager roles', async () => {
    const projectManager = await renderApp({
      route: '/projects',
      role: 'group_project_manager',
      permissions: ['projects:manage', 'projects:read']
    });
    expect(projectManager).toContain('Projects');
    expect(projectManager).toContain('New project');

    const mep = await renderApp({
      route: '/projects',
      role: 'mep_project_manager',
      permissions: ['projects:manage', 'projects:read']
    });
    expect(mep).toContain('New project');

    const director = await renderApp({
      route: '/projects',
      role: 'managing_director',
      permissions: ['projects:manage', 'projects:read']
    });
    expect(director).toContain('New project');
  });

  it('renders import route for admins', async () => {
    const html = await renderApp({ route: '/admin/imports', permissions: ['users:manage'] });

    expect(html).toContain('Data Imports');
    expect(html).toContain('value="users"');
  });

  it('offers only inventory files to inventory managers who cannot manage users', async () => {
    const html = await renderApp({
      route: '/admin/imports',
      role: 'administrative_executive',
      permissions: ['inventory:manage', 'suppliers:manage']
    });

    expect(html).toContain('value="materials"');
    expect(html).toContain('value="opening_stock"');
    for (const template of ['users', 'projects', 'suppliers', 'documents', 'boq']) {
      expect(html).not.toContain(`value="${template}"`);
    }
  });

  it('renders photos route for report viewers', async () => {
    const html = await renderApp({ route: '/photos', permissions: ['reports:view'] });

    expect(html).toContain('Photos and attachments');
  });

  it('renders security route for audit users', async () => {
    const html = await renderApp({ route: '/security', permissions: ['audit:view'] });

    expect(html).toContain('Security And Audit');
  });

  it('renders launch readiness at the existing delivery route for management users', async () => {
    const html = await renderApp({ route: '/delivery', permissions: ['dashboard:company'] });

    expect(html).toContain('Launch readiness');
    expect(html).toContain('operations guide');
    expect(html).toContain('Use disposable test services for synthetic data');
    expect(html).toContain('There is no staging deployment.');
    expect(html).toContain('D-28: Records owner approval of the retain-only policy');
    expect(html).toContain('D-29: System owner approval of independent backup targets');
    expect(html).toContain('D-32: QA lead approval of the Chrome target');
    expect(html).toContain('Daily and monthly database backup schedules are configured.');
    expect(html).toContain(
      'This does not prove a successful run or recovery of referenced files; both require operational evidence and an executed restore drill.'
    );
    expect(html).toContain('Desktop Chrome, including degraded-network checks.');
  });

  it('renders profile route for signed-in users', async () => {
    const html = await renderApp({ route: '/profile' });

    expect(html).toContain('Profile');
    expect(html).toContain('MGR-001');
    expect(html).toContain('Contact an administrator to correct your account details.');
  });

  it('makes the approval outbox available without the approval permission', async () => {
    const html = await renderApp({ route: '/approvals', permissions: ['inventory:view'] });

    expect(html).toContain('My submitted requests');
    expect(html).not.toContain('Report approvals');
  });

  it('redirects unauthenticated users to login for protected routes', async () => {
    const html = await renderApp({ route: '/materials', isAuthenticated: false });

    expect(html).toContain('data-navigate-to="/login"');
  });

  it('shows access denied without mounting the protected route', async () => {
    const html = await renderApp({ route: '/suppliers', permissions: ['inventory:view'] });

    expect(html).toContain('Access denied');
  });

  it('opens the scoped review for QS and reserves the update editor for supervisors', async () => {
    const quantitySurveyor = await renderApp({
      route: '/reports/supervisor-update',
      role: 'quantity_surveyor',
      permissions: ['reports:submit']
    });
    expect(quantitySurveyor).toContain('Site Progress Verification');
    expect(quantitySurveyor).toContain('Choose a project to view eligible submissions.');
    expect(quantitySurveyor).not.toContain('All accessible projects');
    expect(quantitySurveyor).not.toContain('Supervisor Site Update');

    const hrManager = await renderApp({
      route: '/reports/supervisor-update',
      role: 'hr_manager',
      permissions: ['hr:employees:read', 'hr:reports:view']
    });
    expect(hrManager).toContain('Access denied');

    const siteSupervisor = await renderApp({
      route: '/reports/supervisor-update',
      role: 'site_supervisor',
      permissions: ['reports:submit']
    });
    expect(siteSupervisor).toContain('Supervisor Site Update');
  });

  it('opens the HR workspace only for HR staff and account administrators', async () => {
    const hrManager = await renderApp({
      route: '/hr',
      role: 'hr_manager',
      permissions: ['hr:employees:read', 'hr:reports:view']
    });
    expect(hrManager).toContain('HR &amp; Workforce Hub');
    const director = await renderApp({
      route: '/hr',
      role: 'managing_director',
      permissions: ['users:manage']
    });
    expect(director).toContain('HR &amp; Workforce Hub');

    const supervisor = await renderApp({
      route: '/hr',
      role: 'site_supervisor',
      permissions: ['reports:submit']
    });
    expect(supervisor).toContain('Access denied');
    expect(supervisor).not.toContain('Loading HR workspace');
  });
});
