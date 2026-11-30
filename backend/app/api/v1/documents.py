from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Query, Response, UploadFile, status

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.models.user import User
from app.schemas.documents import (
    DocumentDecisionRequest,
    DocumentDownloadResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
    DocumentVersionResponse,
    EvidenceClassificationReviewRequest,
    EvidenceUploadReceipt,
)
from app.schemas.projects import ProjectOption, ProjectOptionListResponse
from app.services.document_service import DocumentService
from app.services.idempotency import validate_key
from app.services.project_service import ProjectService
from app.services.storage_service import release_read_preflight
from app.utils.permissions import (
    PERMISSION_DOCUMENTS_MANAGE,
    PERMISSION_DOCUMENTS_VIEW,
    PERMISSION_FINANCIAL_VIEW,
    has_permission,
)

router = APIRouter(prefix="/documents", tags=["Documents"])
CanManageDocuments = Annotated[User, Depends(require_permission(PERMISSION_DOCUMENTS_MANAGE))]
CanViewDocuments = Annotated[User, Depends(require_permission(PERMISSION_DOCUMENTS_VIEW))]


@router.get("/project-options", response_model=ProjectOptionListResponse)
async def list_document_project_options(
    current_user: CurrentUser,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProjectOptionListResponse:
    projects, total = await ProjectService(session).list_document_project_options(
        current_user, search=search, limit=limit, offset=offset
    )
    return ProjectOptionListResponse(
        items=[ProjectOption.model_validate(project) for project in projects], total=total
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    current_user: CanViewDocuments,
    session: DbSession,
    response: Response,
    project_id: Annotated[UUID | None, Query()] = None,
    document_type: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentListResponse:
    response.headers["Cache-Control"] = "no-store"
    service = DocumentService(session)
    documents, total = await service.list_documents(
        project_id=project_id,
        document_type=document_type,
        search=search,
        limit=limit,
        offset=offset,
        actor=current_user,
    )
    return DocumentListResponse(
        items=await service.describe_documents(documents, current_user),
        total=total,
    )


@router.post("", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    current_user: CanManageDocuments,
    session: DbSession,
    response: Response,
    title: Annotated[str, Form()],
    document_type: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    project_id: Annotated[UUID | None, Form()] = None,
    expiry_date: Annotated[date | None, Form()] = None,
    classification: Annotated[Literal["unclassified", "operational", "financial"], Form()] = (
        "unclassified"
    ),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DocumentUploadResponse:
    response.headers["Cache-Control"] = "no-store"
    await release_read_preflight(session)
    can_view_financial = has_permission(current_user, PERMISSION_FINANCIAL_VIEW)
    service = DocumentService(session)
    document = await service.upload_document(
        title=title,
        document_type=document_type,
        project_id=project_id,
        expiry_date=expiry_date,
        file=file,
        actor=current_user,
        classification=classification,
        idempotency_key=validate_key(idempotency_key),
    )
    if not can_view_financial and (
        document.classification != "operational"
        or document.document_type.strip().lower() in {"contract", "invoice"}
    ):
        return EvidenceUploadReceipt(id=document.id, classification=document.classification)
    return await service.describe_document(document, current_user)


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    current_user: CanViewDocuments,
    session: DbSession,
    response: Response,
) -> DocumentResponse:
    response.headers["Cache-Control"] = "no-store"
    service = DocumentService(session)
    document = await service.get(document_id, current_user)
    return await service.describe_document(document, current_user)


@router.post("/{document_id}/versions", response_model=DocumentUploadResponse)
async def upload_document_version(
    document_id: UUID,
    current_user: CanManageDocuments,
    session: DbSession,
    response: Response,
    file: Annotated[UploadFile, File()],
    classification: Annotated[Literal["unclassified", "operational", "financial"], Form()] = (
        "unclassified"
    ),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> DocumentUploadResponse:
    response.headers["Cache-Control"] = "no-store"
    await release_read_preflight(session)
    can_view_financial = has_permission(current_user, PERMISSION_FINANCIAL_VIEW)
    service = DocumentService(session)
    document = await service.upload_version(
        document_id,
        file,
        current_user,
        classification=classification,
        idempotency_key=validate_key(idempotency_key),
    )
    if not can_view_financial and (
        document.classification != "operational"
        or document.document_type.strip().lower() in {"contract", "invoice"}
    ):
        return EvidenceUploadReceipt(id=document.id, classification=document.classification)
    return await service.describe_document(document, current_user)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionResponse])
async def list_document_versions(
    document_id: UUID,
    current_user: CanViewDocuments,
    session: DbSession,
    response: Response,
) -> list[DocumentVersionResponse]:
    response.headers["Cache-Control"] = "no-store"
    service = DocumentService(session)
    document = await service.get(document_id, current_user)
    return (await service.describe_document(document, current_user)).versions


@router.post("/{document_id}/versions/{version_id}/approve", response_model=DocumentResponse)
async def approve_document_version(
    document_id: UUID,
    version_id: UUID,
    payload: DocumentDecisionRequest,
    current_user: CanManageDocuments,
    session: DbSession,
    response: Response,
) -> DocumentResponse:
    response.headers["Cache-Control"] = "no-store"
    service = DocumentService(session)
    document = await service.approve_version(
        document_id,
        version_id,
        current_user,
        payload.comments,
    )
    return await service.describe_document(document, current_user)


@router.get("/{document_id}/download", response_model=DocumentDownloadResponse)
async def get_document_download_url(
    document_id: UUID,
    response: Response,
    current_user: CanViewDocuments,
    session: DbSession,
    version_id: Annotated[UUID | None, Query()] = None,
) -> DocumentDownloadResponse:
    version = await DocumentService(session).resolve_download_version(
        document_id, version_id, current_user
    )
    response.headers["Cache-Control"] = "no-store"
    return DocumentDownloadResponse(
        url=f"/api/v1/documents/{document_id}/download/content?version_id={version.id}",
        expires_in_seconds=0, requires_auth=True,
        superseded_warning=version.status == "superseded",
    )


@router.get("/{document_id}/download/content", response_model=None)
async def get_document_content(
    document_id: UUID,
    current_user: CanViewDocuments,
    session: DbSession,
    version_id: Annotated[UUID | None, Query()] = None,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await DocumentService(session).download_content(
        document_id, version_id, current_user, range_header
    )


@router.patch("/{document_id}/classification", response_model=DocumentResponse)
async def classify_document(
    document_id: UUID,
    payload: EvidenceClassificationReviewRequest,
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
) -> DocumentResponse:
    response.headers["Cache-Control"] = "no-store"
    service = DocumentService(session)
    document = await service.classify_document(
        document_id,
        payload.classification,
        payload.reason,
        current_user,
        expected_classification=payload.expected_classification,
        expected_updated_at=payload.expected_updated_at,
    )
    return await service.describe_document(document, current_user)
