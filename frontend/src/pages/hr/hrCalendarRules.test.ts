import { describe, expect, it } from 'vitest';

import { calendarWarnings, COUNTRY_DEFAULTS } from './hrCalendarRules';

describe('calendarWarnings', () => {
  it.each(COUNTRY_DEFAULTS)('accepts the $country defaults', (defaults) => {
    expect(calendarWarnings(defaults)).toEqual([]);
  });

  it('warns about a week without rest in either country', () => {
    const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'];
    const warnings = calendarWarnings({ days, hours: 8, timezone: 'Indian/Maldives' });
    expect(warnings[0]).toContain('No weekly rest day is set.');
    expect(warnings[1]).toContain('56 scheduled hours a week is above the usual 48-hour limit');
  });

  it('points a six-day Sri Lankan week to the Wages Board', () => {
    const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
    const warnings = calendarWarnings({ days, hours: 7.5, timezone: 'Asia/Colombo' });
    expect(warnings).toHaveLength(1);
    expect(warnings[0]).toContain('Wages Board');
  });

  it('does not apply either country to another timezone', () => {
    const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
    expect(calendarWarnings({ days, hours: 10, timezone: 'Asia/Qatar' })).toEqual([]);
  });
});
