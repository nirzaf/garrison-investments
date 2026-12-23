"""Shared project/entity authorization helpers.

Only the two director roles have company-wide resource scope. Dashboard grants do
not grant broad resource access. Administrative Executives read permitted documents
on every project, and inventory managers work across all inventory locations. Other
roles require active project membership.
Quantity Surveyors receive default scope on non-deleted projects unless that
project has membership history for them; an active membership still grants scope.

Denial conventions (ground rule 6):
* entity-level denials raise 404 so an out-of-scope id is indistinguishable from a
  missing one;
* project-level scope denials raise 403 ``PROJECT_FORBIDDEN``, mirroring
  ``finance_service._ensure_project_scope``.
"""

from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models.document import Document
from app.models.inventory import InventoryRegistration, MaterialRequest
from app.models.project import Project
from app.models.supervisor_update import SupervisorUpdate, SupervisorUpdateSubmission
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import (
    ALL_PROJECT_DOCUMENT_ROLES,
    BUSINESS_ROLES,
    COMPANY_RESOURCE_ROLES,
    PERMISSION_INVENTORY_MANAGE,
    PERMISSION_INVENTORY_VIEW,
    PERMISSION_REPORTS_SUBMIT,
    PERMISSION_REPORTS_VIEW,
    ROLE_ADMINISTRATIVE_EXECUTIVE,
    ROLE_GROUP_PROJECT_MANAGER,
    ROLE_MEP_PROJECT_MANAGER,
    ROLE_QUANTITY_SURVEYOR,
    SUPERVISOR_ROLES,
    has_permission,
)

COMPANY_WIDE_ROLES = COMPANY_RESOURCE_ROLES
INVENTORY_REGISTRATION_READER_ROLES = COMPANY_RESOURCE_ROLES | {
    ROLE_GROUP_PROJECT_MANAGER,
    ROLE_MEP_PROJECT_MANAGER,
    ROLE_QUANTITY_SURVEYOR,
    ROLE_ADMINISTRATIVE_EXECUTIVE,
}


async def accessible_project_ids(
    session: AsyncSession,
    actor: User,
    *,
    project_ids: set[UUID] | None = None,
) -> list[UUID] | None:
    """Return current project scope; ``None`` means company-wide.

    Empty scope is meaningful. Quantity Surveyors have default scope on every
    non-deleted project without membership history; an explicit revoked membership
    remains an opt-out. ``project_ids`` bounds page-level eligibility checks.
    """
    _ensure_supported_role(actor)
    if actor.role in COMPANY_WIDE_ROLES:
        return None
    return await ProjectRepository(session).list_project_ids_for_user(
        actor.id,
        include_all_without_membership=actor.role == ROLE_QUANTITY_SURVEYOR,
        project_ids=project_ids,
    )


async def ensure_project_access(session: AsyncSession, project_id: UUID, actor: User) -> None:
    _ensure_supported_role(actor)
    if actor.role in COMPANY_WIDE_ROLES:
        return
    project_ids = await accessible_project_ids(session, actor, project_ids={project_id}) or []
    if project_id not in project_ids:
        raise AppException(
            "This project is outside your assigned scope.",
            status_code=403,
            error_code="PROJECT_FORBIDDEN",
        )


async def _project_exists(session: AsyncSession, project_id: UUID) -> bool:
    return await session.scalar(
        select(Project.id).where(Project.id == project_id, Project.deleted_at.is_(None))
    ) is not None


async def document_scope_filter(session: AsyncSession, actor: User) -> ColumnElement[bool] | None:
    """Include company evidence or evidence attached to a current permitted project."""
    _ensure_supported_role(actor)
    if actor.role in ALL_PROJECT_DOCUMENT_ROLES:
        active_project = select(Project.id).where(
            Project.id == Document.project_id, Project.deleted_at.is_(None)
        ).exists()
        if actor.role not in COMPANY_WIDE_ROLES:
            return active_project
        return or_(Document.project_id.is_(None), active_project)
    project_ids = await accessible_project_ids(session, actor) or []
    return Document.project_id.in_(project_ids)


async def ensure_document_access(session: AsyncSession, document: Document, actor: User) -> None:
    _ensure_supported_role(actor)
    if actor.role in COMPANY_WIDE_ROLES:
        if document.project_id is not None and not await _project_exists(
            session, document.project_id
        ):
            raise NotFoundException("Document")
        return
    if document.project_id is None:
        raise NotFoundException("Document")
    if actor.role in ALL_PROJECT_DOCUMENT_ROLES:
        if not await _project_exists(session, document.project_id):
            raise NotFoundException("Document")
        return
    project_ids = await accessible_project_ids(
        session, actor, project_ids={document.project_id}
    ) or []
    if document.project_id not in project_ids:
        raise NotFoundException("Document")


