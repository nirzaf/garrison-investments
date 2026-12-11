from functools import partial
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, status
from fastapi.responses import Response

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.daily_reports import (
    DailyReportCreateRequest,
    DailyReportDecisionRequest,
    DailyReportListResponse,
    DailyReportOverrideRequest,
    DailyReportResponse,
    DailyReportUpdateRequest,
    ReportMaterialCheckRequest,
    ReportMaterialCheckResponse,
    ReportMaterialOption,
    ReportMaterialOptionListResponse,
    ReportMaterialProblem,
)
from app.schemas.projects import ProjectOption, ProjectOptionListResponse
from app.schemas.supervisor_updates import SupervisorUpdateResponse
from app.services.idempotency import validate_key
from app.services.inventory_service import InventoryService
from app.services.pdf_delivery import PDF_RESPONSES, PdfDisposition, render_authorized_pdf
from app.services.project_service import ProjectService
from app.services.report_export_service import PDF_CONTENT_TYPE, ReportExportService
from app.services.report_pdf_evidence import SelectedPdfPhotos, report_evidence_document
from app.services.report_service import ReportService
from app.services.reporting_service import ReportingService
from app.utils.exceptions import AppException
from app.utils.time import utc_now

router = APIRouter(prefix="/reports", tags=["Daily Reports"])


@router.get(
    "/project-options", response_model=ProjectOptionListResponse, response_model_exclude_none=True
)
async def list_report_project_options(
    current_user: CurrentUser,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
    selected_id: Annotated[UUID | None, Query()] = None,
) -> ProjectOptionListResponse:
    service = ProjectService(session)
    projects, total = await service.list_report_project_options(
        current_user, search=search, limit=limit, offset=offset
    )
    selected = (
        await service.get_report_project_option(selected_id, current_user)
        if selected_id is not None else None
    )
    return ProjectOptionListResponse(
        items=[ProjectOption.model_validate(project) for project in projects], total=total,
        selected=selected,
    )


@router.get("/project-options/{project_id}", response_model=ProjectOption)
async def get_report_project_option(
    project_id: UUID, current_user: CurrentUser, session: DbSession, response: Response
) -> ProjectOption:
    response.headers["Cache-Control"] = "private, no-store"
    return ProjectOption.model_validate(
        await ReportService(session).get_draft_project(project_id, current_user)
    )


