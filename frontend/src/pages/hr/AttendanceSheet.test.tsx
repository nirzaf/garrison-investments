import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';

import type { SiteAttendanceCompleteness } from '../../api/siteAttendance';
import { EmptySheetNotice } from './AttendanceSheet';

const none: SiteAttendanceCompleteness = {
  expected_workers: 0,
  recorded_workers: 0,
  missing_workers: 0,
  confirmed_workers: 0,
  unresolved_workers: 0,
  rest_day_workers: 0,
  is_complete: false,
  empty_roster: true,
  items: []
};

function notice(
  counts?: Partial<SiteAttendanceCompleteness>,
  options: { searching?: boolean; laterPage?: boolean } = {}
) {
  return renderToString(
    <EmptySheetNotice
      counts={counts && { ...none, ...counts }}
      workDate="2026-12-23"
      searching={options.searching ?? false}
      laterPage={options.laterPage ?? false}
    />
  )
    .replace(/<!-- -->/g, '')
    .replace(/<[^>]+>/g, '');
}

describe('EmptySheetNotice', () => {
  it.each([false, true])('reports an empty roster as incomplete (searching: %s)', (searching) => {
    const text = notice({}, { searching });
    expect(text).toContain('No workers are rostered for this project on 2026-12-23.');
    expect(text).toContain('This does not mean attendance is complete.');
    expect(text).toContain('ask HR to allocate their shift to this project');
    expect(text).not.toContain('outstanding');
  });

  it('separates records HR must resolve from an empty roster', () => {
    const text = notice({ empty_roster: false, unresolved_workers: 2 });
    expect(text).toContain('No workers can be marked for this project on 2026-12-23.');
    expect(text).toContain('conflicting assignments');
    expect(text).not.toContain('No workers are rostered');
  });

  it('reports recorded workers only when every expected worker has an entry', () => {
    const recorded = { empty_roster: false, expected_workers: 3 };
    expect(notice({ ...recorded, recorded_workers: 3 })).toContain(
      'Attendance is recorded for every rostered worker (3).'
    );
    const missing = notice({ ...recorded, recorded_workers: 1, missing_workers: 2 });
    expect(missing).toContain('Expected workers who cannot be marked here: 2.');
    expect(missing).not.toContain('every rostered worker');
  });

  it('explains a rest day instead of asking HR to fix the roster', () => {
    const text = notice({ empty_roster: false, rest_day_workers: 4 });
    expect(text).toContain('No attendance is due on 2026-12-23.');
    expect(text).toContain('scheduled rest day or holiday: 4. Mark them only if they worked.');
    expect(text).not.toContain('ask HR');
    // Records HR must fix still come first.
    expect(
      notice({ empty_roster: false, rest_day_workers: 4, unresolved_workers: 1 })
    ).toContain('No workers can be marked');
  });

  it('does not claim completion when the counts are unavailable', () => {
    expect(notice()).toContain('Refresh the roster to check whether attendance is complete.');
  });

  it('keeps the search and paging messages for a populated roster', () => {
    const populated = { empty_roster: false, expected_workers: 25, missing_workers: 25 };
    expect(notice(populated, { searching: true })).toContain('No matching outstanding workers.');
    expect(notice(populated, { laterPage: true })).toContain('No further workers.');
  });
});