async def ensure_entity_access(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    actor: User,
) -> None:
    """Verify the actor may reach the owner of a photo/attachment before any I/O."""
    _ensure_supported_role(actor)
    if entity_type == "daily_report":
        # Imported lazily: report_service imports this module, so a top-level import
        # would be circular. get_report already enforces engineer/PM/company-wide rules.
        from app.services.report_service import ReportService

        await ReportService(session).get_report(entity_id, actor)
        return
    if entity_type == "project":
        await ensure_project_access(session, entity_id, actor)
        if actor.role in COMPANY_WIDE_ROLES and not await _project_exists(session, entity_id):
            raise NotFoundException("Project")
        return
    if entity_type == "material_request":
        request = (
            await session.execute(
                select(
                    MaterialRequest.project_id, MaterialRequest.status, MaterialRequest.requester_id
                )
                .join(Project, Project.id == MaterialRequest.project_id)
                .where(
                    MaterialRequest.id == entity_id,
                    MaterialRequest.deleted_at.is_(None),
                    Project.deleted_at.is_(None),
                )
            )
        ).one_or_none()
        if (
            request is None
            or not has_permission(actor, PERMISSION_INVENTORY_VIEW)
            or (request.status == "draft" and request.requester_id != actor.id)
        ):
            raise NotFoundException("Material request")
        await ensure_project_access(session, request.project_id, actor)
        return
    if entity_type == "inventory_registration":
        registration = await session.get(InventoryRegistration, entity_id)
        if registration is None:
            raise NotFoundException("Inventory registration")
        await ensure_inventory_registration_access(session, registration, actor)
        return
    if entity_type == "supervisor_update":
        update = await session.scalar(
            select(SupervisorUpdate)
            .join(Project, Project.id == SupervisorUpdate.project_id)
            .where(
                SupervisorUpdate.id == entity_id, SupervisorUpdate.deleted_at.is_(None),
                Project.deleted_at.is_(None),
            )
        )
        if update is None:
            raise NotFoundException("Supervisor update")
        project_ids = await accessible_project_ids(session, actor)
        if project_ids is not None and update.project_id not in project_ids:
            raise NotFoundException("Supervisor update")
        if update.supervisor_id == actor.id and has_permission(actor, PERMISSION_REPORTS_SUBMIT):
            return
        if actor.role == ROLE_QUANTITY_SURVEYOR and update.status != "draft":
            if await session.scalar(
                select(SupervisorUpdateSubmission.update_id).where(
                    SupervisorUpdateSubmission.update_id == update.id,
                    SupervisorUpdateSubmission.submission_revision == update.submission_revision,
                    SupervisorUpdateSubmission.qs_id == actor.id,
                )
            ):
                return
        if not has_permission(actor, PERMISSION_REPORTS_VIEW):
            raise NotFoundException("Supervisor update")
        if update.status == "draft" or actor.role in SUPERVISOR_ROLES:
            raise NotFoundException("Supervisor update")
        return
    if entity_type == "document":
        document = await session.scalar(
            select(Document).where(Document.id == entity_id, Document.deleted_at.is_(None))
        )
        if document is None:
            raise NotFoundException("Document")
        await ensure_document_access(session, document, actor)
        return
    raise AppException(
        "Invalid file owner.",
        status_code=422,
        error_code="INVALID_ENTITY_TYPE",
    )


def _ensure_supported_role(actor: User) -> None:
    if actor.role not in BUSINESS_ROLES:
        raise AppException(
            "Account has an unsupported role.",
            status_code=403,
            error_code="INVALID_ROLE",
        )


async def inventory_project_ids(session: AsyncSession, actor: User) -> list[UUID] | None:
    """Return the actor's inventory projects, or None when they manage all inventory."""
    if has_permission(actor, PERMISSION_INVENTORY_MANAGE):
        return None
    return await accessible_project_ids(session, actor)


async def ensure_inventory_registration_access(
    session: AsyncSession, registration: InventoryRegistration, actor: User
) -> None:
    scoped = await inventory_project_ids(session, actor)
    if scoped is not None and registration.project_id not in scoped:
        raise NotFoundException("Inventory registration")
    if scoped is None and not await _project_exists(session, registration.project_id):
        raise NotFoundException("Inventory registration")
    if actor.role in SUPERVISOR_ROLES and registration.created_by == actor.id:
        return
    if actor.role in INVENTORY_REGISTRATION_READER_ROLES and registration.status != "draft":
        return
    raise NotFoundException("Inventory registration")
