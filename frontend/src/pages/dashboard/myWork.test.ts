import { describe, expect, it } from 'vitest';

import { buildMyWorkItems, requestTypeLabel } from './myWork';

const now = new Date('2026-12-11T09:00:00Z');

describe('buildMyWorkItems', () => {
  it('puts overdue decisions first, then returned work, drafts and alerts', () => {
    const items = buildMyWorkItems({
      now,
      approvals: [
        { id: 'a-later', title: 'MR-0002', request_type: 'material_request', due_at: '2026-12-12T09:00:00Z' },
        { id: 'a-late', title: 'MR-0001', request_type: 'material_request', due_at: '2026-12-10T09:00:00Z' }
      ],
      returnedUpdates: [{ id: 'u-1', update_date: '2026-12-10', status: 'returned' }],
      localWork: [{
        id: 'site-update', kind: 'site-update', title: 'Site update draft',
        detail: 'Has photos waiting to upload', to: '/reports/supervisor-update', attention: true
      }],
      alerts: [{
        notification: { id: 'n-1', title: 'Leave request', is_read: false, created_at: '2026-12-11T08:00:00Z' },
        to: '/hr/leave?requestId=1'
      }]
    });
    expect(items.map((item) => item.id)).toEqual([
      'approval:a-late', 'approval:a-later', 'site-update:u-1', 'local:site-update', 'alert:n-1'
    ]);
    expect(items[0]).toMatchObject({ badge: 'Overdue', tone: 'danger',
      to: '/approvals?tab=workflow&approvalId=a-late' });
    expect(items[1].badge).toBeUndefined();
    expect(items[2].to).toBe('/reports/supervisor-update?updateId=u-1');
  });

  it('leaves out read alerts and updates that are no longer returned', () => {
    expect(buildMyWorkItems({
      now,
      returnedUpdates: [{ id: 'u-2', update_date: '2026-12-09', status: 'pending_qs' }],
      alerts: [{
        notification: { id: 'n-2', title: 'Done', is_read: true, created_at: '2026-12-11T08:00:00Z' },
        to: '/approvals'
      }]
    })).toEqual([]);
  });

  it('lists the newest unread alert first', () => {
    const items = buildMyWorkItems({
      now,
      alerts: ['2026-12-01T00:00:00Z', '2026-12-10T00:00:00Z'].map((created_at, index) => ({
        notification: { id: `n-${index}`, title: `Alert ${index}`, is_read: false, created_at },
        to: '/notifications'
      }))
    });
    expect(items.map((item) => item.id)).toEqual(['alert:n-1', 'alert:n-0']);
  });

  it('names approval types in plain words', () => {
    expect(requestTypeLabel('material_request')).toBe('Material request');
    expect(requestTypeLabel('role_change')).toBe('Role change');
    expect(requestTypeLabel('new_kind_of_request')).toBe('New kind of request');
  });
});
