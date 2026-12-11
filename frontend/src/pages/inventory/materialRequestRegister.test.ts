import { describe, expect, it } from 'vitest';

import { materialStatusLabel, requiredByText } from './materialRequestRegister';

describe('material request register helpers', () => {
  it('gives every workflow status a plain label', () => {
    expect(materialStatusLabel('pending_gpm')).toEqual({
      label: 'Waiting for project manager', tone: 'warning'
    });
    expect(materialStatusLabel('issued').tone).toBe('success');
    expect(materialStatusLabel('returned').tone).toBe('danger');
    expect(materialStatusLabel('new_state')).toEqual({ label: 'New state', tone: 'neutral' });
  });

  it('says when a request is needed against the business date', () => {
    expect(requiredByText(null, '2026-12-11')).toBeUndefined();
    expect(requiredByText('2026-12-11', '2026-12-11')).toBe('Needed today');
    expect(requiredByText('2026-12-20', '2026-12-11')).toBe('Needed by 2026-12-20');
    expect(requiredByText('2026-12-01', '2026-12-11')).toBe('Needed by 2026-12-01 (date passed)');
  });
});
