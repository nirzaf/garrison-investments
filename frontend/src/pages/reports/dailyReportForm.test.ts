import { describe, expect, it } from 'vitest';

import { isLateReportDate, lateReasonError, LATE_REASON_MIN } from './dailyReportForm';

const today = '2026-12-12';

describe('late daily reports', () => {
  it('treats only dates before today as late', () => {
    expect(isLateReportDate('2026-12-11', today)).toBe(true);
    expect(isLateReportDate(today, today)).toBe(false);
    expect(isLateReportDate('2026-12-13', today)).toBe(false);
    expect(isLateReportDate('', today)).toBe(false);
  });

  it('asks for a reason of the length the server accepts', () => {
    expect(lateReasonError({ report_date: '2026-12-10', late_reason: '' }, today)).toMatch(/why this report is late/);
    expect(lateReasonError({ report_date: '2026-12-10', late_reason: '   short   ' }, today)).not.toBeNull();
    expect(lateReasonError({ report_date: '2026-12-10', late_reason: 'x'.repeat(LATE_REASON_MIN) }, today)).toBeNull();
  });

  it('never asks for a reason on a report dated today', () => {
    expect(lateReasonError({ report_date: today, late_reason: '' }, today)).toBeNull();
  });
});
