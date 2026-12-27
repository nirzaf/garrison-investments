"""Bounded workforce exports and dashboard share a single roster projection."""

from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, or_, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hr import (
    HrAttendanceEntry as A,
)
from app.models.hr import (
    HrEmployee as E,
)
from app.models.hr import (
    HrPosition,
)
from app.models.hr import (
    HrRosterAllocation as R,
)
from app.models.hr import (
    HrShiftAssignment as S,
)
from app.models.hr import (
    HrSiteAttendanceSubmission as Review,
)
from app.models.project import Project
from app.models.user import User
from app.schemas.site_workforce import WorkforceDay, WorkforceFilter, WorkforceSummary
from app.services.authorization import accessible_project_ids
from app.services.hr_site_attendance_service import HrSiteAttendanceService as Attendance
from app.utils.exceptions import AppException, PermissionDeniedException
from app.utils.permissions import ROLE_HR_MANAGER, SITE_READ, has_permission


def obligations(day: date):
    # Restrict the join to employee/project pairs with an assignment or a site entry.
    pairs = union(
        select(R.employee_id, R.project_id).where(R.work_date == day, R.cancelled_at.is_(None)),
        select(S.employee_id, S.project_id).where(
            S.project_id.is_not(None),
            S.effective_from <= day,
            or_(S.effective_to.is_(None), S.effective_to >= day),
        ),
        select(A.employee_id, A.project_id).where(
            A.source == "site", A.work_date == day, A.status != "historical"
        ),
    ).subquery()
    return (
        select(
            Project.id,
            Project.name,
            Project.code,
            E.id,
            E.full_name,
            E.employee_code,
            E.employment_status,
            HrPosition.title,
            A,
            Review,
            User.full_name,
        )
        .select_from(pairs)
        .join(E, E.id == pairs.c.employee_id)
        .join(Project, Project.id == pairs.c.project_id)
        .outerjoin(HrPosition, E.position_id == HrPosition.id)
        .outerjoin(
            A,
            and_(
                A.employee_id == E.id,
                A.project_id == Project.id,
                A.work_date == day,
                A.source == "site",
                A.status != "historical",
            ),
        )
        .outerjoin(
            Review,
            and_(Review.entry_id == A.id, Review.submission_revision == A.site_submission_revision),
        )
        .outerjoin(User, User.id == Review.submitted_by)
        .where(
            Project.deleted_at.is_(None),
            E.deleted_at.is_(None),
            or_(
                A.id.is_not(None),
                and_(
                    *Attendance._worker_eligibility(pairs.c.project_id, day, historical=True),
                    ~Attendance._shift_rest_day(pairs.c.project_id, day),
                ),
            ),
        )
        .order_by(Project.name, E.employee_code)
    )


async def report(session: AsyncSession, actor: User, f: WorkforceFilter) -> WorkforceSummary:
    if not has_permission(actor, SITE_READ):
        Attendance._ensure_reader(actor)
    scope = None if actor.role == ROLE_HR_MANAGER else await accessible_project_ids(session, actor)
    if scope is not None and f.project_id and f.project_id not in scope:
        raise PermissionDeniedException("project attendance")
    span = (f.end - f.start).days + 1
    if not 1 <= span <= 31:
        raise AppException("Choose a range of 1 to 31 days.", status_code=422)
    items: list[WorkforceDay] = []
    previous: dict[UUID, UUID] = {}
    for n in range(span):
        day = f.start + timedelta(days=n)
        q = obligations(day)
        if scope is not None:
            q = q.where(Project.id.in_(scope))
        if f.project_id:
            q = q.where(Project.id == f.project_id)
        if f.project:
            q = q.where(
                or_(
                    Project.name.icontains(f.project, autoescape=True),
                    Project.code.icontains(f.project, autoescape=True),
                )
            )
        if f.worker:
            q = q.where(
                or_(E.employee_code.ilike(f"%{f.worker}%"), E.full_name.ilike(f"%{f.worker}%"))
            )
        if f.category:
            q = q.where(func.lower(HrPosition.title) == f.category.lower())
        if f.employment_status:
            q = q.where(E.employment_status == f.employment_status)
        if f.supervisor:
            q = q.where(User.full_name.ilike(f"%{f.supervisor}%"))
        if f.attendance_status:
            q = q.where(
                A.id.is_(None)
                if f.attendance_status == "unmarked"
                else A.attendance_status == f.attendance_status
            )
        rows = (await session.execute(q.limit(10001))).all()
        for (
            pid,
            project,
            code,
            eid,
            name,
            emp_code,
            status,
            trade,
            entry,
            revision,
            supervisor,
        ) in rows:
            stage = "unmarked"
            if entry:
                stage = Attendance._stage(entry, revision) if revision else "unverified"
                if stage == "approved":
                    stage = (
                        "confirmed"
                        if revision
                        and revision.engineer_decision == "approved"
                        and revision.hr_decision == "approved"
                        and revision.hr_id == entry.approved_by_id
                        and revision.hr_id
                        else "unverified"
                    )
            moved = eid in previous and previous[eid] != pid
            previous[eid] = pid
            if f.review_status and f.review_status != stage:
                continue
            items.append(
                WorkforceDay(
                    day=day,
                    project_id=pid,
                    project=f"{code} · {project}",
                    employee_code=emp_code,
                    name=name,
                    category=trade or "Other workers",
                    employment_status=status,
                    attendance_status=entry.attendance_status if entry else "unmarked",
                    hours=entry.worked_hours if entry else Decimal(0),
                    supervisor=supervisor,
                    stage=stage,
                    entry_id=entry.id if entry else None,
                    moved=moved,
                )
            )
        if len(items) > 10000 or len(rows) > 10000:
            raise AppException("More than 10,000 worker-days. Narrow the report.", status_code=422)
    counts = [i.attendance_status for i in items]
    return WorkforceSummary(
        expected=len(items),
        present=counts.count("present"),
        absent=counts.count("absent"),
        missing=counts.count("unmarked"),
        leave=counts.count("on_leave"),
        off_day=counts.count("off_day"),
        confirmed=sum(i.stage == "confirmed" for i in items),
        submitted=len(items) - counts.count("unmarked"),
        hours=sum((i.hours for i in items), Decimal(0)),
        items=items,
    )


def report_rows(result: WorkforceSummary) -> list[list[str]]:
    return [
        [
            "Date",
            "Project",
            "ID",
            "Name",
            "Trade",
            "Attendance",
            "Hours",
            "Review",
            "Submitted by",
            "Moved",
        ]
    ] + [
        [
            r.day.isoformat(),
            r.project,
            r.employee_code,
            r.name,
            r.category,
            r.attendance_status,
            str(r.hours),
            r.stage,
            r.supervisor or "",
            "Yes" if r.moved else "",
        ]
        for r in result.items
    ]
