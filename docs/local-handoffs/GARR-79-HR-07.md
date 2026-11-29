# GARR-79 HR-07 local handoff

Date: 2026-11-29 (Asia/Qatar). Scope: **HR-07 in the Garrisons 60-finding
queue only**, on the existing Mac `main` at
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding release
assignment is outside this task. Incoming HR-04/05/06 tests, handoffs and
cumulative ledger content are preserved.

**Manual due query/application: `Verified` for the synthetic API/service scope
below. Overall HR-07: `Partially Verified`; automatic activation remains
`BLOCKED_POLICY / BLOCKED_AUTHORIZATION`.**

No meaningful local runtime mismatch was established. Runtime, schemas,
migrations, roles, Celery tasks/schedule, CLI and UI are unchanged. Changes are
limited to [13 focused regressions](../../backend/tests/test_hr_employment_manual_due.py),
this handoff and the [owning ledger row/receipt](../HR_COMPLETION_LEDGER.md#garr-79-hr-07-manual-due-application-local-verification-2026-11-29).
No automatic actor, scheduler, auto-approval, auto-apply or authorization was
implemented or enabled.

## Located existing behavior

The specification's `hr_service.py:1079,1203–1245` references are stale for this
checkout. The actual entry points are listed below; no similarly named service
or configuration was invented.

| Source | Existing contract verified or inspected |
| --- | --- |
| [`HrService.list_due_employment_changes`](../../backend/app/services/hr_service.py) (line 1385) | Evaluates `business_today()`, selects only approved changes effective on/before that date for nondeleted employees, projects six fields including `revision_matches`, and orders by effective date then change UUID. GET `/api/v1/hr/employment-changes/due` supplies existing limit 1–50 and nonnegative offset validation. Queue reads do not apply changes. |
| [`propose_employment_change`, `decide_employment_change`, `apply_employment_change`](../../backend/app/services/hr_service.py) (lines 1428, 1464, 1509) | Existing sensitive-employee permission, independent proposal review, exact employee/change IDs, current approved status, due date and employee revision checks. Apply records the actual authenticated user's ID, time and resulting revision; identical applied-ID replay retains the original result/history. No system identity or policy-source receipt is fabricated. |
| [`_manager_change_boundary`, `_stage_employee_update`](../../backend/app/services/hr_service.py) and [`_reroute_pending_leave_request`](../../backend/app/services/hr_workforce_service.py) | Existing order is payroll-period locks → reporting-line advisory lock → submitted leave requests ordered by UUID → employee → change. Revision/state/field checks and employment history, actual actor audit, manager update and pending-leave reroute share the commit. Manager change clears the old explicit review selection; routing resolves the eligible new supervisor. Notification and email outbox rows are persisted transactionally. |
| [`_check_rehire`, `_apply_rehire`](../../backend/app/services/hr_service.py), [`hr.py` models/schemas](../../backend/app/models/hr.py) | Rehire uses the eligible latest completed separation, independent approved proposal and current revision, retains the prior service period, and creates one new period/onboarding case and dated history. Rehire starts in `onboarding`; it does not activate a portal account. Current employment-change response states are `proposed`, `approved`, `rejected`, `applied`; no employment-change withdrawal operation exists. No withdrawn state or workflow was introduced/tested. |
| [`hr.py` routes](../../backend/app/api/v1/hr.py) (lines 1239–1300) | Due/list/detail/propose/decision/apply retain `CanAccessSensitive` and ordinary current-user authentication. Existing HR responses remain `Cache-Control: no-store`. No new route or dependency. |
| [`HRDueEmploymentChanges.tsx`](../../frontend/src/pages/hr/HRDueEmploymentChanges.tsx), [`HREmploymentChanges.tsx`](../../frontend/src/pages/hr/HREmploymentChanges.tsx), [`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py) | Source inspected only. Existing UI lists 20 rows per page, scopes its query by actor/offset, flags revision mismatch and opens the employee for reviewed manual application. CLI `hr employees changes due/list/propose/decide/apply` retains actor-bound preview/assent/readback. These interfaces were not interactively exercised in this task. |
| [`celery_app.py`](../../backend/app/tasks/celery_app.py), [`maintenance.py`](../../backend/app/tasks/maintenance.py), [`config.py`](../../backend/app/config.py) | Existing maintenance scheduling was located. No employment-change application task, approved automatic execution identity or schedule configuration was found in these sources. Scheduled leave accrual is a different feature and supplies no employment-activation authority. No worker/beat was started or task dispatched. |

## Executed checks

Evidence directory: `/private/tmp/garr79-hr07-20261129-m3u25w0k/`.
Fresh **PostgreSQL 19.0 (Homebrew)**, database `garr79_hr07`, loopback port
`57997`, existing migrations to the actual single Alembic head
**`202605310116`**. `LOG_PURGE_ENABLED=false`; scheduled leave policy IDs are
empty. No schema or migration was changed.

`run.py` clears inherited application/provider configuration, disables `.env`
loading and rejects every socket connection except its own PG19 fixture.
SMTP and rate limiting use in-process doubles. HTTP uses ASGI transport and
ordinary synthetic password/OTP authentication. There are no permission,
identity, current-user or service-eligibility overrides. Existing catalogue
grants are unchanged, with sensitive employee access limited to `hr_manager`.
The maker/reviewer and manager/worker users are fictional business accounts,
linked to fixture employees; they supply no approved real actor custody.

The new tests use outer transactions/savepoints that roll back. Rehire tests
seed fictional completed separation/history and optional prior-period source
rows, then execute actual proposal, independent decision and apply services.
They do not verify the offboarding workflow itself or invent an automatic
execution receipt. A controlled exception after real reroute staging tests
ordinary transaction rollback; it is not an exploit or bypass reproduction.

| Executed scope | Observed result |
| --- | --- |
| 13 new HR-07 checks | Due/overdue inclusion, future/proposed/rejected exclusion, stable minimal pagination and invalid-bound validation; future apply refusal; same-day/overdue apply and exact replay; stale approved revision refusal with unchanged domain columns/audit and subsequent manual success for another due ID; manager-transfer reroute with one history/audit/notification/outbox; staged failure rollback and retry; rehire with/without an already recorded prior period, original separation/history retention and no duplicate new period/history/onboarding. |
| Existing dated-apply concurrency regression | Independent authenticated review, due-date/current-revision gates, concurrent identical apply, one transfer history and position-capacity conflict remain intact. |
| Existing LM-06 concurrency regression | Manager changes and leave decisions serialize; reviewed transfer reroutes once to the new eligible supervisor; unrelated edits retain existing routing. No LM-06 source or finding was changed. |
| Existing OpenAPI contract tests | Both committed-contract checks passed. |
| Final combined run | **17 passed in 5.76s; 0 failures, 0 errors, 0 skipped.** One existing Celery `queue` deprecation warning. |

Executed from repository root:

```bash
backend/.venv/bin/python /private/tmp/garr79-hr07-20261129-m3u25w0k/run.py setup
backend/.venv/bin/python /private/tmp/garr79-hr07-20261129-m3u25w0k/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr79-hr07-20261129-m3u25w0k/run.py pytest -q -rs --tb=short --durations=5 \
  tests/test_hr_employment_manual_due.py \
  tests/test_hr.py::test_hr_employment_change_independent_dated_and_applied_once \
  tests/test_hr.py::test_lm06_manager_changes_reroute_pending_leave_once_and_serialize_with_decisions \
  tests/test_openapi_contract.py \
  --junitxml=/private/tmp/garr79-hr07-20261129-m3u25w0k/final.xml
backend/.venv/bin/python /private/tmp/garr79-hr07-20261129-m3u25w0k/run.py script \
  /private/tmp/garr79-hr07-20261129-m3u25w0k/readback.py
```

Also passed from `backend/`:

```bash
.venv/bin/ruff check tests/test_hr_employment_manual_due.py \
  app/services/hr_service.py app/services/hr_workforce_service.py \
  app/api/v1/hr.py app/models/hr.py app/schemas/hr.py
.venv/bin/ruff format --check tests/test_hr_employment_manual_due.py
.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_employment_manual_due.py
```

AST-only `graphify update .`, task Markdown links/anchors and `git diff --check`
passed. The first new-test run was **12 passed/1 failed**, caused solely by an
async generator passed to `all()` in the new audit-count assertion. That test
assertion was corrected to an awaited loop; no application defect or runtime
fix resulted. The initial sandbox restriction on binding a local socket was
resolved through the authorized tool approval for this disposable fixture.

`final.log`/`final.xml`, invocation/source manifests, static/network receipts,
database readback and preservation/disposal records remain local. Final JUnit
SHA-256: `f6662bacbc867e1bc6f5d482a55d0695f7c5f211e7431c908b7ab29fe15599cf`.
New-test SHA-256: `a1d16c4cd38157719fdf02c1297bd3673931aaebb9e82f1bf9f49218d9d14fd1`.

## Preservation and disposal

Readback confirmed PG19/head, zero residual `SYN-HR07` employee/leave-type or
`hr07-` user rows after rollback, unchanged sensitive-role catalogue and all
three revision-114 unique indexes valid/ready/unique. Existing concurrent tests
commit their own fictional fixtures in this disposable database; no claim is
made that those tests roll back or that the entire database is empty.
The task-only PostgreSQL process is stopped; synthetic data/logs are retained
without deletion or purge. No application server, worker, scheduler, Redis/object service
or external provider was started/contacted.

`baseline.json` records 934 initial source files. All initial files outside the
owning ledger are byte-identical, including every cumulative HR-04/05/06 file.
The ledger delta is confined to its 60-finding HR-07 row and appended receipt.
HEAD, branch and staged diff are unchanged. This task made no staging, commit,
push, merge, deployment, Plane access/update, live read/write or remote write.

## Missing approvals and remaining acceptance

- **`BLOCKED_POLICY`:** no approved versioned employment-activation schedule,
  cadence/timezone, effective window, change selection/batch limit or policy
  source is available. Approval must also define stale/conflicting-item
  handling, sanitized reporting and operational custody/retry expectations.
- **`BLOCKED_AUTHORIZATION`:** no approved execution identity, current scoped
  permission, actor/key custody, owner or revocation/independence arrangement
  exists. A synthetic actor, HR job title, technical `super_admin`, reminder or
  unrelated leave scheduler does not supply that authority. No new grant or
  identity design/activation is authorized by this task.
- **Automatic acceptance remains open:** no approved scheduled batch,
  system-execution/policy-source receipt, stale-item continuation, scheduler
  replay/concurrency or live worker readback was implemented or verified.
  A later separately authorized implementation must reuse the existing
  Celery maintenance path and application service/locks, bind exact approved
  IDs/revisions/due dates, recheck mutable eligibility atomically and preserve
  manual application. Future/rejected/withdrawn proposals must not auto-apply;
  locate an approved withdrawal contract before introducing one.
- **Verification limits:** no interactive browser/Computer Use, full-suite,
  production, real employee or live policy acceptance claim. Simulated failure
  verifies transactional persistence, not exactly-once email delivery. The
  manual successes and existing concurrency checks do not establish approved
  automatic execution or close HR-07 section 5.1 in full.

The next dependency is owner-approved scheduling policy and execution-identity
custody plus separate implementation/activation authorization. Until then,
retain the authorized due queue and reviewed manual apply.
