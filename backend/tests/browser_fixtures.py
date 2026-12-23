"""Start the isolated browser-test API or seed an account and project for one test."""

import argparse
import asyncio
import calendar
import json
import os
import secrets
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import uvicorn
from sqlalchemy.engine import make_url

from tests.password_fixtures import hash_fixture_password


def configure() -> None:
    database_url = os.environ.get(
        "BROWSER_TEST_DATABASE_URL",
        "postgresql+asyncpg://garrison:garrison_dev_password@127.0.0.1:5432/garrison_browser_test",
    )
    url = make_url(database_url)
    name = url.database or ""
    if url.host not in {"localhost", "127.0.0.1"} or not (
        name == "garrison_browser_test" or name.startswith("garrison_browser_test_")
    ):
        raise ValueError("Browser tests require a dedicated local garrison_browser_test database.")
    redis_url = os.environ.get("BROWSER_TEST_REDIS_URL", "redis://127.0.0.1:6379/8")
    s3_endpoint = os.environ.get("BROWSER_TEST_MINIO_ENDPOINT", "127.0.0.1:9000")
    if urlsplit(redis_url).hostname not in {"localhost", "127.0.0.1"} or urlsplit(
        f"http://{s3_endpoint}"
    ).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Browser tests require local Redis and object storage.")
    os.environ.update(
        APP_ENV="test",
        DATABASE_URL=database_url,
        REDIS_URL=redis_url,
        DEV_EXPOSE_OTP="true",
        AUTH_RATE_LIMIT_MAX_REQUESTS="60",
        EXCEPTION_EMAIL_ENABLED="false",
        HR_LINE_MANAGER_REVIEW_ENABLED="true",
        HR_SELF_TIME_SUBMISSION_ENABLED="true",
        LOG_LEVEL="WARNING",
        FRONTEND_BASE_URL="http://127.0.0.1:4325",
        SMTP_HOST="127.0.0.1",
        SMTP_PORT="1",
        USESEND_API_URL="http://127.0.0.1:1",
        USESEND_API_KEY="",
        MINIO_ENDPOINT=s3_endpoint,
        MINIO_BUCKET="garrison-browser-test",
        MINIO_SECURE="false",
        MINIO_PUBLIC_ENDPOINT=s3_endpoint,
        MINIO_PUBLIC_SECURE="false",
    )


async def seed_accounts(
    roles: list[str],
    existing_project_id: UUID | None = None,
    *,
    shared_project: bool = False,
) -> list[dict[str, str]]:
    from app.database import AsyncSessionLocal, engine
    from app.models.project import Project
    from app.models.project_member import ProjectMember
    from app.models.user import User
    from app.utils.time import business_today

    accounts: list[dict[str, str]] = []
    try:
        async with AsyncSessionLocal() as session:
            project_id = existing_project_id
            for role in roles:
                identifier = uuid4().hex[:12]
                email = f"browser-{identifier}@example.com"
                password = secrets.token_urlsafe(24)
                user = User(
                    email=email,
                    full_name=f"Browser Test {role.replace('_', ' ').title()} {identifier}",
                    role=role,
                    employee_code=f"E2E-{identifier}",
                    password_hash=hash_fixture_password(password),
                    must_change_password=False,
                )
                session.add(user)
                await session.flush()
                joining = project_id is not None
                if project_id is not None:
                    project = await session.get(Project, project_id)
                    if project is None:
                        raise ValueError("The browser-test project does not exist.")
                else:
                    project = Project(
                        name=f"Browser Test {identifier}",
                        code=f"E2E-{identifier}",
                        status="active",
                        scope_of_work="Browser regression tests",
                        target_end_date=business_today() + timedelta(days=60),
                        created_by=user.id,
                    )
                    session.add(project)
                    await session.flush()
                if role == "site_supervisor":
                    session.add(ProjectMember(project_id=project.id, user_id=user.id))
                if joining and (
                    role == "group_project_manager"
                    or (shared_project and role == "mep_project_manager")
                ):
                    session.add(
                        ProjectMember(
                            project_id=project.id,
                            user_id=user.id,
                            role_in_project=role,
                        )
                    )
                accounts.append(
                    {
                        "email": email,
                        "password": password,
                        "projectId": str(project.id),
                        "projectCode": project.code,
                    }
                )
                if shared_project:
                    project_id = project.id
            await session.commit()
    finally:
        await engine.dispose()
    return accounts


