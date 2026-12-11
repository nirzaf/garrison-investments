import { describe, expect, it } from 'vitest';

import { approvalStatusLabel, pageRangeText, reportStatusLabel } from './approvalLabels';

describe('approval labels', () => {
  it('names the material request step that is waiting', () => {
    expect(approvalStatusLabel({ status: 'pending', step_order: 3, submission_revision: 1 }).label)
      .toBe('Pending Operations approval');
    expect(approvalStatusLabel({ status: 'pending', step_order: 1, submission_revision: null }))
      .toEqual({ label: 'Waiting for a decision', tone: 'warning' });
  });

  it('turns raw statuses into plain words', () => {
    expect(approvalStatusLabel({ status: 'approved' })).toEqual({ label: 'Approved', tone: 'success' });
    expect(approvalStatusLabel({ status: 'on_hold' }).label).toBe('On hold');
    expect(reportStatusLabel('submitted').label).toBe('Waiting for approval');
  });

  it('describes the visible page range', () => {
    expect(pageRangeText(0, 20, 57)).toBe('Showing 1–20 of 57');
    expect(pageRangeText(40, 17, 57)).toBe('Showing 41–57 of 57');
    expect(pageRangeText(0, 0, 0)).toBe('');
  });
});
