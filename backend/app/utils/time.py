from datetime import UTC, date, datetime, timedelta
from typing import TypedDict
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.utils.security import utc_now


class BusinessClockSnapshot(TypedDict):
    utc_now: datetime
    business_timezone: str
    business_date: date
    supervisor_update_earliest_date: date


def business_now() -> datetime:
    return utc_now().astimezone(ZoneInfo(get_settings().business_timezone))


def business_today() -> date:
    return business_now().date()


def business_date_at(instant: datetime) -> date:
    """Project a stored event instant onto the configured business calendar."""
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Event timestamps must be timezone-aware.")
    return instant.astimezone(ZoneInfo(get_settings().business_timezone)).date()


def business_clock_snapshot(now_utc: datetime | None = None) -> BusinessClockSnapshot:
    """Return one consistent server-clock reading and the current date policy boundary."""
    instant = now_utc or utc_now()
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("The application clock must be timezone-aware.")
    instant = instant.astimezone(UTC)
    settings = get_settings()
    current_business_date = instant.astimezone(ZoneInfo(settings.business_timezone)).date()
    return {
        "utc_now": instant,
        "business_timezone": settings.business_timezone,
        "business_date": current_business_date,
        "supervisor_update_earliest_date": current_business_date - timedelta(days=1),
    }