async def seed(role: str, existing_project_id: UUID | None) -> None:
    (account,) = await seed_accounts([role], existing_project_id)
    print(json.dumps(account))


async def seed_delegation() -> None:
    from app.database import AsyncSessionLocal, engine
    from app.models.approval import Approval
    from app.models.inventory import (
        InventoryItem,
        MaterialRequest,
        MaterialRequestLine,
        StorageLocation,
    )
    from app.models.project import Project
    from app.models.user import User
    from app.utils.security import hash_password, utc_now
    from app.utils.time import business_today

    identifier = uuid4().hex[:12]
    email = f"browser-delegator-{identifier}@example.com"
    password = secrets.token_urlsafe(24)
    title = f"Browser delegation {identifier}"
    candidate_name = "Browser Candidate 060"
    try:
        async with AsyncSessionLocal() as session:
            actor = User(
                email=email,
                full_name=f"Browser Test Operations Director {identifier}",
                role="operations_director",
                employee_code=f"E2E-{identifier}",
                password_hash=hash_password(password),
                must_change_password=False,
            )
            submitter = User(
                email=f"browser-submitter-{identifier}@example.com",
                full_name=f"Browser Submitter {identifier}",
                role="quantity_surveyor",
                employee_code=f"E2E-SUB-{identifier}",
                password_hash=hash_password(secrets.token_urlsafe(24)),
                must_change_password=False,
            )
            candidates = [
                User(
                    email=f"browser-candidate-{identifier}-{index:03d}@example.com",
                    full_name=f"Browser Candidate {index:03d}",
                    role="managing_director",
                    employee_code=f"E2E-CAN-{identifier}-{index:03d}",
                    password_hash=hash_password(secrets.token_urlsafe(24)),
                    must_change_password=False,
                )
                for index in range(61)
            ]
            project = Project(
                name=f"Browser Delegation {identifier}",
                code=f"BD-{identifier}",
                status="active",
                scope_of_work="Browser delegation search regression",
                target_end_date=business_today() + timedelta(days=30),
                created_by=actor.id,
            )
            session.add_all([actor, submitter, *candidates, project])
            await session.flush()
            location = StorageLocation(
                name=f"Browser Store {identifier}",
                code=f"BS-{identifier}",
                location_type="project_site",
                project_id=project.id,
            )
            item = InventoryItem(
                name=f"Browser item {identifier}",
                item_code=f"BI-{identifier}",
                category="Browser test",
                item_type="consumable",
                unit="each",
            )
            session.add_all([location, item])
            await session.flush()
            request = MaterialRequest(
                request_number=f"BR-{identifier}",
                project_id=project.id,
                requester_id=submitter.id,
                from_location_id=location.id,
                status="requested",
                notes="Disposable browser-test approval.",
            )
            session.add(request)
            await session.flush()
            approval = Approval(
                request_type="material_request",
                request_id=request.id,
                project_id=project.id,
                submitter_id=submitter.id,
                approver_id=actor.id,
                status="pending",
                title=title,
                submitted_at=utc_now(),
                due_at=utc_now() + timedelta(days=1),
            )
            session.add_all(
                [
                    MaterialRequestLine(
                        request_id=request.id,
                        item_id=item.id,
                        quantity=Decimal("1.000"),
                    ),
                    approval,
                ]
            )
            await session.flush()
            await session.commit()
    finally:
        await engine.dispose()
    print(
        json.dumps(
            {
                "email": email,
                "password": password,
                "approvalId": str(approval.id),
                "approvalTitle": title,
                "candidateId": str(candidates[60].id),
                "candidateName": candidate_name,
            }
        )
    )


