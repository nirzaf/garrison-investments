import os
import re
from dataclasses import asdict
from datetime import date, timedelta
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.notification import Notification
from app.models.photo import Photo
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.supervisor_update import SupervisorUpdate, SupervisorUpdateSubmission
from app.models.user import User
from app.observability.context import bind_log_context, clear_log_context, get_log_context
from app.repositories.project_repository import ProjectRepository
from app.repositories.supervisor_update_repository import SupervisorUpdateRepository
from app.repositories.user_repository import business_user_visibility
from app.schemas.supervisor_updates import (
    SupervisorUpdateAction,
    SupervisorUpdateCorrectionRequest,
    SupervisorUpdateCreateRequest,
    SupervisorUpdateDecisionRequest,
    SupervisorUpdateResponse,
)
from app.services.approval_service import ApprovalService
from app.services.audit_service import AuditService
from app.services.authorization import accessible_project_ids, ensure_entity_access
from app.services.notification_service import NotificationService
from app.utils.exceptions import (
    AppException,
    ErrorDetail,
    NotFoundException,
    PermissionDeniedException,
)
from app.utils.links import append_link, build_frontend_url
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    OFFICIAL_REPORT_AUTHOR_ROLES,
    PERMISSION_REPORTS_SUBMIT,
    PERMISSION_REPORTS_VIEW,
    PROJECT_ENGINEER_REVIEW_ROLES,
    ROLE_GROUP_PROJECT_MANAGER,
    ROLE_QUANTITY_SURVEYOR,
    SUPERVISOR_ROLES,
    ensure_permission,
    has_permission,
)
from app.utils.security import utc_now
from app.utils.time import business_today

logger = structlog.get_logger("app.services.reporting")

SUPERVISOR_UPDATE_STATUSES = {
    "draft",
    "submitted",
    "pending_qs",
    "pending_engineer",
    "returned",
    "verified",
    "rejected",
}


