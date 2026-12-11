import { useSyncExternalStore } from 'react';

export type BusinessClockSnapshot = {
  utc_now: string;
  business_timezone: string;
  business_date: string;
  supervisor_update_earliest_date: string;
};

type ClockAnchor = {
  snapshot: BusinessClockSnapshot;
  utcMilliseconds: number;
  monotonicMilliseconds: number;
};

export type LocalDateTimeConversion =
  | { ok: true; utc: string }
  | { ok: false; reason: 'invalid' | 'ambiguous' | 'nonexistent' };

let clockAnchor: ClockAnchor | null = null;
const clockListeners = new Set<() => void>();

function notifyClockListeners() {
  for (const listener of clockListeners) listener();
}

function isValidTimeZone(timeZone: string) {
  try {
    new Intl.DateTimeFormat('en', { timeZone });
    return true;
  } catch {
    return false;
  }
}

function calendarDateAt(instant: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone
  }).formatToParts(instant);
  const value = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value;
  return `${value('year')}-${value('month')}-${value('day')}`;
}

/**
 * Accept only a coherent clock snapshot from the authenticated server.
 * The device wall clock is never used to establish the business date.
 */
export function setBusinessClock(snapshot: BusinessClockSnapshot) {
  const utcMilliseconds = Date.parse(snapshot.utc_now);
  const utcHasOffset = /(?:Z|[+-]\d{2}:\d{2})$/i.test(snapshot.utc_now);
  const earliestInstant = new Date(`${snapshot.supervisor_update_earliest_date}T00:00:00.000Z`);
  const businessDateInstant = new Date(`${snapshot.business_date}T00:00:00.000Z`);
  if (
    !Number.isFinite(utcMilliseconds) ||
    !utcHasOffset ||
    !isValidTimeZone(snapshot.business_timezone) ||
    calendarDateAt(new Date(utcMilliseconds), snapshot.business_timezone) !== snapshot.business_date ||
    !Number.isFinite(earliestInstant.getTime()) ||
    !Number.isFinite(businessDateInstant.getTime()) ||
    addCalendarDays(snapshot.business_date, -1) !== snapshot.supervisor_update_earliest_date
  ) {
    throw new Error('The server returned an invalid business clock snapshot.');
  }
  // A slower response from an earlier refresh in this session must not move the
  // trusted clock anchor backwards.
  if (clockAnchor && utcMilliseconds < clockAnchor.utcMilliseconds) return;
  clockAnchor = {
    snapshot: { ...snapshot },
    utcMilliseconds,
    monotonicMilliseconds: performance.now()
  };
  notifyClockListeners();
}

export function clearBusinessClock() {
  if (!clockAnchor) return;
  clockAnchor = null;
  notifyClockListeners();
}

export function getBusinessClock(): BusinessClockSnapshot | null {
  return clockAnchor?.snapshot ?? null;
}

export function estimatedBusinessClockInstant() {
  return estimatedServerInstant();
}

export function subscribeBusinessClock(listener: () => void) {
  clockListeners.add(listener);
  return () => clockListeners.delete(listener);
}

export function useBusinessClock() {
  return useSyncExternalStore(subscribeBusinessClock, getBusinessClock, () => null);
}

function estimatedServerInstant() {
  if (!clockAnchor) return null;
  const elapsed = Math.max(0, performance.now() - clockAnchor.monotonicMilliseconds);
  return new Date(clockAnchor.utcMilliseconds + elapsed);
}

export function businessDate(now?: Date, timeZone?: string) {
  if (!now) {
    const serverInstant = estimatedServerInstant();
    if (!serverInstant || !clockAnchor) return '';
    return calendarDateAt(serverInstant, clockAnchor.snapshot.business_timezone);
  }
  const zone =
    timeZone ??
    clockAnchor?.snapshot.business_timezone ??
    import.meta.env.VITE_BUSINESS_TIMEZONE ??
    'Asia/Qatar';
  return calendarDateAt(now, zone);
}

