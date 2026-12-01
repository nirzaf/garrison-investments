"""Private selected photo appendices for report and supervisor print copies."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.daily_report import DailyReport
from app.models.photo import Photo
from app.models.supervisor_update import SupervisorUpdate, SupervisorUpdateSubmission
from app.models.user import User
from app.services.authorization import ensure_entity_access
from app.services.evidence_classification import ensure_evidence_classification_access
from app.services.pdf_delivery import pdf_source_changed
from app.services.pdf_rendering import (
    MAX_IMAGE_BYTES,
    MAX_IMAGES,
    PdfDocumentSpec,
    PdfImage,
    PdfMetadata,
    PdfTable,
    PdfTextBlock,
    canonical_pdf_digest,
    pdf_limit,
)
from app.services.report_export_service import ReportExportService, report_document_spec
from app.services.reporting_service import ReportingService
from app.services.storage_service import (
    minio_upload_client,
    release_read_preflight,
    run_storage_operation,
    stat_verified_object,
)
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import ROLE_QUANTITY_SURVEYOR


class SelectedPdfPhotos:
    def __init__(self, ids: list[UUID] | None) -> None:
        self.ids = tuple(ids or ())
        if len(self.ids) > MAX_IMAGES:
            raise pdf_limit()
        if len(set(self.ids)) != len(self.ids):
            raise AppException(
                "Select each photo only once.",
                status_code=422,
                error_code="VALIDATION_ERROR",
            )
        self._identity: str | None = None
        self._images: tuple[PdfImage, ...] = ()

    async def read(
        self,
        session: AsyncSession,
        actor: User,
        *,
        report: DailyReport | None = None,
        update: SupervisorUpdate | None = None,
    ) -> tuple[tuple[PdfImage, ...], str]:
        if not self.ids:
            return (), ""
        indexed = {
            photo.id: photo
            for photo in await session.scalars(
                select(Photo).where(
                    Photo.id.in_(self.ids),
                    Photo.deleted_at.is_(None),
                    Photo.kind == "photo",
                    Photo.processing_status == "ready",
                    Photo.classification != "unclassified",
                )
            )
        }
        if len(indexed) != len(self.ids):
            raise NotFoundException("Photo")
        photos = [indexed[id_] for id_ in self.ids]
        linked_update_ids = {
            photo.entity_id for photo in photos if photo.entity_type == "supervisor_update"
        }
        valid_links = {("daily_report", report.id)} if report is not None else set()
        allowed_updates: dict[UUID, tuple[int | None, set[UUID] | None]] = {}
        if report is not None and linked_update_ids:
            allowed = {id_ for id_ in linked_update_ids if str(id_) in report.supervisor_update_ids}
            rows = await session.scalars(
                select(SupervisorUpdate).where(
                    SupervisorUpdate.id.in_(allowed),
                    SupervisorUpdate.deleted_at.is_(None),
                    SupervisorUpdate.project_id == report.project_id,
                    SupervisorUpdate.verified_report_id == report.id,
                    SupervisorUpdate.status == "verified",
                )
            )
            allowed_updates.update(
                {
                    item.id: (item.submission_revision, set())
                    for item in rows
                    if item.submission_revision is not None
                }
            )
        if update is not None:
            allowed_updates[update.id] = (
                update.submission_revision,
                None if update.submission_revision is None else set(),
            )
        revisions = [
            (id_, revision)
            for id_, (revision, _) in allowed_updates.items()
            if revision is not None
        ]
        if revisions:
            submissions = await session.scalars(
                select(SupervisorUpdateSubmission).where(
                    tuple_(
                        SupervisorUpdateSubmission.update_id,
                        SupervisorUpdateSubmission.submission_revision,
                    ).in_(revisions)
                )
            )
            for entry in submissions:
                allowed_updates[entry.update_id] = (
                    entry.submission_revision,
                    {UUID(str(value)) for value in entry.evidence_ids},
                )

        # Resolve all applicable links and current classification before touching storage.
        distinct_parents = set()
        for photo in photos:
            if (photo.entity_type, photo.entity_id) in valid_links:
                if (
                    report
                    and photo.report_revision is not None
                    and photo.report_revision > report.revision
                ):
                    raise NotFoundException("Photo")
            elif photo.entity_type == "supervisor_update" and photo.entity_id in allowed_updates:
                _, frozen_ids = allowed_updates[photo.entity_id]
                if frozen_ids is not None and photo.id not in frozen_ids:
                    raise NotFoundException("Photo")
                distinct_parents.add(photo.entity_id)
            else:
                raise NotFoundException("Photo")
            try:
                ensure_evidence_classification_access(
                    photo.classification,
                    photo.uploaded_by,
                    actor,
                )
            except NotFoundException:
                raise NotFoundException("Photo") from None
            if photo.thumbnail_path is None:
                raise AppException(
                    "A selected photo thumbnail is unavailable.",
                    status_code=404,
                    error_code="FILE_OBJECT_MISSING",
                )
        for id_ in sorted(distinct_parents):
            await ensure_entity_access(session, "supervisor_update", id_, actor)

        identity = canonical_pdf_digest(
            tuple(
                (
                    photo.id,
                    photo.entity_id,
                    photo.thumbnail_path,
                    photo.updated_at,
                    photo.classification,
                    photo.report_revision,
                    allowed_updates.get(photo.entity_id, (None, None))[0],
                )
                for photo in photos
            )
        )
        if self._identity is not None:
            if identity != self._identity:
                raise pdf_source_changed()
            return self._images, identity

        keys = [photo.thumbnail_path for photo in photos if photo.thumbnail_path is not None]
        await release_read_preflight(session)
        images = []
        for index, key in enumerate(keys, start=1):
            images.append(PdfImage(await self._read_thumbnail(key), f"Selected photo {index}"))
        self._identity, self._images = identity, tuple(images)
        return self._images, identity

    @staticmethod
    async def _read_thumbnail(key: str) -> bytes:
        settings = get_settings()
        client = minio_upload_client(settings)
        bucket = settings.minio_bucket
        info = await stat_verified_object(client, bucket, key, expected_mime="image/jpeg")
        if info.size is None or info.size < 1:
            raise AppException(
                "A selected photo thumbnail is invalid.",
                status_code=503,
                error_code="FILE_OBJECT_INVALID",
            )
        if info.size > MAX_IMAGE_BYTES:
            raise pdf_limit()
        size = info.size

        def read() -> bytes:
            response = client.get_object(
                bucket, key, request_headers={"If-Match": f'"{info.etag}"'}
            )
            try:
                data = response.read(size + 1)
                if len(data) != size:
                    raise ValueError("Unexpected thumbnail size")
                return data
            finally:
                response.close()
                response.release_conn()

        try:
            return await run_storage_operation(read)
        except ValueError:
            raise AppException(
                "A selected photo thumbnail is invalid.",
                status_code=503,
                error_code="FILE_OBJECT_INVALID",
            ) from None
        except Exception:
            raise AppException(
                "A selected photo thumbnail could not be retrieved.",
                status_code=503,
                error_code="FILE_STORAGE_UNAVAILABLE",
            ) from None


def _appendix(images: Sequence[PdfImage]) -> tuple[PdfTextBlock | PdfImage, ...]:
    return (
        PdfTextBlock(
            "Selected current photographs." if images else "No photos were selected for this copy.",
            "AUTHORIZED SITE EVIDENCE — CURRENT VIEW",
        ),
        *images,
    )


async def report_evidence_document(
    session: AsyncSession,
    actor: User,
    report_id: UUID,
    photos: SelectedPdfPhotos,
    as_of: datetime,
) -> PdfDocumentSpec:
    service = ReportExportService(session)
    report = await service._approved_report(report_id, actor)
    spec = report_document_spec(
        await service._snapshot(report),
        service.settings.report_pdf_template_name,
    )
    images, stamp = await photos.read(session, actor, report=report)
    return replace(
        spec,
        metadata=replace(
            spec.metadata,
            filename="report-evidence-copy.pdf",
            as_of=as_of,
            document_label="REPORT COPY WITH AUTHORIZED EVIDENCE",
        ),
        blocks=(*spec.blocks, *_appendix(images)),
        source_identity=(str(report.id), str(report.revision), stamp),
    )


async def supervisor_update_document(
    session: AsyncSession,
    actor: User,
    update_id: UUID,
    project_id: UUID | None,
    photos: SelectedPdfPhotos,
    as_of: datetime,
) -> PdfDocumentSpec:
    service = ReportingService(session)
    records, _ = await service.list_supervisor_updates(
        current_user=actor,
        project_id=project_id,
        status=None,
        update_id=update_id,
        limit=1,
        offset=0,
        review_only=actor.role == ROLE_QUANTITY_SURVEYOR,
    )
    if not records:
        raise NotFoundException("Supervisor update")
    await ensure_entity_access(session, "supervisor_update", update_id, actor)
    record = records[0]
    summary = (await service.describe_updates(records, actor=actor))[0]
    history = await service.supervisor_submission_history(update_id, actor)
    blocks: tuple[PdfTextBlock | PdfTable, ...] = (
        PdfTextBlock(summary.work_location, "Work location"),
        PdfTextBlock(summary.progress_notes, "Progress"),
        PdfTextBlock(summary.delay_notes or "Not recorded", "Delays"),
        PdfTextBlock(summary.required_notes, "Required notes"),
        PdfTable(
            (
                "Completed area",
                "Recorded quantity",
                "Unit",
                "Progress (%)",
                "Attendance",
                "Overtime",
            ),
            (
                (
                    summary.completed_area,
                    summary.completed_quantity,
                    summary.quantity_unit,
                    summary.progress_percentage,
                    summary.attendance_count,
                    summary.overtime_hours,
                ),
            ),
        ),
        PdfTable(
            (
                "Revision",
                "Submitted",
                "QS decision",
                "QS decision time",
                "Engineer decision",
                "Engineer decision time",
            ),
            tuple(
                (
                    item.submission_revision,
                    item.created_at,
                    item.qs_decision,
                    item.qs_decided_at,
                    item.engineer_decision,
                    item.engineer_decided_at,
                )
                for item in history
            ),
            "Review history",
        ),
    )
    images, stamp = await photos.read(session, actor, update=record)
    return PdfDocumentSpec(
        PdfMetadata(
            "SUPERVISOR SITE PROGRESS",
            "supervisor-progress.pdf",
            reference=str(update_id),
            status=summary.status,
            revision=summary.submission_revision or summary.revision,
            source_date=summary.update_date,
            as_of=as_of,
            document_label="VERIFIED SITE UPDATE"
            if summary.status == "verified"
            else "NOT APPROVED",
        ),
        (*blocks, *_appendix(images)),
        wide=True,
        source_identity=(str(record.id), str(record.revision), stamp),
    )
