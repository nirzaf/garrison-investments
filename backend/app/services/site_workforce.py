"""Site workers share the employee, encrypted identity, shift and compensation stores."""

import hmac
import re
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError

from app.models.hr import (
    HrCompensationTerm,
    HrEmployee,
    HrEmployeePrivate,
    HrPosition,
    HrShiftAssignment,
    HrWorkCalendar,
)
from app.models.project import Project
from app.models.user import User
from app.schemas.hr import (
    CompensationTermCreateRequest,
    CompensationTermDecisionRequest,
    CompensationTermResponse,
    EmployeeCreateRequest,
    EmployeeUpdateRequest,
    ShiftAssignmentChangeRequest,
    ShiftAssignmentCreateRequest,
)
from app.schemas.site_workforce import (
    AllocationOptions,
    SalaryChange,
    SalaryPage,
    SalaryRow,
    SiteAllocation,
    SiteIdentity,
    SiteOption,
    SiteSchedule,
    Trade,
    TradeEdit,
    TradeInput,
    WorkbookResult,
    WorkerEdit,
    WorkerPage,
    WorkerProfile,
    WorkerRecord,
    WorkerRegistration,
)
from app.services.hr_crypto import (
    _derive_fernet_key,
    decrypt_hr_value,
    encrypt_hr_value,
    mask_identifier,
)
from app.services.hr_payroll_snapshot import lock_payroll_periods
from app.services.hr_service import HrService
from app.services.hr_workbook import _read_workbook_rows
from app.utils.exceptions import AppException, ErrorDetail, NotFoundException
from app.utils.permissions import (
    SITE_ALLOCATE,
    SITE_APPROVE,
    SITE_IDENTITY,
    SITE_MANAGE,
    SITE_PAY,
    ensure_permission,
    has_permission,
)


