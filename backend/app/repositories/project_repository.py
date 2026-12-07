from uuid import UUID

from sqlalchemy import Select, and_, false, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models.boq_item import BoqItem
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.project_milestone import ProjectMilestone
from app.models.project_task import ProjectTask
from app.models.user import User
from app.repositories.user_repository import business_user_visibility


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def next_project_sequence(self) -> int:
        result = await self.session.execute(text("SELECT nextval('project_code_seq')"))
        return int(result.scalar_one())

    async def membership_state(self, project_id: UUID, user_id: UUID) -> tuple[bool, bool]:
        deleted_dates = (await self.session.scalars(
            select(ProjectMember.deleted_at).where(
                ProjectMember.project_id == project_id, ProjectMember.user_id == user_id
            )
        )).all()
        return any(deleted is None for deleted in deleted_dates), bool(deleted_dates)

    async def has_project_code(self, code: str) -> bool:
        return bool(await self.session.scalar(select(
            select(Project.id).where(Project.code == code).exists()
        )))

    async def get_by_id(self, project_id: UUID, *, for_update: bool = False) -> Project | None:
        query = select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        return await self.session.scalar(query)

    async def list_projects(
        self,
        *,
        current_user_id: UUID,
        unrestricted: bool,
        project_ids: set[UUID] | None = None,
        status: str | None,
        search: str | None,
        limit: int,
        offset: int,
        own_unassigned_statuses: tuple[str, ...] = (),
    ) -> tuple[list[tuple[Project, bool]], int]:
        query: Select = select(Project).where(Project.deleted_at.is_(None))
        assignment_required: ColumnElement[bool] = false()
        if project_ids is not None:
            query = query.where(Project.id.in_(project_ids))
        elif not unrestricted:
            membership = select(ProjectMember.id).where(
                ProjectMember.project_id == Project.id, ProjectMember.user_id == current_user_id
            )
            active_membership = membership.where(ProjectMember.deleted_at.is_(None)).exists()
            if own_unassigned_statuses:
                # A former assignment must not be recovered through creator visibility.
                assignment_required = and_(
                    Project.created_by == current_user_id,
                    Project.status.in_(own_unassigned_statuses),
                    ~membership.exists(),
                )
                query = query.where(or_(active_membership, assignment_required))
            else:
                query = query.where(active_membership)
        if status:
            query = query.where(Project.status == status)
        if search:
            pattern = f"%{search.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(Project.name).like(pattern),
                    func.lower(Project.code).like(pattern),
                    and_(
                        ~assignment_required,
                        or_(
                            func.lower(Project.client_name).like(pattern),
                            func.lower(Project.contract_number).like(pattern),
                        ),
                    ),
                )
            )
        count_query = select(func.count()).select_from(
            query.with_only_columns(Project.id).subquery()
        )
        total = await self.session.scalar(count_query)
        result = await self.session.execute(
            query.add_columns(assignment_required)
            .order_by(Project.created_at.desc(), Project.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return [(project, bool(required)) for project, required in result], int(total or 0)

    async def add_project(self, project: Project) -> Project:
        self.session.add(project)
        await self.session.flush()
        return project

    async def add_member(self, member: ProjectMember) -> ProjectMember:
        self.session.add(member)
        await self.session.flush()
        return member

    async def get_member(self, project_id: UUID, user_id: UUID) -> ProjectMember | None:
        return await self.session.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
                ProjectMember.deleted_at.is_(None),
            )
        )

    async def list_members(
        self, project_id: UUID, *, business_directory: bool = False
    ) -> list[ProjectMember]:
        query = select(ProjectMember).where(
            ProjectMember.project_id == project_id, ProjectMember.deleted_at.is_(None)
        )
        if business_directory:
            query = query.join(User, User.id == ProjectMember.user_id).where(
                business_user_visibility()
            )
        result = await self.session.execute(query.order_by(ProjectMember.assigned_at.asc()))
        return list(result.scalars().all())

    async def list_project_ids_for_user(
        self,
        user_id: UUID,
        *,
        include_all_without_membership: bool = False,
        project_ids: set[UUID] | None = None,
    ) -> list[UUID]:
        if include_all_without_membership:
            has_membership = select(ProjectMember.id).where(
                ProjectMember.project_id == Project.id,
                ProjectMember.user_id == user_id,
            )
            has_active_membership = has_membership.where(
                ProjectMember.deleted_at.is_(None)
            ).exists()
            query = (
                select(Project.id)
                .where(
                    Project.deleted_at.is_(None),
                    or_(
                        ~has_membership.exists(),
                        has_active_membership,
                    ),
                )
            )
            if project_ids is not None:
                query = query.where(Project.id.in_(project_ids))
            result = await self.session.execute(
                query.order_by(Project.name.asc(), Project.id.asc())
            )
            return list(result.scalars().all())

        query = (
            select(ProjectMember.project_id)
            .join(Project, Project.id == ProjectMember.project_id)
            .where(
                ProjectMember.user_id == user_id,
                ProjectMember.deleted_at.is_(None),
                Project.deleted_at.is_(None),
            )
        )
        if project_ids is not None:
            query = query.where(ProjectMember.project_id.in_(project_ids))
        result = await self.session.execute(query.order_by(ProjectMember.assigned_at.asc()))
        return list(result.scalars().all())

    async def add_milestone(self, milestone: ProjectMilestone) -> ProjectMilestone:
        self.session.add(milestone)
        await self.session.flush()
        return milestone

    async def list_milestones(self, project_id: UUID) -> list[ProjectMilestone]:
        result = await self.session.execute(
            select(ProjectMilestone)
            .where(ProjectMilestone.project_id == project_id, ProjectMilestone.deleted_at.is_(None))
            .order_by(ProjectMilestone.sort_order.asc(), ProjectMilestone.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_milestone(self, project_id: UUID, milestone_id: UUID) -> ProjectMilestone | None:
        result = await self.session.execute(
            select(ProjectMilestone).where(
                ProjectMilestone.id == milestone_id,
                ProjectMilestone.project_id == project_id,
                ProjectMilestone.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def add_task(self, task: ProjectTask) -> ProjectTask:
        self.session.add(task)
        await self.session.flush()
        return task

    async def get_task(self, project_id: UUID, task_id: UUID) -> ProjectTask | None:
        result = await self.session.execute(
            select(ProjectTask).where(
                ProjectTask.id == task_id,
                ProjectTask.project_id == project_id,
                ProjectTask.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def list_tasks(self, project_id: UUID) -> list[ProjectTask]:
        result = await self.session.execute(
            select(ProjectTask)
            .where(ProjectTask.project_id == project_id, ProjectTask.deleted_at.is_(None))
            .order_by(ProjectTask.sort_order.asc(), ProjectTask.created_at.asc())
        )
        return list(result.scalars().all())

    async def add_boq_item(self, item: BoqItem) -> BoqItem:
        self.session.add(item)
        await self.session.flush()
        return item

    async def list_boq_items(self, project_id: UUID) -> list[BoqItem]:
        result = await self.session.execute(
            select(BoqItem)
            .where(BoqItem.project_id == project_id, BoqItem.deleted_at.is_(None))
            .order_by(BoqItem.item_code.asc())
        )
        return list(result.scalars().all())
