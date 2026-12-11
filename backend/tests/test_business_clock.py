from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.testing import capture_logs

from app.schemas.supervisor_updates import SupervisorUpdateCreateRequest
from app.services.reporting_service import ReportingService
from app.utils.exceptions import AppException
from app.utils.time import business_clock_snapshot, business_date_at


@pytest.mark.parametrize(
    ("timezone", "instant", "expected_date"),
    [
        ("Asia/Qatar", "2026-12-09T21:00:00+00:00", "2026-12-10"),
        ("Asia/Qatar", "2024-02-28T21:00:00+00:00", "2024-02-29"),
        ("Asia/Colombo", "2026-12-09T18:30:00+00:00", "2026-12-10"),
        ("Asia/Kolkata", "2026-12-09T18:30:00+00:00", "2026-12-10"),
        ("Etc/UTC", "2026-12-09T23:59:00+00:00", "2026-12-09"),
        ("America/New_York", "2026-01-01T04:30:00+00:00", "2025-12-31"),
        ("Europe/London", "2026-03-29T00:30:00+00:00", "2026-03-29"),
        ("Asia/Kathmandu", "2026-12-09T18:15:00+00:00", "2026-12-10"),
        ("Pacific/Chatham", "2026-12-09T10:15:00+00:00", "2026-12-10"),
        ("Etc/GMT+12", "2026-12-10T11:59:00+00:00", "2026-12-09"),
    ],
)
def test_business_clock_uses_one_aware_utc_instant_for_supported_offsets(
    timezone: str,
    instant: str,
    expected_date: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.utils.time.get_settings",
        lambda: SimpleNamespace(business_timezone=timezone),
    )
    snapshot = business_clock_snapshot(datetime.fromisoformat(instant))
    assert snapshot["business_timezone"] == timezone
    assert snapshot["business_date"].isoformat() == expected_date
    assert snapshot["utc_now"].tzinfo is UTC
    assert snapshot["supervisor_update_earliest_date"] == (
        snapshot["business_date"] - timedelta(days=1)
    )


def test_business_clock_rejects_a_naive_instant() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        business_clock_snapshot(datetime(2026, 12, 9, 12))


@pytest.mark.parametrize(
    ("timezone", "instant", "expected_date"),
    [
        ("Asia/Qatar", "2026-12-09T21:00:00+00:00", "2026-12-10"),
        ("Asia/Kathmandu", "2026-12-09T18:15:00+00:00", "2026-12-10"),
        ("America/New_York", "2026-01-01T04:30:00+00:00", "2025-12-31"),
    ],
)
def test_stored_event_calendar_date_uses_the_configured_zone(
    timezone: str, instant: str, expected_date: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.utils.time.get_settings",
        lambda: SimpleNamespace(business_timezone=timezone),
    )
    assert business_date_at(datetime.fromisoformat(instant)).isoformat() == expected_date


def test_stored_event_calendar_date_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        business_date_at(datetime(2026, 12, 9, 12))


def test_rejected_supervisor_date_logs_safe_request_and_clock_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    instant = datetime.fromisoformat("2026-12-10T06:00:00+00:00")
    monkeypatch.setattr(
        "app.utils.time.get_settings",
        lambda: SimpleNamespace(business_timezone="Asia/Qatar"),
    )
    monkeypatch.setenv("APP_COMMIT_SHA", "a" * 40)
    payload = SupervisorUpdateCreateRequest(
        project_id=uuid4(),
        update_date=datetime(2026, 12, 7).date(),
        work_location="SENTINEL-CONFIDENTIAL-WORK-LOCATION",
        attendance_count=3,
        progress_notes="SENTINEL-CONFIDENTIAL-PROGRESS",
        required_notes="SENTINEL-CONFIDENTIAL-NOTES",
    )
    # The date guard does not access a repository.
    service = ReportingService(cast(AsyncSession, None))
    from app.observability import bind_log_context, clear_log_context

    monkeypatch.setattr(
        "app.utils.time.utc_now",
        lambda: instant,
    )
    bind_log_context(request_id="req-timezone-date-001")
    try:
        with capture_logs() as events:
            with pytest.raises(AppException) as failure:
                service._validate_previous_date(
                    payload,
                    route_template="/api/v1/supervisor-updates/{update_id}",
                    method="PUT",
                    stored_date=datetime(2026, 12, 9).date(),
                )
    finally:
        clear_log_context()

    assert failure.value.status_code == 409
    assert failure.value.error_code == "PREVIOUS_DATE_UPDATE_UNSUPPORTED"
    assert failure.value.errors == [
        {
            "field": "update_date",
            "message": (
                "The site update date is earlier than the permitted reporting period. "
                "The server business date is 2026-12-10; the earliest permitted date is "
                "2026-12-09 in Asia/Qatar. No draft date or evidence was changed. "
                "If this is a legitimate late completion, contact Operations. "
                "Do not change the date unless it accurately reflects the work."
            ),
        }
    ]
    event = next(item for item in events if item.get("event") == "supervisor_update_date_rejected")
    assert event["request_id"] == "req-timezone-date-001"
    assert event["submitted_reporting_date"] == "2026-12-07"
    assert event["stored_reporting_date"] == "2026-12-09"
    assert event["server_business_date"] == "2026-12-10"
    assert event["earliest_permitted_date"] == "2026-12-09"
    assert event["business_timezone"] == "Asia/Qatar"
    assert event["release_version"] == "a" * 40
    assert all(
        "SENTINEL-CONFIDENTIAL" not in repr(event)
        for event in events
    )
