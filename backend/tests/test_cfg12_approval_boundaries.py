"""CFG-12 defensive fixtures; these request labels are not approved policy inputs."""

from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine
from app.models.activity_log import ActivityLog
from app.models.approval import Approval
from app.models.finance import Invoice, Payment
from app.models.inventory import InventoryMovement, MaterialRequest, MaterialRequestSubmission
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.schemas.approvals import ApprovalCreateRequest
from app.services.approval_service import ApprovalService
from app.utils.exceptions import AppException
from app.utils.security import utc_now

pytestmark = pytest.mark.asyncio

# Independent expectations, not a copy of the runtime eligibility mapping. Super
# Admin is deliberately tested separately from the ten business-role keys.
ROLES = (
    "managing_director",
    "operations_director",
    "group_project_manager",
    "mep_project_manager",
    "quantity_surveyor",
    "senior_site_supervisor",
    "site_supervisor",
    "hr_manager",
    "hr_executive_reader",
    "administrative_executive",
    "super_admin",
)
UNAPPROVED_TYPES = ("payment", "project_change", "cfg12_unapproved_fixture")


@pytest.fixture
async def session(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncSession]:
    def forbid_delivery(*_args, **_kwargs):
        pytest.fail("CFG-12 boundary checks must not send mail or publish tasks")

    monkeypatch.setattr("app.services.email_service.EmailService.send", forbid_delivery)
    monkeypatch.setattr("app.tasks.outbox.celery_app.send_task", forbid_delivery)
    await engine.dispose()
    try:
        async with engine.connect() as connection, connection.begin():
            async with AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as isolated:
                yield isolated
            # Even an unexpectedly permitted service commit cannot retain fixtures.
            await connection.rollback()
    finally:
        await engine.dispose()


