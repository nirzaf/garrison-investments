import asyncio
from dataclasses import dataclass, replace
from functools import partial
from hashlib import sha256
from io import BytesIO
from uuid import UUID, uuid4

import structlog
from minio import Minio, S3Error
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.daily_report import DailyReport
from app.models.project import Project
from app.models.report_export import ReportExport
from app.models.user import User
from app.repositories.report_export_repository import ReportExportRepository
from app.services.audit_service import AuditService
from app.services.pdf_rendering import (
    MAX_PDF_BYTES,
    PDF_CONTENT_TYPE,
    TEMPLATE_VERSION,
    PdfDocumentSpec,
    PdfMetadata,
    PdfTable,
    PdfTextBlock,
    render_pdf_bytes,
)
from app.services.report_service import ReportService
from app.services.storage_service import (
    actor_auth_session,
    discard_new_uploads,
    minio_client,
    release_read_preflight,
    reload_verified_actor,
    run_storage_operation,
    settle_storage_operation,
)
from app.utils.exceptions import AppException, PermissionDeniedException
from app.utils.security import utc_now

_logger = structlog.get_logger(__name__)

@dataclass(frozen=True)
class ReportPdfData:
    """Plain-data snapshot of a report, safe to render on a worker thread.

    Rendering reads every field it needs up front on the event loop, so the worker never
    touches an ORM instance or the session and cannot trigger a lazy load off-greenlet.
    """

    report_number: str
    status: str
    report_date: str
    day_type: str
    work_location: str
    weather: str
    progress: str
    submitted_at: str
    approved_at: str
    work_completed: str
    next_day_plan: str
    site_visitors: str
    subcontractors: str
    safety_incidents: str
    safety_notes: str
    wir_number: str
    wir_status: str
    inspection_status: str
    delay_notes: str
    manpower: tuple[tuple[str, str, str], ...]
    equipment: tuple[tuple[str, str, str, str], ...]
    materials: tuple[tuple[str, str, str, str], ...]
    project_name: str | None = None
    project_code: str | None = None
    late_reason: str | None = None


def report_pdf_data(report: DailyReport) -> ReportPdfData:
    extra = report.extra_fields
    return ReportPdfData(
        report_number=report.report_number or "-",
        status=report.status,
        report_date=report.report_date.isoformat(),
        day_type=str(extra.get("day_type") or "-"),
        work_location=report.work_location,
        weather=str(extra.get("weather_condition") or "-"),
        progress=f"{report.progress_percentage}%",
        submitted_at=report.submitted_at.isoformat() if report.submitted_at else "-",
        approved_at=report.approved_at.isoformat() if report.approved_at else "-",
        work_completed=report.work_completed,
        next_day_plan=report.next_day_plan,
        site_visitors=str(extra.get("site_visitors") or "-"),
        subcontractors=str(extra.get("subcontractors") or "-"),
        safety_incidents=str(report.safety_incidents),
        safety_notes=report.safety_notes or "-",
        wir_number=str(extra.get("wir_number") or "-"),
        wir_status=report.wir_status,
        inspection_status=report.inspection_status,
        delay_notes=report.delay_notes or "-",
        late_reason=report.late_reason,
        manpower=tuple(
            (entry.trade, str(entry.count), str(entry.overtime_hours))
            for entry in report.manpower_entries
        ),
        equipment=tuple(
            (
                entry.equipment_name,
                str(entry.quantity),
                str(entry.hours_used),
                entry.remarks or "-",
            )
            for entry in report.equipment_entries
        ),
        materials=tuple(
            (entry.material_name, entry.unit, str(entry.quantity), entry.remarks or "-")
            for entry in report.material_consumption
        ),
    )


