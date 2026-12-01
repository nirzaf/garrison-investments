from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, DbSession
from app.models.user import User
from app.schemas.analytics import AnalyticsSummaryResponse
from app.services.analytics_service import AnalyticsService
from app.services.pdf_delivery import PDF_RESPONSES, PdfDisposition, render_authorized_pdf
from app.services.pdf_rendering import PdfDocumentSpec
from app.utils.security import utc_now

router = APIRouter(tags=["Analytics"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/analytics/summary", response_model=AnalyticsSummaryResponse)
async def analytics_summary(
    current_user: CurrentUser,
    session: DbSession,
    response: Response,
    project_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=100)] = None,
) -> AnalyticsSummaryResponse:
    response.headers["Cache-Control"] = "no-store"
    return await AnalyticsService(session).summary(
        current_user,
        project_id=project_id,
        date_from=date_from,
        date_to=date_to,
        location=location,
        department=department,
    )


@router.get("/export/project-progress", response_model=None)
async def export_project_progress(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    data = await AnalyticsService(session).project_progress_export(
        current_user,
        project_id=project_id,
        date_from=date_from,
        date_to=date_to,
        location=location,
        department=department,
    )
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": 'attachment; filename="project-progress.xlsx"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/export/material-usage", response_model=None)
async def export_material_usage(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    department: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    data = await AnalyticsService(session).material_usage_export(
        current_user,
        project_id=project_id,
        date_from=date_from,
        date_to=date_to,
        department=department,
    )
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": 'attachment; filename="material-usage.xlsx"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/export/management-summary", response_model=None,
    response_class=Response, responses=PDF_RESPONSES,
)
async def export_management_summary(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    return await _analytics_pdf(
        session, current_user, project_id=project_id, date_from=date_from, date_to=date_to,
        location=location, department=department, progress_only=False, disposition="attachment",
    )


@router.get("/export/project-progress.pdf", response_model=None,
    response_class=Response, responses=PDF_RESPONSES,
)
async def export_project_progress_pdf(
    current_user: CurrentUser,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=100)] = None,
    disposition: PdfDisposition = "attachment",
) -> Response:
    return await _analytics_pdf(
        session, current_user, project_id=project_id, date_from=date_from, date_to=date_to,
        location=location, department=department, progress_only=True, disposition=disposition,
    )


async def _analytics_pdf(
    session: AsyncSession,
    actor: User,
    *,
    project_id: UUID | None,
    date_from: date | None,
    date_to: date | None,
    location: str | None,
    department: str | None,
    progress_only: bool,
    disposition: PdfDisposition,
) -> Response:
    as_of = utc_now()

    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        return await AnalyticsService(fresh).management_pdf_document(
            current, project_id=project_id, date_from=date_from, date_to=date_to,
            location=location, department=department, as_of=as_of, progress_only=progress_only,
        )

    return await render_authorized_pdf(
        session, actor, load=load, entity_type="project_analytics", entity_id=project_id,
        disposition=disposition,
        cache_control="private, no-store" if progress_only else "no-store",
    )
