from datetime import date
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.hr import EmploymentCategory, ShiftAssignmentListItem


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TradeInput(Input):
    code: str = Field(pattern=r"^[A-Z0-9_-]{1,40}$")
    title: str = Field(min_length=2, max_length=160)
    headcount_limit: int = Field(ge=1, le=100000, default=1)


class TradeEdit(Input):
    title: str = Field(min_length=2, max_length=160)
    is_active: bool
    headcount_limit: int = Field(ge=1, le=100000)
    expected_updated_at: AwareDatetime


class Trade(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    code: str
    is_active: bool
    headcount_limit: int
    updated_at: AwareDatetime


class SiteAllocation(Input):
    project_id: UUID
    calendar_id: UUID
    effective_from: date
    effective_to: date | None = None
    shift_name: str = Field(min_length=1, max_length=80, default="Day shift")


class SiteSalary(Input):
    base_salary: str = Field(pattern=r"^[0-9]{1,16}(\.[0-9]{1,2})?$")
    currency: str = Field(pattern="^[A-Z]{3}$")
    pay_frequency: Literal["monthly", "biweekly", "weekly", "daily"]

    @model_validator(mode="after")
    def positive(self) -> Self:
        if Decimal(self.base_salary) <= 0:
            raise ValueError("Enter a positive salary.")
        return self


class SalaryChange(SiteSalary):
    effective_from: date


class SiteIdentity(Input):
    passport_number: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 -]{2,63}$")
    passport_country: str = Field(pattern="^[A-Z]{2}$")
    passport_expiry: date | None = None
    nationality: str | None = Field(default=None, max_length=80)
    remarks: str | None = Field(default=None, max_length=1000)


class WorkerRegistration(SiteIdentity, SiteSalary):
    employee_code: str | None = Field(default=None, pattern=r"^[A-Z0-9][A-Z0-9_-]{0,39}$")
    full_name: str = Field(min_length=1, max_length=120)
    category_id: UUID
    join_date: date
    employment_category: EmploymentCategory
    employment_status: Literal["active", "on_probation"]
    mobile: str | None = Field(default=None, max_length=32)
    allocation: SiteAllocation | None = None


class WorkerEdit(Input):
    expected_revision: int = Field(ge=1)
    category_id: UUID
    mobile: str | None = Field(default=None, max_length=32)
    identity: SiteIdentity | None = None


class WorkerRecord(BaseModel):
    id: UUID
    employee_code: str
    full_name: str
    category_id: UUID | None
    category: str | None
    join_date: date | None
    employment_status: str
    employment_category: str
    mobile: str | None
    record_revision: int


class WorkerPage(BaseModel):
    items: list[WorkerRecord]
    total: int


class WorkerProfile(WorkerRecord):
    shifts: list[ShiftAssignmentListItem]


class SiteOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str


class SiteSchedule(SiteOption):
    project_id: UUID | None
    effective_from: date
    effective_to: date
    daily_hours: Decimal


class AllocationOptions(BaseModel):
    projects: list[SiteOption]
    calendars: list[SiteSchedule]


class SalaryRow(BaseModel):
    id: UUID
    employee_code: str
    full_name: str
    effective_from: date
    pay_frequency: str
    currency: str
    base_salary: str
    approval_status: str
    can_decide: bool


class SalaryPage(BaseModel):
    items: list[SalaryRow]
    total: int


class WorkbookResult(BaseModel):
    count: int
    applied: bool


class WorkforceFilter(BaseModel):
    start: date
    end: date
    project_id: UUID | None = None
    project: str | None = Field(default=None, max_length=160)
    category: str | None = Field(default=None, max_length=160)
    employment_status: str | None = Field(default=None, max_length=30)
    attendance_status: str | None = Field(default=None, max_length=30)
    supervisor: str | None = Field(default=None, max_length=120)
    worker: str | None = Field(default=None, max_length=120)
    review_status: str | None = Field(default=None, max_length=30)


class WorkforceDay(BaseModel):
    day: date
    project_id: UUID
    project: str
    employee_code: str
    name: str
    category: str
    employment_status: str
    attendance_status: str
    hours: Decimal
    supervisor: str | None
    stage: str
    entry_id: UUID | None
    moved: bool = False


class WorkforceSummary(BaseModel):
    expected: int
    present: int
    absent: int
    missing: int
    leave: int
    off_day: int
    confirmed: int
    submitted: int
    hours: Decimal
    items: list[WorkforceDay]