async def seed_site_worker(project_id: UUID | None, rest_today: bool = False) -> None:
    from datetime import time

    from app.database import AsyncSessionLocal
    from app.models.hr import HrEmployee, HrShiftAssignment, HrWorkCalendar
    from app.utils.security import utc_now
    from app.utils.time import business_today

    day = business_today()
    # A resting worker needs later days too, so a test can replace the calendar from tomorrow.
    end = day + timedelta(days=30) if rest_today else day
    week = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    code = uuid4().hex[:10]
    async with AsyncSessionLocal() as session:
        employee = HrEmployee(
            employee_code=f"SITE-{code}",
            first_name="Browser",
            last_name="Site Worker",
            full_name="Browser Site Worker",
            employment_status="active",
            join_date=day,
        )
        calendar = HrWorkCalendar(
            code=f"SITE-{code}",
            name="Browser site hours" if project_id else f"Browser hours SITE-{code}",
            work_days_json=[name for name in week if not rest_today or name != week[day.weekday()]],
            project_id=project_id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day,
            effective_to=end,
        )
        session.add_all([employee, calendar])
        await session.flush()
        session.add(
            HrShiftAssignment(
                employee_id=employee.id,
                calendar_id=calendar.id,
                project_id=project_id,
                shift_name="Site",
                effective_from=day,
                effective_to=end,
                start_time=time(7),
                end_time=time(16),
            )
        )
        await session.commit()
        print(json.dumps({"id": str(employee.id), "code": employee.employee_code}))


async def seed_analytics_finance(project_id: UUID) -> None:
    """Create read-only finance facts for analytics browser coverage."""
    from app.database import AsyncSessionLocal, engine
    from app.models.finance import Invoice, Payment
    from app.models.project import Project
    from app.utils.security import utc_now

    try:
        async with AsyncSessionLocal() as session:
            project = await session.get(Project, project_id)
            if project is None or project.created_by is None:
                raise ValueError("The analytics browser-test project is unavailable.")
            first = Invoice(
                invoice_number=f"AN-{project_id.hex[:8]}-1",
                project_id=project.id,
                invoice_date=date(2024, 1, 1),
                due_date=date(2024, 1, 31),
                amount=Decimal("100.00"),
                tax_amount=Decimal("7.25"),
                total_amount=Decimal("107.25"),
                status="approved",
                payment_status="partial",
                created_by=project.created_by,
                approved_by=project.created_by,
                approved_at=utc_now(),
            )
            second = Invoice(
                invoice_number=f"AN-{project_id.hex[:8]}-2",
                project_id=project.id,
                invoice_date=date(2024, 1, 1),
                due_date=date(2024, 1, 31),
                amount=Decimal("100.00"),
                tax_amount=Decimal("7.25"),
                total_amount=Decimal("107.25"),
                status="approved",
                payment_status="unpaid",
                created_by=project.created_by,
                approved_by=project.created_by,
                approved_at=utc_now(),
            )
            session.add_all([first, second])
            await session.flush()
            session.add(
                Payment(
                    invoice_id=first.id,
                    payment_date=date(2024, 1, 15),
                    amount=Decimal("42.15"),
                    method="browser test fixture",
                    recorded_by=project.created_by,
                )
            )
            await session.commit()
    finally:
        await engine.dispose()
    print(json.dumps({"seeded": True, "projectId": str(project_id)}))


async def expire_login_challenge(challenge_id: UUID) -> None:
    from app.database import AsyncSessionLocal, engine
    from app.models.auth import AuthOtpChallenge
    from app.models.user import User

    try:
        async with AsyncSessionLocal() as session:
            challenge = await session.get(AuthOtpChallenge, challenge_id)
            user = await session.get(User, challenge.user_id) if challenge else None
            if (
                not challenge
                or challenge.purpose != "login"
                or challenge.consumed_at is not None
                or not user
                or not user.email.startswith("browser-")
                or not user.email.endswith("@example.com")
            ):
                raise ValueError("Expected an unconsumed browser fixture login challenge.")
            challenge.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await session.commit()
    finally:
        await engine.dispose()


