from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

DocumentVersionAction = Literal["approve", "reject"]
DocumentAction = Literal["upload_version", "review_classification"]
DocumentStorageAvailability = Literal["live", "archived", "recovery_pending"]


class DocumentVersionResponse(BaseModel):
    id: UUID
    document_id: UUID
    version: int
    status: str
    classification: Literal["unclassified", "operational", "financial"]
    storage_path: str
    original_name: str
    mime_type: str
    size_bytes: int
    storage_availability: DocumentStorageAvailability = "live"
    uploaded_by: UUID | None
    approved_by: UUID | None
    approved_at: datetime | None
    approval_comments: str | None
    allowed_actions: list[DocumentVersionAction] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class DocumentResponse(BaseModel):
    id: UUID
    title: str
    document_type: str
    classification: Literal["unclassified", "operational", "financial"]
    project_id: UUID | None
    status: str
    active_version: int | None
    metadata_json: dict[str, Any]
    expiry_date: date | None
    uploaded_by: UUID | None
    versions: list[DocumentVersionResponse]
    updated_at: datetime
    allowed_actions: list[DocumentAction] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int


class EvidenceUploadReceipt(BaseModel):
    id: UUID
    classification: Literal["unclassified", "operational", "financial"]
    restricted: bool = True


DocumentUploadResponse = DocumentResponse | EvidenceUploadReceipt


class DocumentDecisionRequest(BaseModel):
    comments: str | None = None


class EvidenceClassificationReviewRequest(BaseModel):
    classification: Literal["operational", "financial"]
    expected_classification: Literal["unclassified", "operational", "financial"]
    expected_updated_at: datetime
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def reason_must_be_meaningful(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("A classification reason is required.")
        return normalized


class DocumentDownloadResponse(BaseModel):
    url: str
    expires_in_seconds: Literal[0]
    requires_auth: Literal[True]
    superseded_warning: bool
