from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.business_policy import MAX_MONEY, SUPPORTED_BUSINESS_CURRENCIES, BusinessCurrency
from app.models.base import Base, TimestampMixin

QUOTATION_NUMBER_INDEX = "uq_quotations_normalized_number"


class Quotation(TimestampMixin, Base):
    __tablename__ = "quotations"
    __table_args__ = (
        CheckConstraint("length(btrim(quotation_number)) > 0", name="number_nonblank"),
        CheckConstraint("length(btrim(client_name)) > 0", name="client_nonblank"),
        CheckConstraint(
            "description ~ '[^[:space:]]' AND length(description) <= 4000", name="description_valid"
        ),
        CheckConstraint(f"amount BETWEEN 0 AND {MAX_MONEY}", name="amount_range"),
        CheckConstraint(f"currency IN {SUPPORTED_BUSINESS_CURRENCIES}", name="currency_valid"),
        CheckConstraint("status IN ('pending', 'accepted', 'rejected')", name="status_valid"),
        CheckConstraint("record_revision >= 1", name="revision_positive"),
        Index(QUOTATION_NUMBER_INDEX, text("lower(btrim(quotation_number))"), unique=True),
        Index("ix_quotations_owner_date_id", "created_by_id", "quotation_date", "id"),
        Index("ix_quotations_date_id", "quotation_date", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    quotation_number: Mapped[str] = mapped_column(String(120))
    client_name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    quotation_date: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[BusinessCurrency] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    created_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    record_revision: Mapped[int] = mapped_column(server_default="1")
    create_request_digest: Mapped[str] = mapped_column(String(64))


class QuotationAttachment(Base):
    __tablename__ = "quotation_attachments"
    __table_args__ = (
        UniqueConstraint("quotation_id", "version", name="uq_quotation_attachments_version"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("mime_type = 'application/pdf'", name="pdf_only"),
        CheckConstraint("size_bytes BETWEEN 1 AND 62914560", name="size_range"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    quotation_id: Mapped[UUID] = mapped_column(ForeignKey("quotations.id", ondelete="RESTRICT"))
    version: Mapped[int]
    storage_path: Mapped[str] = mapped_column(String(500), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    upload_request_digest: Mapped[str] = mapped_column(String(64))
