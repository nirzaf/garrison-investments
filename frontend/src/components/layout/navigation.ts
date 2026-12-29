import { BookOpen, BookOpenText, ClipboardCheck, FileSignature, IdCard, UsersRound, LockKeyhole, BriefcaseBusiness, Camera, Cloud, ClipboardList, FileText, Home, Import, LineChart, ListChecks, Package, Receipt, ShieldCheck, Truck, UserCog, UserRound, CalendarCheck } from 'lucide-react';
import { siteAttendanceRoles } from '../../api/siteAttendance';
import navigationPolicy from './portalNavigation.json';

// A login return applies only to the document that made the redirect.
export const loginNavigationId = globalThis.crypto?.randomUUID?.() ?? Math.random().toString(36);

export type NavItem = {
  label: string;
  to: string;
  id: keyof typeof navigationPolicy | 'site-attendance';
  icon: typeof Home;
};

const navItems: NavItem[] = [
  { id: 'dashboard', label: 'Dashboard', to: '/dashboard', icon: Home },
  {
    id: 'projects',
    label: 'Projects',
    to: '/projects',
    icon: BriefcaseBusiness
  },
  {
    id: 'reports',
    label: 'Reports',
    to: '/reports',
    icon: ClipboardList
  },
  {
    id: 'supervisor-updates',
    label: 'Supervisor updates',
    to: '/reports/supervisor-update',
    icon: ClipboardCheck
  },
  {
    id: 'materials',
    label: 'Materials',
    to: '/materials',
    icon: Package
  },
  {
    id: 'inventory-catalogue',
    label: 'Inventory Catalogue',
    to: '/inventory/catalogue',
    icon: Package
  },
  { id: 'site-attendance', label: 'Site attendance', to: '/hr/site-attendance', icon: CalendarCheck },
  { id: 'suppliers', label: 'Suppliers', to: '/suppliers', icon: Truck },
  { id: 'finance', label: 'Finance', to: '/finance', icon: Receipt },
  { id: 'analytics', label: 'Analytics', to: '/analytics', icon: LineChart },
  { id: 'documents', label: 'Documents', to: '/documents', icon: FileText },
  { id: 'quotations', label: 'Quotations', to: '/quotations', icon: FileSignature },
  { id: 'hr-workforce', label: 'HR & Workforce', to: '/hr', icon: UsersRound },
  { id: 'employee-relations', label: 'Employee relations', to: '/hr/cases', icon: IdCard },
  { id: 'my-hr', label: 'My HR', to: '/me/hr', icon: UserRound },
  { id: 'photos', label: 'Photos', to: '/photos', icon: Camera },
  { id: 'approvals', label: 'Approvals', to: '/approvals', icon: ShieldCheck },
  { id: 'security', label: 'Security', to: '/security', icon: LockKeyhole },
  { id: 'launch-readiness', label: 'Launch readiness', to: '/delivery', icon: Cloud },
  { id: 'roles', label: 'Roles & Permissions', to: '/roles', icon: BookOpen },
  { id: 'manual', label: 'User Manual', to: '/manual', icon: BookOpenText },
  { id: 'audit', label: 'Audit', to: '/admin/audit-logs', icon: ListChecks },
  { id: 'imports', label: 'Imports', to: '/admin/imports', icon: Import },
  { id: 'users', label: 'Users', to: '/admin/users', icon: UserCog },
];

function canAccess(item: NavItem, permissions: string[], role: string) {
  if (item.id === 'site-attendance') return siteAttendanceRoles.has(role);
  const { any_permissions, excluded_roles } = navigationPolicy[item.id];
  return !excluded_roles.some((excludedRole) => excludedRole === role)
    && (any_permissions.length === 0 || any_permissions.some((permission) => permissions.includes(permission)));
}


export const navigationGroups: [string, NavItem['id'][]][] = [
  ['Operations', ['projects', 'reports', 'supervisor-updates', 'site-attendance', 'materials', 'inventory-catalogue']],
  ['Commercial', ['quotations', 'suppliers', 'finance']],
  ['Workforce', ['hr-workforce', 'employee-relations', 'my-hr']],
  ['Documents', ['documents', 'photos']],
  ['Management', ['approvals', 'analytics']],
  ['Administration', ['users', 'security', 'audit', 'imports', 'launch-readiness', 'roles']],
];