async def actor(session: AsyncSession, role: str) -> User:
    user = User(
        id=uuid4(),
        email=f"cfg12-{uuid4().hex}@example.test",
        full_name="Synthetic CFG-12 actor",
        role=role,
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    await session.flush()
    return user


async def effects(session: AsyncSession) -> list[list[dict]]:
    """Compare stored effects, including existing rows, rather than just HTTP errors."""
    result = []
    for model in (
        Approval,
        Invoice,
        Payment,
        InventoryMovement,
        Notification,
        TaskOutbox,
        ActivityLog,
    ):
        rows = await session.execute(select(model.__table__).order_by(model.id))
        result.append(deepcopy([dict(row) for row in rows.mappings()]))
    return result


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("request_type", UNAPPROVED_TYPES)
@pytest.mark.parametrize("internal", (False, True))
async def test_unapproved_category_creation_is_denied_without_effects(
    session: AsyncSession, role: str, request_type: str, internal: bool
) -> None:
    user = await actor(session, role)
    before = await effects(session)
    with pytest.raises(AppException) as denied:
        await ApprovalService(session).create_approval(
            ApprovalCreateRequest(
                request_type=request_type,
                request_id=uuid4(),
                title="Unapproved synthetic category",
            ),
            user,
            internal=internal,
        )
    assert (denied.value.status_code, denied.value.error_code) == (
        403,
        "APPROVAL_TYPE_FORBIDDEN",
    )
    assert await effects(session) == before


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(
    "request_type", ("material_request", "daily_report", "document", "invoice")
)
async def test_entity_backed_creation_requires_owning_workflow(
    session: AsyncSession, role: str, request_type: str
) -> None:
    user = await actor(session, role)
    before = await effects(session)
    with pytest.raises(AppException) as denied:
        await ApprovalService(session).create_approval(
            ApprovalCreateRequest(
                request_type=request_type, request_id=uuid4(), title="Synthetic owning workflow"
            ),
            user,
        )
    assert (denied.value.status_code, denied.value.error_code) == (
        403,
        "APPROVAL_TYPE_FORBIDDEN",
    )
    assert await effects(session) == before


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("request_type", (*UNAPPROVED_TYPES, "invoice"))
@pytest.mark.parametrize("self_submitted", (False, True))
async def test_legacy_assignment_cannot_authorize_unapproved_or_finance_decisions(
    session: AsyncSession, role: str, request_type: str, self_submitted: bool
) -> None:
    user = await actor(session, role)
    submitter = user if self_submitted else await actor(session, "site_supervisor")
    now = utc_now()
    project = Project(
        name="Synthetic CFG-12 scope",
        code=f"CFG12-{uuid4().hex[:10]}",
        location="Synthetic site",
        description="Disposable category boundary fixture",
        scope_of_work="Synthetic scope",
        status="active",
        start_date=now.date(),
        target_end_date=now.date(),
        client_name="Synthetic client",
        contract_number=f"CFG12-{uuid4().hex[:10]}",
        created_by=submitter.id,
    )
    session.add(project)
    await session.flush()
    session.add(ProjectMember(project_id=project.id, user_id=user.id))
    approval = Approval(
        request_type=request_type,
        request_id=uuid4(),
        project_id=project.id,
        # Valid scope and historical recipient fields cannot confer category grants.
        submitter_id=submitter.id,
        approver_id=user.id,
        delegated_to_id=user.id,
        escalation_user_id=user.id,
        status="escalated",
        title="Synthetic historical assignment",
        submitted_at=now,
        due_at=now + timedelta(days=1),
        escalated_at=now,
    )
    session.add(approval)
    await session.flush()
    service = ApprovalService(session)
    before = await effects(session)
    if role == "super_admin":
        with pytest.raises(AppException) as unsupported:
            await service.describe_approvals([approval], user)
        assert (unsupported.value.status_code, unsupported.value.error_code) == (
            403,
            "INVALID_ROLE",
        )
    else:
        assert not (await service.describe_approvals([approval], user))[0].allowed_actions
    expected_error = "INVALID_ROLE" if role == "super_admin" else "APPROVAL_FORBIDDEN"
    operations = (
        lambda: service.approve(approval.id, user, "Synthetic decision"),
        lambda: service.reject(approval.id, user, "Synthetic rejection"),
        lambda: service.reject(approval.id, user, "Synthetic return", return_for_correction=True),
        lambda: service.delegate(approval.id, user, uuid4(), "Synthetic delegation"),
        lambda: service.list_delegation_candidates(approval.id, user),
    )
    for operation in operations:
        with pytest.raises(AppException) as denied:
            await operation()
        assert (denied.value.status_code, denied.value.error_code) == (403, expected_error)
        assert await effects(session) == before
    for decision in ("approved", "rejected"):
        with pytest.raises(AppException) as denied:
            await service.override(approval.id, user, decision, "Synthetic override")
        assert (denied.value.status_code, denied.value.error_code) == (
            403,
            "APPROVAL_OVERRIDE_FORBIDDEN",
        )
        assert await effects(session) == before


@pytest.mark.parametrize("request_type", ("daily_report", "document"))
async def test_inbox_cannot_replace_report_or_document_decision_workflow(
    session: AsyncSession, request_type: str
) -> None:
    user = await actor(session, "operations_director")
    submitter = await actor(session, "managing_director")
    now = utc_now()
    approval = Approval(
        request_type=request_type,
        request_id=uuid4(),
        submitter_id=submitter.id,
        approver_id=user.id,
        status="pending",
        title="Synthetic owning workflow decision",
        submitted_at=now,
        due_at=now + timedelta(days=1),
    )
    session.add(approval)
    await session.flush()
    service = ApprovalService(session)
    before = await effects(session)
    assert not (await service.describe_approvals([approval], user))[0].allowed_actions
    operations = (
        lambda: service.approve(approval.id, user, "Synthetic decision"),
        lambda: service.reject(approval.id, user, "Synthetic rejection"),
        lambda: service.reject(approval.id, user, "Synthetic return", return_for_correction=True),
        lambda: service.delegate(approval.id, user, submitter.id, "Synthetic delegation"),
        lambda: service.list_delegation_candidates(approval.id, user),
    )
    for operation in operations:
        with pytest.raises(AppException) as denied:
            await operation()
        assert (denied.value.status_code, denied.value.error_code) == (
            409,
            "APPROVAL_REQUIRES_OWNING_WORKFLOW",
        )
        assert await effects(session) == before


@pytest.mark.parametrize(
    ("revision", "status", "project_status"),
    ((2, "pending_gpm", "active"), (1, "pending_engineer", "active"),
     (1, "pending_gpm", "completed")),
)
async def test_inbox_withholds_actions_for_a_stale_material_stage(
    session: AsyncSession, revision: int, status: str, project_status: str
) -> None:
    reviewer = await actor(session, "group_project_manager")
    owner = await actor(session, "managing_director")
    engineer = await actor(session, "mep_project_manager")
    now = utc_now()
    project = Project(
        name="Synthetic approval scope", code=f"CFG12-{uuid4().hex[:10]}",
        status=project_status, scope_of_work="Synthetic scope",
        target_end_date=now.date(), created_by=owner.id,
    )
    session.add(project)
    await session.flush()
    session.add(ProjectMember(project_id=project.id, user_id=reviewer.id))
    request = MaterialRequest(
        project_id=project.id, request_number=f"MR-{uuid4().hex[:8]}",
        requester_id=owner.id, status=status, submission_revision=revision,
    )
    session.add(request)
    await session.flush()
    for n in range(1, revision + 1):
        session.add(MaterialRequestSubmission(
            request_id=request.id, submission_revision=n, submitted_by=owner.id,
            engineer_id=engineer.id, manager_id=reviewer.id, requirements={},
        ))
    await session.flush()
    approval = Approval(
        request_type="material_request", request_id=request.id, project_id=project.id,
        submitter_id=owner.id, approver_id=reviewer.id, status="pending", step_order=2,
        submission_revision=1, title="Synthetic decision", submitted_at=now,
        due_at=now + timedelta(days=1),
    )
    session.add(approval)
    await session.flush()
    service = ApprovalService(session)
    before = await effects(session)
    with pytest.raises(AppException) as denied:
        await service.approve(approval.id, reviewer, "Synthetic decision", 1)
    assert (denied.value.status_code, denied.value.error_code) == (409, "REQUEST_STATUS_INVALID")
    assert await effects(session) == before
    assert (await service.describe_approvals([approval], reviewer))[0].allowed_actions == []