@router.get("/material-options", response_model=ReportMaterialOptionListResponse)
async def list_report_material_options(
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
    project_id: Annotated[UUID, Query()],
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ReportMaterialOptionListResponse:
    response.headers["Cache-Control"] = "private, no-store"
    project = await ReportService(session).get_draft_project(project_id, current_user)
    rows = await InventoryService(session).daily_report_material_options(
        project.id, search=search, limit=limit
    )
    return ReportMaterialOptionListResponse(
        items=[ReportMaterialOption.model_validate(row) for row in rows]
    )


@router.post("/material-check", response_model=ReportMaterialCheckResponse)
async def check_report_materials(
    payload: ReportMaterialCheckRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ReportMaterialCheckResponse:
    """Read-only: tells the author which consumption lines approval would refuse today."""
    project = await ReportService(session).get_draft_project(payload.project_id, current_user)
    problems = await InventoryService(session).check_daily_report_materials(
        project.id, payload.lines
    )
    return ReportMaterialCheckResponse(
        problems=[
            ReportMaterialProblem(field=problem.field or "", message=problem.message)
            for problem in problems
        ]
    )


@router.get("", response_model=DailyReportListResponse)
async def list_reports(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DailyReportListResponse:
    reports, total = await ReportService(session).list_reports(
        actor=current_user,
        project_id=project_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return DailyReportListResponse(
        items=await ReportService(session).describe_reports(reports, current_user),
        total=total,
    )


@router.post("", response_model=DailyReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    payload: DailyReportCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    offline_owner: Annotated[
        UUID | None,
        Header(alias="X-Offline-Owner", description="Required for local-* Idempotency-Key values."),
    ] = None,
) -> DailyReportResponse:
    key = validate_key(idempotency_key)
    if key and key.startswith("local-") and offline_owner is None:
        raise AppException(
            "Reload the portal before saving this offline draft.",
            status_code=409,
            error_code="OFFLINE_REPORT_CLIENT_UPGRADE_REQUIRED",
        )
    if offline_owner is not None and offline_owner != current_user.id:
        raise AppException(
            "The offline draft belongs to another account.",
            status_code=403,
            error_code="OFFLINE_REPORT_OWNER_MISMATCH",
        )
    service = ReportService(session)
    report = await service.create_report(
        payload,
        current_user,
        idempotency_key=key,
    )
    return await service.describe_report(report, current_user)


@router.get("/{report_id}", response_model=DailyReportResponse)
async def get_report(
    report_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.get_report(report_id, current_user)
    return await service.describe_report(report, current_user)


@router.get("/{report_id}/pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def download_report_pdf(
    report_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> Response:
    export, pdf_bytes = await ReportExportService(session).get_or_create_pdf(
        report_id,
        current_user,
    )
    headers = {
        "Content-Disposition": f'attachment; filename="{export.file_name}"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if export.sha256 is not None:
        headers["X-Document-SHA256"] = export.sha256
    return Response(content=pdf_bytes, media_type=PDF_CONTENT_TYPE, headers=headers)


@router.get("/{report_id}/evidence.pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def daily_report_evidence_pdf(
    report_id: UUID, actor: CurrentUser, session: DbSession,
    photo_id: Annotated[list[UUID] | None, Query(max_length=20)] = None,
    disposition: PdfDisposition = "attachment",
) -> Response:
    photo_selection = SelectedPdfPhotos(photo_id)
    return await render_authorized_pdf(
        session, actor, entity_type="daily_report_evidence", entity_id=report_id,
        disposition=disposition, load=partial(
            report_evidence_document, report_id=report_id, photos=photo_selection, as_of=utc_now(),
        ),
    )


@router.get("/{report_id}/supervisor-updates", response_model=list[SupervisorUpdateResponse])
async def list_report_supervisor_updates(
    report_id: UUID, current_user: CurrentUser, session: DbSession
) -> list[SupervisorUpdateResponse]:
    updates = await ReportService(session).list_supervisor_evidence(report_id, current_user)
    return await ReportingService(session).describe_updates(updates, actor=current_user)


@router.put("/{report_id}", response_model=DailyReportResponse)
async def update_report(
    report_id: UUID,
    payload: DailyReportUpdateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.update_report(report_id, payload, current_user)
    return await service.describe_report(report, current_user)


@router.post("/{report_id}/submit", response_model=DailyReportResponse)
async def submit_report(
    report_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.submit_report(report_id, current_user)
    return await service.describe_report(report, current_user)


@router.post("/{report_id}/approve", response_model=DailyReportResponse)
async def approve_report(
    report_id: UUID,
    payload: DailyReportDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.approve_report(
        report_id,
        current_user,
        comments=payload.comments,
        target_covered=payload.target_covered,
    )
    return await service.describe_report(report, current_user)


@router.post("/{report_id}/reject", response_model=DailyReportResponse)
async def reject_report(
    report_id: UUID,
    payload: DailyReportDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.reject_report(
        report_id,
        current_user,
        comments=payload.comments,
    )
    return await service.describe_report(report, current_user)


@router.post("/{report_id}/override", response_model=DailyReportResponse)
async def override_report(
    report_id: UUID,
    payload: DailyReportOverrideRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> DailyReportResponse:
    service = ReportService(session)
    report = await service.override_report(
        report_id,
        current_user,
        decision=payload.decision,
        reason=payload.reason,
        target_covered=payload.target_covered,
    )
    return await service.describe_report(report, current_user)