async def seed_employee_payslip(employee_id: UUID, maker_id: UUID, reviewer_id: UUID) -> None:
    # This key belongs only to the Playwright run and is shared by its API and fixture process.
    os.environ["HR_ENCRYPTION_KEY"] = os.environ["BROWSER_TEST_HR_ENCRYPTION_KEY"]
    from sqlalchemy import select

    from app.database import AsyncSessionLocal, engine
    from app.models.hr import HrEmployee, HrPayrollPeriod
    from app.models.user import User
    from app.schemas.hr import (
        CompensationTermCreateRequest,
        CompensationTermDecisionRequest,
        PayrollPeriodCreateRequest,
        PayrollPolicyCreateRequest,
        PayrollRunCreateRequest,
    )
    from app.services.hr_payroll_snapshot import (
        approve_payroll_snapshot,
        calculate_payroll_snapshot,
        publish_payslips,
    )
    from app.services.hr_service import HrService
    from app.utils.permissions import (
        PERMISSION_HR_PAYROLL_APPROVE,
        PERMISSION_HR_PAYROLL_PREPARE,
        PERMISSION_HR_PAYROLL_SENSITIVE,
        ROLE_PERMISSIONS,
    )
    from app.utils.time import business_today
    try:
        async with AsyncSessionLocal() as session:
            employee = await session.get(HrEmployee, employee_id)
            maker = await session.get(User, maker_id)
            reviewer = await session.get(User, reviewer_id)
            recipient = (
                await session.get(User, employee.user_id) if employee and employee.user_id else None
            )
            if (
                employee is None
                or maker is None
                or reviewer is None
                or recipient is None
                or len({maker.id, reviewer.id, recipient.id}) != 3
                or maker.role != "hr_manager"
                or reviewer.role != "hr_manager"
                or not all(
                    user.email.startswith("browser-") and user.email.endswith("@example.com")
                    for user in (maker, reviewer, recipient)
                )
            ):
                raise ValueError("Expected three distinct browser fixture accounts.")
            # Scoped to this short-lived test process. The API retains its standard role grants.
            ROLE_PERMISSIONS["hr_manager"] |= {
                PERMISSION_HR_PAYROLL_PREPARE,
                PERMISSION_HR_PAYROLL_APPROVE,
                PERMISSION_HR_PAYROLL_SENSITIVE,
            }
            service = HrService(session)
            existing_periods = list(
                (
                    await session.execute(
                        select(HrPayrollPeriod.period_start, HrPayrollPeriod.period_end)
                    )
                ).all()
            )
            today = business_today()
            first_month_index = 2025 * 12
            current_month_index = today.year * 12 + today.month - 1
            last_closed_month_index = current_month_index - 1
            month_count = last_closed_month_index - first_month_index + 1
            if month_count < 1:
                raise RuntimeError("No closed synthetic payroll month is available.")
            start_offset = int(employee.id.hex[:8], 16) % month_count
            payroll_start = payroll_end = None
            for step in range(month_count):
                month_index = first_month_index + ((start_offset + step) % month_count)
                year = month_index // 12
                month = month_index % 12 + 1
                candidate_start = date(year, month, 1)
                candidate_end = date(year, month, calendar.monthrange(year, month)[1])
                if not any(
                    candidate_start <= existing_end and candidate_end >= existing_start
                    for existing_start, existing_end in existing_periods
                ):
                    payroll_start, payroll_end = candidate_start, candidate_end
                    break
            if payroll_start is None or payroll_end is None:
                raise RuntimeError("No unused synthetic payroll month is available.")
            term = await service.create_compensation_term(
                CompensationTermCreateRequest(
                    employee_id=employee.id,
                    effective_from=date(2025, 1, 1),
                    base_salary="100.05",
                    currency="LKR",
                ),
                maker,
            )
            await service.decide_compensation_term(
                term.id, CompensationTermDecisionRequest(decision="approve"), reviewer
            )
            period = await service.create_payroll_period(
                PayrollPeriodCreateRequest(
                    period_code=f"Synthetic Chrome payroll {employee.id.hex[:8]}",
                    period_start=payroll_start,
                    period_end=payroll_end,
                    pay_date=payroll_end + timedelta(days=1),
                ),
                maker,
            )
            policy = await service.create_payroll_policy(
                PayrollPolicyCreateRequest(
                    code=f"CHROME-PAY-{employee.id.hex[:8]}",
                    name="Synthetic Chrome policy",
                    rules_json={
                        "calculation_basis": "base_salary_only",
                        "currency": "LKR",
                        "rounding": "half_up",
                        "pay_frequency": "monthly",
                        "employee_deduction_rate": "0.10",
                    },
                ),
                maker,
            )
            await service.approve_payroll_policy(policy.id, reviewer)
            draft = await service.create_payroll_run(
                PayrollRunCreateRequest(payroll_period_id=period.id, policy_id=policy.id), maker
            )
            run = await calculate_payroll_snapshot(session, draft.id, [employee.id], maker)
            digest = run.snapshot_digest
            assert digest is not None
            await approve_payroll_snapshot(session, run.id, digest, reviewer)
            await publish_payslips(session, run.id, digest, reviewer)
            print(json.dumps({
                "runId": str(run.id),
                "periodStart": payroll_start.isoformat(),
                "periodEnd": payroll_end.isoformat(),
            }))
    finally:
        await engine.dispose()


