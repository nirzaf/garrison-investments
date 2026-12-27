from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, DbSession, require_any_permission, require_permission
from app.models.user import User
from app.schemas.hr import (
    CompensationTermDecisionRequest,
    CompensationTermResponse,
    ShiftAssignmentChangeRequest,
)
from app.schemas.site_workforce import (
    AllocationOptions,
    SalaryChange,
    SalaryPage,
    SiteAllocation,
    SiteIdentity,
    Trade,
    TradeEdit,
    TradeInput,
    WorkbookResult,
    WorkerEdit,
    WorkerPage,
    WorkerProfile,
    WorkerRegistration,
    WorkforceFilter,
    WorkforceSummary,
)
from app.services.analytics_service import build_xlsx
from app.services.audit_service import AuditService
from app.services.pdf_delivery import PDF_RESPONSES, render_authorized_pdf
from app.services.pdf_rendering import PdfDocumentSpec, PdfMetadata, PdfTable, PdfTextBlock
from app.services.site_workforce import SiteWorkforce
from app.services.workforce_report import report, report_rows
from app.utils.exceptions import AppException
from app.utils.permissions import (
    SITE_ALLOCATE,
    SITE_APPROVE,
    SITE_IDENTITY,
    SITE_MANAGE,
    SITE_PAY,
    SITE_READ,
)
from app.utils.security import utc_now

router = APIRouter(prefix="/hr", tags=["Site workforce"])
Reader = Annotated[User, Depends(require_permission(SITE_READ))]
Manager = Annotated[User, Depends(require_permission(SITE_MANAGE))]
Allocator = Annotated[User, Depends(require_permission(SITE_ALLOCATE))]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Filters = Annotated[WorkforceFilter, Query()]


@router.get("/site-workers/categories")
async def categories(actor: Reader, session: DbSession) -> list[Trade]:
    return await SiteWorkforce(session).categories()


@router.post("/site-workers/categories", status_code=201)
async def add_category(data: TradeInput, actor: Manager, session: DbSession) -> Trade:
    return await SiteWorkforce(session).save_trade(data, actor)


@router.patch("/site-workers/categories/{category_id}")
async def edit_category(
    category_id: UUID, data: TradeEdit, actor: Manager, session: DbSession
) -> Trade:
    return await SiteWorkforce(session).save_trade(data, actor, category_id)


@router.get("/site-workers/options")
async def options(actor: Allocator, session: DbSession) -> AllocationOptions:
    return await SiteWorkforce(session).options()


@router.get("/site-workers")
async def register(
    actor: Reader,
    session: DbSession,
    search: Annotated[str, Query(max_length=120)] = "",
    limit: Limit = 30,
    offset: Offset = 0,
) -> WorkerPage:
    return await SiteWorkforce(session).register_page(search, limit, offset)


@router.post("/site-workers", status_code=201)
async def create_worker(
    data: WorkerRegistration, actor: Manager, session: DbSession
) -> WorkerProfile:
    return await SiteWorkforce(session).register(data, actor)


@router.post("/site-workers/import")
async def import_workers(
    file: UploadFile, actor: Manager, session: DbSession, apply: bool = False
) -> WorkbookResult:
    content = await file.read(2_000_001)
    if len(content) > 2_000_000:
        raise AppException("Maximum upload size is 2 MB.", status_code=413)
    return await SiteWorkforce(session).workbook(content, actor, apply)


@router.get("/site-workers/salaries")
async def salaries(
    actor: Annotated[User, Depends(require_any_permission(SITE_PAY, SITE_APPROVE))],
    session: DbSession,
    worker_id: UUID | None = None,
    limit: Limit = 30,
    offset: Offset = 0,
) -> SalaryPage:
    return await SiteWorkforce(session).salaries(actor, worker_id, limit, offset)


@router.post("/site-workers/salaries/{term_id}/decision")
async def decide_salary(
    term_id: UUID,
    data: CompensationTermDecisionRequest,
    actor: Annotated[User, Depends(require_permission(SITE_APPROVE))],
    session: DbSession,
) -> CompensationTermResponse:
    return await SiteWorkforce(session).decide_salary(term_id, data, actor)


@router.get("/site-workers/{worker_id}")
async def profile(worker_id: UUID, actor: Reader, session: DbSession) -> WorkerProfile:
    return await SiteWorkforce(session).profile(worker_id)


