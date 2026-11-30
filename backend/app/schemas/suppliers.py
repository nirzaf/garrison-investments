from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator

from app.utils.time import business_today


class SupplierCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    rating: str = Field(min_length=1, max_length=20)
    payment_terms: str = Field(min_length=2, max_length=120)
    contact_person: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=3, max_length=32)
    email: EmailStr
    address: str = Field(min_length=3)
    tax_registration_number: str = Field(min_length=2, max_length=80)
    tds_certificate_number: str | None = Field(default=None, max_length=120)
    tds_expiry_date: date | None = None
    compliance_status: str = Field(pattern="^(compliant|pending|expired|blocked)$")


class SupplierUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    expected_revision: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    rating: str | None = Field(default=None, min_length=1, max_length=20)
    payment_terms: str | None = Field(default=None, min_length=2, max_length=120)
    contact_person: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=3, max_length=32)
    email: EmailStr | None = None
    address: str | None = Field(default=None, min_length=3)
    tax_registration_number: str | None = Field(default=None, min_length=2, max_length=80)
    tds_certificate_number: str | None = Field(default=None, max_length=120)
    tds_expiry_date: date | None = None
    compliance_status: str | None = Field(
        default=None, pattern="^(compliant|pending|expired|blocked)$"
    )
    is_active: bool | None = None

    @field_validator(
        "name",
        "category",
        "rating",
        "payment_terms",
        "contact_person",
        "phone",
        "email",
        "address",
        "tax_registration_number",
        "compliance_status",
        "is_active",
        mode="before",
    )
    @classmethod
    def require_non_null_field(cls, value: object) -> object:
        if value is None:
            raise ValueError("This field cannot be cleared.")
        return value


SupplierAction = Literal["edit", "upload_tds", "deactivate"]


class SupplierResponse(BaseModel):
    id: UUID
    name: str
    category: str
    rating: str
    payment_terms: str
    contact_person: str
    phone: str
    email: str
    address: str
    tax_registration_number: str
    tds_certificate_number: str | None
    tds_expiry_date: date | None
    tds_document_key: str | None
    compliance_status: str
    is_active: bool
    revision: int
    allowed_actions: list[SupplierAction] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def tds_days_remaining(self) -> int | None:
        return (self.tds_expiry_date - business_today()).days if self.tds_expiry_date else None


class SupplierListResponse(BaseModel):
    items: list[SupplierResponse]
    total: int


class SupplierDocumentUrlResponse(BaseModel):
    url: str
    expires_in_seconds: Literal[0]
    requires_auth: Literal[True]
