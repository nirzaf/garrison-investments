from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BirthdayItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)


class BirthdayPageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[BirthdayItem]
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)


class AnniversaryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    completed_years: int = Field(ge=1)


class AnniversaryPageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AnniversaryItem]
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)


class SiteOperationsSummary(BaseModel):
    confirmed_progress: int
    progress_awaiting_review: int
    material_requests_awaiting_review: int
    registrations_awaiting_review: int
    confirmed_registrations: int
    confirmed_present_today: int


class DashboardSummaryResponse(BaseModel):
    active_projects: int
    pending_reports: int
    approved_reports: int
    pending_documents: int
    unread_notifications: int
    recent_activity: list[str]
    recent_activity_items: list["RecentActivityItem"] = Field(
        default_factory=list,
        description="The same recent reports as recent_activity, with a record id to link to.",
    )
    approvals_waiting: int | None = Field(
        default=None,
        description="Open approvals in the actor's inbox. Null when the actor cannot approve.",
    )
    approvals_overdue: int | None = Field(
        default=None,
        description="Open approvals in the actor's inbox past their due time.",
    )
    site_operations: SiteOperationsSummary | None = None


class RecentActivityItem(BaseModel):
    entity_type: Literal["daily_report"]
    entity_id: UUID
    label: str
    status: str
    project_name: str | None = None
    actor_name: str | None = None
    occurred_at: datetime


DashboardSummaryResponse.model_rebuild()