@router.patch("/site-workers/{worker_id}")
async def edit_worker(
    worker_id: UUID, data: WorkerEdit, actor: Manager, session: DbSession
) -> WorkerProfile:
    return await SiteWorkforce(session).edit(worker_id, data, actor)


@router.get("/site-workers/{worker_id}/identity")
async def identity(
    worker_id: UUID,
    actor: Annotated[User, Depends(require_permission(SITE_IDENTITY))],
    session: DbSession,
) -> SiteIdentity:
    return await SiteWorkforce(session).identity(worker_id, actor)


@router.post("/site-workers/{worker_id}/salary")
async def propose_salary(
    worker_id: UUID,
    data: SalaryChange,
    actor: Annotated[User, Depends(require_permission(SITE_PAY))],
    session: DbSession,
) -> CompensationTermResponse:
    return await SiteWorkforce(session).propose(worker_id, data, actor)


@router.post("/site-workers/{worker_id}/allocations")
async def allocate(
    worker_id: UUID, data: SiteAllocation, actor: Allocator, session: DbSession
) -> WorkerProfile:
    service = SiteWorkforce(session)
    await service.allocate(worker_id, data, actor)
    return await service.profile(worker_id)


@router.post("/site-workers/{worker_id}/allocations/{shift_id}/change")
async def transfer(
    worker_id: UUID,
    shift_id: UUID,
    data: ShiftAssignmentChangeRequest,
    actor: Allocator,
    session: DbSession,
) -> WorkerProfile:
    return await SiteWorkforce(session).transfer(worker_id, shift_id, data, actor)


@router.get("/site-attendance/summary")
async def summary(filters: Filters, actor: CurrentUser, session: DbSession) -> WorkforceSummary:
    return await report(session, actor, filters)


@router.get("/site-attendance/export.xlsx", response_class=Response)
async def export_excel(filters: Filters, actor: CurrentUser, session: DbSession) -> Response:
    data = await report(session, actor, filters)
    rows = report_rows(data)
    rows.append(
        [
            "Totals",
            str(data.expected),
            "Present",
            str(data.present),
            "Absent",
            str(data.absent),
            "Missing",
            str(data.missing),
            "Confirmed",
            str(data.confirmed),
        ]
    )
    rows.append(
        [
            "Submitted",
            str(data.submitted),
            "Hours",
            str(data.hours),
            "Leave",
            str(data.leave),
            "Off day",
            str(data.off_day),
        ]
    )
    content = build_xlsx("Attendance", rows, context=filters.model_dump_json())
    await AuditService(session).record(
        user_id=actor.id,
        action="hr.site_attendance.exported",
        entity_type="site_attendance",
        entity_id=filters.project_id,
        new_values={"rows": data.expected, "format": "xlsx"},
    )
    await session.commit()
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="workforce.xlsx"'},
    )


@router.get("/site-attendance/export.pdf", response_class=Response, responses=PDF_RESPONSES)
async def export_pdf(filters: Filters, actor: CurrentUser, session: DbSession) -> Response:
    as_of = utc_now()

    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        data = await report(fresh, current, filters)
        if data.expected > 1000:
            raise AppException(
                "PDF limit is 1,000 worker-days. Narrow the range or use Excel.", status_code=422
            )
        rows = report_rows(data)
        return PdfDocumentSpec(
            PdfMetadata(
                "WORKFORCE ATTENDANCE",
                "workforce.pdf",
                reference=f"{filters.start} to {filters.end}",
                source_date=filters.end,
                as_of=as_of,
                document_label="FULL FILTERED REPORT",
            ),
            (
                PdfTextBlock(
                    f"Expected {data.expected} · Present {data.present} "
                    f"· Absent {data.absent} · Missing {data.missing} · Submitted {data.submitted} "
                    f"· Confirmed {data.confirmed} · Hours {data.hours}",
                    "Worker-days",
                ),
                PdfTable(tuple(rows[0]), tuple(tuple(row) for row in rows[1:]), "Attendance"),
            ),
            wide=True,
        )

    return await render_authorized_pdf(
        session,
        actor,
        load=load,
        entity_type="site_attendance",
        entity_id=filters.project_id,
        disposition="attachment",
    )
