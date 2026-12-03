from datetime import date
from functools import partial
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.supervisor_updates import (
    SupervisorUpdateCorrectionRequest,
    SupervisorUpdateCreateRequest,
    SupervisorUpdateDecisionRequest,
    SupervisorUpdateListResponse,
    SupervisorUpdateResponse,
    SupervisorUpdateSubmissionResponse,
    SupervisorUpdateSubmitRequest,
)
from app.services.evidence_classification import readable_photo_ids
from app.services.pdf_delivery import PDF_RESPONSES, PdfDisposition, render_authorized_pdf
from app.services.report_pdf_evidence import SelectedPdfPhotos, supervisor_update_document
from app.services.reporting_service import ReportingService
from app.utils.permissions import PERMISSION_FINANCIAL_VIEW, has_permission
from app.utils.time import utc_now

router = APIRouter(prefix="/supervisor-updates", tags=["Supervisor Updates"])


@router.get("/{update_id}/pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def supervisor_progress_pdf(
    update_id: UUID, actor: CurrentUser, session: DbSession,
    photo_id: Annotated[list[UUID] | None, Query(max_length=20)] = None,
    project_id: UUID | None = None, disposition: PdfDisposition = "attachment",
) -> Response:
    photo_selection = SelectedPdfPhotos(photo_id)
    return await render_authorized_pdf(
        session, actor, entity_type="supervisor_updates", entity_id=update_id,
        disposition=disposition, load=partial(
            supervisor_update_document, update_id=update_id, project_id=project_id,
            photos=photo_selection, as_of=utc_now(),
        ),
    )


@router.get("", response_model=SupervisorUpdateListResponse)
async def list_supervisor_updates(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[
        UUID | None, Query(description="Required for Quantity Surveyor review listings.")
    ] = None,
    status: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    review_only: bool = False,
    reporting_date: date | None = None,
    supervisor_search: Annotated[str | None, Query(max_length=100)] = None,
    update_id: UUID | None = None,
) -> SupervisorUpdateListResponse:
    service = ReportingService(session)
    updates, total = await service.list_supervisor_updates(
        current_user=current_user,
        project_id=project_id,
        status=status,
        limit=limit,
        offset=offset,
        review_only=review_only,
        reporting_date=reporting_date,
        supervisor_search=supervisor_search,
        update_id=update_id,
    )
    return SupervisorUpdateListResponse(
        items=await service.describe_updates(updates, actor=current_user),
        total=total,
    )


@router.post("", response_model=SupervisorUpdateResponse, status_code=status.HTTP_201_CREATED)
async def create_supervisor_update(
    payload: SupervisorUpdateCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> SupervisorUpdateResponse:
    service = ReportingService(session)
    update = await service.create_supervisor_update(payload, current_user)
    return (await service.describe_updates([update], actor=current_user))[0]


@router.post(
    "/{update_id}/correction",
    response_model=SupervisorUpdateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def correct_verified_supervisor_update(
    update_id: UUID,
    payload: SupervisorUpdateCorrectionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> SupervisorUpdateResponse:
    service = ReportingService(session)
    update = await service.correct_verified_update(update_id, payload, current_user)
    return (await service.describe_updates([update], actor=current_user))[0]


@router.post("/{update_id}/submit", response_model=SupervisorUpdateResponse)
async def submit_supervisor_update(
    update_id: UUID,
    payload: SupervisorUpdateSubmitRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> SupervisorUpdateResponse:
    service = ReportingService(session)
    update = await service.submit_supervisor_update(
        update_id, current_user, payload.expected_revision
    )
    return (await service.describe_updates([update], actor=current_user))[0]


@router.post("/{update_id}/review", response_model=SupervisorUpdateResponse)
async def review_supervisor_update(
    update_id: UUID,
    payload: SupervisorUpdateDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> SupervisorUpdateResponse:
    service = ReportingService(session)
    update = await service.review_supervisor_update(update_id, payload, current_user)
    return (await service.describe_updates([update], actor=current_user))[0]


@router.get("/{update_id}/submissions", response_model=list[SupervisorUpdateSubmissionResponse])
async def supervisor_submission_history(
    update_id: UUID, current_user: CurrentUser, session: DbSession
) -> list[SupervisorUpdateSubmissionResponse]:
    history = await ReportingService(session).supervisor_submission_history(update_id, current_user)
    responses = [
        SupervisorUpdateSubmissionResponse.model_validate(row).model_copy(
            update={"gpm_confirmation": ReportingService.uses_gpm_confirmation(row)}
        )
        for row in history
    ]
    if has_permission(current_user, PERMISSION_FINANCIAL_VIEW):
        return responses
    photo_ids = [photo_id for response in responses for photo_id in response.evidence_ids]
    visible_ids = set(await readable_photo_ids(session, photo_ids, current_user))
    return [
        response.model_copy(
            update={
                "evidence_ids": [
                    photo_id for photo_id in response.evidence_ids if photo_id in visible_ids
                ]
            }
        )
        for response in responses
    ]


@router.put("/{update_id}", response_model=SupervisorUpdateResponse)
async def update_supervisor_update(
    update_id: UUID,
    payload: SupervisorUpdateCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> SupervisorUpdateResponse:
    service = ReportingService(session)
    update = await service.update_supervisor_update(
        update_id,
        payload,
        current_user,
    )
    return (await service.describe_updates([update], actor=current_user))[0]
