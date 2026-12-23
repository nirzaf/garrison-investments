import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';

import type { ShiftListRecord } from '../../api/hr';
import { HRShiftList } from './HRShiftList';
import { defaultChangeDate, matchesShift } from './hrShifts';

const shift: ShiftListRecord = {
  id: '1',
  employee_id: '2',
  calendar_id: '3',
  project_id: null,
  shift_name: 'Main',
  effective_from: '2026-12-01',
  effective_to: '2026-12-31',
  start_time: '07:00:00',
  end_time: '16:00:00',
  assigned_by_id: null,
  created_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
  employee_name: 'Test Worker',
  employee_code: 'W-1',
  project_name: null,
  project_code: null
};
const placed = { ...shift, project_id: '4', project_name: 'North Site', project_code: 'N-1' };

function list(shifts: ShiftListRecord[], canChange = true) {
  return renderToString(
    <QueryClientProvider client={new QueryClient()}>
      <HRShiftList shifts={shifts} canChange={canChange} onChanged={async () => {}} />
    </QueryClientProvider>
  ).replace(/<!-- -->/g, '');
}

describe('HRShiftList', () => {
  it('names the worker and project, and flags a shift with no project', () => {
    expect(list([shift])).toContain('Test Worker (W-1) · Main');
    expect(list([shift])).toContain('No project · not on any site attendance roster');
    expect(list([placed])).toContain('North Site (N-1)');
    expect(list([])).toContain('No shifts yet.');
  });

  it('offers changes only to people who can assign shifts', () => {
    expect(list([shift])).toContain('Change shift');
    expect(list([shift], false)).not.toContain('Change shift');
  });

  it('finds shifts by worker, project or missing project', () => {
    expect(matchesShift(placed, ' north ')).toBe(true);
    expect(matchesShift(placed, 'w-1')).toBe(true);
    expect(matchesShift(placed, 'no project')).toBe(false);
    expect(matchesShift(shift, 'no project')).toBe(true);
  });

  it('starts a change today only while the shift is running', () => {
    expect(defaultChangeDate(shift, '2026-12-23')).toBe('2026-12-23');
    expect(defaultChangeDate(shift, '2026-11-01')).toBe('2026-12-01');
    expect(defaultChangeDate(shift, '2027-01-01')).toBe('2026-12-01');
    expect(defaultChangeDate({ ...shift, effective_to: null }, '2027-01-01')).toBe('2027-01-01');
  });
});