async def seed_legacy_leave(employee_id: UUID, reviewer_id: UUID) -> None:
    from app.database import AsyncSessionLocal, engine
    from app.models.hr import HrLeaveLedger, HrLeaveRequest, HrLeaveType

    try:
        async with AsyncSessionLocal() as session:
            leave_type = HrLeaveType(
                code=f"E2E-LEGACY-{uuid4().hex[:12]}", name="Synthetic legacy leave", is_paid=False
            )
            session.add(leave_type)
            await session.flush()
            request = HrLeaveRequest(
                employee_id=employee_id,
                leave_type_id=leave_type.id,
                start_date=date(2036, 3, 30),
                end_date=date(2036, 4, 3),
                days_requested=Decimal("2.00"),
                status="approved",
                decided_by_id=reviewer_id,
                decided_at=datetime.now(UTC),
            )
            session.add(request)
            await session.flush()
            session.add(
                HrLeaveLedger(
                    employee_id=employee_id,
                    leave_type_id=leave_type.id,
                    entry_type="taken",
                    days_delta=Decimal("-2.00"),
                    leave_year=2036,
                    reference_request_id=request.id,
                    reason="Synthetic legacy fixture",
                )
            )
            await session.commit()
            print(json.dumps({"request_id": str(request.id)}))
    finally:
        await engine.dispose()


