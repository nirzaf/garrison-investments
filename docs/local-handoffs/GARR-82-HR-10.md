# GARR-82 HR-10 local lifecycle CLI inventory

Date: 2026-11-29 (Asia/Qatar). **HR-10 in the Garrisons 60-finding queue only.**
The separate 26-finding release assignment is outside this task.

**Status: `Verified` for the local inventory and documented focused checks;
`Partially Verified` for overall lifecycle CLI acceptance.** Existing partial
receipt paths, source-only CLI scenarios and preceding business policy gates
remain explicit. No missing accepted command was established that justified
an application change. Missing accepted actions implemented/closed: **zero**.

Existing Mac workspace: `/Users/qts/Repos/garrison-investments`, branch `main`,
HEAD `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. Incoming HR-04–09 and
unrelated edits are retained. No checkout switch, staging, commit, push, merge,
deploy, Plane access/change or competing assignment occurred.

## Delivered scope

The owning [accepted lifecycle matrix](../HR_COMPLETION_LEDGER.md#garr-82-hr-10-accepted-lifecycle-cli-inventory-2026-11-29)
records concrete existing command, API, permission and test evidence for each
relevant lifecycle family, with **IMPLEMENTED / PARTIAL / BLOCKED** and the
explicit **MISSING: none established** disposition. Supporting endpoints,
private/self-service workflows and proposed gated extensions have a separate
non-goal/blocked list. No command-per-endpoint requirement was inferred.

The [CLI guide](../CLI_ADMINISTRATION.md#workforce-administration) now lists
previously omitted existing employment, correction, training/performance,
financial/case and own-payslip families. It links to the matrix and identifies
legacy attendance correction/submission and private-letter verification limits.
Only the 60-finding HR-10 row and this task's appended matrix/receipt changed in
the ledger. No other finding was closed or rewritten.

Application, service, API/schema, migration, frontend, permission and test files
are unchanged from task start. In particular, the incoming HR-09 changes to
`hr_workforce_service.py`, `garrisonctl_hr.py`, schema and generated contracts
were retained. Existing actor-bound plans, explicit `--dry-run` /
`--apply --expect`, revisions/digests, API permission rechecks, sanitized
canonical receipts and readback are inventoried instead of replaced.

The inventory located **202 HR commands (104 mutating)** and **286 decorated
HR routes** from the actual registry/router. These counts are discovery
receipts, not counts of independently executed command workflows. Graphify
query was used for initial navigation; direct source/tests supplied the
behavior evidence. No repository code changed, so no AST graph update was
required. Portal components/callers were inspected as source only.

## Findings retained without expansion

- Managed leave baseline, final current-supervisor decision, HR fallback,
  route refresh/restoration and final HR reversal commands already exist.
  Their focused mock and authenticated API tests passed. Company policy,
  approved baseline source and actual employee/account readback remain outside
  this local assignment.
- Approved HR attendance correction already uses `hr attendance corrections
  create/decide`. Private JSON, actor-bound/full-record-hash plans, current
  permissions, saved-state readback and service entry-revision/independence/
  open-period checks are present. Its decision schema has no client
  `expected_revision`; none was invented. The legacy singular shorthand
  remains partial: it returns POST data without independent GET verification
  and can display its reason. No backward-incompatible rewrite was made.
- Ordinary employment/name correction, renewal, manual due application and
  rehire commands exist. Their service/API safeguards were tested; all CLI
  branches were not exercised. Automatic activation remains HR-07 blocked.
- Current role grants still contain **no payroll or restricted-case grant
  for any of eleven roles**, including technical Super Admin. Existing
  compensation, benefits, claims/advances, payroll correction and case commands
  are dormant operationally. Their synthetic contracts do not supply CFG-10,
  CFG-15/16 or HR-01/03/04/05/06 policy, account assignment, Finance execution,
  corrected statements or independent case decision/appeal authority.
- Payroll period/run creation and source-adjustment routes have no registered
  CLI commands. The checked guide establishes no standalone accepted CLI
  requirement; proposed parity also remains policy/authorization blocked.
  Other missing configuration/self-service wrappers are non-goals in the
  owning matrix, not automatically accepted implementation work.
- Legacy leave submission, organization/access-create, workbook counter
  receipts, private letter output and source-only CLI branches retain their
  stated partial verification. An existing handler is not proof of complete
  safe terminal output, independent receipt verification or live acceptance.

## Executed verification

Private evidence directory: `/private/tmp/garr82-hr10-_cewq1of/`.
The runner is local-only, clears inherited provider configuration, disables
`.env` loading, sets `LOG_PURGE_ENABLED=false`, leaves scheduled policy IDs
empty and permits socket connections only to the fixture PostgreSQL port or
an exact loopback HTTP server created by a test. SMTP, rate limiting and object
upload transport use in-process doubles; file-download tests use their own
loopback mock. No external provider, real record, balance or recipient was used.

Disposable **PostgreSQL 19.0 (Homebrew)**, loopback port **61121**, migrated from
empty to existing single head **`202605310116`**. Final CLI checks used
`garr82_hr10_test`; final service checks used a separate fresh
`garr82_hr10_services_test`. Intermediate `garr82_hr10_services` and all prior
synthetic audit/outbox evidence are retained; no rows/database were deleted
or purged to obtain a pass.

| Final check | Observed result |
| --- | --- |
| All 16 `test_garrisonctl_hr_*.py` modules; `test_garrisonctl.py`; `test_openapi_contract.py`; existing CLI functions in `test_hr.py` | **133 passed in 36.43s; 0 failed/errors/skipped.** Includes mock preview/apply/readback contracts and real authenticated leave, compensation, benefit and reimbursement CLI/API fixtures. |
| `test_permissions.py`, `test_hr_attendance_import.py`, `test_hr_leave_actions.py`, `test_hr_leave_baseline.py`, `test_hr_case_scope.py`, `test_hr_payroll_correction_boundaries.py`, `test_hr_employment_manual_due.py`, `test_hr_recruitment_existing_behavior.py`, `test_hr_leave_accrual.py` and seven selected existing HR API/service cases | **176 passed in 30.29s; 0 failed/errors/skipped.** One existing Celery `queue` deprecation warning. |
| Scoped Ruff: `app/api/v1/hr.py`, `app/services/hr_workforce_service.py`, `scripts/garrisonctl_hr.py` | Passed. These files are unchanged from task start. |
| Exact selectors/receipts | `selection.json`, `commands.json`, `routes.json`, `executions.jsonl`, `network-receipts.jsonl`, `cli-final.xml/log`, `services-final.xml/log`, `result-summary.json` in the evidence directory. |
| Database readback | Both final databases report PG19/head, retain-only audit, empty scheduled policy IDs, all 11 catalogue roles without restricted grants, and all three revision-114 unique indexes valid/ready. |
| Documentation/preservation | Task Markdown links/anchors, cited test symbols, scoped source/route references, `git diff --check`, unchanged incoming-file hashes and ledger-prefix/index/HEAD checks passed; see `preservation.json` and `documentation-checks.json`. |

The seven selected `test_hr.py` service cases cover ordinary RBAC,
calendar/time/correction detail/approval, leave reversal, independent dated
employment application, reviewed profile names, independent published calendar
rules, and roster serialization/retained attendance. Real API fixtures use
synthetic passwords/OTP and business actors through existing authentication.
Some transactional fixtures substitute only session construction for rollback.
Existing positive financial/case tests explicitly provide process-local test
capabilities; those are not persisted company grants and do not establish that
a current production account can operate these workflows. No new capability
fixture, authorization override or exploit reproduction was added.

Reproduction commands from repository root (the stopped fixture must first be
started again; `selection.json` pins the exact existing cases):

```bash
backend/.venv/bin/python /private/tmp/garr82-hr10-_cewq1of/run.py suite cli
backend/.venv/bin/python /private/tmp/garr82-hr10-_cewq1of/run-services.py suite services
backend/.venv/bin/python /private/tmp/garr82-hr10-_cewq1of/run.py script \
  /private/tmp/garr82-hr10-_cewq1of/readback.py
