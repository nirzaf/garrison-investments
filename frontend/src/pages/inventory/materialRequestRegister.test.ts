import { describe, expect, it } from 'vitest';

import {
  activeRegisterFilterCount,
  emptyRegisterFilters,
  materialStatusLabel,
  registerFilterParams,
  requiredByText
} from './materialRequestRegister';

describe('material request register helpers', () => {
  it('gives every workflow status a plain label', () => {
    expect(materialStatusLabel('pending_gpm')).toEqual({
      label: 'Waiting for project manager', tone: 'warning'
    });
    expect(materialStatusLabel('issued').tone).toBe('success');
    expect(materialStatusLabel('returned').tone).toBe('danger');
    expect(materialStatusLabel('new_state')).toEqual({ label: 'New state', tone: 'neutral' });
  });

  it('sends a status group or one status, never both', () => {
    expect(registerFilterParams({ ...emptyRegisterFilters, status: 'open' }))
      .toEqual({ status_group: 'open' });
    expect(registerFilterParams({ ...emptyRegisterFilters, status: 'returned' }))
      .toEqual({ status: 'returned' });
  });

  it('drops empty and unknown values and trims the search', () => {
    expect(registerFilterParams({
      ...emptyRegisterFilters, search: '  MR-0042 ', urgency: 'someday', projectId: 'p-1'
    })).toEqual({ search: 'MR-0042', project_id: 'p-1' });
    expect(registerFilterParams(emptyRegisterFilters)).toEqual({});
    expect(activeRegisterFilterCount({ ...emptyRegisterFilters, search: '  ' })).toBe(0);
    expect(activeRegisterFilterCount({
      ...emptyRegisterFilters, urgency: 'critical', projectId: 'p-1'
    })).toBe(2);
  });

  it('says when a request is needed against the business date', () => {
    expect(requiredByText(null, '2026-12-11')).toBeUndefined();
    expect(requiredByText('2026-12-11', '2026-12-11')).toBe('Needed today');
    expect(requiredByText('2026-12-20', '2026-12-11')).toBe('Needed by 2026-12-20');
    expect(requiredByText('2026-12-01', '2026-12-11')).toBe('Needed by 2026-12-01 (date passed)');
  });
});
