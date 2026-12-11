import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  businessDate,
  clearBusinessClock,
  formatEventTimestamp,
  localDateTimeToUtc,
  setBusinessClock,
  supervisorUpdateEarliestDate,
  utcToLocalDateTime
} from './businessDate';

describe('businessDate', () => {
  it('uses the requested business day without modifying the source instant', () => {
    const instant = new Date('2026-05-30T22:15:00Z');
    expect(businessDate(instant, 'Asia/Qatar')).toBe('2026-05-31');
    expect(businessDate(instant, 'Etc/UTC')).toBe('2026-05-30');
    expect(instant.toISOString()).toBe('2026-05-30T22:15:00.000Z');
  });

  it('does not invent a business date from the browser clock before server sync', () => {
    clearBusinessClock();
    expect(businessDate()).toBe('');
  });

  it('uses the server instant rather than an incorrect device wall clock', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2034-07-20T11:30:00Z'));
    let monotonic = 500;
    vi.spyOn(performance, 'now').mockImplementation(() => monotonic);
    setBusinessClock({
      utc_now: '2026-12-09T20:59:00Z',
      business_timezone: 'Asia/Qatar',
      business_date: '2026-12-09',
      supervisor_update_earliest_date: '2026-12-08'
    });
    expect(businessDate()).toBe('2026-12-09');
    expect(supervisorUpdateEarliestDate()).toBe('2026-12-08');
    monotonic += 60_000;
    expect(businessDate()).toBe('2026-12-10');
    expect(supervisorUpdateEarliestDate()).toBe('2026-12-09');
    setBusinessClock({
      utc_now: '2026-12-09T20:58:00Z',
      business_timezone: 'Asia/Qatar',
      business_date: '2026-12-09',
      supervisor_update_earliest_date: '2026-12-08'
    });
    expect(businessDate()).toBe('2026-12-10');
  });

  it('formats event instants in an explicit timezone and labels that zone', () => {
    const instant = '2026-12-09T21:00:00Z';
    expect(formatEventTimestamp(instant, 'Asia/Kathmandu')).toContain('Asia/Kathmandu');
    expect(formatEventTimestamp(instant, 'Asia/Kathmandu')).toContain('02:45:00');
    expect(formatEventTimestamp(instant, 'America/New_York')).toContain('America/New_York');
    expect(formatEventTimestamp('not a timestamp', 'UTC')).toBe('Time unavailable');
  });

  it.each([
    ['Asia/Qatar', '2026-12-09T12:00', '2026-12-09T09:00:00.000Z'],
    ['Asia/Colombo', '2026-12-09T12:00', '2026-12-09T06:30:00.000Z'],
    ['Asia/Kolkata', '2026-12-09T12:00', '2026-12-09T06:30:00.000Z'],
    ['Asia/Kathmandu', '2026-12-09T12:00', '2026-12-09T06:15:00.000Z'],
    ['Pacific/Kiritimati', '2026-12-10T01:00', '2026-12-09T11:00:00.000Z'],
    ['Etc/GMT+12', '2026-12-09T12:00', '2026-12-10T00:00:00.000Z']
  ])('converts a wall time in %s without consulting the device timezone', (zone, local, utc) => {
    const result = localDateTimeToUtc(local, zone);
    expect(result).toEqual({ ok: true, utc });
    expect(utcToLocalDateTime(utc, zone)).toBe(local);
  });

  it('rejects nonexistent and repeated local times at daylight-saving transitions', () => {
    expect(localDateTimeToUtc('2026-03-29T01:30', 'Europe/London'))
      .toEqual({ ok: false, reason: 'nonexistent' });
    expect(localDateTimeToUtc('2026-10-25T01:30', 'Europe/London'))
      .toEqual({ ok: false, reason: 'ambiguous' });
    expect(localDateTimeToUtc('2026-03-08T02:30', 'America/New_York'))
      .toEqual({ ok: false, reason: 'nonexistent' });
  });

  it('rejects a clock snapshot without an explicit UTC offset or matching server boundary', () => {
    expect(() => setBusinessClock({
      utc_now: '2026-12-09T12:00:00',
      business_timezone: 'Asia/Qatar',
      business_date: '2026-12-09',
      supervisor_update_earliest_date: '2026-12-08'
    })).toThrow('invalid business clock snapshot');
    expect(() => setBusinessClock({
      utc_now: '2026-12-09T12:00:00Z',
      business_timezone: 'Asia/Qatar',
      business_date: '2026-12-09',
      supervisor_update_earliest_date: '2026-12-01'
    })).toThrow('invalid business clock snapshot');
  });

  it('keeps leap-day validation boundaries as calendar dates', () => {
    setBusinessClock({
      utc_now: '2024-02-29T21:00:00Z',
      business_timezone: 'Asia/Qatar',
      business_date: '2024-03-01',
      supervisor_update_earliest_date: '2024-02-29'
    });
    expect(supervisorUpdateEarliestDate()).toBe('2024-02-29');
  });
});

afterEach(() => {
  clearBusinessClock();
  vi.useRealTimers();
  vi.restoreAllMocks();
});
