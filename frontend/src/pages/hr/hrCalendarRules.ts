export const WEEKDAYS = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'] as const;
export type Weekday = (typeof WEEKDAYS)[number];

export type CalendarRules = { days: string[]; hours: number; timezone: string };

type CountryDefault = CalendarRules & { country: string; weeklyHours: number; days: Weekday[] };

// Starting points only. HR can change every value before the calendar is reviewed.
// Sources and limits: docs/HR_WORKFORCE.md#rest-days-and-the-last-working-day
export const COUNTRY_DEFAULTS: CountryDefault[] = [
  {
    country: 'Sri Lanka',
    days: ['MON', 'TUE', 'WED', 'THU', 'FRI'],
    hours: 8,
    weeklyHours: 45,
    timezone: 'Asia/Colombo'
  },
  {
    country: 'Maldives',
    days: ['MON', 'TUE', 'WED', 'THU', 'SAT', 'SUN'],
    hours: 8,
    weeklyHours: 48,
    timezone: 'Indian/Maldives'
  }
];

export function calendarWarnings({ days, hours, timezone }: CalendarRules): string[] {
  const country = COUNTRY_DEFAULTS.find((item) => item.timezone === timezone);
  const warnings: string[] = [];
  if (days.length === 7)
    warnings.push(
      'No weekly rest day is set. Employees in Sri Lanka and the Maldives are entitled to weekly rest.'
    );
  else if (country?.country === 'Sri Lanka' && days.length > 5)
    warnings.push(
      'Shop and office employees in Sri Lanka get one and a half rest days a week. For construction and other Wages Board trades, check the weekly holiday set by the Board.'
    );
  const weekly = days.length * hours;
  if (country && weekly > country.weeklyHours)
    warnings.push(
      `${weekly} scheduled hours a week is above the usual ${country.weeklyHours}-hour limit for ${country.country}.`
    );
  return warnings;
}
