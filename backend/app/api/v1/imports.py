import csv
from io import StringIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select

from app.api.dependencies import DbSession, require_any_permission
from app.models.import_batch import ImportBatch
from app.models.user import User
from app.schemas.imports import (
    ImportBatchListResponse,
    ImportPreviewResponse,
    ImportQueueResponse,
    ImportRunResponse,
)
from app.services.idempotency import validate_key
from app.services.import_service import TEMPLATE_COLUMNS, ImportService, spool_upload_file
from app.tasks.outbox import dispatch_import_outbox_for_batch
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PERMISSION_INVENTORY_MANAGE,
    PERMISSION_USERS_MANAGE,
)

router = APIRouter(prefix="/imports", tags=["Imports"])

# Each template also checks its own permission in ImportService.ensure_template_access.
CanManageImports = Annotated[
    User, Depends(require_any_permission(PERMISSION_USERS_MANAGE, PERMISSION_INVENTORY_MANAGE))
]


@router.get("/templates/{template_type}")
async def download_template(
    template_type: str,
    current_user: CanManageImports,
    session: DbSession,
) -> Response:
    ImportService(session).template_path(template_type, current_user)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(TEMPLATE_COLUMNS[template_type])
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{template_type}.csv"'},
    )


@router.get("/batches/{batch_id}")
async def get_batch_status(
    batch_id: UUID,
    current_user: CanManageImports,
    session: DbSession,
):
    batch = await session.scalar(select(ImportBatch).where(ImportBatch.id == batch_id))
    if not batch:
        return JSONResponse(status_code=404, content={"detail": "Import batch not found"})
    ImportService.ensure_template_access(current_user, batch.template_type)
    if current_user.role not in COMPANY_RESOURCE_ROLES and batch.created_by != current_user.id:
        return JSONResponse(status_code=404, content={"detail": "Import batch not found"})
    return {
        "batch_id": str(batch.id),
        "template_type": batch.template_type,
        "file_name": batch.file_name,
        "status": batch.status,
        "row_count": batch.row_count,
        "error_count": batch.error_count,
        "summary": batch.summary,
    }


@router.get("/batches", response_model=ImportBatchListResponse)
async def list_import_batches(
    current_user: CanManageImports,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ImportBatchListResponse:
    query = select(ImportBatch).where(ImportBatch.deleted_at.is_(None))
    if current_user.role not in COMPANY_RESOURCE_ROLES:
        query = query.where(ImportBatch.created_by == current_user.id)
    total = await session.scalar(
        select(func.count()).select_from(query.with_only_columns(ImportBatch.id).subquery())
    )
    batches = (
        await session.scalars(
            query.order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return ImportBatchListResponse(
        items=[
            ImportRunResponse(
                batch_id=batch.id,
                template_type=batch.template_type,
                file_name=batch.file_name,
                status=batch.status,
                row_count=batch.row_count,
                error_count=batch.error_count,
                summary=batch.summary or {},
            )
            for batch in batches
        ],
        total=int(total or 0),
    )


@router.post("/{template_type}/preview", response_model=ImportPreviewResponse)
async def preview_import(
    template_type: str,
    current_user: CanManageImports,
    session: DbSession,
    file: Annotated[UploadFile, File()],
) -> ImportPreviewResponse:
    spool, _, _ = await spool_upload_file(file)
    try:
        return await ImportService(session).preview(template_type, spool, current_user)
    finally:
        spool.close()


@router.post("/{template_type}/run", response_model=ImportRunResponse)
async def run_import(
    template_type: str,
    current_user: CanManageImports,
    session: DbSession,
    file: Annotated[UploadFile, File()],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ImportRunResponse:
    spool, _, digest = await spool_upload_file(file)
    try:
        return await ImportService(session).run_import(
            template_type=template_type,
            file_name=file.filename or "import.csv",
            content=spool,
            actor=current_user,
            idempotency_key=validate_key(idempotency_key),
            content_sha256=digest,
        )
    finally:
        spool.close()


@router.post("/{template_type}/run-async", response_model=ImportQueueResponse, status_code=202)
async def run_import_async_endpoint(
    template_type: str,
    current_user: CanManageImports,
    session: DbSession,
    file: Annotated[UploadFile, File()],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ImportQueueResponse:
    spool, _, digest = await spool_upload_file(file)
    try:
        batch = await ImportService(session).queue_import(
            template_type=template_type,
            file_name=file.filename or "import.csv",
            content=spool,
            actor=current_user,
            idempotency_key=validate_key(idempotency_key),
            content_sha256=digest,
        )
    finally:
        spool.close()
    task_id = f"import-batch-{batch.batch_id}"
    if batch.status == "queued":
        # Persist the batch and TaskOutbox payload atomically before publishing,
        # then attempt immediate handoff with periodic outbox recovery if deferred.
        await dispatch_import_outbox_for_batch(batch.batch_id)
    return ImportQueueResponse(**batch.model_dump(), task_id=task_id)
