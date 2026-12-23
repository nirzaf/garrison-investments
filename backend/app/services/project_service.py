from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.boq_item import BoqItem
from app.models.idempotency_record import IdempotencyRecord
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.project_milestone import ProjectMilestone
from app.models.project_task import ProjectTask
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.repositories.user_repository import UserRepository, is_super_admin_only_account
from app.schemas.projects import (
    BoqItemCreateRequest,
    ProjectAction,
    ProjectCreateRequest,
    ProjectMemberCreateRequest,
    ProjectOption,
    ProjectResponse,
    ProjectTaskCreateRequest,
    ProjectTaskResponse,
    ProjectTaskUpdateRequest,
    ProjectUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.authorization import accessible_project_ids
from app.services.idempotency import bind, lock_reservation, request_fingerprint
from app.services.storage_service import actor_auth_session, reload_verified_actor
from app.utils.exceptions import (
    AppException,
    ErrorDetail,
    NotFoundException,
    PermissionDeniedException,
)
from app.utils.permissions import (
    ALL_PROJECT_DOCUMENT_ROLES,
    COMPANY_RESOURCE_ROLES,
    PERMISSION_DOCUMENTS_VIEW,
    PERMISSION_FINANCIAL_VIEW,
    PERMISSION_PROJECTS_MANAGE,
    PERMISSION_PROJECTS_READ,
    PERMISSION_REPORTS_SUBMIT,
    PERMISSION_REPORTS_VIEW,
    ROLE_GROUP_PROJECT_MANAGER,
    ROLE_MEP_PROJECT_MANAGER,
    ensure_permission,
    has_permission,
)
from app.utils.security import utc_now

PROJECT_STATUSES = {"planning", "active", "on_hold", "completed", "cancelled"}
PROJECT_CREATE_ROUTE = "projects.create"
INTERACTIVE_INITIAL_STATUSES = {"planning", "active", "on_hold"}
PROJECT_TASK_STATUSES = {"not_started", "in_progress", "blocked", "completed", "cancelled"}
READ_ONLY_STATUSES = {"completed", "cancelled"}
UNRESTRICTED_PROJECT_ROLES = COMPANY_RESOURCE_ROLES
PROJECT_MANAGER_INITIAL_STATUSES = {
    ROLE_GROUP_PROJECT_MANAGER: ("planning", "active", "on_hold"),
    ROLE_MEP_PROJECT_MANAGER: ("planning",),
}


def planned_boq_amount(item: BoqItemCreateRequest, field: str) -> Decimal:
    amount = (item.planned_quantity * item.unit_rate).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    if amount >= Decimal("10000000000000"):
        raise ProjectService._invalid_field(
            field, "The planned amount is too large.", "BOQ_AMOUNT_TOO_LARGE"
        )
    return amount


def validate_project_status(status: str | None) -> None:
    if status and status not in PROJECT_STATUSES:
        raise AppException(
            "Invalid project status.", status_code=422, error_code="INVALID_PROJECT_STATUS"
        )


def validate_project_dates(start: date | None, end: date | None, end_field: str) -> None:
    if start is not None and end is not None and end < start:
        raise ProjectService._invalid_field(
            end_field, "End date must be on or after the start date.", "PROJECT_DATE_ORDER"
        )


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = ProjectRepository(session)
        self.users = UserRepository(session)
        self.audit = AuditService(session)

    async def list_projects(
        self,
        *,
        current_user: User,
        status: str | None,
        search: str | None,
        limit: int,
        offset: int,
        include_own_planning: bool = False,
        include_own_unassigned: bool = False,
    ) -> tuple[list[tuple[Project, bool]], int]:
        ensure_permission(current_user, PERMISSION_PROJECTS_READ)
        self._validate_status(status)
        own_statuses = PROJECT_MANAGER_INITIAL_STATUSES.get(current_user.role, ())
        if not include_own_unassigned:
            own_statuses = ("planning",) if include_own_planning and own_statuses else ()
        return await self.projects.list_projects(
            current_user_id=current_user.id,
            unrestricted=current_user.role in UNRESTRICTED_PROJECT_ROLES,
            status=status,
            search=search,
            limit=min(limit, 200),
            offset=max(offset, 0),
            own_unassigned_statuses=own_statuses,
        )

    async def list_report_project_options(
        self, actor: User, *, search: str | None, limit: int, offset: int
    ) -> tuple[list[ProjectOption], int]:
        if not (
            has_permission(actor, PERMISSION_REPORTS_SUBMIT)
            or has_permission(actor, PERMISSION_REPORTS_VIEW)
        ):
            raise PermissionDeniedException(PERMISSION_REPORTS_VIEW)
        return await self._list_project_options(actor, search=search, limit=limit, offset=offset)

    async def get_report_project_option(self, project_id: UUID, actor: User) -> ProjectOption:
        """Resolve a retained selection using the same current scope as report options."""
        if not (
            has_permission(actor, PERMISSION_REPORTS_SUBMIT)
            or has_permission(actor, PERMISSION_REPORTS_VIEW)
        ):
            raise PermissionDeniedException(PERMISSION_REPORTS_VIEW)
        project = await self.projects.get_by_id(project_id)
        if project is None:
            raise NotFoundException("Project")
        scope = await accessible_project_ids(self.session, actor, project_ids={project_id})
        if scope is not None and project_id not in scope:
            raise NotFoundException("Project")
        return ProjectOption.model_validate(project)

    async def list_document_project_options(
        self, actor: User, *, search: str | None, limit: int, offset: int
    ) -> tuple[list[ProjectOption], int]:
        ensure_permission(actor, PERMISSION_DOCUMENTS_VIEW)
        return await self._list_project_options(
            actor,
            search=search,
            limit=limit,
            offset=offset,
            all_projects=actor.role in ALL_PROJECT_DOCUMENT_ROLES,
        )

    async def _list_project_options(
        self,
        actor: User,
        *,
        search: str | None,
        limit: int,
        offset: int,
        all_projects: bool = False,
    ) -> tuple[list[ProjectOption], int]:
        scope = None if all_projects else await accessible_project_ids(self.session, actor)
        projects, total = await self.projects.list_projects(
            current_user_id=actor.id,
            unrestricted=scope is None,
            project_ids=set(scope) if scope is not None else None,
            status=None,
            search=search,
            limit=min(limit, 100),
            offset=max(offset, 0),
        )
        return [ProjectOption.model_validate(project) for project, _ in projects], total

    async def get_project_detail(self, project_id: UUID, current_user: User):
        ensure_permission(current_user, PERMISSION_PROJECTS_READ)
        project = await self._get_authorized_project(project_id, current_user)
        members = await self.projects.list_members(project.id, business_directory=True)
        milestones = await self.projects.list_milestones(project.id)
        boq_items = await self.projects.list_boq_items(project.id)
        return project, members, milestones, boq_items

    async def create_or_replay_project(
        self, payload: ProjectCreateRequest, actor: User, *, idempotency_key: str | None
    ) -> tuple[Project, bool]:
        reservation = None
        digest = None
        if idempotency_key is not None:
            digest = request_fingerprint(PROJECT_CREATE_ROUTE, actor.id, payload)
            reservation = await lock_reservation(
                self.session, key=idempotency_key, user_id=actor.id, route=PROJECT_CREATE_ROUTE
            )
        actor_id, role, revision = actor.id, actor.role, actor.access_revision
        auth_session_id = actor_auth_session(actor)
        await self._lock_membership_users(actor)
        current = await reload_verified_actor(
            self.session, actor_id=actor_id, expected_role=role,
            expected_access_revision=revision, auth_session_id=auth_session_id,
        )
        if reservation is not None and reservation.resource_id is not None:
            project = await self.projects.get_by_id(reservation.resource_id)
            if project is None:
                raise NotFoundException("Project")
            limited = False
            if current.role not in COMPANY_RESOURCE_ROLES:
                assigned, previously_assigned = await self.projects.membership_state(
                    project.id, current.id
                )
                if not assigned:
                    if not (
                        not previously_assigned
                        and project.created_by == current.id
                        and project.status in PROJECT_MANAGER_INITIAL_STATUSES.get(current.role, ())
                    ):
                        raise NotFoundException("Project")
                    limited = True
            if reservation.request_fingerprint != digest:
                raise AppException(
                    "This save key belongs to another request. Review the project register.",
                    status_code=409,
                    error_code="PROJECT_CREATE_KEY_CONFLICT",
                )
            return project, limited
        project = await self.create_project(
            payload, current, reservation=reservation, digest=digest
        )
        return project, False

    async def create_project(
        self, payload: ProjectCreateRequest, actor: User, *,
        reservation: IdempotencyRecord | None = None, digest: str | None = None,
    ) -> Project:
        ensure_permission(actor, PERMISSION_PROJECTS_MANAGE)
        if actor.role not in COMPANY_RESOURCE_ROLES and (
            payload.status not in PROJECT_MANAGER_INITIAL_STATUSES.get(actor.role, ())
        ):
            raise PermissionDeniedException(PERMISSION_PROJECTS_MANAGE)
        self._validate_status(payload.status)
        if payload.status not in INTERACTIVE_INITIAL_STATUSES:
            raise AppException(
                "Choose Planning, Active, or On Hold for a new project.",
                status_code=422,
                error_code="INVALID_PROJECT_STATUS",
            )
        self._validate_dates(payload.start_date, payload.target_end_date, "target_end_date")
        if actor.role not in COMPANY_RESOURCE_ROLES and (
            payload.budget_amount is not None or payload.boq_items
        ):
            raise PermissionDeniedException(PERMISSION_FINANCIAL_VIEW)
        amounts = self._validate_setup(payload)
        try:
            project = await self._insert_project(payload, actor.id)
            milestones = await self._create_milestones(project.id, payload)
            if payload.boq_items:
                await self._create_boq_items(project.id, payload.boq_items, amounts, milestones)
            if reservation is not None:
                winner_id = await bind(
                    self.session, key=reservation.key, user_id=actor.id, route=PROJECT_CREATE_ROUTE,
                    resource_type="project", resource_id=project.id, request_fingerprint=digest,
                )
                if winner_id != project.id:
                    raise AppException(
                        "This project save key belongs to another request.",
                        status_code=409,
                        error_code="PROJECT_CREATE_KEY_CONFLICT",
                    )
            await self.audit.record(
                action="projects.created",
                user_id=actor.id,
                entity_type="projects",
                entity_id=project.id,
                new_values={"code": project.code, "status": project.status},
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "Project code or BOQ item code already exists.",
                status_code=409,
                error_code="PROJECT_CONFLICT",
            ) from exc
        return project

    async def _insert_project(self, payload: ProjectCreateRequest, actor_id: UUID) -> Project:
        for _ in range(16):
            try:
                async with self.session.begin_nested():
                    code = await self._generate_project_code(payload.name)
                    if await self.projects.has_project_code(code):
                        continue
                    project = Project(
                        code=code,
                        created_by=actor_id,
                        **payload.model_dump(exclude={"milestones", "boq_items"}),
                    )
                    await self.projects.add_project(project)
                return project
            except IntegrityError as exc:
                cause: BaseException | None = exc.orig
                while cause is not None:
                    if getattr(cause, "constraint_name", None) == "uq_projects_code_active":
                        break
                    cause = cause.__cause__
                if cause is None:
                    raise
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) != "2200H":
                    raise
                break
        raise AppException(
            "Unable to allocate a project code. Contact support if the problem continues.",
            status_code=409,
            error_code="PROJECT_CONFLICT",
        )

    async def add_boq_item(
        self, project_id: UUID, payload: BoqItemCreateRequest, actor: User
    ) -> BoqItem:
        ensure_permission(actor, PERMISSION_PROJECTS_MANAGE)
        if not self._can_change_project_commercial_fields(actor):
            raise PermissionDeniedException(PERMISSION_PROJECTS_MANAGE)

        project = await self._get_editable_project(project_id, actor)
        existing_items = await self.projects.list_boq_items(project.id)
        item_code = payload.item_code.casefold()
        if any(item.item_code.casefold() == item_code for item in existing_items):
            raise self._invalid_field(
                "item_code", "BOQ item codes must be unique.", "BOQ_DUPLICATE_ITEM_CODE"
            )

        milestone_id = None
        if payload.milestone_name:
            milestone = next(
                (
                    item
                    for item in await self.projects.list_milestones(project.id)
                    if item.name.casefold() == payload.milestone_name.casefold()
                ),
                None,
            )
            if milestone is None:
                raise self._invalid_field(
                    "milestone_name",
                    "Select a milestone included in this project.",
                    "BOQ_UNKNOWN_MILESTONE",
                )
            milestone_id = milestone.id

        planned_amount = self._planned_boq_amount(payload, "unit_rate")
        item = BoqItem(
            project_id=project.id,
            milestone_id=milestone_id,
            item_code=payload.item_code,
            description=payload.description,
            discipline=payload.discipline,
            phase=payload.phase,
            unit=payload.unit,
            planned_quantity=payload.planned_quantity,
            unit_rate=payload.unit_rate,
            planned_amount=planned_amount,
        )
        try:
            await self.projects.add_boq_item(item)
            project.revision += 1
            await self.audit.record(
                action="projects.boq_item_added",
                user_id=actor.id,
                entity_type="projects",
                entity_id=project.id,
                new_values={
                    "project_id": str(project.id),
                    "boq_item_id": str(item.id),
                    "item_code": item.item_code,
                    "revision": project.revision,
                },
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "The BOQ item conflicts with an existing project item.",
                status_code=409,
                error_code="PROJECT_CONFLICT",
            ) from exc
        return item

    async def update_project(
        self,
        project_id: UUID,
        payload: ProjectUpdateRequest,
        actor: User,
    ) -> Project:
        project = await self._get_editable_project(project_id, actor)
        self._check_revision(
            project.revision, payload.expected_revision, "PROJECT_REVISION_CONFLICT"
        )
        proposed = payload.model_dump(exclude_unset=True, exclude={"expected_revision"})
        changes = {key: value for key, value in proposed.items() if getattr(project, key) != value}
        if not changes:
            return project
        self._validate_status(changes.get("status"))
        if "budget_amount" in changes and not self._can_change_project_commercial_fields(actor):
            raise PermissionDeniedException(PERMISSION_FINANCIAL_VIEW)
        start = changes.get("start_date", project.start_date)
        if "start_date" in changes or "target_end_date" in changes:
            self._validate_dates(
                start, changes.get("target_end_date", project.target_end_date), "target_end_date"
            )
        if "start_date" in changes or "actual_end_date" in changes:
            self._validate_dates(
                start, changes.get("actual_end_date", project.actual_end_date), "actual_end_date"
            )
        fields = set(changes) | {"revision"}
        old_values = ProjectResponse.model_validate(project).model_dump(mode="json", include=fields)
        for field, value in changes.items():
            setattr(project, field, value)
        project.revision += 1
        await self.audit.record(
            action="projects.updated",
            user_id=actor.id,
            entity_type="projects",
            entity_id=project.id,
            old_values=old_values,
            new_values=ProjectResponse.model_validate(project).model_dump(
                mode="json", include=fields
            ),
        )
        await self.session.commit()
        return project

    @staticmethod
    def can_manage_manual_membership(actor: User) -> bool:
        return (
            actor.is_active
            and actor.deleted_at is None
            and actor.role in COMPANY_RESOURCE_ROLES
            and has_permission(actor, PERMISSION_PROJECTS_MANAGE)
        )

    @staticmethod
    def _can_change_project_commercial_fields(actor: User) -> bool:
        return actor.role in COMPANY_RESOURCE_ROLES

    @staticmethod
    def project_is_editable(project: Project) -> bool:
        return project.status not in READ_ONLY_STATUSES

    def allowed_actions(self, project: Project, actor: User) -> list[ProjectAction]:
        actions: list[ProjectAction] = []
        if has_permission(actor, PERMISSION_PROJECTS_MANAGE):
            actions.append("review_hr_assignments")
            if self.project_is_editable(project):
                actions.extend(("edit_project", "manage_tasks"))
                if self._can_change_project_commercial_fields(actor):
                    actions.extend(("edit_budget", "add_boq_item"))
        return actions

    def _ensure_manual_membership(self, actor: User) -> None:
        if not self.can_manage_manual_membership(actor):
            raise PermissionDeniedException(PERMISSION_PROJECTS_MANAGE)

    async def assign_member(
        self,
        project_id: UUID,
        payload: ProjectMemberCreateRequest,
        actor: User,
    ) -> ProjectMember:
        self._ensure_manual_membership(actor)
        project = await self._get_editable_project(project_id, actor)
        self._check_revision(
            project.revision, payload.expected_revision, "PROJECT_REVISION_CONFLICT"
        )
        users = await self._lock_membership_users(actor, payload.user_id)
        self._ensure_manual_membership(users[actor.id])
        member = await self._assign_member(project, users.get(payload.user_id), payload, actor)
        await self.session.commit()
        return member

    async def _assign_member(
        self,
        project: Project,
        user: User | None,
        payload: ProjectMemberCreateRequest,
        actor: User,
    ) -> ProjectMember:
        if payload.user_id == actor.id:
            raise PermissionDeniedException(PERMISSION_PROJECTS_MANAGE)
        if not user or not user.is_active or is_super_admin_only_account(user.email):
            raise NotFoundException("User")
        member = ProjectMember(
            project_id=project.id,
            user_id=user.id,
            role_in_project=payload.role_in_project or None,
        )
        try:
            await self.projects.add_member(member)
            project.revision += 1
            await self.audit.record(
                action="projects.member_assigned",
                user_id=actor.id,
                entity_type="projects",
                entity_id=project.id,
                new_values={
                    "member_user_id": str(user.id),
                    "role_in_project": member.role_in_project,
                    "revision": project.revision,
                },
            )
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "User is already assigned to this project.",
                status_code=409,
                error_code="PROJECT_MEMBER_EXISTS",
            ) from exc
        return member

    async def revoke_member(
        self, project_id: UUID, user_id: UUID, expected_revision: int, actor: User
    ) -> int:
        self._ensure_manual_membership(actor)
        project = await self._get_editable_project(project_id, actor)
        self._check_revision(project.revision, expected_revision, "PROJECT_REVISION_CONFLICT")
        users = await self._lock_membership_users(actor, user_id)
        self._ensure_manual_membership(users[actor.id])
        await self._revoke_member(project, user_id, users.get(user_id), actor)
        await self.session.commit()
        return project.revision

    async def _revoke_member(
        self, project: Project, user_id: UUID, target: User | None, actor: User
    ) -> None:
        member = await self.projects.get_member(project.id, user_id)
        if not member or (target and is_super_admin_only_account(target.email)):
            raise AppException(
                "Project membership not found.",
                status_code=404,
                error_code="PROJECT_MEMBER_NOT_FOUND",
            )
        previous_revision = project.revision
        member.deleted_at = utc_now()
        project.revision += 1
        await self.audit.record(
            action="projects.member_revoked",
            user_id=actor.id,
            entity_type="projects",
            entity_id=project.id,
            old_values={
                "member_user_id": str(member.user_id),
                "role_in_project": member.role_in_project,
                "revision": previous_revision,
            },
            new_values={"revision": project.revision},
        )

    async def _lock_membership_users(self, actor: User, *targets: UUID) -> dict[UUID, User]:
        actor_access_revision = actor.access_revision
        actor_role = actor.role
        users = await self.users.lock_users(actor.id, *targets)
        current_actor = users.get(actor.id)
        if (
            not current_actor
            or not current_actor.is_active
            or current_actor.role != actor_role
            or current_actor.access_revision != actor_access_revision
        ):
            raise PermissionDeniedException(PERMISSION_PROJECTS_MANAGE)
        ensure_permission(current_actor, PERMISSION_PROJECTS_MANAGE)
        return users

    async def get_project(self, project_id: UUID, current_user: User) -> Project:
        ensure_permission(current_user, PERMISSION_PROJECTS_READ)
        return await self._get_authorized_project(project_id, current_user)

    async def list_members(self, project_id: UUID, current_user: User) -> list[ProjectMember]:
        project = await self.get_project(project_id, current_user)
        return await self.projects.list_members(project.id, business_directory=True)

    async def list_timeline(self, project_id: UUID, current_user: User):
        ensure_permission(current_user, PERMISSION_PROJECTS_READ)
        project = await self._get_authorized_project(project_id, current_user)
        milestones = await self.projects.list_milestones(project.id)
        tasks = await self.projects.list_tasks(project.id)
        return project, milestones, tasks

    async def create_task(
        self,
        project_id: UUID,
        payload: ProjectTaskCreateRequest,
        actor: User,
    ) -> ProjectTask:
        project = await self._get_editable_project(project_id, actor)
        values = payload.model_dump()
        await self._validate_task_fields(project.id, values)
        task = ProjectTask(project_id=project.id, **values)
        await self.projects.add_task(task)
        await self.audit.record(
            action="projects.task_created",
            user_id=actor.id,
            entity_type="project_tasks",
            entity_id=task.id,
            new_values={
                "project_id": str(project.id),
                "owner_id": str(payload.owner_id) if payload.owner_id else None,
                "status": task.status,
            },
        )
        await self.session.commit()
        return task

    async def update_task(
        self,
        project_id: UUID,
        task_id: UUID,
        payload: ProjectTaskUpdateRequest,
        actor: User,
    ) -> ProjectTask:
        project = await self._get_editable_project(project_id, actor)
        task = await self.projects.get_task(project.id, task_id)
        if task is None:
            raise NotFoundException("Task")
        self._check_revision(
            task.revision, payload.expected_revision, "PROJECT_TASK_REVISION_CONFLICT"
        )
        proposed = payload.model_dump(exclude_unset=True, exclude={"expected_revision"})
        changes = {key: value for key, value in proposed.items() if getattr(task, key) != value}
        if not changes:
            return task
        await self._validate_task_fields(project.id, changes, task=task)
        fields = set(changes) | {"revision"}
        old_values = ProjectTaskResponse.model_validate(task).model_dump(
            mode="json", include=fields
        )
        for field, value in changes.items():
            setattr(task, field, value)
        task.revision += 1
        await self.audit.record(
            action="projects.task_updated",
            user_id=actor.id,
            entity_type="project_tasks",
            entity_id=task.id,
            old_values=old_values,
            new_values=ProjectTaskResponse.model_validate(task).model_dump(
                mode="json", include=fields
            ),
        )
        await self.session.commit()
        return task

    def _validate_setup(self, payload: ProjectCreateRequest) -> list[Decimal]:
        milestone_names: set[str] = set()
        for index, milestone in enumerate(payload.milestones):
            field = f"milestones.{index}"
            name = milestone.name.casefold()
            if name in milestone_names:
                raise self._invalid_field(
                    f"{field}.name",
                    "Milestone names must be unique.",
                    "PROJECT_MILESTONE_DUPLICATE",
                )
            milestone_names.add(name)
            self._validate_dates(
                milestone.planned_start_date,
                milestone.planned_end_date,
                f"{field}.planned_end_date",
            )
        seen_codes: set[str] = set()
        amounts: list[Decimal] = []
        for index, item in enumerate(payload.boq_items):
            field = f"boq_items.{index}"
            code = item.item_code.casefold()
            if code in seen_codes:
                raise self._invalid_field(
                    f"{field}.item_code",
                    "BOQ item codes must be unique.",
                    "BOQ_DUPLICATE_ITEM_CODE",
                )
            seen_codes.add(code)
            if item.milestone_name and item.milestone_name.casefold() not in milestone_names:
                raise self._invalid_field(
                    f"{field}.milestone_name",
                    "Select a milestone included in this project.",
                    "BOQ_UNKNOWN_MILESTONE",
                )
            amounts.append(self._planned_boq_amount(item, f"{field}.unit_rate"))
        return amounts

    def _planned_boq_amount(self, item: BoqItemCreateRequest, field: str) -> Decimal:
        return planned_boq_amount(item, field)

    async def _validate_task_fields(
        self, project_id: UUID, fields: dict[str, Any], *, task: ProjectTask | None = None
    ) -> None:
        self._validate_task_status(fields.get("status"))
        for date_type in ("baseline", "planned", "actual"):
            start = f"{date_type}_start_date"
            end = f"{date_type}_end_date"
            if start in fields or end in fields:
                self._validate_dates(
                    fields.get(start, getattr(task, start, None)),
                    fields.get(end, getattr(task, end, None)),
                    end,
                )
        milestone_id = fields.get("milestone_id")
        if milestone_id and not await self.projects.get_milestone(project_id, milestone_id):
            raise self._invalid_field(
                "milestone_id",
                "Milestone does not belong to this project.",
                "PROJECT_TASK_INVALID_MILESTONE",
            )
        dependency_id = fields.get("dependency_task_id")
        if dependency_id:
            dependencies = {
                existing.id: existing.dependency_task_id
                for existing in await self.projects.list_tasks(project_id)
            }
            if dependency_id not in dependencies:
                raise self._invalid_field(
                    "dependency_task_id",
                    "Dependency task does not belong to this project.",
                    "PROJECT_TASK_INVALID_DEPENDENCY",
                )
            seen = {task.id} if task else set()
            while dependency_id is not None:
                if dependency_id in seen:
                    raise self._invalid_field(
                        "dependency_task_id",
                        "The dependency would create a cycle.",
                        "PROJECT_TASK_DEPENDENCY_CYCLE",
                    )
                seen.add(dependency_id)
                dependency_id = dependencies.get(dependency_id)
        owner_id = fields.get("owner_id")
        if owner_id:
            owner = await self.users.get_by_id(owner_id, for_update=True)
            if not owner or not owner.is_active or is_super_admin_only_account(owner.email):
                raise NotFoundException("User")

    async def _create_milestones(
        self,
        project_id: UUID,
        payload: ProjectCreateRequest,
    ) -> dict[str, UUID]:
        milestone_map: dict[str, UUID] = {}
        for index, milestone_payload in enumerate(payload.milestones):
            milestone = await self.projects.add_milestone(
                ProjectMilestone(
                    project_id=project_id,
                    name=milestone_payload.name.strip(),
                    discipline=milestone_payload.discipline,
                    planned_start_date=milestone_payload.planned_start_date,
                    planned_end_date=milestone_payload.planned_end_date,
                    sort_order=(
                        milestone_payload.sort_order
                        if "sort_order" in milestone_payload.model_fields_set
                        else index
                    ),
                )
            )
            milestone_map[milestone.name.casefold()] = milestone.id
        return milestone_map

    async def _create_boq_items(
        self,
        project_id: UUID,
        boq_items: list[BoqItemCreateRequest],
        amounts: list[Decimal],
        milestone_map: dict[str, UUID],
    ) -> None:
        for item, amount in zip(boq_items, amounts, strict=True):
            await self.projects.add_boq_item(
                BoqItem(
                    project_id=project_id,
                    milestone_id=milestone_map[item.milestone_name.casefold()]
                    if item.milestone_name
                    else None,
                    item_code=item.item_code,
                    description=item.description,
                    discipline=item.discipline,
                    phase=item.phase,
                    unit=item.unit,
                    planned_quantity=item.planned_quantity,
                    unit_rate=item.unit_rate,
                    planned_amount=amount,
                )
            )

    async def _get_editable_project(self, project_id: UUID, actor: User) -> Project:
        ensure_permission(actor, PERMISSION_PROJECTS_MANAGE)
        project = await self._get_authorized_project(project_id, actor, for_update=True)
        if not self.project_is_editable(project):
            raise AppException(
                "Completed or cancelled projects are read-only.",
                status_code=409,
                error_code="PROJECT_READ_ONLY",
            )
        return project

    async def _get_authorized_project(
        self, project_id: UUID, current_user: User, *, for_update: bool = False
    ) -> Project:
        project = await self.projects.get_by_id(project_id, for_update=for_update)
        if not project:
            raise NotFoundException("Project")
        if current_user.role in UNRESTRICTED_PROJECT_ROLES:
            return project
        members = await self.projects.list_members(project_id)
        if any(member.user_id == current_user.id for member in members):
            return project
        raise NotFoundException("Project")

    async def _generate_project_code(self, name: str) -> str:
        sequence = await self.projects.next_project_sequence()
        prefix = "".join(char for char in name.upper() if char.isalnum())[:3] or "PRJ"
        return f"{prefix}-{sequence:04d}"

    def _validate_status(self, status: str | None) -> None:
        validate_project_status(status)

    def _validate_task_status(self, status: str | None) -> None:
        if status and status not in PROJECT_TASK_STATUSES:
            raise AppException(
                "Invalid project task status.",
                status_code=422,
                error_code="INVALID_PROJECT_TASK_STATUS",
            )

    @staticmethod
    def _check_revision(revision: int, expected_revision: int | None, error_code: str) -> None:
        if expected_revision is not None and expected_revision != revision:
            raise AppException(
                "This record changed. Compare your edits with the latest version.",
                status_code=409,
                error_code=error_code,
            )

    def _validate_dates(self, start: date | None, end: date | None, end_field: str) -> None:
        validate_project_dates(start, end, end_field)

    @staticmethod
    def _invalid_field(field: str, message: str, error_code: str) -> AppException:
        return AppException(
            message,
            status_code=422,
            error_code=error_code,
            errors=[ErrorDetail(field=field, message=message)],
        )