export function visibleNavigation(permissions: string[], role: string) {
  return navItems.filter((item) => canAccess(item, permissions, role)).map((item) =>
    item.id === 'reports' ? {
      ...item,
      to: ['senior_site_supervisor', 'site_supervisor'].includes(role)
        ? '/reports/supervisor-update' : '/reports/daily'
    } : item.id === 'supervisor-updates' && role === 'quantity_surveyor'
      ? { ...item, label: 'Site Progress Verification' } : item
  );
}

export function preferredNavigation(role: string, items: NavItem[]) {
  let order: NavItem['id'][];
  switch (role) {
    case 'senior_site_supervisor':
    case 'site_supervisor':
      order = ['reports', 'site-attendance', 'materials', 'projects']; break;
    case 'group_project_manager':
    case 'mep_project_manager':
      order = ['projects', 'reports', 'site-attendance', 'materials', 'quotations']; break;
    case 'quantity_surveyor':
      order = ['reports', 'supervisor-updates', 'materials', 'documents']; break;
    case 'inventory_catalogue_manager':
      order = ['inventory-catalogue']; break;
    case 'managing_director':
    case 'operations_director':
      order = ['approvals', 'projects', 'finance', 'analytics']; break;
    case 'hr_manager':
      order = ['hr-workforce', 'site-attendance', 'my-hr']; break;
    case 'administrative_executive':
      order = ['hr-workforce', 'my-hr', 'approvals', 'documents', 'users']; break;
    default:
      order = ['my-hr', 'approvals', 'documents', 'users'];
  }
  const result = order.flatMap((id) => items.filter((item) => item.id === id));
  return [...result, ...items].filter((item, index, candidates) =>
    item.id !== 'dashboard' && item.id !== 'manual' && candidates.findIndex((other) => other.to === item.to) === index);
}

export function preferredPortalHome(role: string, items: NavItem[]) {
  return items.find((item) => item.id === 'dashboard')?.to
    ?? preferredNavigation(role, items)[0]?.to
    ?? '/dashboard';
}

const additionalTitles: Record<string, string> = {
  '/reports/daily': 'Daily reports',
  '/hr/employees': 'HR & Workforce',
  '/notifications': 'Notifications',
  '/profile': 'Profile',
  '/change-password': 'Change password'
};

export function resolveScreen(path: string) {
  const lookup = path === '/reports/daily' ? '/reports' : path === '/hr/employees' ? '/hr' : path;
  const item = navItems.find((entry) => entry.to === lookup);
  const group = navigationGroups.find(([, ids]) => item && ids.includes(item.id))?.[0];
  return { title: additionalTitles[path] ?? item?.label ?? 'Not found', group };
}

const recordParameters: Record<string, string[]> = {
  '/projects': ['projectId'],
  '/approvals': ['approvalId', 'reportId'],
  '/reports/daily': ['reportId'],
  '/reports/supervisor-update': ['updateId'],
  '/documents': ['documentId', 'versionId'],
  '/finance': ['invoiceId'],
  '/materials': ['materialRequestId', 'registrationId'],
  '/hr/site-attendance': ['attendanceId']
};

const viewParameters: Record<string, Record<string, string[]>> = {
  '/approvals': { tab: ['reports', 'workflow', 'outbox'], overdue: ['true'] },
  '/hr': { tab: ['overview', 'directory', 'access', 'site', 'recruitment', 'documents', 'attendance', 'leave',
    'operations', 'training', 'payroll', 'performance'] },
  '/hr/employees': { tab: ['overview', 'directory', 'access', 'site', 'recruitment', 'documents', 'attendance',
    'leave', 'operations', 'training', 'payroll', 'performance'] },
  '/materials': { view: ['stock', 'requests', 'registrations', 'assets', 'movements'] }
};

export function safeReturnPath(value: unknown): string {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') ||
      value.includes('#') || value.includes('\\') || [...value].some((character) => character.charCodeAt(0) < 32)) {
    return '/dashboard';
  }
  const [path, search] = value.split('?', 2);
  if (!navItems.some((item) => item.to === path) && additionalTitles[path] === undefined) return '/dashboard';
  const original = new URLSearchParams(search);
  const cleaned = new URLSearchParams();
  for (const key of new Set(original.keys())) {
    const values = original.getAll(key);
    if (values.length !== 1) continue;
    const [item] = values;
    const isRecord = recordParameters[path]?.includes(key) &&
      /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(item);
    if (isRecord || viewParameters[path]?.[key]?.includes(item)) cleaned.set(key, item);
  }
  return cleaned.size ? `${path}?${cleaned}` : path;
}
