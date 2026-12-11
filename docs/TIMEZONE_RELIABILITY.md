# Timezone reliability

Garrisons distinguishes a calendar date from an event instant. A project work
date, attendance work date, leave date, or reporting date is a calendar value
serialized as ISO `YYYY-MM-DD`; it must not be converted through UTC or shifted
when a user travels. An event such as a submission, decision, check-in, or
notification is an instant stored as an aware UTC timestamp.

## Authoritative business clock

`GET /api/v1/auth/business-clock` is available to an authenticated portal
session. It returns the server UTC instant, the validated IANA
`BUSINESS_TIMEZONE`, the current business date, and the earliest date accepted
for a new or editable supervisor update. The server derives all of these from
one clock reading. `BUSINESS_TIMEZONE` is validated at application startup;
invalid or host-local timezone aliases fail configuration rather than silently
using the machine timezone.

The browser keeps the last authenticated server instant and advances it with a
monotonic timer. It refreshes the snapshot on reconnect, page resume, return to
the visible tab, and periodically while signed in. If it has no server snapshot,
the date helper returns no business date rather than inventing one from the
device clock. The server remains authoritative on every write.

Supervisor update dates retain the existing policy: new dates earlier than the
previous business-calendar day are rejected. The rejection includes the
earliest permitted calendar date and timezone, identifies `update_date`, and
does not change the saved date. The form refreshes the clock after this conflict,
preserves local fields and evidence, marks the field, and stops repeating the
same invalid autosave until the date changes. It does not rewrite a date to make
the request pass. A legitimate older date still needs an approved late-
completion process; this implementation does not create one.

## Display and local-time input

Event timestamps are rendered in the browser's configured display timezone and
include both the timezone abbreviation and IANA identifier. A user who changes
their device/browser timezone sees a different display of the same stored
instant; the underlying event and all date-only fields remain unchanged.

Attendance wall-clock entries use the published work calendar's timezone for
the employee and work date. Interview scheduling uses the configured business
timezone and names that timezone beside the input. Both paths convert the
entered wall time to a UTC instant explicitly. Nonexistent or repeated local
times during daylight-saving transitions are rejected with field guidance
instead of being guessed by the browser. Quarter-hour and half-hour offsets are
handled without relying on the device timezone.

## Workers, storage, and compatibility

Celery Beat remains scheduled in UTC. Date-based worker decisions use the
business clock or the owning published calendar according to the existing
workflow; absolute expiry and elapsed-time checks remain UTC instants. Docker
passes the same `BUSINESS_TIMEZONE` to the API and worker processes and passes
it to the frontend build for display-only fallback behavior.

No database migration or historical date conversion is required. Existing
`DateTime(timezone=True)` columns and UTC event records remain intact. The
authenticated clock response is additive. API, CLI, PDF, import, and export
calendar fields retain their existing ISO date meanings.

## Verification boundary

Synthetic tests cover Qatar, Sri Lanka, India, UTC, New York, London,
Kathmandu, Chatham's quarter-hour offset, UTC+14 and UTC-12; server-clock
midnight rollover; invalid timezone configuration; device-clock mismatch; and
daylight-saving gaps and repeats. The supervisor draft browser regression uses
a Pacific/Kiritimati browser timezone while checking the server-dated form.
These checks do not reconstruct the exact rejected date in the WAT-0004
production request. The original request body was not recorded, and no
production records or configuration were accessed or changed for this work.