def report_document_spec(data: ReportPdfData, template: str) -> PdfDocumentSpec:
    return PdfDocumentSpec(
        PdfMetadata(
            "Daily Site Report", f"{data.report_number}.pdf",
            reference=data.report_number, status=data.status, source_date=data.report_date,
        ),
        (
            PdfTextBlock(f"Template: {template}"),
            PdfTable(("Record field", "Value"), (
                ("Project", data.project_name), ("Project Code", data.project_code),
                ("Report Number", data.report_number), ("Status", data.status),
                ("Report Date", data.report_date), ("Day Type", data.day_type),
                ("Work Location", data.work_location), ("Weather", data.weather),
                ("Progress", data.progress), ("Submitted At", data.submitted_at),
                ("Approved At", data.approved_at),
            ), column_weights=(1, 3)),
            PdfTextBlock(data.work_completed, "Work Completed"),
            PdfTextBlock(data.next_day_plan, "Next-Day Plan"),
            PdfTable(("Coordination", "Value"), (
                ("Site Visitors", data.site_visitors), ("Subcontractors", data.subcontractors),
            ), "Site Coordination", (1, 3)),
            PdfTable(("Safety and inspection field", "Value"), (
                ("Safety Incidents", data.safety_incidents), ("Safety Notes", data.safety_notes),
                ("WIR Number", data.wir_number), ("WIR Status", data.wir_status),
                ("Inspection Status", data.inspection_status), ("Delay Notes", data.delay_notes),
                *((("Late Submission Reason", data.late_reason),) if data.late_reason else ()),
            ), "Safety And Inspections", (1, 3)),
            PdfTable(("Trade", "Count", "Overtime"), data.manpower, "Manpower", (3, 1, 1)),
            PdfTable(("Equipment", "Qty", "Hours", "Remarks"), data.equipment, "Equipment"),
            PdfTable(
                ("Material", "Unit", "Qty", "Remarks"), data.materials, "Material Consumption",
            ),
        ),
    )


class ReportExportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.exports = ReportExportRepository(session)
        self.audit = AuditService(session)

    async def generate_pdf_export(
        self, report_id: UUID, actor: User | None = None, *, reuse_existing: bool = False
    ) -> ReportExport:
        # The worker's historical reuse_existing argument remains accepted. An official
        # approved report always keeps its first ready artifact.
        actor_id = actor.id if actor is not None else None
        report = await self._approved_report(report_id, actor)
        existing = await self.exports.latest_for_report(report_id)
        if existing is not None:
            return existing
        data = await self._snapshot(report)
        file_name = f"{report.report_number or report.id}.pdf"
        object_key = f"reports/{report.project_id}/{report_id}/{uuid4().hex}/{file_name}"
        await release_read_preflight(self.session)
        pdf_bytes = await asyncio.to_thread(self.build_pdf, data)
        digest = sha256(pdf_bytes).hexdigest()
        try:
            await run_storage_operation(partial(self._upload_pdf, object_key, pdf_bytes))
            report = await self._approved_report(report_id, actor, lock=True)
            existing = await self.exports.latest_for_report(report_id)
            if existing is not None:
                await release_read_preflight(self.session)
                await settle_storage_operation(self._discard_unreferenced(object_key, report_id))
                return existing
            if await self._snapshot(report) != data:
                raise AppException(
                    "The approved report changed. Refresh before exporting.",
                    status_code=409, error_code="PDF_SOURCE_CHANGED",
                )
            export = await self.exports.add(ReportExport(
                report_id=report_id, generated_by=actor_id,
                file_name=file_name, object_key=object_key, sha256=digest,
                content_type=PDF_CONTENT_TYPE, status="ready", generated_at=utc_now(),
            ))
            await self.audit.record(
                action="report_exports.generated",
                user_id=actor_id,
                entity_type="daily_reports",
                entity_id=report_id,
                new_values={
                    "export_id": str(export.id),
                    "template": self.settings.report_pdf_template_name,
                    "template_version": TEMPLATE_VERSION,
                    "sha256": digest,
                },
            )
            await self.session.commit()
            return export
        except BaseException:
            await self.session.rollback()
            await settle_storage_operation(self._discard_unreferenced(object_key, report_id))
            raise

    async def _snapshot(self, report: DailyReport) -> ReportPdfData:
        project = (
            await self.session.execute(
                select(Project.name, Project.code).where(
                    Project.id == report.project_id, Project.deleted_at.is_(None)
                )
            )
        ).one_or_none()
        return replace(
            report_pdf_data(report),
            project_name=project.name if project else None,
            project_code=project.code if project else None,
        )

    async def _approved_report(
        self, report_id: UUID, actor: User | None, *, lock: bool = False,
    ) -> DailyReport:
        service = ReportService(self.session)
        if actor is not None:
            actor = await reload_verified_actor(
                self.session, actor_id=actor.id, expected_role=actor.role,
                expected_access_revision=actor.access_revision,
                auth_session_id=actor_auth_session(actor),
            )
            report = await service.get_report(report_id, actor)
            if lock:
                report = await service.get_report_for_export(report_id, for_update=True)
                await service.get_report(report_id, actor)
        else:
            report = await service.get_report_for_export(report_id, for_update=lock)
        if report.status != "approved":
            raise AppException(
                "Only approved reports can be exported.",
                status_code=409, error_code="REPORT_EXPORT_REQUIRES_APPROVAL",
            )
        if actor is not None and not service._can_export_pdf(report, actor, has_access=True):
            raise PermissionDeniedException("download an approved report PDF")
        return report

    async def _discard_unreferenced(self, key: str, report_id: UUID) -> None:
        try:
            async with AsyncSessionLocal() as check:
                referenced = await check.scalar(
                    select(ReportExport.id).where(ReportExport.object_key == key)
                )
            if referenced is None:
                failed = await discard_new_uploads(
                    self._client(), self.settings.minio_bucket, [key],
                )
                if failed:
                    _logger.warning("report_export_cleanup_pending", report_id=str(report_id))
        except Exception as error:
            _logger.warning(
                "report_export_cleanup_pending",
                report_id=str(report_id), error_type=type(error).__name__,
            )

    async def get_or_create_pdf(self, report_id: UUID, actor: User) -> tuple[ReportExport, bytes]:
        await self._approved_report(report_id, actor)
        export = await self.exports.latest_for_report(report_id)
        if not export:
            export = await self.generate_pdf_export(report_id, actor, reuse_existing=True)
        await release_read_preflight(self.session)
        try:
            pdf = await run_storage_operation(
                partial(self._download_pdf, export.object_key, export.sha256)
            )
        except S3Error as exc:
            if exc.code not in {"NoSuchKey", "NoSuchBucket"}:
                raise
            raise AppException(
                "The original report PDF is missing. Ask support to restore the retained file.",
                status_code=404,
                error_code="FILE_OBJECT_MISSING",
            ) from None
        await self._approved_report(report_id, actor)
        current_export = await self.exports.get_by_id(export.id)
        if (
            current_export is None or current_export.status != "ready"
            or current_export.report_id != report_id
            or current_export.object_key != export.object_key
            or current_export.sha256 != export.sha256
        ):
            raise AppException(
                "The original report PDF is unavailable.",
                status_code=404, error_code="FILE_OBJECT_MISSING",
            )
        await self.audit.record(
            action="report_exports.downloaded",
            user_id=actor.id,
            entity_type="daily_reports",
            entity_id=report_id,
            new_values={
                "export_id": str(export.id),
                "file_name": export.file_name,
                "sha256": export.sha256 or sha256(pdf).hexdigest(),
                "checksum_verified": export.sha256 is not None,
            },
        )
        await self.session.commit()
        return export, pdf

    def build_pdf(self, data: ReportPdfData) -> bytes:
        return render_pdf_bytes(report_document_spec(data, self.settings.report_pdf_template_name))

    def _client(self) -> Minio:
        return minio_client(self.settings)

    def _upload_pdf(self, object_key: str, data: bytes) -> None:
        client = self._client()
        if not client.bucket_exists(self.settings.minio_bucket):
            client.make_bucket(self.settings.minio_bucket)
        client.put_object(
            self.settings.minio_bucket,
            object_key,
            BytesIO(data),
            length=len(data),
            content_type=PDF_CONTENT_TYPE,
        )

    def _download_pdf(self, object_key: str, expected_sha256: str | None) -> bytes:
        response = self._client().get_object(self.settings.minio_bucket, object_key)
        try:
            content = response.read(MAX_PDF_BYTES + 1)
            if len(content) > MAX_PDF_BYTES or not content.startswith(b"%PDF-"):
                raise AppException(
                    "The original report PDF could not be read.",
                    status_code=503, error_code="FILE_OBJECT_INVALID",
                )
            if expected_sha256 is not None and sha256(content).hexdigest() != expected_sha256:
                raise AppException(
                    "The retained report PDF does not match its original checksum.",
                    status_code=503, error_code="FILE_OBJECT_INVALID",
                )
            return content
        finally:
            response.close()
            response.release_conn()