function addCalendarDays(day: string, offset: number) {
  const instant = new Date(`${day}T00:00:00.000Z`);
  if (!Number.isFinite(instant.getTime())) return '';
  instant.setUTCDate(instant.getUTCDate() + offset);
  return instant.toISOString().slice(0, 10);
}

export function supervisorUpdateEarliestDate() {
  if (!clockAnchor) return '';
  return addCalendarDays(businessDate(), -1);
}

export function formatEventTimestamp(value: string | Date, timeZone?: string) {
  const instant = value instanceof Date ? value : new Date(value);
  if (!Number.isFinite(instant.getTime())) return 'Time unavailable';
  const selectedZone =
    timeZone ?? Intl.DateTimeFormat().resolvedOptions().timeZone ?? 'UTC';
  const safeZone = isValidTimeZone(selectedZone) ? selectedZone : 'UTC';
  const formatted = new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
    timeZone: safeZone,
    timeZoneName: 'short'
  }).format(instant);
  return `${formatted} (${safeZone})`;
}

function localDateTimeParts(value: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (!match) return null;
  const parts = match.slice(1).map(Number);
  const [year, month, day, hour, minute] = parts;
  const check = new Date(Date.UTC(year, month - 1, day, hour, minute));
  if (
    check.getUTCFullYear() !== year || check.getUTCMonth() + 1 !== month ||
    check.getUTCDate() !== day || check.getUTCHours() !== hour || check.getUTCMinutes() !== minute
  ) return null;
  return { year, month, day, hour, minute };
}

function zonedDateTimeParts(instant: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat('en-CA-u-nu-latn', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23', timeZone
  }).formatToParts(instant);
  const value = (type: Intl.DateTimeFormatPartTypes) => Number(parts.find((part) => part.type === type)?.value);
  return {
    year: value('year'), month: value('month'), day: value('day'),
    hour: value('hour'), minute: value('minute')
  };
}

/** Convert a datetime-local wall time in an explicit schedule zone to UTC. */
export function localDateTimeToUtc(value: string, timeZone: string): LocalDateTimeConversion {
  const desired = localDateTimeParts(value);
  if (!desired || !isValidTimeZone(timeZone)) return { ok: false, reason: 'invalid' };
  const wallMilliseconds = Date.UTC(
    desired.year, desired.month - 1, desired.day, desired.hour, desired.minute
  );
  const matches: number[] = [];
  const offsets = new Set<number>();
  const twelveHours = 12 * 60 * 60_000;
  for (let delta = -48 * 60 * 60_000; delta <= 48 * 60 * 60_000; delta += twelveHours) {
    const sample = wallMilliseconds + delta;
    const parts = zonedDateTimeParts(new Date(sample), timeZone);
    const localAsUtc = Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute);
    offsets.add(localAsUtc - sample);
  }
  for (const offset of offsets) {
    const candidate = wallMilliseconds - offset;
    const parts = zonedDateTimeParts(new Date(candidate), timeZone);
    if (Object.keys(desired).every((key) =>
      parts[key as keyof typeof parts] === desired[key as keyof typeof desired]
    )) matches.push(candidate);
    if (matches.length > 1) return { ok: false, reason: 'ambiguous' };
  }
  return matches.length === 1
    ? { ok: true, utc: new Date(matches[0]).toISOString() }
    : { ok: false, reason: 'nonexistent' };
}

export function utcToLocalDateTime(value: string | null | undefined, timeZone: string) {
  if (!value || !isValidTimeZone(timeZone)) return '';
  const instant = new Date(value);
  if (!Number.isFinite(instant.getTime())) return '';
  const parts = zonedDateTimeParts(instant, timeZone);
  return `${String(parts.year).padStart(4, '0')}-${String(parts.month).padStart(2, '0')}-` +
    `${String(parts.day).padStart(2, '0')}T${String(parts.hour).padStart(2, '0')}:` +
    `${String(parts.minute).padStart(2, '0')}`;
}