class SiteWorkforce(HrService):
    async def worker(self, worker_id: UUID, *, lock: bool = False) -> HrEmployee:
        emp = await self._require_employee(worker_id, for_update=lock)
        if emp.workforce_type != "site_worker":
            raise NotFoundException("Site worker")
        return emp

    async def categories(self) -> list[Trade]:
        rows = await self.session.scalars(
            select(HrPosition)
            .where(HrPosition.site_category, HrPosition.deleted_at.is_(None))
            .order_by(HrPosition.title)
        )
        return [Trade.model_validate(r) for r in rows]

    async def trade(self, id: UUID, *, active: bool = True) -> HrPosition:
        row = await self.session.scalar(
            select(HrPosition)
            .where(HrPosition.id == id, HrPosition.site_category, HrPosition.deleted_at.is_(None))
            .with_for_update()
        )
        if row is None or (active and not row.is_active):
            raise NotFoundException("Site category")
        return row

    async def save_trade(
        self, data: TradeInput | TradeEdit, actor: User, trade_id: UUID | None = None
    ) -> Trade:
        ensure_permission(actor, SITE_MANAGE)
        if isinstance(data, TradeInput):
            row = HrPosition(**data.model_dump(), site_category=True)
            self.session.add(row)
        else:
            if trade_id is None:
                raise NotFoundException("Site category")
            row = await self.trade(trade_id, active=False)
            if data.expected_updated_at != row.updated_at:
                raise AppException("Refresh the category before editing.", status_code=409)
            row.title, row.is_active, row.headcount_limit = (
                data.title,
                data.is_active,
                data.headcount_limit,
            )
        try:
            await self.session.flush()
            await self.audit.record(
                action="hr.site_category.saved",
                user_id=actor.id,
                entity_id=row.id,
                entity_type="hr_positions",
                new_values={
                    "code": row.code,
                    "active": row.is_active,
                    "limit": row.headcount_limit,
                },
            )
            await self._commit_and_refresh(row)
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException("Position code already in use.", status_code=409) from exc
        return Trade.model_validate(row)

    async def options(self) -> AllocationOptions:
        projects = await self.session.scalars(
            select(Project)
            .where(Project.deleted_at.is_(None), Project.status == "active")
            .order_by(Project.name)
        )
        calendars = await self.session.scalars(
            select(HrWorkCalendar)
            .where(
                HrWorkCalendar.status == "published",
                HrWorkCalendar.deleted_at.is_(None),
                HrWorkCalendar.effective_from.is_not(None),
                HrWorkCalendar.effective_to.is_not(None),
            )
            .order_by(HrWorkCalendar.name)
        )
        return AllocationOptions(
            projects=[SiteOption.model_validate(p) for p in projects],
            calendars=[SiteSchedule.model_validate(c) for c in calendars],
        )

    @staticmethod
    def record(emp: HrEmployee, category: str | None) -> WorkerRecord:
        return WorkerRecord(
            id=emp.id,
            employee_code=emp.employee_code,
            full_name=emp.full_name,
            mobile=emp.work_phone,
            category_id=emp.position_id,
            category=category,
            employment_status=emp.employment_status,
            employment_category=emp.employment_category,
            join_date=emp.join_date,
            record_revision=emp.record_revision,
        )

    async def register_page(self, search: str, limit: int, offset: int) -> WorkerPage:
        q = (
            select(HrEmployee, HrPosition.title)
            .outerjoin(HrPosition, HrPosition.id == HrEmployee.position_id)
            .where(HrEmployee.workforce_type == "site_worker", HrEmployee.deleted_at.is_(None))
        )
        if search:
            term = f"%{search.strip()}%"
            q = q.where(
                or_(
                    HrEmployee.employee_code.ilike(term),
                    HrEmployee.full_name.ilike(term),
                    HrPosition.title.ilike(term),
                )
            )
        total = await self.session.scalar(select(func.count()).select_from(q.subquery()))
        rows = await self.session.execute(
            q.order_by(HrEmployee.full_name, HrEmployee.id).limit(limit).offset(offset)
        )
        return WorkerPage(total=total or 0, items=[self.record(e, title) for e, title in rows])

    async def profile(self, id: UUID) -> WorkerProfile:
        emp = await self.worker(id)
        category = await self.session.scalar(
            select(HrPosition.title).where(HrPosition.id == emp.position_id)
        )
        shifts, _ = await self.list_shift_assignments(employee_id=id)
        return WorkerProfile(**self.record(emp, category).model_dump(), shifts=shifts)

    async def save_identity(self, emp: HrEmployee, data: SiteIdentity, actor: User) -> None:
        priv = await self.session.scalar(
            select(HrEmployeePrivate).where(HrEmployeePrivate.employee_id == emp.id)
        )
        if priv is None:
            priv = HrEmployeePrivate(employee_id=emp.id)
            self.session.add(priv)
        number = re.sub("[^A-Z0-9]", "", data.passport_number.upper())
        if len(number) < 3:
            raise AppException("Invalid passport number.", status_code=422)
        priv.passport_fingerprint = hmac.digest(
            _derive_fernet_key(),
            f"site-passport:v1:{data.passport_country}:{number}".encode(),
            "sha256",
        ).hex()
        priv.passport_encrypted = encrypt_hr_value(data.passport_number)
        priv.passport_masked = mask_identifier(data.passport_number)
        priv.passport_country = data.passport_country
        priv.passport_expiry = data.passport_expiry
        priv.nationality = data.nationality
        priv.worker_remarks_encrypted = encrypt_hr_value(data.remarks)
        priv.updated_by_id = actor.id
        await self.audit.record(
            action="hr.site_identity.saved",
            user_id=actor.id,
            entity_id=emp.id,
            entity_type="hr_employees",
        )
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppException(
                "This passport and issuing country are already registered.",
                status_code=409,
                error_code="DUPLICATE_PASSPORT",
            ) from exc

    async def identity(self, id: UUID, actor: User) -> SiteIdentity:
        ensure_permission(actor, SITE_IDENTITY)
        await self.worker(id)
        p = await self.session.scalar(
            select(HrEmployeePrivate).where(HrEmployeePrivate.employee_id == id)
        )
        if not p or not p.passport_country:
            raise NotFoundException("Worker identity")
        await self.audit.record(
            action="hr.site_identity.viewed",
            user_id=actor.id,
            entity_id=id,
            entity_type="hr_employees",
        )
        await self.session.commit()
        return SiteIdentity(
            passport_country=p.passport_country,
            passport_number=decrypt_hr_value(p.passport_encrypted) or "",
            passport_expiry=p.passport_expiry,
            nationality=p.nationality,
            remarks=decrypt_hr_value(p.worker_remarks_encrypted),
        )

    async def stage_worker(self, data: WorkerRegistration, actor: User) -> HrEmployee:
        ensure_permission(actor, SITE_MANAGE)
        if data.allocation:
            ensure_permission(actor, SITE_ALLOCATE)
            await lock_payroll_periods(self.session)
        await self.trade(data.category_id)
        code = data.employee_code
        if not code:
            while True:
                value = await self.session.scalar(text("SELECT nextval('hr_worker_code_seq')"))
                code = f"SW-{value:06d}"
                if not await self.session.scalar(
                    select(HrEmployee.id).where(func.upper(HrEmployee.employee_code) == code)
                ):
                    break
        elif code.startswith("DRAFT-") or await self.session.scalar(
            select(HrEmployee.id).where(func.upper(HrEmployee.employee_code) == code)
        ):
            raise AppException("Employee code reserved or in use.", status_code=409)
        names = data.full_name.split(maxsplit=1)
        emp = await self._stage_employee(
            EmployeeCreateRequest(
                employee_code=code,
                first_name=names[0],
                last_name=names[-1],
                full_name=data.full_name,
                work_phone=data.mobile,
                position_id=data.category_id,
                employment_status=data.employment_status,
                employment_category=data.employment_category,
                join_date=data.join_date,
            ),
            actor,
            site_worker=True,
        )
        await self.save_identity(emp, data, actor)
        await self._stage_compensation(
            CompensationTermCreateRequest(
                employee_id=emp.id,
                effective_from=data.join_date,
                base_salary=data.base_salary,
                pay_frequency=data.pay_frequency,
                currency=data.currency,
            ),
            actor,
        )
        if data.allocation:
            await self.allocate(emp.id, data.allocation, actor, commit=False)
        return emp

    async def register(self, data: WorkerRegistration, actor: User) -> WorkerProfile:
        emp = await self.stage_worker(data, actor)
        await self.session.commit()
        return await self.profile(emp.id)

    async def edit(self, id: UUID, data: WorkerEdit, actor: User) -> WorkerProfile:
        ensure_permission(actor, SITE_MANAGE)
        emp = await self.worker(id, lock=True)
        if data.identity:
            ensure_permission(actor, SITE_IDENTITY)
        if data.category_id != emp.position_id:
            await self.trade(data.category_id)
        changes = EmployeeUpdateRequest(
            expected_revision=data.expected_revision,
            work_phone=data.mobile,
            reason="Site workforce profile update",
        )
        if data.category_id != emp.position_id:
            changes.position_id = data.category_id
        from app.utils.time import business_today

        await self._stage_employee_update(emp, changes, actor, "updated", business_today())
        if data.identity:
            await self.save_identity(emp, data.identity, actor)
        await self.session.commit()
        return await self.profile(id)

    async def allocate(
        self, id: UUID, data: SiteAllocation, actor: User, *, commit: bool = True
    ) -> None:
        ensure_permission(actor, SITE_ALLOCATE)
        await lock_payroll_periods(self.session)
        emp = await self.worker(id, lock=True)
        if emp.employment_status not in {"active", "on_probation", "on_leave", "notice_period"}:
            raise AppException("Worker is not active.", status_code=409)
        project = await self._require_open_project(data.project_id)
        if project.status != "active":
            raise AppException("Select an active project.", status_code=409)
        cal = await self._require_work_calendar(data.calendar_id, for_update=True)
        await self.create_shift_assignment(
            ShiftAssignmentCreateRequest(
                **data.model_dump(),
                employee_id=id,
                start_time=cal.standard_start_time,
                end_time=cal.standard_end_time,
            ),
            actor,
            commit=commit,
        )

    async def transfer(
        self, id: UUID, shift_id: UUID, data: ShiftAssignmentChangeRequest, actor: User
    ) -> WorkerProfile:
        ensure_permission(actor, SITE_ALLOCATE)
        await lock_payroll_periods(self.session)
        await self.worker(id, lock=True)
        if not await self.session.scalar(
            select(HrShiftAssignment.id).where(
                HrShiftAssignment.employee_id == id, HrShiftAssignment.id == shift_id
            )
        ):
            raise NotFoundException("Shift")
        if (
            data.project_id
            and (await self._require_open_project(data.project_id)).status != "active"
        ):
            raise AppException("Select an active project.", status_code=409)
        await self.change_shift_assignment(shift_id, data, actor)
        return await self.profile(id)

    async def propose(self, id: UUID, data: SalaryChange, actor: User) -> CompensationTermResponse:
        ensure_permission(actor, SITE_PAY)
        emp = await self.worker(id, lock=True)
        if (emp.join_date and data.effective_from < emp.join_date) or (
            emp.termination_date and data.effective_from > emp.termination_date
        ):
            raise AppException("Choose a date during employment.", status_code=422)
        term = await self._stage_compensation(
            CompensationTermCreateRequest(employee_id=id, **data.model_dump()), actor
        )
        await self.session.commit()
        return self._compensation_term_response(term)

    async def decide_salary(
        self, term_id: UUID, data: CompensationTermDecisionRequest, actor: User
    ) -> CompensationTermResponse:
        ensure_permission(actor, SITE_APPROVE)
        id = await self.session.scalar(
            select(HrCompensationTerm.employee_id).where(HrCompensationTerm.id == term_id)
        )
        if not id:
            raise NotFoundException("Salary proposal")
        await self.worker(id)
        return await self._decide_compensation(term_id, data, actor)

    async def salaries(
        self, actor: User, worker_id: UUID | None, limit: int, offset: int
    ) -> SalaryPage:
        approve = has_permission(actor, SITE_APPROVE)
        if not approve:
            ensure_permission(actor, SITE_PAY)
        t = HrCompensationTerm
        q = (
            select(t, HrEmployee)
            .join(HrEmployee, HrEmployee.id == t.employee_id)
            .where(HrEmployee.workforce_type == "site_worker", HrEmployee.deleted_at.is_(None))
        )
        if approve:
            q = q.where(t.approval_status == "proposed", t.proposed_by_id != actor.id)
        if worker_id:
            q = q.where(t.employee_id == worker_id)
        count = await self.session.scalar(select(func.count()).select_from(q.subquery()))
        rows = await self.session.execute(
            q.order_by(t.created_at.desc(), t.id).limit(limit).offset(offset)
        )
        result = [
            SalaryRow(
                id=r.id,
                employee_code=e.employee_code,
                full_name=e.full_name,
                effective_from=r.effective_from,
                pay_frequency=r.pay_frequency,
                currency=r.currency,
                base_salary=decrypt_hr_value(r.base_salary_encrypted) or "",
                approval_status=r.approval_status,
                can_decide=approve,
            )
            for r, e in rows
        ]
        await self.audit.record(
            action="hr.site_salaries.viewed",
            user_id=actor.id,
            entity_type="hr_compensation_terms",
            new_values={"terms": [str(r.id) for r in result]},
        )
        await self.session.commit()
        return SalaryPage(items=result, total=count or 0)

    async def workbook(self, content: bytes, actor: User, apply: bool) -> WorkbookResult:
        ensure_permission(actor, SITE_MANAGE)
        rows = _read_workbook_rows(content)
        if not 1 <= len(rows) <= 100:
            raise AppException("Use 1 to 100 worker rows.", status_code=422)
        trades = {r.code: r.id for r in await self.categories() if r.is_active}
        for num, row in enumerate(rows, 2):
            try:
                values = {k: v for k, v in row.items() if v}
                category = trades.get(values.pop("category_code", "").upper())
                await self.stage_worker(
                    WorkerRegistration.model_validate(dict(values, category_id=category)), actor
                )
            except ValidationError as exc:
                # Only expose known column names, never uploaded values or arbitrary headers.
                fields = []
                for error in exc.errors(include_input=False):
                    field = error["loc"][0] if error["loc"] else None
                    if field == "category_id":
                        field = "category_code"
                    elif error["type"] == "extra_forbidden":
                        field = "columns"
                    elif field is None and exc.title == "WorkerRegistration":
                        field = "base_salary"
                    elif field not in WorkerRegistration.model_fields:
                        field = None
                    path = f"row[{num}]" + (f".{field}" if field else "")
                    fields.append(ErrorDetail(field=path, message="Check this value."))
                raise AppException(
                    f"Check worker row {num}.",
                    status_code=422,
                    error_code="WORKER_IMPORT_INVALID_ROW",
                    errors=fields,
                ) from exc
            except AppException as exc:
                raise AppException(
                    f"Row {num}. {exc.message}",
                    status_code=422,
                    error_code=exc.error_code,
                    errors=[ErrorDetail(field=f"row[{num}]", message="Check this row.")],
                ) from exc
        if apply:
            await self.session.commit()
        else:
            await self.session.rollback()
        return WorkbookResult(count=len(rows), applied=apply)
