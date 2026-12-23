import {
  Bell,
  BookOpen,
  ChevronDown,
  Menu,
  ShieldCheck,
  UserRound,
  PanelLeftClose,
  PanelLeftOpen
} from 'lucide-react';
import { useEffect, useId, useMemo, useRef, useState, Suspense } from 'react';
import { Link, NavLink, Navigate, Outlet, useLocation } from 'react-router-dom';

import { isAxiosError } from 'axios';
import { useQuery } from '@tanstack/react-query';
import { getBrowserSession } from '../../api/browserSession';
import { getUnreadCount, notificationQueryKey } from '../../api/notifications';
import { listApprovals } from '../../api/approvals';
import { listDailyReports } from '../../api/reports';
import { readSidebarCollapsed, writeSidebarCollapsed } from './sidebarPreference';
import { useAuth } from '../../context/useAuth';
import { ErrorBoundary } from '../shared/ErrorBoundary';
import { FeedbackButton } from '../shared/FeedbackButton';
import { OfflineIndicator } from '../shared/OfflineIndicator';
import { StatusBadge } from '../shared/StatusBadge';
import { loginNavigationId, navigationGroups, preferredNavigation, preferredPortalHome, resolveScreen, safeReturnPath, visibleNavigation, type NavItem } from './navigation';
import { ROLE_LABELS } from './roleLabels';
import { Drawer } from '../shared/Drawer';
import { HelpTooltip } from '../help/HelpTooltip';
import { DataState } from '../shared/DataState';
import { helpTopics } from '../../guidance/registry';

