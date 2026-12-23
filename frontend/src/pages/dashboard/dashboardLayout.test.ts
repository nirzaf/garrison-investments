import { describe, expect, it } from 'vitest';

import type { DashboardSummary } from '../../api/dashboard';
import { greeting, headlineMetrics, quickCreateActions, siteStatusMetrics } from './dashboardLayout';

const summary: DashboardSummary = {
  active_projects: 4,
  pending_reports: 3,
  approved_reports: 20,
  pending_documents: 2,
  unread_notifications: 5,
  recent_activity: [],
  recent_activity_items: [],
  approvals_waiting: 6,
  approvals_overdue: 2,
  site_operations: {
    confirmed_progress: 9,
    progress_awaiting_review: 1,
    material_requests_awaiting_review: 2,
    registrations_awaiting_review: 0,
    confirmed_registrations: 11,
    confirmed_present_today: 14
  }
};
const destinations = {
  approvals: '/approvals', reports: '/reports/daily', projects: '/projects',
  documents: '/documents', materials: '/materials', supervisorUpdates: '/reports/supervisor-update'
};

describe('dashboard layout', () => {
  it('leads approvers with their own waiting and overdue counts', () => {
    const { headline, more } = headlineMetrics(summary, destinations, true);
    expect(headline.map((metric) => [metric.label, metric.value])).toEqual([
      ['Waiting on you', 6], ['Overdue', 2], ['Reports awaiting approval', 3]
    ]);
    expect(headline[0].to).toBe('/approvals?tab=workflow');
    expect(headline[1]).toMatchObject({ tone: 'danger', to: '/approvals?tab=workflow&overdue=true' });
    expect(more.map((metric) => metric.id)).toEqual(['active-projects', 'pending-documents', 'unread-alerts']);
  });

  it('never shows history-only totals', () => {
    const { headline, more } = headlineMetrics(summary, destinations, false);
    const labels = [...headline, ...more, ...siteStatusMetrics(summary.site_operations!, destinations)]
      .map((metric) => metric.label);
    expect(headline).toHaveLength(3);
    expect(labels).not.toContain('Approved reports');
    expect(labels.some((label) => /inventory registrations/i.test(label))).toBe(false);
  });

  it('falls back to project counts when the summary has no approval counts', () => {
    const { headline } = headlineMetrics({ ...summary, approvals_waiting: null }, destinations, true);
    expect(headline[0].id).toBe('active-projects');
    expect(headline[1].to).toBe('/approvals?tab=reports');
  });

  it('names the thing each quick create button starts, four at most', () => {
    expect(quickCreateActions({
      role: 'site_supervisor', permissions: ['reports:submit'],
      destinations: { ...destinations, reports: '/reports/supervisor-update' }
    }).map((action) => action.label)).toEqual(['New site update', 'New material request']);
    expect(quickCreateActions({
      role: 'group_project_manager', permissions: ['reports:submit', 'inventory:manage', 'projects:manage'],
      destinations
    }).map((action) => action.label)).toEqual(['New daily report', 'New material request', 'New project']);
    expect(quickCreateActions({
      role: 'administrative_executive', permissions: ['inventory:manage'], destinations
    }).map((action) => action.label)).not.toContain('New material request');
    expect(quickCreateActions({ role: 'hr_manager', permissions: [], destinations: {} })).toEqual([]);
  });

  it('greets by first name and time of day', () => {
    expect(greeting('Fazrin Example', new Date('2026-12-11T06:00:00Z'), 'Asia/Qatar')).toBe('Good morning, Fazrin');
    expect(greeting(undefined, new Date('2026-12-11T06:00:00Z'), 'America/Los_Angeles')).toBe('Good evening');
  });
});