backend/.venv/bin/python /private/tmp/garr82-hr10-_cewq1of/run-services.py script \
  /private/tmp/garr82-hr10-_cewq1of/readback.py
cd backend
.venv/bin/ruff check app/api/v1/hr.py app/services/hr_workforce_service.py scripts/garrisonctl_hr.py
```

For an exact service-suite replay, use a **new empty test database** and apply
the unchanged migrations first. HR-07's existing whole-table outbox assertions
require that module first in the clean fixture; rerunning over retained history
is not equivalent isolation. Keep prior data and logs retained.

Final JUnit SHA-256:

- CLI: `d62ec020707088efa6bcdeeed277d5dba785879682d653b1f6e29c3ce1d2dadf`
- Services: `1edae5374a54159c7eb659322c61cddace0819d1e499f33e7d8bd0fb16187cbd`
- Exact selector JSON: `2b1f75b10ec55b3222ecc59ac5476c65d7ae8d3552e5c649cbacdeb64e9b72ae`

### Earlier fixture failures, retained and resolved

The initial CLI run had **110 passes / 2 failures** because the runner blocked
an existing test-created file server and a MinIO upload. The isolated transport
mocks fixed the setup; the affected two tests passed, then the final full
133-check CLI selection passed. No application validation/authorization changed.

The initial service selection had **174 passes / 2 failures**: HR-07's two
global outbox-count assertions included retained synthetic outbox rows from
preceding tests. Running that unchanged module first in a fresh database
resolved the isolation issue. The first fresh-database attempt used a name
without `test`, triggering 38 existing baseline safety-guard setup errors
(**138 passes / 38 errors**). I corrected the disposable database name and used
another fresh database. The final unchanged 176-check selection passed.
`services-initial.*`, `services-naming-guard.*`, the initial CLI JUnit and
fixture-recheck receipts are retained. No failed/skipped case is counted as
passing in the final receipts.

## Final checkpoint and next step

Only `docs/CLI_ADMINISTRATION.md`, the 60-finding HR-10 ledger row/appended
matrix, and this new handoff changed in HR-10. Incoming backend/frontend,
HR-04–09 tests/handoffs and other ledger content are byte-identical. HEAD,
branch and staged diff remain unchanged. The task-only PostgreSQL process is
stopped; data/logs remain available in the private evidence directory.

The local inventory/documentation task is complete. No owner action is needed
for this local scope. Review the matrix and the task delta against the captured
incoming snapshot, preserving the existing worktree. Any later implementation
must establish a specific accepted missing action or reproducible stale/
unauthorized rejection mismatch and use existing authorization and receipt
conventions. Business policies, named operators, actual records, Finance
execution and live acceptance need their own applicable authorization.

No browser/Computer Use, full backend/frontend suite, release CI, deployment,
production readiness or complete lifecycle acceptance is claimed. This task
introduces no new grant, policy, command, migration, real-data operation,
payment/publication or self-service exposure.