async def seed_document_archive(version_id: UUID, digest: str, state: str) -> None:
    from app.config import get_settings
    from app.database import AsyncSessionLocal, engine
    from app.models.document import DocumentVersion
    from app.models.document_archive import DocumentArchive, archive_source_fingerprint

    try:
        async with AsyncSessionLocal.begin() as session:
            version = await session.get_one(DocumentVersion, version_id)
            fingerprint = archive_source_fingerprint(version)
            if version.status != "superseded" or fingerprint is None:
                raise ValueError("This browser fixture requires a superseded version.")
            archive = await session.get(DocumentArchive, version_id)
            if archive is not None:
                archive.state = state
                return
            session.add(
                DocumentArchive(
                    document_version_id=version.id,
                    document_id=version.document_id,
                    source_bucket=get_settings().minio_bucket,
                    source_key=version.storage_path,
                    source_size=version.size_bytes,
                    source_mime=version.mime_type,
                    source_sha256=digest,
                    source_timestamp=version.created_at,
                    source_fingerprint=fingerprint,
                    tenant_id="fixture-tenant",
                    site_id="fixture-site",
                    list_id="fixture-list",
                    drive_id="fixture-drive",
                    parent_folder_id="fixture-folder",
                    remote_name=f"{version_id}.pdf",
                    remote_item_id=str(version_id),
                    remote_etag="fixture-etag",
                    remote_size=version.size_bytes,
                    remote_sha256=digest,
                    policy_revision="fixture",
                    policy_digest="a" * 64,
                    verified_at=datetime.now(UTC),
                    last_verification_result="verified",
                    state=state,
                    batch_id="b" * 64,
                    receipt_digest="c" * 64,
                )
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    from app.utils.permissions import BUSINESS_ROLES

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "seed",
            "seed-group",
            "seed-supervisor",
            "seed-delegation",
            "seed-analytics-finance",
            "seed-site-worker",
            "seed-employee-payslip",
            "seed-legacy-leave",
            "seed-document-archive",
            "serve",
            "expire-login",
        ],
    )
    parser.add_argument("--role", choices=sorted(BUSINESS_ROLES), action="append")
    parser.add_argument("--project-id", type=UUID)
    parser.add_argument("--without-project", action="store_true")
    parser.add_argument("--rest-today", action="store_true")
    parser.add_argument("--challenge-id", type=UUID)
    parser.add_argument("--employee-id", type=UUID)
    parser.add_argument("--maker-id", type=UUID)
    parser.add_argument("--reviewer-id", type=UUID)
    parser.add_argument("--version-id", type=UUID)
    parser.add_argument("--digest")
    parser.add_argument("--archive-state", choices=["reclaim_pending", "archived_only"])
    parser.add_argument("--enable-fixture-payroll", action="store_true")
    parser.add_argument("--enable-fixture-hr-cases", action="store_true")
    args = parser.parse_args()
    if args.command == "expire-login" and args.challenge_id is None:
        parser.error("expire-login requires --challenge-id")
    if args.command == "seed-analytics-finance" and args.project_id is None:
        parser.error("seed-analytics-finance requires --project-id")
    if args.command == "seed-site-worker" and (args.project_id is None) != args.without_project:
        parser.error("seed-site-worker requires either --project-id or --without-project")
    roles = args.role or ["managing_director"]
    if args.command == "seed-group":
        if len(roles) < 2:
            parser.error("seed-group requires at least two --role options")
    elif len(roles) > 1:
        parser.error("Only seed-group accepts multiple --role options")
    configure()
    if args.command == "seed-group":
        print(json.dumps(asyncio.run(seed_accounts(roles, args.project_id, shared_project=True))))
    elif args.command == "serve":
        if args.enable_fixture_hr_cases:
            from app.utils.permissions import PERMISSION_HR_CASES_RESTRICTED, ROLE_PERMISSIONS

            ROLE_PERMISSIONS["hr_manager"] |= {PERMISSION_HR_CASES_RESTRICTED}
        if args.enable_fixture_payroll:
            from app.utils.permissions import (
                PERMISSION_HR_PAYROLL_APPROVE,
                PERMISSION_HR_PAYROLL_PREPARE,
                PERMISSION_HR_PAYROLL_SENSITIVE,
                ROLE_PERMISSIONS,
            )

            # Inject only into the loopback browser fixture server.
            ROLE_PERMISSIONS["hr_manager"] |= {
                PERMISSION_HR_PAYROLL_APPROVE,
                PERMISSION_HR_PAYROLL_PREPARE,
                PERMISSION_HR_PAYROLL_SENSITIVE,
            }
        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8425,
            access_log=False,
            timeout_keep_alive=65,
        )
    elif args.command == "expire-login":
        asyncio.run(expire_login_challenge(args.challenge_id))
    elif args.command == "seed-delegation":
        asyncio.run(seed_delegation())
    elif args.command == "seed-legacy-leave":
        if not (args.employee_id and args.reviewer_id):
            parser.error("seed-legacy-leave needs employee and reviewer IDs")
        asyncio.run(seed_legacy_leave(args.employee_id, args.reviewer_id))
    elif args.command == "seed-employee-payslip":
        if not (args.employee_id and args.maker_id and args.reviewer_id):
            parser.error("seed-employee-payslip needs employee, maker and reviewer IDs")
        asyncio.run(seed_employee_payslip(args.employee_id, args.maker_id, args.reviewer_id))
    elif args.command == "seed-site-worker":
        asyncio.run(seed_site_worker(args.project_id, args.rest_today))
    elif args.command == "seed-document-archive":
        if not (args.version_id and args.digest and args.archive_state):
            parser.error("seed-document-archive needs version ID, digest and archive state")
        asyncio.run(seed_document_archive(args.version_id, args.digest, args.archive_state))
    elif args.command == "seed-analytics-finance":
        asyncio.run(seed_analytics_finance(args.project_id))
    else:
        asyncio.run(
            seed(
                "site_supervisor" if args.command == "seed-supervisor" else roles[0],
                args.project_id,
            )
        )
