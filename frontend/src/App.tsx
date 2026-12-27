import { Suspense } from 'react';
import { Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';

import { RouteUnavailable } from './components/shared/RouteUnavailable';
import { AppLayout } from './components/layout/AppLayout';
import { RequirePermission } from './components/layout/RequirePermission';
import navigationPolicy from './components/layout/portalNavigation.json';
import { preferredPortalHome, visibleNavigation } from './components/layout/navigation';
import { lazyWithRetry } from './components/shared/lazyWithRetry';
import { useAuth } from './context/useAuth';
import { LoginPage } from './pages/auth/LoginPage';
import { DashboardPage } from './pages/dashboard/DashboardPage';
import { siteAttendanceRoles } from './api/siteAttendance';
import { DailyReportPage } from './pages/reports/DailyReportPage';
import { SupervisorUpdatePage } from './pages/reports/SupervisorUpdatePage';
import { SupervisorReviewPage } from './pages/reports/SupervisorReviewPage';

const AnalyticsPage = lazyWithRetry(() => import('./pages/analytics/AnalyticsPage').then((module) => ({ default: module.AnalyticsPage })));
const AuditLogPage = lazyWithRetry(() => import('./pages/admin/AuditLogPage').then((module) => ({ default: module.AuditLogPage })));
const ChangePasswordPage = lazyWithRetry(() => import('./pages/auth/ChangePasswordPage').then((module) => ({ default: module.ChangePasswordPage })));
const PasswordResetPage = lazyWithRetry(() => import('./pages/auth/PasswordResetPage').then((module) => ({ default: module.PasswordResetPage })));
const ImportPage = lazyWithRetry(() => import('./pages/admin/ImportPage').then((module) => ({ default: module.ImportPage })));
const UserManagementPage = lazyWithRetry(() => import('./pages/admin/UserManagementPage').then((module) => ({ default: module.UserManagementPage })));
const ApprovalInboxPage = lazyWithRetry(() => import('./pages/approvals/ApprovalInboxPage').then((module) => ({ default: module.ApprovalInboxPage })));
const SiteAttendancePage = lazyWithRetry(() => import('./pages/hr/SiteAttendancePage').then((module) => ({ default: module.SiteAttendancePage })));
const DeliveryPlanPage = lazyWithRetry(() => import('./pages/delivery/DeliveryPlanPage').then((module) => ({ default: module.DeliveryPlanPage })));
const DocumentsPage = lazyWithRetry(() => import('./pages/documents/DocumentsPage').then((module) => ({ default: module.DocumentsPage })));
const FinancePage = lazyWithRetry(() => import('./pages/finance/FinancePage').then((module) => ({ default: module.FinancePage })));
const InventoryPage = lazyWithRetry(() => import('./pages/inventory/InventoryPage').then((module) => ({ default: module.InventoryPage })));
const InventoryCataloguePage = lazyWithRetry(() => import('./pages/inventory/InventoryCataloguePage').then((module) => ({ default: module.InventoryCataloguePage })));
const NotificationsPage = lazyWithRetry(() => import('./pages/notifications/NotificationsPage').then((module) => ({ default: module.NotificationsPage })));
const PhotosPage = lazyWithRetry(() => import('./pages/photos/PhotosPage').then((module) => ({ default: module.PhotosPage })));
const ProfilePage = lazyWithRetry(() => import('./pages/profile/ProfilePage').then((module) => ({ default: module.ProfilePage })));
const ProjectListPage = lazyWithRetry(() => import('./pages/projects/ProjectListPage').then((module) => ({ default: module.ProjectListPage })));
const RolesPermissionsPage = lazyWithRetry(() => import('./pages/roles/RolesPermissionsPage').then((module) => ({ default: module.RolesPermissionsPage })));
const SecurityPage = lazyWithRetry(() => import('./pages/security/SecurityPage').then((module) => ({ default: module.SecurityPage })));
const SuppliersPage = lazyWithRetry(() => import('./pages/suppliers/SuppliersPage').then((module) => ({ default: module.SuppliersPage })));
const ManualPage = lazyWithRetry(() => import('./pages/manual/ManualPage').then((module) => ({ default: module.ManualPage })));

const QuotationsPage = lazyWithRetry(() => import('./pages/quotations/QuotationsPage'));

const HRMePage = lazyWithRetry(() =>
  import('./pages/hr/HRMePage').then(({ HRMePage }) => ({ default: HRMePage }))
);
const HRWorkspacePage = lazyWithRetry(() =>
  import('./pages/hr/HRWorkspacePage').then(({ HRWorkspacePage }) => ({ default: HRWorkspacePage }))
);
const HRCasePage = lazyWithRetry(() =>
  import('./pages/hr/HRCasePage').then(({ HRCasePage }) => ({ default: HRCasePage }))
);

function DailyReportsRoute() {
  const { user } = useAuth();
  return ['senior_site_supervisor', 'site_supervisor'].includes(user?.role ?? '') ? (
    <Navigate to="/reports/supervisor-update" replace />
  ) : (
    <DailyReportPage />
  );
}

function SupervisorUpdatesRoute() {
  const { user } = useAuth();
  if (['senior_site_supervisor', 'site_supervisor'].includes(user?.role ?? '')) {
    return (
      <RequirePermission permission="reports:submit">
        <SupervisorUpdatePage />
      </RequirePermission>
    );
  }
  if (user?.role === 'quantity_surveyor') {
    return (
      <RequirePermission permission="reports:submit">
        <SupervisorReviewPage />
      </RequirePermission>
    );
  }
  return (
    <RequirePermission permission="reports:view">
      <SupervisorReviewPage />
    </RequirePermission>
  );
}

function SiteAttendanceRoute() {
  const { user } = useAuth();
  if (!user || !siteAttendanceRoles.has(user.role)) return <RouteUnavailable status="forbidden" />;
  return <SiteAttendancePage />;
}

function PhotosRoute() {
  const { user } = useAuth();
  if (user?.permissions?.includes('reports:view')) return <PhotosPage />;
  if (!user?.permissions?.includes('reports:submit')) return <RouteUnavailable status="forbidden" />;
  const supervisor = ['senior_site_supervisor', 'site_supervisor'].includes(user.role);
  return <RouteUnavailable status="forbidden"
    reason="The recent photo gallery requires report viewing access."
    resolution="Open your own site records to work with their attachments."
    action={<Link className="button-secondary" to={supervisor ? '/reports/supervisor-update' : '/reports/daily'}>
      {supervisor ? 'Open supervisor updates' : 'Open daily reports'}
    </Link>} />;
}

function HRRoute({ selfService = false }: { selfService?: boolean }) {
  const { user } = useAuth();
  const identity = JSON.stringify([user?.id, user?.role, user?.permissions]);
  return (
    <Suspense fallback={<p role="status">Loading HR workspace…</p>}>
      {selfService ? (
        <HRMePage key={identity} />
      ) : (
        <RequirePermission permission={['hr:employees:read', 'users:manage', 'hr:site_workers:read']}>
          <HRWorkspacePage key={identity} />
        </RequirePermission>
      )}
    </Suspense>
  );
}

function HRCaseRoute() {
  const { user } = useAuth();
  return (
    <RequirePermission permission="hr:cases:restricted">
      <Suspense fallback={<p role="status">Loading employee relations…</p>}>
        <HRCasePage key={user?.id} />
      </Suspense>
    </RequirePermission>
  );
}

function PortalHomeRoute() {
  const { user } = useAuth();
  const items = visibleNavigation(user?.permissions ?? [], user?.role ?? '');
  const target = preferredPortalHome(user?.role ?? '', items);
  return <Navigate to={target} replace />;
}

function CatalogueRoleBoundary() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const allowedPaths = new Set([
    '/', '/inventory/catalogue', '/profile', '/change-password'
  ]);
  if (user?.role === 'inventory_catalogue_manager' && !allowedPaths.has(pathname)) {
    return <RouteUnavailable status="forbidden" action={
      <Link className="button-secondary" to="/inventory/catalogue">Back to Inventory Catalogue</Link>
    } />;
  }
  return <Outlet />;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/password-reset"
        element={
          <Suspense fallback={<p role="status">Loading password reset…</p>}>
            <PasswordResetPage />
          </Suspense>
        }
      />
      <Route element={<AppLayout />}>
        <Route element={<CatalogueRoleBoundary />}>
        <Route path="/change-password" element={<ChangePasswordPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/hr" element={<HRRoute />} />
        <Route path="/hr/employees" element={<HRRoute />} />
        <Route path="/hr/cases" element={<HRCaseRoute />} />
        <Route path="/me/hr" element={<HRRoute selfService />} />
        <Route path="/roles" element={<RolesPermissionsPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/hr/site-attendance" element={<SiteAttendanceRoute />} />
        <Route
          path="/projects"
          element={
            <RequirePermission permission="projects:read">
              <ProjectListPage />
            </RequirePermission>
          }
        />
        <Route
          path="/admin/users"
          element={
            <RequirePermission permission="users:read">
              <UserManagementPage />
            </RequirePermission>
          }
        />
        <Route
          path="/admin/audit-logs"
          element={
            <RequirePermission permission="audit:view">
              <AuditLogPage />
            </RequirePermission>
          }
        />
        <Route
          path="/admin/imports"
          element={
            <RequirePermission permission={['users:manage', 'inventory:manage']}>
              <ImportPage />
            </RequirePermission>
          }
        />
        <Route
          path="/documents"
          element={
            <RequirePermission permission="documents:view">
              <DocumentsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/quotations"
          element={
            <RequirePermission permission="quotations:view">
              <Suspense fallback={<p role="status">Loading quotations…</p>}>
                <QuotationsPage />
              </Suspense>
            </RequirePermission>
          }
        />
        <Route path="/photos" element={<PhotosRoute />} />
        <Route
          path="/inventory/catalogue"
          element={
            <RequirePermission permission="inventory:catalogue:read">
              <InventoryCataloguePage />
            </RequirePermission>
          }
        />
        <Route
          path="/materials"
          element={
            <RequirePermission permission="inventory:view">
              <InventoryPage />
            </RequirePermission>
          }
        />
        <Route
          path="/suppliers"
          element={
            <RequirePermission permission="suppliers:manage">
              <SuppliersPage />
            </RequirePermission>
          }
        />
        <Route
          path="/finance"
          element={
            <RequirePermission permission="financial:view">
              <FinancePage />
            </RequirePermission>
          }
        />
        <Route
          path="/analytics"
          element={
            <RequirePermission permission={navigationPolicy.analytics.any_permissions}>
              <AnalyticsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/security"
          element={
            <RequirePermission permission="audit:view">
              <SecurityPage />
            </RequirePermission>
          }
        />
        <Route
          path="/delivery"
          element={
            <RequirePermission permission="dashboard:company">
              <DeliveryPlanPage />
            </RequirePermission>
          }
        />
        <Route path="/reports" element={<Navigate to="/reports/daily" replace />} />
        <Route
          path="/reports/daily"
          element={
            <RequirePermission permission={['reports:view', 'reports:submit']}>
              <DailyReportsRoute />
            </RequirePermission>
          }
        />
        <Route path="/reports/supervisor-update" element={<SupervisorUpdatesRoute />} />
        <Route path="/approvals" element={<ApprovalInboxPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/manual" element={<ManualPage />} />
        <Route path="/" element={<PortalHomeRoute />} />
        <Route path="*" element={<RouteUnavailable status="notFound" />} />
        </Route>
      </Route>
    </Routes>
  );
}