export function AppLayout() {
  const { isAuthenticated, isLoading, logout, sessionEndReason, user } = useAuth();
  const [sidebarLocation, setSidebarLocation] = useState<string>();
  const [collapsedChoice, setCollapsedChoice] = useState<Record<string, boolean>>({});
  const accountButton = useRef<HTMLButtonElement>(null);
  const accountMenu = useRef<HTMLDivElement>(null);
  const accountMenuId = useId();
  const [accountMenuLocation, setAccountMenuLocation] = useState<string>();
  const [signOutError, setSignOutError] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);
  const location = useLocation();
  const identity = `${user?.id}:${user?.role}:${getBrowserSession()?.scope.generation ?? ''}`;
  const sidebarKey = `${identity}:${location.key}`;
  const isSidebarOpen = sidebarLocation === sidebarKey;
  const isUserMenuOpen = accountMenuLocation === sidebarKey;
  const collapsed = Boolean(user && (collapsedChoice[user.id] ?? readSidebarCollapsed(user.id)));
  const toggleCollapsed = () => {
    if (!user) return;
    writeSidebarCollapsed(user.id, !collapsed);
    setCollapsedChoice((current) => ({ ...current, [user.id]: !collapsed }));
  };
  const showSidebar = () => setSidebarLocation(sidebarKey);
  const closeSidebar = () => setSidebarLocation(undefined);

  useEffect(() => {
    if (!isUserMenuOpen) return;
    const dismiss = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      setAccountMenuLocation(undefined);
      accountButton.current?.focus();
    };
    const outside = (event: PointerEvent | FocusEvent) => {
      if (event.target instanceof Node && !accountMenu.current?.contains(event.target)) {
        setAccountMenuLocation(undefined);
      }
    };
    document.addEventListener('keydown', dismiss);
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    return () => {
      document.removeEventListener('keydown', dismiss);
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
    };
  }, [isUserMenuOpen]);

  useEffect(() => {
    if (!isSidebarOpen) return;
    const desktop = window.matchMedia('(min-width: 1024px)');
    const closeOnDesktop = () => { if (desktop.matches) setSidebarLocation(undefined); };
    desktop.addEventListener('change', closeOnDesktop);
    closeOnDesktop();
    return () => desktop.removeEventListener('change', closeOnDesktop);
  }, [isSidebarOpen]);


  const visibleNavItems = useMemo(
    () => visibleNavigation(user?.permissions ?? [], user?.role ?? ''),
    [user?.permissions, user?.role]
  );
  const portalHome = preferredPortalHome(user?.role ?? '', visibleNavItems);
  const mobileNavItems = [
    ...visibleNavItems.filter((item) => item.id === 'dashboard'),
    ...preferredNavigation(user?.role ?? '', visibleNavItems).slice(0, 2)
  ];
  const { title, group } = resolveScreen(location.pathname);
  const screenTitle = visibleNavItems.find((item) =>
    item.id === 'supervisor-updates' && item.to === location.pathname
  )?.label ?? title;
  const hasMore = visibleNavItems.some((item) => !mobileNavItems.includes(item));
  const previousPath = useRef(location.pathname);
  useEffect(() => {
    if (!isAuthenticated) return;
    const initialTitle = document.title;
    document.title = `${screenTitle} · Garrisons`;
    return () => { document.title = initialTitle; };
  }, [isAuthenticated, screenTitle]);
  useEffect(() => {
    if (previousPath.current === location.pathname) return;
    previousPath.current = location.pathname;
    if (location.hash) return;
    const main = document.getElementById('portal-content');
    if (!main || main.contains(document.activeElement)) return;
    main.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'instant' });
  }, [location.pathname, location.hash]);

  const unread = useQuery({
    queryKey: [...notificationQueryKey(user?.id), 'unread', identity],
    queryFn: ({ signal }) => getUnreadCount(signal),
    enabled: isAuthenticated && Boolean(user?.id) && user?.role !== 'inventory_catalogue_manager',
    refetchInterval: 60_000
  });
  const canApprove = Boolean(user?.permissions?.includes('reports:approve'));
  const waiting = useQuery({
    queryKey: ['approvals-waiting', identity],
    queryFn: async ({ signal }) => {
      const [inbox, reports] = await Promise.all([
        listApprovals({ box: 'inbox', status_group: 'open', limit: 1 }),
        listDailyReports({ status: 'submitted', limit: 1 }, signal)
      ]);
      return inbox.total + reports.total;
    },
    enabled: isAuthenticated && canApprove,
    refetchInterval: 60_000,
    retry: false
  });
  const navCounts = useMemo(
    () => (canApprove && !waiting.isError && waiting.data ? { approvals: waiting.data } : undefined),
    [canApprove, waiting.data, waiting.isError]
  );
  const denied = isAxiosError(unread.error) && [401, 403].includes(unread.error.response?.status ?? 0);
  const unreadCount = denied ? undefined : unread.data;
  const staleUnread = unreadCount !== undefined && (unread.isError || unread.fetchStatus === 'paused');
  const unreadDisplay =
    unreadCount !== undefined && unreadCount > 99 ? '99+' : String(unreadCount ?? '');
  const unreadLabel = unreadCount === undefined
    ? `Notifications, unread count ${unread.isPending && unread.fetchStatus !== 'paused' ? 'loading' : 'unavailable'}`
    : unreadCount === 0 && !staleUnread ? 'Notifications'
    : `Notifications, ${unreadCount} unread${staleUnread ? ' (last known)' : ''}`;

  if (isLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-theme-main text-sm text-theme-text-secondary">
        Loading
      </main>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={sessionEndReason === 'logout' ? undefined : {
      returnTo: safeReturnPath(location.pathname + location.search),
      loginNavigationId,
      sessionEnded: sessionEndReason === 'access-changed'
    }} />;
  }

  return (
    <div className={`min-h-screen bg-theme-main text-theme-text-primary lg:grid ${collapsed
      ? 'lg:grid-cols-[72px_minmax(0,1fr)]' : 'lg:grid-cols-[256px_minmax(0,1fr)]'}`}>
      <a className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-theme-card focus:p-3 focus:text-theme-link"
        href="#portal-content">Skip to main content</a>
      <aside className="sticky top-0 hidden h-screen overflow-y-auto border-r border-theme-border bg-theme-sidebar lg:block">
        <ShellBrand collapsed={collapsed} home={portalHome} />
        <button type="button" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!collapsed} className="mx-3 mt-2 grid size-11 place-items-center rounded-lg hover:bg-theme-card-elevated"
          onClick={toggleCollapsed}>
          {collapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
        </button>
        <SidebarNav key={identity} items={visibleNavItems} collapsed={collapsed} counts={navCounts} />
      </aside>

      <Drawer key={sidebarKey} open={isSidebarOpen} title="Navigation" onClose={closeSidebar}>
        <div data-help-avoid=""><SidebarNav items={visibleNavItems} onNavigate={closeSidebar} counts={navCounts} /></div>
        {user?.permissions?.includes('reports:submit') && (
          <div className="help-drawer-info mt-2 flex items-center justify-between gap-2 border-t border-theme-border pt-1 text-sm text-theme-text-secondary">
            <span>Offline access</span>
            <HelpTooltip topic={helpTopics.offlineNavigation} />
          </div>
        )}
      </Drawer>

      <div className="min-w-0 pb-[calc(5rem+env(safe-area-inset-bottom))] lg:pb-0">
        <header className="sticky top-0 z-40 border-b border-theme-border bg-theme-sidebar/95 backdrop-blur">
          <div className="flex min-h-16 items-center justify-between gap-3 px-4 py-3 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                aria-label="Open navigation"
                className="grid size-11 shrink-0 place-items-center rounded-lg border border-theme-border-control lg:hidden"
                onClick={showSidebar}
                type="button"
              >
                <Menu className="h-5 w-5" />
              </button>
              <nav aria-label="Breadcrumb" className="min-w-0 text-sm text-theme-text-secondary">
                <Link className="hidden text-theme-link sm:inline" to={portalHome}>Portal</Link>
                {group && <span className="hidden sm:inline"> / {group}</span>}
                <span aria-current="page" className="block text-xs font-semibold leading-4 text-theme-text-primary sm:inline sm:text-sm sm:font-normal">
                  <span className="hidden sm:inline"> / </span>{screenTitle}
                </span>
              </nav>
            </div>

            <div className="flex shrink-0 items-center gap-1 sm:gap-2">
              <FeedbackButton key={user?.id} screen={screenTitle} />
              {user?.role !== 'inventory_catalogue_manager' ? (
                <Link
                  aria-label={unreadLabel}
                  className="relative grid size-11 place-items-center rounded-lg border border-theme-border-control text-theme-text-secondary hover:bg-theme-card-elevated"
                  to="/notifications"
                >
                  <Bell className="h-5 w-5" aria-hidden="true" />
                  {unreadCount !== undefined && (unreadCount > 0 || staleUnread) ? (
                    <span className="pointer-events-none absolute -right-2 -top-2 inline-flex max-w-[3.25rem] items-center gap-0.5 truncate rounded-full bg-red-700 px-1.5 py-0.5 text-center text-[11px] font-semibold leading-none text-white">
                      <span>{unreadDisplay}</span>
                      {staleUnread ? (
                        <span aria-hidden="true" title="Unread count may be stale">
                          !
                        </span>
                      ) : null}
                    </span>
                  ) : null}
                </Link>
              ) : null}
              <div className="relative" ref={accountMenu}>
                <button
                  ref={accountButton}
                  aria-label="Account menu"
                  aria-expanded={isUserMenuOpen}
                  aria-controls={isUserMenuOpen ? accountMenuId : undefined}
                  className="flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-md border border-theme-border-control px-2 sm:px-3 py-2 text-left text-sm hover:bg-theme-card-elevated"
                  onClick={() => setAccountMenuLocation(isUserMenuOpen ? undefined : sidebarKey)}
                  type="button"
                >
                  <span className="hidden max-w-40 truncate sm:inline">{user?.full_name}</span>
                  <UserRound className="size-5 sm:hidden" aria-hidden="true" />
                  <ChevronDown className="hidden size-4 text-theme-text-muted sm:block" aria-hidden="true" />
                </button>
                {isUserMenuOpen ? (
                  <div id={accountMenuId} className="absolute right-0 z-40 mt-2 max-h-[calc(100dvh-6rem-env(safe-area-inset-bottom))] w-64 overflow-y-auto overscroll-contain rounded-lg border border-theme-border bg-theme-card p-2 shadow-lg">
                    <div className="border-b border-theme-border px-3 py-2">
                      <p className="truncate text-sm font-semibold text-theme-text-primary">
                        {user?.full_name}
                      </p>
                      <p className="truncate text-xs text-theme-text-muted">{user?.email}</p>
                      <div className="mt-2">
                        <StatusBadge tone="info">
                          {(user?.role && ROLE_LABELS[user.role]) ?? 'User'}
                        </StatusBadge>
                      </div>
                    </div>
                    <Link
                      className="mt-2 flex min-h-11 w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-theme-text-secondary hover:bg-theme-card-elevated"
                      onClick={() => setAccountMenuLocation(undefined)}
                      to="/profile"
                    >
                      <UserRound className="h-4 w-4" aria-hidden="true" />
                      Profile
                    </Link>
                    <Link
                      className="flex min-h-11 w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-theme-text-secondary hover:bg-theme-card-elevated"
                      onClick={() => setAccountMenuLocation(undefined)}
                      to="/change-password"
                    >
                      <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                      Change password
                    </Link>
                    {user?.role !== 'inventory_catalogue_manager' ? (
                      <Link
                        className="flex min-h-11 w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-theme-text-secondary hover:bg-theme-card-elevated"
                        onClick={() => setAccountMenuLocation(undefined)}
                        to="/manual"
                      >
                        <BookOpen className="h-4 w-4" aria-hidden="true" />
                        User Manual
                      </Link>
                    ) : null}
                    <button
                      className="mt-2 min-h-11 w-full rounded-md border-t border-theme-border px-3 py-2 text-left text-sm text-[var(--status-error-text)] hover:bg-[var(--status-error-bg)]"
                      disabled={isSigningOut}
                      onClick={() => {
                        setSignOutError(false);
                        setIsSigningOut(true);
                        void logout()
                          .catch(() => setSignOutError(true))
                          .finally(() => setIsSigningOut(false));
                      }}
                      type="button"
                    >
                      Sign out
                    </button>
                    {signOutError ? (
                      <p className="px-3 py-2 text-sm text-[var(--status-error-text)]" role="alert">
                        Unable to clear local drafts. Try signing out again.
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </div>
          </div>
          <OfflineIndicator scope={identity} />
        </header>

        <main id="portal-content" data-portal-focus tabIndex={-1} className="px-4 py-6 lg:px-6">
          <ErrorBoundary key={`${identity}:${location.pathname}`}>
            <Suspense fallback={<DataState status="loading" />}><Outlet /></Suspense>
          </ErrorBoundary>
        </main>
      </div>

      <nav aria-label="Quick navigation" style={{ gridTemplateColumns: `repeat(${mobileNavItems.length + Number(hasMore)}, minmax(0, 1fr))` }} className="fixed inset-x-0 bottom-0 z-30 grid border-t border-theme-border bg-theme-sidebar pb-[env(safe-area-inset-bottom)] lg:hidden">
        {mobileNavItems.map((item) => (
          <MobileNavLink key={item.to} item={item} />
        ))}
        {hasMore && <button type="button" onClick={showSidebar} aria-haspopup="dialog" className="flex min-h-16 flex-col items-center justify-center gap-1 text-xs font-medium">
          <Menu className="size-5" aria-hidden="true" /> More
        </button>}
      </nav>
    </div>
  );
}

function ShellBrand({ collapsed, home }: { collapsed: boolean; home: string }) {
  return (
    <Link
      className="flex items-center gap-3 border-b border-theme-border px-3 py-4 hover:bg-theme-card-elevated"
      aria-label="Garrisons Construction Internal Portal"
      to={home}
    >
      <img
        alt=""
        className="h-11 w-11 rounded-md border border-theme-border object-cover"
        src="/brand/logo-mark.png"
      />
      <span className={collapsed ? "sr-only" : "min-w-0"}>
        <span className="block text-sm font-semibold text-theme-link">Garrisons</span>
        <span className="block truncate text-xs text-theme-text-muted">
          Construction Internal Portal
        </span>
      </span>
    </Link>
  );
}

function SidebarNav({ items, collapsed, onNavigate, counts }: {
  items: NavItem[]; collapsed?: boolean; onNavigate?: () => void; counts?: Record<string, number>;
}) {
  const { pathname } = useLocation();
  const activeGroup = resolveScreen(pathname).group;
  const [hidden, setHidden] = useState<Record<string, string>>({});
  const groupId = useId();
  const itemLink = (item: NavItem) => {
    const Icon = item.icon;
    const active = pathname === item.to || (item.id === 'hr-workforce' && pathname === '/hr/employees');
    const count = counts?.[item.id] ?? 0;
    const countText = count > 99 ? '99+' : String(count);
    return (
      <Link key={item.id} to={item.to} onClick={onNavigate}
        aria-current={active ? 'page' : undefined}
        title={collapsed ? (count ? `${item.label}, ${countText} waiting` : item.label) : undefined}
        className={`flex min-h-11 items-center gap-3 rounded-lg px-2 py-2 text-sm font-medium md:min-h-10 ${active
          ? 'bg-theme-nav-active text-theme-nav-active-text'
          : 'text-theme-text-secondary hover:bg-theme-card-elevated'}`}>
        <Icon className="size-5 shrink-0" aria-hidden="true" />
        <span className={collapsed ? 'sr-only' : undefined}>{item.label}</span>
        {count > 0 && (
          <span className={collapsed ? 'sr-only' : 'ml-auto rounded-full bg-[var(--status-warning-bg)] px-2 text-xs font-semibold text-[var(--status-warning-text)]'}>
            {countText}<span className="sr-only"> waiting</span>
          </span>
        )}
      </Link>
    );
  };
  return (
    <nav aria-label="Portal navigation" className="space-y-2 p-3">
      {items.filter((item) => item.id === 'dashboard').map(itemLink)}
      {navigationGroups.map(([group, ids], index) => {
        const links = ids.flatMap((id) => items.filter((item) => item.id === id));
        if (!links.length) return null;
        const id = `${groupId}-${index}`;
        const expanded = collapsed || hidden[group] !== (group === activeGroup ? pathname : '*');
        return (
          <div key={group}>
            {!collapsed && <button type="button" aria-expanded={expanded} aria-controls={id}
              className="flex min-h-11 w-full items-center justify-between gap-2 rounded-lg px-2 text-xs font-semibold text-theme-text-muted md:min-h-10"
              onClick={() => setHidden((previous) => ({ ...previous, [group]: expanded ? group === activeGroup ? pathname : '*' : '' }))}>
              {group}<ChevronDown size={14} aria-hidden="true" className={expanded ? undefined : "-rotate-90"} />
            </button>}
            <div id={id} hidden={!expanded}>{links.map(itemLink)}</div>
          </div>
        );
      })}
    </nav>
  );
}

function MobileNavLink({ item }: { item: NavItem }) {
  const Icon = item.icon;
  return (
    <NavLink
      className={({ isActive }) =>
        `flex min-h-16 flex-col items-center justify-center gap-1 text-xs font-medium ${
          isActive ? 'bg-theme-nav-active text-theme-nav-active-text' : 'text-theme-text-secondary'
        }`
      }
      to={item.to}
    >
      <Icon className="h-5 w-5" />
      <span className="text-center">{item.id === "dashboard" ? "Home" : item.label}</span>
    </NavLink>
  );
}