class ReportingService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = ProjectRepository(session)
        self.updates = SupervisorUpdateRepository(session)
        self.audit = AuditService(session)

    @staticmethod
    def _can_edit_update(
        update: SupervisorUpdate,
        actor: User,
        *,
        project_exists: bool,
        has_access: bool,
    ) -> bool:
        correcting = update.status in {"returned", "rejected"} or (
            update.status == "submitted" and update.submission_revision is None
        )
        return (
            has_permission(actor, PERMISSION_REPORTS_SUBMIT)
            and actor.role in SUPERVISOR_ROLES
            and update.supervisor_id == actor.id
            and project_exists
            and has_access
            and (update.status == "draft" or correcting)
        )

    @staticmethod
    def _can_submit_update(
        update: SupervisorUpdate,
        actor: User,
        *,
        project_active: bool,
        has_access: bool,
    ) -> bool:
        return (
            has_permission(actor, PERMISSION_REPORTS_SUBMIT)
            and actor.role in SUPERVISOR_ROLES
            and update.supervisor_id == actor.id
            and project_active
            and has_access
            and update.status == "draft"
        )

    @staticmethod
    def uses_gpm_confirmation(submission: SupervisorUpdateSubmission | None) -> bool:
        return submission is not None and submission.requirements.get("confirmation_role") == (
            ROLE_GROUP_PROJECT_MANAGER
        )

    @staticmethod
    def _can_review_update(
        update: SupervisorUpdate,
        submission: SupervisorUpdateSubmission | None,
        actor: User,
        *,
        stage: str,
        project_active: bool,
        is_member: bool,
    ) -> bool:
        roles = (ROLE_QUANTITY_SURVEYOR,) if stage == "qs" else PROJECT_ENGINEER_REVIEW_ROLES
        gpm_stage = stage == "engineer" and ReportingService.uses_gpm_confirmation(submission)
        if gpm_stage:
            roles = (ROLE_GROUP_PROJECT_MANAGER,)
        if (
            actor.role not in roles
            or not project_active
            or not is_member
            or submission is None
            or update.supervisor_id == actor.id
            or update.status != f"pending_{stage}"
            or ReportingService._pending_reviewer(update, submission) != actor.id
        ):
            return False
        if stage == "engineer" and submission.qs_id is not None:
            return (
                submission.qs_decision == "approved"
                and submission.qs_decided_at is not None
                and (not gpm_stage or submission.qs_id != actor.id)
            )
        return True

    async def describe_updates(
        self, updates: list[SupervisorUpdate], *, actor: User | None = None
    ) -> list[SupervisorUpdateResponse]:
        verifier_ids = {update.verified_by for update in updates if update.verified_by is not None}
        named_ids = verifier_ids | {update.supervisor_id for update in updates}
        names: dict[UUID, str] = {}
        if named_ids:
            result = await self.session.execute(
                select(User.id, User.full_name).where(
                    User.id.in_(named_ids), business_user_visibility()
                )
            )
            names = {user_id: full_name for user_id, full_name in result}
        reviewers = (
            {
                row.update_id: row
                for row in await self.session.scalars(
                    select(SupervisorUpdateSubmission)
                    .join(
                        SupervisorUpdate,
                        SupervisorUpdate.id == SupervisorUpdateSubmission.update_id,
                    )
                    .where(
                        SupervisorUpdate.id.in_([update.id for update in updates]),
                        SupervisorUpdate.submission_revision
                        == SupervisorUpdateSubmission.submission_revision,
                    )
                )
            }
            if updates
            else {}
        )
        linkable = await self.updates.linkable_update_ids(
            [
                update.id
                for update in updates
                if update.status == "verified" and update.submission_revision is not None
            ]
        )
        actions_by_id: dict[UUID, list[SupervisorUpdateAction]] = {}
        if actor is not None and updates:
            project_ids = {update.project_id for update in updates}
            project_rows = (
                await self.session.execute(
                    select(Project.id, Project.status).where(
                        Project.id.in_(project_ids),
                        Project.deleted_at.is_(None),
                    )
                )
            ).all()
            non_deleted_projects = {pid for pid, _ in project_rows}
            active_projects = {pid for pid, status in project_rows if status == "active"}
            if actor.role in COMPANY_RESOURCE_ROLES:
                member_projects = set(
                    await self.session.scalars(
                        select(ProjectMember.project_id).where(
                            ProjectMember.project_id.in_(project_ids),
                            ProjectMember.user_id == actor.id,
                            ProjectMember.deleted_at.is_(None),
                        )
                    )
                )
            else:
                member_projects = set(
                    await accessible_project_ids(
                        self.session, actor, project_ids=project_ids
                    ) or []
                )
            company_wide = actor.role in COMPANY_RESOURCE_ROLES
            verified_owned = [
                update
                for update in updates
                if update.status == "verified"
                and update.supervisor_id == actor.id
                and actor.role in SUPERVISOR_ROLES
                and has_permission(actor, PERMISSION_REPORTS_SUBMIT)
            ]
            blocked_correction_dates: set[tuple[UUID, object]] = set()
            if verified_owned:
                verified_projects = {u.project_id for u in verified_owned}
                verified_dates = {u.update_date for u in verified_owned}
                open_rows = (
                    await self.session.execute(
                        select(SupervisorUpdate.project_id, SupervisorUpdate.update_date).where(
                            SupervisorUpdate.supervisor_id == actor.id,
                            SupervisorUpdate.project_id.in_(verified_projects),
                            SupervisorUpdate.update_date.in_(verified_dates),
                            SupervisorUpdate.deleted_at.is_(None),
                            SupervisorUpdate.status != "verified",
                        )
                    )
                ).all()
                blocked_correction_dates = {(pid, d) for pid, d in open_rows}
            for update in updates:
                submission = reviewers.get(update.id)
                project_exists = update.project_id in non_deleted_projects
                project_active = update.project_id in active_projects
                is_member = update.project_id in member_projects
                has_access = company_wide or is_member
                allowed: list[SupervisorUpdateAction] = []
                if self._can_edit_update(
                    update, actor, project_exists=project_exists, has_access=has_access
                ):
                    allowed.append("edit")
                if self._can_submit_update(
                    update, actor, project_active=project_active, has_access=has_access
                ):
                    allowed.append("submit")
                if self._can_review_update(
                    update,
                    submission,
                    actor,
                    stage="qs",
                    project_active=project_active,
                    is_member=is_member,
                ):
                    allowed.append("review_qs")
                if self._can_review_update(
                    update,
                    submission,
                    actor,
                    stage="engineer",
                    project_active=project_active,
                    is_member=is_member,
                ):
                    allowed.append("review_engineer")
                if (
                    actor.role in SUPERVISOR_ROLES
                    and has_permission(actor, PERMISSION_REPORTS_SUBMIT)
                    and update.supervisor_id == actor.id
                    and update.status == "verified"
                    and project_exists
                    and has_access
                    and (update.project_id, update.update_date) not in blocked_correction_dates
                ):
                    allowed.append("correct")
                actions_by_id[update.id] = allowed
        return [
            SupervisorUpdateResponse.model_validate(update).model_copy(
                update={
                    "verified_by_name": names.get(update.verified_by)
                    if update.verified_by is not None
                    else None,
                    "supervisor_name": names.get(update.supervisor_id),
                    "gpm_confirmation": self.uses_gpm_confirmation(reviewers.get(update.id)),
                    "pending_reviewer_id": self._pending_reviewer(update, reviewers.get(update.id)),
                    "eligible_for_report": update.id in linkable,
                    "allowed_actions": actions_by_id.get(update.id, []),
                }
            )
            for update in updates
        ]

    @staticmethod
    def _pending_reviewer(
        update: SupervisorUpdate, submission: SupervisorUpdateSubmission | None
    ) -> UUID | None:
        if submission is None:
            return None
        if update.status == "pending_qs":
            return submission.qs_id
        if update.status == "pending_engineer":
            return submission.engineer_id
        return None

    async def create_supervisor_update(
        self,
        payload: SupervisorUpdateCreateRequest,
        actor: User,
        *,
        previous: SupervisorUpdate | None = None,
        reason: str | None = None,
    ) -> SupervisorUpdate:
        ensure_permission(actor, PERMISSION_REPORTS_SUBMIT)
        if actor.role not in SUPERVISOR_ROLES:
            raise AppException(
                "Only site supervisors can create supervisor updates.",
                status_code=403,
                error_code="SUPERVISOR_UPDATE_FORBIDDEN",
            )
        await self._ensure_project_member(payload.project_id, actor)
        self._validate_day_type(payload.day_type)
        if previous is None:
            self._validate_previous_date(
                payload,
                route_template="/api/v1/supervisor-updates",
                method="POST",
            )
        update = SupervisorUpdate(
            project_id=payload.project_id,
            supervisor_id=actor.id,
            previous_id=previous.id if previous else None,
            update_date=payload.update_date,
            day_type=payload.day_type,
            work_location=payload.work_location,
            attendance_count=payload.attendance_count,
            overtime_hours=payload.overtime_hours,
            progress_notes=payload.progress_notes,
            delay_notes=payload.delay_notes,
            required_notes=payload.required_notes,
            attachment_refs=[ref.model_dump() for ref in payload.attachment_refs],
            status="draft",
        )
        self._update_progress_fields(update, payload)
        try:
            await self.updates.add(update)
            await self.audit.record(
                action="supervisor_updates.corrected" if previous else "supervisor_updates.created",
                comments=reason,
                user_id=actor.id,
                entity_type="supervisor_updates",
                entity_id=update.id,
                new_values={"project_id": str(update.project_id), "date": str(update.update_date)},
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "You already have a draft or submitted update for this project date.",
                status_code=409,
                error_code="SUPERVISOR_UPDATE_EXISTS",
            ) from exc
        return update

    async def correct_verified_update(
        self, update_id: UUID, payload: SupervisorUpdateCorrectionRequest, actor: User
    ) -> SupervisorUpdate:
        await self.updates.lock_correction_roots([update_id])
        original = await self.updates.get_by_id(update_id, for_update=True)
        if original is None or original.supervisor_id != actor.id:
            raise NotFoundException("Supervisor update")
        self._check_draft_revision(original, payload.expected_revision)
        if original.status != "verified":
            raise AppException("Only confirmed progress can be corrected here.", status_code=409)
        if original.project_id != payload.project_id or original.update_date != payload.update_date:
            raise AppException("A correction must retain project and date.", status_code=422)
        reason = payload.reason.strip()
        if not reason:
            raise AppException("A correction reason is required.", status_code=422)
        return await self.create_supervisor_update(payload, actor, previous=original, reason=reason)

    async def update_supervisor_update(
        self,
        update_id: UUID,
        payload: SupervisorUpdateCreateRequest,
        actor: User,
    ) -> SupervisorUpdate:
        ensure_permission(actor, PERMISSION_REPORTS_SUBMIT)
        if actor.role not in SUPERVISOR_ROLES:
            raise AppException(
                "This role cannot edit supervisor updates.",
                status_code=403,
                error_code="SUPERVISOR_UPDATE_FORBIDDEN",
            )
        update = await self.updates.get_by_id(update_id, for_update=True)
        if not update:
            raise NotFoundException("Supervisor update")
        if update.supervisor_id != actor.id:
            raise NotFoundException("Supervisor update")
        legacy = update.status == "submitted" and update.submission_revision is None
        correcting = update.status in {"returned", "rejected"} or legacy
        if update.status != "draft" and not correcting:
            raise AppException(
                "Only drafts or returned site updates can be edited.",
                status_code=409,
                error_code="SUPERVISOR_UPDATE_LOCKED",
            )
        if correcting or payload.expected_revision is not None or update.submission_revision:
            self._check_draft_revision(update, payload.expected_revision)
        if (correcting or update.submission_revision or update.previous_id) and (
            update.project_id != payload.project_id or update.update_date != payload.update_date
        ):
            raise AppException(
                "A corrected update must keep its original project and reporting date.",
                status_code=422,
                error_code="SUPERVISOR_CORRECTION_SCOPE_INVALID",
            )
        await self._ensure_project_member(payload.project_id, actor)
        self._validate_day_type(payload.day_type)
        if not correcting and update.submission_revision is None and update.previous_id is None:
            self._validate_previous_date(
                payload,
                route_template="/api/v1/supervisor-updates/{update_id}",
                method="PUT",
                stored_date=update.update_date,
            )
        if update.project_id != payload.project_id and await self.session.scalar(
            select(Photo.id)
            .where(
                Photo.entity_type == "supervisor_update",
                Photo.entity_id == update.id,
                Photo.deleted_at.is_(None),
            )
            .limit(1)
        ):
            raise AppException(
                "Remove the draft's uploaded files before changing its project.",
                status_code=409,
                error_code="SUPERVISOR_EVIDENCE_PROJECT_LOCKED",
            )
        update.project_id = payload.project_id
        update.update_date = payload.update_date
        update.day_type = payload.day_type
        update.work_location = payload.work_location
        update.attendance_count = payload.attendance_count
        update.overtime_hours = payload.overtime_hours
        update.progress_notes = payload.progress_notes
        update.delay_notes = payload.delay_notes
        update.required_notes = payload.required_notes
        update.attachment_refs = [ref.model_dump() for ref in payload.attachment_refs]
        self._update_progress_fields(update, payload)
        update.status = "draft"
        update.revision += 1
        await self.audit.record(
            action="supervisor_updates.autosaved",
            user_id=actor.id,
            entity_type="supervisor_updates",
            entity_id=update.id,
            new_values={"project_id": str(update.project_id), "date": str(update.update_date)},
        )
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "You already have a draft or submitted update for this project date.",
                status_code=409,
                error_code="SUPERVISOR_UPDATE_EXISTS",
            ) from exc
        return update

    @staticmethod
    def _update_progress_fields(
        update: SupervisorUpdate, payload: SupervisorUpdateCreateRequest
    ) -> None:
        update.activity_scope = (payload.activity_scope or "").strip() or None
        update.remaining_work = (payload.remaining_work or "").strip() or None
        update.completed_area = (payload.completed_area or "").strip() or None
        update.completed_quantity = payload.completed_quantity
        update.quantity_unit = (payload.quantity_unit or "").strip() or None
        update.progress_percentage = payload.progress_percentage

    @staticmethod
    def _check_draft_revision(update: SupervisorUpdate, expected: int | None) -> None:
        if update.revision != expected:
            raise AppException(
                "Reload the site update before making further changes.",
                status_code=409,
                error_code="SITE_UPDATE_REVISION_CONFLICT",
            )

    async def submit_supervisor_update(
        self, update_id: UUID, actor: User, expected_revision: int
    ) -> SupervisorUpdate:
        ensure_permission(actor, PERMISSION_REPORTS_SUBMIT)
        if actor.role not in SUPERVISOR_ROLES:
            raise PermissionDeniedException("submit site progress")
        update = await self.updates.get_by_id(update_id, for_update=True)
        if not update or update.supervisor_id != actor.id:
            raise NotFoundException("Supervisor update")
        self._check_draft_revision(update, expected_revision)
        if update.status != "draft":
            raise AppException(
                "Only draft updates can be submitted.",
                status_code=409,
                error_code="SUPERVISOR_UPDATE_LOCKED",
            )
        await self._ensure_project_member(update.project_id, actor)
        await self._ensure_active_project(update.project_id)
        if (
            not update.activity_scope
            or not update.remaining_work
            or not update.progress_notes.strip()
        ):
            raise AppException(
                "Enter work scope, completed work and remaining work before submitting.",
                status_code=422,
                error_code="SITE_PROGRESS_DETAILS_REQUIRED",
            )
        photos = list(
            await self.session.scalars(
                select(Photo.id)
                .where(
                    Photo.entity_type == "supervisor_update",
                    Photo.entity_id == update.id,
                    Photo.kind == "photo",
                    Photo.uploaded_by == actor.id,
                    Photo.deleted_at.is_(None),
                    Photo.processing_status == "ready",
                    Photo.classification == "operational",
                )
                .order_by(Photo.created_at, Photo.id)
            )
        )
        if not photos:
            raise AppException(
                "Upload at least one photograph before submitting site progress.",
                status_code=422,
                error_code="SITE_PROGRESS_PHOTO_REQUIRED",
            )
        reviewers = ApprovalService(self.session)
        needs_qs = update.completed_quantity is not None or bool(update.completed_area)
        if needs_qs:
            engineer = await self._require_progress_gpm(update.project_id, reviewers, {actor.id})
            qs = await reviewers.require_project_reviewer(
                update.project_id, ROLE_QUANTITY_SURVEYOR, excluded_user_ids={actor.id, engineer.id}
            )
        else:
            engineer = await reviewers.require_project_reviewer(
                update.project_id, PROJECT_ENGINEER_REVIEW_ROLES, excluded_user_ids={actor.id}
            )
            qs = None
        update.submission_revision = (update.submission_revision or 0) + 1
        update.revision += 1
        update.status = "pending_qs" if qs else "pending_engineer"
        update.submitted_at = utc_now()
        snapshot = SupervisorUpdateCreateRequest.model_validate(update, from_attributes=True)
        requirements = snapshot.model_dump(mode="json", exclude={"expected_revision"})
        if qs:
            # Older snapshots keep their Site Engineer assignment and wire stage.
            requirements["confirmation_role"] = ROLE_GROUP_PROJECT_MANAGER
        self.session.add(
            SupervisorUpdateSubmission(
                update_id=update.id,
                submission_revision=update.submission_revision,
                requirements=requirements,
                evidence_ids=[str(photo) for photo in photos],
                engineer_id=engineer.id,
                qs_id=qs.id if qs else None,
            )
        )
        await self.audit.record(
            action="supervisor_updates.submitted",
            user_id=actor.id,
            entity_type="supervisor_updates",
            entity_id=update.id,
            new_values={
                "submission_revision": update.submission_revision,
                "status": update.status,
            },
        )
        await self._notify(
            update,
            qs.id if qs else engineer.id,
            "Site progress awaiting review",
            "Review the submitted progress and photographs.",
        )
        await self.session.commit()
        return update

    @staticmethod
    async def _require_progress_gpm(
        project_id: UUID, reviewers: ApprovalService, excluded: set[UUID],
        approver_id: UUID | None = None,
    ) -> User:
        try:
            return await reviewers.require_project_reviewer(
                project_id, ROLE_GROUP_PROJECT_MANAGER,
                excluded_user_ids=excluded, approver_id=approver_id,
            )
        except AppException as exc:
            if exc.error_code != "APPROVER_NOT_CONFIGURED":
                raise
            raise AppException(
                "Assign an active Group Project Manager to this project before submitting "
                "progress requiring QS verification. If an assigned reviewer has lost access, "
                "contact the project administrator.",
                status_code=409,
                error_code="SITE_PROGRESS_GPM_REQUIRED",
            ) from exc

    async def review_supervisor_update(
        self, update_id: UUID, payload: SupervisorUpdateDecisionRequest, actor: User
    ) -> SupervisorUpdate:
        roles = (
            (ROLE_QUANTITY_SURVEYOR,) if payload.stage == "qs" else PROJECT_ENGINEER_REVIEW_ROLES
        )
        if actor.role not in roles:
            raise PermissionDeniedException("perform this progress review")
        await self.updates.lock_correction_roots([update_id])
        update = await self.updates.get_by_id(update_id, for_update=True)
        if update is None:
            raise NotFoundException("Supervisor update")
        await ensure_entity_access(self.session, "supervisor_update", update.id, actor)
        submission = await self.session.get(
            SupervisorUpdateSubmission, (update.id, update.submission_revision)
        )
        if submission is None or update.submission_revision != payload.expected_submission_revision:
            raise AppException(
                "Reload the submitted progress before deciding.",
                status_code=409,
                error_code="SUBMISSION_REVISION_CONFLICT",
            )
        if self._pending_reviewer(update, submission) != actor.id:
            raise PermissionDeniedException("review this supervisor submission")
        if update.status != f"pending_{payload.stage}":
            raise AppException(
                "This review stage is no longer open.",
                status_code=409,
                error_code="SUPERVISOR_REVIEW_STAGE_INVALID",
            )
        await self._ensure_active_project(update.project_id)
        reviewers = ApprovalService(self.session)
        uses_gpm = self.uses_gpm_confirmation(submission)
        if uses_gpm and payload.stage == "engineer":
            roles = (ROLE_GROUP_PROJECT_MANAGER,)
            if actor.role not in roles or actor.id == submission.qs_id:
                raise PermissionDeniedException("confirm this supervisor submission")
        await reviewers.require_project_reviewer(
            update.project_id,
            roles,
            approver_id=actor.id,
            excluded_user_ids={update.supervisor_id},
        )
        if uses_gpm and payload.stage == "qs" and payload.decision == "approved":
            await self._require_progress_gpm(
                update.project_id, reviewers, {update.supervisor_id, actor.id},
                approver_id=submission.engineer_id,
            )
        comments = (payload.comments or "").strip() or None
        if payload.decision != "approved" and comments is None:
            raise AppException(
                "Give a reason for returning or rejecting progress.",
                status_code=422,
                error_code="DECISION_REASON_REQUIRED",
            )
        now = utc_now()
        if payload.stage == "qs":
            submission.qs_decision = payload.decision
            submission.qs_decided_at = now
            submission.qs_comments = comments
        else:
            if submission.qs_id is not None and (
                submission.qs_decision != "approved" or submission.qs_decided_at is None
            ):
                raise AppException(
                    "Independent QS confirmation is required.",
                    status_code=409,
                    error_code="QS_REVIEW_REQUIRED",
                )
            submission.engineer_decision = payload.decision
            submission.engineer_decided_at = now
            submission.engineer_comments = comments
        if payload.decision != "approved":
            update.status = payload.decision
            await self._notify(
                update, update.supervisor_id, f"Site progress {update.status}", comments or ""
            )
        elif payload.stage == "qs":
            update.status = "pending_engineer"
            await self._notify(
                update,
                submission.engineer_id,
                "Site progress awaiting GPM confirmation" if uses_gpm
                else "Site progress awaiting technical confirmation",
                "The independent quantity and area check is complete.",
            )
        else:
            update.status = "verified"
            update.verified_by = actor.id
            update.verified_at = now
            update.verification_notes = comments
            await self._notify(
                update,
                update.supervisor_id,
                "Site progress confirmed",
                "The Group Project Manager confirmed the submitted progress." if uses_gpm
                else "The independent technical review is complete.",
            )
        if uses_gpm and payload.stage == "engineer" and submission.qs_id is not None:
            outcome = "confirmed" if update.status == "verified" else update.status
            await self._notify(
                update, submission.qs_id, f"Site progress {outcome}",
                "The Group Project Manager recorded a decision on progress you verified.",
            )
        update.revision += 1
        await self.audit.record(
            action=f"supervisor_updates.review.{payload.stage}.{payload.decision}",
            user_id=actor.id,
            entity_type="supervisor_updates",
            entity_id=update.id,
            comments=comments,
            new_values={"submission_revision": update.submission_revision, "status": update.status},
        )
        await self.session.commit()
        return update

    async def supervisor_submission_history(
        self, update_id: UUID, actor: User
    ) -> list[SupervisorUpdateSubmission]:
        await ensure_entity_access(self.session, "supervisor_update", update_id, actor)
        query = select(SupervisorUpdateSubmission).where(
            SupervisorUpdateSubmission.update_id == update_id
        )
        if actor.role == ROLE_QUANTITY_SURVEYOR:
            query = query.where(SupervisorUpdateSubmission.qs_id == actor.id)
        return list(
            await self.session.scalars(
                query.order_by(SupervisorUpdateSubmission.submission_revision.desc())
            )
        )

    async def _ensure_active_project(self, project_id: UUID) -> None:
        if not await self.session.scalar(
            select(Project.id)
            .where(
                Project.id == project_id, Project.status == "active", Project.deleted_at.is_(None)
            )
            .with_for_update(read=True)
        ):
            raise NotFoundException("Active project")

    async def _notify(self, update: SupervisorUpdate, user_id: UUID, title: str, body: str) -> None:
        await NotificationService(self.session).create(
            user_id=user_id,
            title=title,
            body=append_link(
                body,
                label="Open site progress",
                url=build_frontend_url(
                    "/reports/supervisor-update", query={"updateId": str(update.id)}
                ),
            ),
            notification_type="report",
            reference_type="supervisor_update",
            reference_id=update.id,
        )

    async def can_deliver_notification_email(self, notification: Notification) -> bool:
        """Revalidate a queued site-progress email against the current assigned review stage."""
        if (
            notification.reference_type != "supervisor_update"
            or notification.reference_id is None
            or notification.event_revision is None
        ):
            return False

        update = await self.session.scalar(
            select(SupervisorUpdate)
            .where(
                SupervisorUpdate.id == notification.reference_id,
                SupervisorUpdate.deleted_at.is_(None),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if update is None or update.submission_revision != notification.event_revision:
            return False
        submission = await self.session.get(
            SupervisorUpdateSubmission, (update.id, notification.event_revision)
        )
        recipient = await self.session.scalar(
            select(User).where(
                User.id == notification.user_id,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
        project = await self.session.scalar(
            select(Project).where(Project.id == update.project_id, Project.deleted_at.is_(None))
        )
        if submission is None or recipient is None or recipient.email is None or project is None:
            return False

        event_code = notification.event_code
        expected_role: str | tuple[str, ...] | None = None
        expected_user_id: UUID | None = None
        needs_open_project = False
        current_state = False

        if event_code == "submitted_qs":
            expected_role = ROLE_QUANTITY_SURVEYOR
            expected_user_id = submission.qs_id
            needs_open_project = True
            current_state = update.status == "pending_qs" and submission.qs_decision is None
        elif event_code == "submitted_engineer":
            expected_role = PROJECT_ENGINEER_REVIEW_ROLES
            expected_user_id = submission.engineer_id
            needs_open_project = True
            current_state = (
                update.status == "pending_engineer"
                and submission.qs_id is None
                and submission.engineer_decision is None
            )
        elif event_code == "qs_approved":
            expected_role = ROLE_GROUP_PROJECT_MANAGER
            expected_user_id = submission.engineer_id
            needs_open_project = True
            current_state = (
                update.status == "pending_engineer"
                and self.uses_gpm_confirmation(submission)
                and submission.qs_id is not None
                and submission.qs_decision == "approved"
                and submission.engineer_decision is None
            )
        elif event_code in {"confirmed_supervisor", "returned_supervisor", "rejected_supervisor"}:
            expected_user_id = update.supervisor_id
            current_state = (
                (
                    event_code == "confirmed_supervisor"
                    and update.status == "verified"
                    and submission.engineer_decision == "approved"
                    and (submission.qs_id is None or submission.qs_decision == "approved")
                )
                or (
                    event_code == "returned_supervisor"
                    and update.status == "returned"
                    and (
                        submission.qs_decision == "returned"
                        or submission.engineer_decision == "returned"
                    )
                )
                or (
                    event_code == "rejected_supervisor"
                    and update.status == "rejected"
                    and (
                        submission.qs_decision == "rejected"
                        or submission.engineer_decision == "rejected"
                    )
                )
            )
        elif event_code in {"confirmed_qs", "returned_qs", "rejected_qs"}:
            expected_role = ROLE_QUANTITY_SURVEYOR
            expected_user_id = submission.qs_id
            current_state = (
                (
                    event_code == "confirmed_qs"
                    and update.status == "verified"
                    and self.uses_gpm_confirmation(submission)
                    and submission.qs_decision == "approved"
                    and submission.engineer_decision == "approved"
                )
                or (
                    event_code == "returned_qs"
                    and update.status == "returned"
                    and submission.qs_decision == "approved"
                    and submission.engineer_decision == "returned"
                )
                or (
                    event_code == "rejected_qs"
                    and update.status == "rejected"
                    and submission.qs_decision == "approved"
                    and submission.engineer_decision == "rejected"
                )
            )
        else:
            return False

        if not current_state or expected_user_id != recipient.id:
            return False
        if needs_open_project and project.status != "active":
            return False

        if expected_role is not None:
            try:
                await ApprovalService(self.session).require_project_reviewer(
                    update.project_id,
                    expected_role,
                    approver_id=recipient.id,
                    excluded_user_ids={update.supervisor_id},
                )
            except AppException:
                return False
            return True

        if recipient.role not in SUPERVISOR_ROLES:
            return False
        return bool(
            await self.session.scalar(
                select(ProjectMember.id).where(
                    ProjectMember.project_id == update.project_id,
                    ProjectMember.user_id == recipient.id,
                    ProjectMember.deleted_at.is_(None),
                )
            )
        )

    async def list_supervisor_updates(
        self,
        *,
        current_user: User,
        project_id: UUID | None,
        status: str | None,
        limit: int,
        offset: int,
        review_only: bool = False,
        reporting_date: date | None = None,
        supervisor_search: str | None = None,
        update_id: UUID | None = None,
    ) -> tuple[list[SupervisorUpdate], int]:
        self._validate_status(status)
        is_supervisor = current_user.role in SUPERVISOR_ROLES
        supervisor_id = current_user.id if is_supervisor else None
        project_ids: list[UUID] | None = None
        reviewer_id = None
        if review_only and current_user.role == ROLE_QUANTITY_SURVEYOR:
            if project_id is None:
                raise AppException(
                    "Choose an assigned project to verify site progress.",
                    status_code=422,
                    error_code="SUPERVISOR_UPDATE_PROJECT_REQUIRED",
                )
            await self._ensure_project_member(project_id, current_user)
            reviewer_id = current_user.id
        elif is_supervisor:
            project_ids = await accessible_project_ids(self.session, current_user) or []
            if project_id is not None:
                await self._ensure_project_member(project_id, current_user)
            elif not project_ids:
                return [], 0
        elif (
            current_user.role in OFFICIAL_REPORT_AUTHOR_ROLES
            and has_permission(current_user, PERMISSION_REPORTS_SUBMIT)
            and not has_permission(current_user, PERMISSION_REPORTS_VIEW)
        ):
            # Keep official report evidence selection project-explicit and confirmed-only.
            if project_id is None:
                raise AppException(
                    "Choose an assigned project to view confirmed supervisor updates.",
                    status_code=422,
                    error_code="SUPERVISOR_UPDATE_PROJECT_REQUIRED",
                )
            await self._ensure_project_member(project_id, current_user)
            status = "verified"
        elif (
            has_permission(current_user, PERMISSION_REPORTS_VIEW)
            and current_user.role not in COMPANY_RESOURCE_ROLES
        ):
            if project_id is not None:
                await self._ensure_project_member(project_id, current_user)
            else:
                project_ids = await accessible_project_ids(self.session, current_user) or []
        elif current_user.role not in COMPANY_RESOURCE_ROLES and not is_supervisor:
            raise AppException(
                "You do not have access to supervisor updates.",
                status_code=403,
                error_code="SUPERVISOR_UPDATE_FORBIDDEN",
            )
        return await self.updates.list_updates(
            project_id=project_id,
            supervisor_id=supervisor_id,
            status=status,
            limit=min(limit, 200),
            offset=max(offset, 0),
            project_ids=project_ids,
            qs_reviewer_id=reviewer_id,
            reporting_date=reporting_date,
            supervisor_search=supervisor_search,
            update_id=update_id,
        )

    async def _ensure_project_member(self, project_id: UUID, actor: User) -> None:
        project = await self.projects.get_by_id(project_id)
        if not project:
            raise NotFoundException("Project")
        if actor.role in COMPANY_RESOURCE_ROLES:
            return
        if actor.role == ROLE_QUANTITY_SURVEYOR:
            accessible = await accessible_project_ids(
                self.session, actor, project_ids={project_id}
            ) or []
            if project_id not in accessible:
                raise NotFoundException("Project")
        else:
            members = await self.projects.list_members(project_id)
            if not any(member.user_id == actor.id for member in members):
                raise NotFoundException("Project")

    @staticmethod
    def _validate_previous_date(
        payload: SupervisorUpdateCreateRequest,
        *,
        route_template: str,
        method: str,
        stored_date: date | None = None,
    ) -> None:
        server_business_date = business_today()
        earliest_permitted_date = server_business_date - timedelta(days=1)
        if payload.update_date >= earliest_permitted_date:
            return

        timezone = get_settings().business_timezone
        message = (
            "The site update date is earlier than the permitted reporting period. "
            f"The server business date is {server_business_date.isoformat()}; the earliest "
            f"permitted date is {earliest_permitted_date.isoformat()} in {timezone}. "
            "No draft date or evidence was changed. If this is a legitimate late completion, "
            "contact Operations. Do not change the date unless it accurately reflects the work."
        )
        context = get_log_context()
        release_sha = os.environ.get("APP_COMMIT_SHA", "").strip().lower()
        release_version = release_sha if re.fullmatch(r"[0-9a-f]{40}", release_sha) else "unknown"
        clear_log_context()
        try:
            logger.warning(
                "supervisor_update_date_rejected",
                event_type="business_rule_rejection",
                request_id=context.request_id or "unknown",
                route_template=route_template,
                method=method,
                error_code="PREVIOUS_DATE_UPDATE_UNSUPPORTED",
                submitted_reporting_date=payload.update_date.isoformat(),
                stored_reporting_date=stored_date.isoformat() if stored_date else None,
                server_business_date=server_business_date.isoformat(),
                earliest_permitted_date=earliest_permitted_date.isoformat(),
                business_timezone=timezone,
                release_version=release_version,
            )
        finally:
            bind_log_context(**asdict(context))

        raise AppException(
            message,
            status_code=409,
            error_code="PREVIOUS_DATE_UPDATE_UNSUPPORTED",
            errors=[ErrorDetail(field="update_date", message=message)],
        )

    def _validate_day_type(self, day_type: str) -> None:
        if day_type not in {"weekday", "friday", "public_holiday"}:
            raise AppException("Invalid day type.", status_code=422, error_code="INVALID_DAY_TYPE")

    def _validate_status(self, status: str | None) -> None:
        if status and status not in SUPERVISOR_UPDATE_STATUSES:
            raise AppException(
                "Invalid supervisor update status.",
                status_code=422,
                error_code="INVALID_SUPERVISOR_UPDATE_STATUS",
            )
