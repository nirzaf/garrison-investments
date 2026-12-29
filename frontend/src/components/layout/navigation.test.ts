import { describe, expect, it } from 'vitest';
import { preferredNavigation, preferredPortalHome, resolveScreen, safeReturnPath, visibleNavigation } from './navigation';

describe('portal navigation', () => {
  it('prioritizes Site Workforce for admins only when the server grants access', () => {
    const role = 'administrative_executive';
    const quick = (permissions: string[]) =>
      preferredNavigation(role, visibleNavigation(permissions, role)).map(({ id }) => id);
    expect(quick([])).not.toContain('hr-workforce');
    expect(quick(['hr:site_workers:read']).slice(0, 2)).toEqual(['hr-workforce', 'my-hr']);
    expect(safeReturnPath('/hr?tab=site&token=private')).toBe('/hr?tab=site');
  });

  it('preserves exact routes and keeps restricted navigation out of the quick links', () => {
    const items = visibleNavigation([], 'site_supervisor');
    expect(items.some(({ id }) => id === 'site-attendance')).toBe(true);
    expect(items.some(({ id }) => id === 'finance')).toBe(false);
    expect(preferredNavigation('site_supervisor', items)[0]?.id).toBe('site-attendance');
    expect(resolveScreen('/hr/site-attendance').title).toBe('Site attendance');
    expect(resolveScreen('/hr/cases').title).toBe('Employee relations');
    expect(resolveScreen('/unknown').title).toBe('Not found');
  });

  it('shows site progress verification to a QS with the existing submit grant', () => {
    const reviewEntry = (permissions: string[], role: string) =>
      visibleNavigation(permissions, role).find((item) => item.id === 'supervisor-updates');
    expect(reviewEntry(['reports:submit'], 'quantity_surveyor')).toMatchObject({
      label: 'Site Progress Verification', to: '/reports/supervisor-update'
    });
    expect(reviewEntry([], 'quantity_surveyor')).toBeUndefined();
    expect(reviewEntry(['reports:submit'], 'site_supervisor')).toBeUndefined();
    expect(reviewEntry(['reports:view'], 'mep_project_manager')?.label).toBe('Supervisor updates');
  });

  it('shows only the dedicated catalogue workspace to a catalogue manager', () => {
    const permissions = ['inventory:catalogue:read', 'inventory:catalogue:manage'];
    const items = visibleNavigation(permissions, 'inventory_catalogue_manager');
    expect(items).toEqual([expect.objectContaining({
      id: 'inventory-catalogue', label: 'Inventory Catalogue', to: '/inventory/catalogue'
    })]);
    expect(preferredNavigation('inventory_catalogue_manager', items)).toEqual(items);
    expect(preferredPortalHome('inventory_catalogue_manager', items)).toBe('/inventory/catalogue');
  });

  it('keeps Dashboard as home when the role can access it', () => {
    const items = visibleNavigation(['dashboard:company'], 'managing_director');
    expect(preferredPortalHome('managing_director', items)).toBe('/dashboard');
  });

  it.each(['//example.org', '/login', '/hr/%2e%2e/dashboard', '/finance#token', '/\\evil.test'])(
    'rejects an unsafe return target %s', (value) => expect(safeReturnPath(value)).toBe('/dashboard')
  );

  it('retains supported workflow IDs and drops duplicate, invalid and private query parameters', () => {
    const id = '550e8400-e29b-41d4-a716-446655440000';
    expect(safeReturnPath(`/approvals?approvalId=${id}&tab=reports&token=private`))
      .toBe(`/approvals?approvalId=${id}&tab=reports`);
    expect(safeReturnPath('/finance?invoiceId=invalid&invoiceId=second')).toBe('/finance');
    expect(safeReturnPath(`/projects?projectId=${id}&view=team&returnTo=https://example.com`))
      .toBe(`/projects?projectId=${id}`);
    expect(safeReturnPath(`/projects?projectId=${id}&projectId=${id}`)).toBe('/projects');
    expect(safeReturnPath('/projects?projectId=invalid')).toBe('/projects');
  });
});
