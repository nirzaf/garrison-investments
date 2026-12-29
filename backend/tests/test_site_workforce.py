import asyncio
from datetime import timedelta
from io import BytesIO
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.hr import HrCompensationTerm, HrEmployee, HrEmployeePrivate
from app.services.analytics_service import build_xlsx
from app.tasks.maintenance import _missing_site_attendance
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr_shift_changes import Setup
from tests.test_inventory import create_test_client, create_user

pytestmark = pytest.mark.asyncio
ROOT = "/api/v1/hr/site-workers"
SITE = "/api/v1/hr/site-attendance"


@pytest.fixture(autouse=True)
async def pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def test_site_workers():
    base = await Setup().build()
    async with create_test_client() as c:
        hr = await base.headers(c)
        admin = await base.headers(c, await create_user("administrative_executive"))
        exec_hr = await base.headers(c, await create_user("hr_executive_reader"))
        director = await base.headers(c, await create_user("operations_director"))
        sup = await base.headers(c, base.supervisor)
        other = await base.headers(c, await create_user("mep_project_manager"))
        assert (await c.get(ROOT, headers=sup)).status_code == 403
        assert (await c.get(ROOT + "/options", headers=admin)).status_code == 200
        trade = {"title": "Test trade", "code": uuid4().hex[:10].upper(), "headcount_limit": 10}
        result = await c.post(ROOT + "/categories", json=trade, headers=admin)
        assert result.status_code == 201, result.text
        cat = result.json()
        assert cat in (await c.get(ROOT + "/categories", headers=hr)).json()
        edit = dict(
            title="New trade",
            expected_updated_at=cat["updated_at"],
            is_active=True,
            headcount_limit=10,
        )
        assert (
            await c.patch(ROOT + "/categories/" + cat["id"], json=edit, headers=hr)
        ).status_code == 200
        data = dict(
            full_name="Example Worker",
            passport_number=uuid4().hex,
            passport_country="LK",
            base_salary="45432.78",
            currency="LKR",
            pay_frequency="monthly",
            category_id=cat["id"],
            employment_category="permanent",
            employment_status="active",
            join_date=base.start.isoformat(),
        )
        alloc = dict(
            calendar_id=str(base.calendar),
            project_id=str(base.first),
            effective_from=base.start.isoformat(),
        )
        bad = dict(data, allocation=dict(alloc, calendar_id=str(uuid4())))
        assert (await c.post(ROOT, headers=admin, json=bad)).status_code == 404
        created = await c.post(ROOT, headers=admin, json=data)
        assert created.status_code == 201, created.text
        assert created.headers["cache-control"] == "no-store"
        worker = created.json()
        assert worker["shifts"] == [] and worker["employee_code"].startswith("SW-")
        assert "passport" not in created.text and data["base_salary"] not in created.text
        id = worker["id"]
        path = f"{ROOT}/{id}"
        dup = await c.post(
            ROOT,
            headers=hr,
            json=dict(data, passport_number=" " + data["passport_number"].upper() + " "),
        )
        assert dup.status_code == 409
        async with AsyncSessionLocal() as s:
            emp = await s.get(HrEmployee, UUID(id))
            assert emp and emp.user_id is None and emp.portal_access_policy == "not_permitted"
            private = await s.scalar(
                select(HrEmployeePrivate).where(HrEmployeePrivate.employee_id == emp.id)
            )
            term = await s.scalar(
                select(HrCompensationTerm).where(HrCompensationTerm.employee_id == emp.id)
            )
            assert (
                private
                and private.passport_encrypted
                and data["passport_number"] not in private.passport_encrypted
            )
            assert term and data["base_salary"] not in term.base_salary_encrypted
            logs = str(
                (
                    await s.scalars(
                        select(ActivityLog.new_values).where(
                            ActivityLog.entity_id.in_([emp.id, term.id])
                        )
                    )
                ).all()
            )
            assert data["base_salary"] not in logs and data["passport_number"] not in logs
            emp.user_id = base.hr[0].id
            with pytest.raises(IntegrityError):
                await s.flush()
        assert (
            await c.post(
                f"/api/v1/hr/employees/{id}/link-account",
                json={"user_id": str(base.hr[0].id)},
                headers=director,
            )
        ).status_code == 409
        assert (
            await c.post(
                "/api/v1/hr/access-requests",
                json={"employee_id": id, "request_type": "provision"},
                headers=hr,
            )
        ).status_code == 409
        assert (await c.get(path, headers=admin)).status_code == 200
        assert (
            await c.get(ROOT, headers=exec_hr, params={"search": worker["employee_code"]})
        ).json()["total"] == 1
        # Even if a separate HR profile update supplies a work email, the existing
        # account reconciliation workbook must never offer provisioning.
        email = f"worker-{uuid4().hex}@example.com"
        async with AsyncSessionLocal.begin() as session:
            existing = await session.get(HrEmployee, UUID(id))
            assert existing is not None
            existing.work_email = email
        csv = (
            "User Name,Email,Portal Access Required,Role to Assign\n"
            f"Test worker,{email},Yes,site_supervisor\n"
        ).encode()
        preview = await c.post(
            "/api/v1/hr/imports/workbook-preview",
            headers=hr,
            files={"file": ("staff.csv", csv, "text/csv")},
        )
        assert preview.status_code == 200
        assert not preview.json()["rows"][0]["can_provision_user"]
        update = dict(expected_revision=1, category_id=cat["id"], mobile="5551234")
        assert (await c.patch(path, json=update, headers=exec_hr)).status_code == 200
        assert (await c.patch(path, json=update, headers=admin)).status_code == 409
        for headers in (sup, admin, exec_hr, director):
            assert (await c.get(path + "/identity", headers=headers)).status_code == 403
        assert (await c.get(path + "/identity", headers=hr)).json()["passport_number"] == data[
            "passport_number"
        ]
        private_change = dict(
            update,
            expected_revision=2,
            identity={"passport_number": uuid4().hex, "passport_country": "MV"},
        )
        for denied in (admin, exec_hr):
            assert (await c.patch(path, json=private_change, headers=denied)).status_code == 403
        edited = await c.patch(path, json=private_change, headers=hr)
        assert edited.status_code == 200 and "passport_number" not in edited.text
        assert (await c.get(path + "/identity", headers=hr)).json()["passport_country"] == "MV"
        salary = ROOT + "/salaries"
        for headers in (sup, admin, exec_hr):
            assert (await c.get(salary, headers=headers)).status_code == 403
        pending = (await c.get(salary, params={"worker_id": id}, headers=director)).json()["items"][
            0
        ]
        assert pending["base_salary"] == data["base_salary"]
        decision = salary + "/" + pending["id"] + "/decision"
        assert (await c.post(decision, json={"decision": "approve"}, headers=hr)).status_code == 403
        approved = await c.post(decision, json={"decision": "approve"}, headers=director)
        assert approved.status_code == 200, approved.text
        assert (await c.get(salary, params={"worker_id": id}, headers=director)).json()[
            "total"
        ] == 0
        change = dict(
            base_salary="47000",
            currency="LKR",
            pay_frequency="monthly",
            effective_from=base.today.isoformat(),
        )
        assert (await c.post(path + "/salary", headers=hr, json=change)).status_code == 200
        params = dict(project_id=str(base.first), work_date=base.today.isoformat())
        assert (await c.get(SITE + "/workers", headers=sup, params=params)).json()["total"] == 0
        placed = await c.post(path + "/allocations", headers=admin, json=alloc)
        assert placed.status_code == 200, placed.text
        assert (await c.post(path + "/allocations", headers=hr, json=alloc)).status_code == 409
        shift = placed.json()["shifts"][0]
        move = dict(
            expected_updated_at=shift["updated_at"],
            action="reassign",
            project_id=str(base.second),
            apply_from=(base.today + timedelta(days=1)).isoformat(),
            reason="Next site",
        )
        moved = await c.post(
            path + "/allocations/" + shift["id"] + "/change", headers=hr, json=move
        )
        assert moved.status_code == 200 and len(moved.json()["shifts"]) == 2, moved.text
        assert (await c.get(SITE + "/workers", headers=sup, params=params)).json()["items"][0][
            "category"
        ] == "New trade"
        filters = dict(
            start=base.today.isoformat(), end=base.today.isoformat(), project_id=str(base.first)
        )
        assert (await c.get(SITE + "/summary", headers=other, params=filters)).status_code == 403
        report = await c.get(SITE + "/summary", headers=director, params=filters)
        assert report.status_code == 200, report.text
        assert report.json()["missing"] == 1 and report.json()["absent"] == 0
        assert await _missing_site_attendance(base.today) > 0
        assert await _missing_site_attendance(base.today) == 0
        submission = dict(params, employee_id=id, attendance_status="absent", worked_hours="0")
        attempts = await asyncio.gather(
            c.post(SITE, headers=sup, json=submission),
            c.post(SITE, headers=sup, json=submission),
        )
        assert sorted(r.status_code for r in attempts) == [201, 409]
        daily = (await c.get(SITE + "/summary", headers=director, params=filters)).json()
        assert daily["submitted"] == daily["absent"] == 1 and daily["confirmed"] == 0
        assert (
            await c.get(
                SITE + "/summary",
                headers=director,
                params=dict(filters, start=(base.today - timedelta(days=31)).isoformat()),
            )
        ).status_code == 422
        period = dict(
            start=base.today.isoformat(),
            end=(base.today + timedelta(days=1)).isoformat(),
            worker=worker["employee_code"],
            category="new trade",
        )
        transfer = (await c.get(SITE + "/summary", headers=director, params=period)).json()
        assert transfer["expected"] == 2 and transfer["items"][1]["moved"]
        assert transfer["submitted"] == transfer["missing"] == 1
        project_name = transfer["items"][0]["project"].split(" · ")[0]
        scoped = await c.get(
            SITE + "/summary", headers=director, params=dict(period, project=project_name)
        )
        assert scoped.json()["expected"] == 1
        for fmt in ["pdf", "xlsx"]:
            response = await c.get(SITE + "/export." + fmt, params=filters, headers=director)
            assert response.status_code == 200
            if fmt == "xlsx":
                xml = ZipFile(BytesIO(response.content)).read("xl/worksheets/sheet1.xml")
                assert worker["employee_code"].encode() in xml and b"absent" in xml
            else:
                from tests.test_blocking_io_offload import pdf_text

                assert "Absent 1" in pdf_text(response.content)
            assert (
                await c.get(SITE + "/export." + fmt, params=filters, headers=other)
            ).status_code == 403
        columns = {k: v for k, v in data.items() if k != "category_id"}
        categories = (await c.get(ROOT + "/categories", headers=hr)).json()
        supervisors = [t for t in categories if t["title"] == "Supervisor"]
        assert len(supervisors) == 1
        assert supervisors[0]["code"] == "SUP" and supervisors[0]["is_active"]
        columns.update(passport_number=uuid4().hex, category_code="sup")
        invalid = build_xlsx(
            "Workers",
            [
                list(columns),
                list(columns.values()),
                list(dict(columns, category_code="INVALID").values()),
            ],
            context="test",
        )
        rejected = await c.post(
            ROOT + "/import?apply=true", headers=hr, files={"file": ("workers.xlsx", invalid)}
        )
        assert rejected.status_code == 422
        assert rejected.json()["error_code"] == "WORKER_IMPORT_INVALID_ROW"
        assert rejected.json()["errors"][0]["field"] == "row[3].category_code"
        assert columns["passport_number"] not in rejected.text
        file = build_xlsx("Workers", [list(columns), list(columns.values())], context="test")
        for apply in (False, True):
            result = await c.post(
                ROOT + "/import",
                headers=hr,
                files={"file": ("workers.xlsx", file)},
                params={"apply": apply},
            )
            assert result.json() == dict(applied=apply, count=1), result.text
