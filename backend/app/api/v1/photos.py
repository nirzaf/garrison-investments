from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Query, Response, UploadFile, status

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.models.photo import Photo
from app.models.user import User
from app.schemas.documents import EvidenceClassificationReviewRequest
from app.schemas.photos import (
    PhotoDecisionRequest,
    PhotoListResponse,
    PhotoResponse,
    ProtectedFileUrlResponse,
)
from app.services.idempotency import validate_key
from app.services.photo_service import PHOTO_RECOVERY_DAYS, PhotoService
from app.services.storage_service import release_read_preflight
from app.utils.exceptions import AppException
from app.utils.permissions import (
    PERMISSION_FINANCIAL_VIEW,
    PERMISSION_REPORTS_SUBMIT,
    has_permission,
)

router = APIRouter(prefix="/photos", tags=["Photos"])
CanSubmitReports = Annotated[User, Depends(require_permission(PERMISSION_REPORTS_SUBMIT))]
MAX_UPLOAD_FILES = 100
MAX_UPLOAD_BATCH_SIZE = 60 * 1024 * 1024


@router.post(
    "/upload",
    response_model=list[PhotoResponse],
    status_code=status.HTTP_201_CREATED,
    responses={201: {"headers": {"X-Report-Revision": {"schema": {"type": "integer"}}}}},
)
async def upload_files(
    current_user: CanSubmitReports,
    session: DbSession,
    response: Response,
    entity_type: Annotated[str, Form()],
    entity_id: Annotated[UUID, Form()],
    kind: Annotated[str, Form()] = "photo",
    caption: Annotated[str | None, Form()] = None,
    classification: Annotated[
        Literal["unclassified", "operational", "financial"], Form()
    ] = "unclassified",
    files: Annotated[list[UploadFile] | None, File()] = None,
    expected_report_revision: Annotated[
        int | None,
        Form(ge=1, description="Required for keyed single-file daily-report uploads."),
    ] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> list[PhotoResponse]:
    response.headers["Cache-Control"] = "no-store"
    if not files:
        raise AppException("Select at least one file.", status_code=422)
    if (
        len(files) > MAX_UPLOAD_FILES
        or sum(file.size or 0 for file in files) > MAX_UPLOAD_BATCH_SIZE
    ):
        raise AppException(
            "An upload may contain up to 100 files and 60 MiB total.",
            status_code=413,
            error_code="UPLOAD_BATCH_TOO_LARGE",
        )
    base_key = validate_key(idempotency_key)
    if base_key and len(f"{base_key}:{len(files) - 1}") > 200:
        raise AppException(
            "Idempotency-Key exceeds the maximum length for this upload batch.",
            status_code=422,
            error_code="IDEMPOTENCY_KEY_TOO_LARGE",
        )
    if (
        entity_type == "daily_report"
        and len(files) == 1
        and base_key
        and expected_report_revision is None
    ):
        raise AppException(
            "Reload the portal and reopen the report before uploading this file.",
            status_code=409,
            error_code="DAILY_REPORT_REVISION_REQUIRED",
        )
    if expected_report_revision is not None and (
        not base_key or len(files) != 1 or entity_type != "daily_report"
    ):
        raise AppException(
            "Versioned uploads require one daily report file and an Idempotency-Key.",
            status_code=422,
            error_code="INVALID_VERSIONED_UPLOAD",
        )
    can_view_financial = has_permission(current_user, PERMISSION_FINANCIAL_VIEW)
    await release_read_preflight(session)
    service = PhotoService(session)
    uploaded = [
        await service.upload(
            file=file,
            entity_type=entity_type,
            entity_id=entity_id,
            kind=kind,
            caption=caption,
            actor=current_user,
            classification=classification,
            # One key per queue item: a multi-file request derives a stable key per file
            # so replaying the batch cannot duplicate any individual upload.
            idempotency_key=f"{base_key}:{index}" if base_key else None,
            expected_report_revision=expected_report_revision,
        )
        for index, file in enumerate(files)
    ]
    if len(uploaded) == 1 and uploaded[0].report_revision is not None:
        response.headers["X-Report-Revision"] = str(uploaded[0].report_revision)
    return [
        _upload_response(photo, current_user, can_view_financial=can_view_financial)
        for photo in uploaded
    ]


def _upload_response(
    photo: Photo, actor: User, *, can_view_financial: bool | None = None
) -> PhotoResponse:
    return _project_photo(
        photo, actor, can_delete=True, can_view_financial=can_view_financial
    )


def _project_photo(
    photo: Photo,
    actor: User,
    *,
    can_delete: bool,
    can_view_financial: bool | None = None,
) -> PhotoResponse:
    if can_view_financial is None:
        can_view_financial = has_permission(actor, PERMISSION_FINANCIAL_VIEW)
    if photo.classification != "operational" and not can_view_financial:
        return PhotoResponse(
            id=photo.id,
            entity_type=photo.entity_type,
            entity_id=photo.entity_id,
            kind=photo.kind,
            classification=photo.classification,
            uploaded_by=photo.uploaded_by,
            processing_status="restricted",
            can_delete=can_delete,
            restricted=True,
            updated_at=photo.updated_at,
        )
    return PhotoResponse.model_validate(photo).model_copy(update={"can_delete": can_delete})


@router.get("", response_model=PhotoListResponse)
async def list_files(
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
    entity_type: Annotated[str | None, Query()] = None,
    entity_id: Annotated[UUID | None, Query()] = None,
    kind: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    deleted: Annotated[bool, Query()] = False,
) -> PhotoListResponse:
    response.headers["Cache-Control"] = "no-store"
    service = PhotoService(session)
    if deleted:
        photos, total = await service.list_deleted(
            entity_type=entity_type,
            entity_id=entity_id,
            kind=kind,
            limit=limit,
            offset=offset,
            actor=current_user,
        )
        return PhotoListResponse(
            items=[
                _project_photo(photo, current_user, can_delete=False).model_copy(
                    update={
                        "recoverable_until": photo.deleted_at + timedelta(days=PHOTO_RECOVERY_DAYS)
                        if photo.deleted_at
                        else None
                    }
                )
                for photo in photos
            ],
            total=total,
        )
    if entity_type and entity_id:
        photos, total = await service.list_for_entity(
            entity_type=entity_type,
            entity_id=entity_id,
            kind=kind,
            actor=current_user,
            limit=limit,
            offset=offset,
        )
    else:
        photos, total = await service.list_recent(
            entity_type=entity_type,
            kind=kind,
            limit=limit,
            offset=offset,
            actor=current_user,
        )
    deletable = await service.deletable_ids(photos, current_user)
    return PhotoListResponse(
        items=[
            _project_photo(photo, current_user, can_delete=photo.id in deletable)
            for photo in photos
        ],
        total=total,
    )


@router.get("/{photo_id}", response_model=PhotoResponse)
async def get_file(
    photo_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
) -> PhotoResponse:
    response.headers["Cache-Control"] = "no-store"
    photo = await PhotoService(session).get(photo_id, actor=current_user)
    return _project_photo(photo, current_user, can_delete=False)


@router.get("/{photo_id}/download", response_model=ProtectedFileUrlResponse)
async def get_file_download_url(
    photo_id: UUID,
    response: Response,
    current_user: CurrentUser,
    session: DbSession,
) -> ProtectedFileUrlResponse:
    await PhotoService(session).describe_content(photo_id, variant="original", actor=current_user)
    response.headers["Cache-Control"] = "no-store"
    return ProtectedFileUrlResponse(
        url=f"/api/v1/photos/{photo_id}/download/content", expires_in_seconds=0, requires_auth=True,
    )


@router.get("/{photo_id}/thumbnail", response_model=ProtectedFileUrlResponse)
async def get_thumbnail_url(
    photo_id: UUID,
    response: Response,
    current_user: CurrentUser,
    session: DbSession,
) -> ProtectedFileUrlResponse:
    await PhotoService(session).describe_content(photo_id, variant="thumbnail", actor=current_user)
    response.headers["Cache-Control"] = "no-store"
    return ProtectedFileUrlResponse(
        url=f"/api/v1/photos/{photo_id}/thumbnail/content",
        expires_in_seconds=0, requires_auth=True,
    )


@router.get("/{photo_id}/download/content", response_model=None)
async def get_file_content(
    photo_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await PhotoService(session).download_content(
        photo_id, variant="original", actor=current_user, range_header=range_header,
    )


@router.get("/{photo_id}/thumbnail/content", response_model=None)
async def get_thumbnail_content(
    photo_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await PhotoService(session).download_content(
        photo_id, variant="thumbnail", actor=current_user, range_header=range_header,
    )


@router.patch("/{photo_id}/classification", response_model=PhotoResponse)
async def classify_photo(
    photo_id: UUID,
    payload: EvidenceClassificationReviewRequest,
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
) -> PhotoResponse:
    response.headers["Cache-Control"] = "no-store"
    photo = await PhotoService(session).classify(
        photo_id,
        payload.classification,
        payload.reason,
        current_user,
        expected_classification=payload.expected_classification,
        expected_updated_at=payload.expected_updated_at,
    )
    return PhotoResponse.model_validate(photo)


@router.delete("/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    photo_id: UUID,
    current_user: CanSubmitReports,
    session: DbSession,
    payload: PhotoDecisionRequest | None = None,
) -> None:
    await PhotoService(session).delete(photo_id, current_user, payload.reason if payload else None)


@router.post("/{photo_id}/recover", response_model=PhotoResponse)
async def recover_file(
    photo_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
    payload: PhotoDecisionRequest | None = None,
) -> PhotoResponse:
    response.headers["Cache-Control"] = "no-store"
    photo = await PhotoService(session).recover(
        photo_id, current_user, payload.reason if payload else None
    )
    return PhotoResponse.model_validate(photo)
