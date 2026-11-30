import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.business_policy import MAX_MONEY, BusinessCurrency
from app.utils.time import business_today

QuotationStatus = Literal["pending", "accepted", "rejected"]
MoneyInput = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{1,12}(\.[0-9]{1,2})?$")]
ExpectedRevision = Annotated[int, Field(ge=1, le=2147483647)]


def has_control_characters(value: str) -> bool:
    return any(unicodedata.category(character) == "Cc" for character in value)


class QuotationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    quotation_number: str = Field(min_length=1, max_length=120)
    client_name: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    quotation_date: date
    amount: MoneyInput
    status: QuotationStatus = "pending"

    @field_validator("quotation_number", "client_name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> object:
        if isinstance(value, str) and has_control_characters(value):
            raise ValueError("Control characters are not allowed.")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if "\0" in value:
            raise ValueError("NUL characters are not allowed.")
        return value

    @field_validator("quotation_date", mode="before")
    @classmethod
    def validate_date(cls, value: object) -> date:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Use an ISO calendar date (YYYY-MM-DD).")
        try:
            day = date.fromisoformat(value)
        except ValueError:
            raise ValueError("Enter a valid calendar date.") from None
        if day > business_today():
            raise ValueError("Quotation date cannot be in the future.")
        return day

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, value: object) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,2})?", value):
            raise ValueError("Enter a nonnegative decimal string with up to two decimal places.")
        amount = Decimal(value)
        if amount > MAX_MONEY:
            raise ValueError("Quotation amount exceeds the supported limit.")
        return format(amount, ".2f")


class QuotationUpdateRequest(QuotationCreateRequest):
    status: QuotationStatus
    expected_revision: Annotated[ExpectedRevision, Field(strict=True)]


class QuotationAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: int
    original_name: str
    size_bytes: int
    mime_type: Literal["application/pdf"]
    uploaded_at: datetime


class QuotationResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True, json_schema_serialization_defaults_required=True
    )

    id: UUID
    quotation_number: str
    client_name: str
    description: str
    quotation_date: date
    amount: Decimal
    currency: BusinessCurrency
    status: QuotationStatus
    created_by_id: UUID
    updated_by_id: UUID
    created_at: datetime
    updated_at: datetime
    record_revision: int
    attachment: QuotationAttachmentResponse | None = None
    can_edit: bool = False

    def with_attachment(
        self, attachment: QuotationAttachmentResponse | None, *, can_edit: bool
    ) -> Self:
        return self.model_copy(update={"attachment": attachment, "can_edit": can_edit})


class QuotationStatusCounts(BaseModel):
    total: int = Field(ge=0)
    pending: int = Field(ge=0)
    accepted: int = Field(ge=0)
    rejected: int = Field(ge=0)


class QuotationListResponse(BaseModel):
    items: list[QuotationResponse]
    total: int
    status_counts: QuotationStatusCounts


class QuotationDownloadResponse(BaseModel):
    url: str
    expires_in_seconds: Literal[0]
    requires_auth: Literal[True]
