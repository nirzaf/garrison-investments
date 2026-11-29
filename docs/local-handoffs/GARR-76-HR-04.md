# GARR-76 HR-04 local handoff

Date: 2026-11-28. Scope: **HR-04 in the 60-finding queue only**. Work used the
existing Mac `main` checkout at `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`.
The separate 26-finding release thread and other findings remain unchanged.

**Original owner reads: `Verified` locally. Overall HR-04: `Partially Verified`;
replacement issuance remains `BLOCKED_POLICY` and `BLOCKED_AUTHORIZATION`.**

The reported original-read mismatch was **not reproduced**. The actual
`close_payroll_period` creates `HrPayrollClosure`, retaining its reviewed
snapshot/CSV/settlement digests, and keeps the period `locked` and run
`approved`. Original published payslips remain visible under the existing
filters. No runtime compatibility fix was necessary or made. No historical
status or evidence was patched to manufacture a defect.

Changes: [two positive synthetic regressions](../../backend/tests/test_hr_payslip_closed_original.py),
the [60-finding ledger row and receipt](../HR_COMPLETION_LEDGER.md#garr-76-hr-04-original-payslip-local-verification-2026-11-28)
and this handoff. Existing cumulative implementation remains intact.

## Located source and retained contract

| Existing source | Independently inspected behavior |
| --- | --- |
| [`hr_workforce_service.py`](../../backend/app/services/hr_workforce_service.py) | `require_self_employee` resolves the current linked, nondeleted employee in existing eligible employment states. Existing cumulative edits retained. |
| [`hr_payroll_snapshot.py`](../../backend/app/services/hr_payroll_snapshot.py) | Calculation freezes encrypted lines; independent approval sets `approved`/`locked`. `publish_payslips` requires the approved locked run, its approver and exact snapshot. List/detail retain original publication and own-line selection; detail verifies publication digest and stored snapshot/line integrity, then records an owner-view audit. |
| [`hr_payroll_export.py`](../../backend/app/services/hr_payroll_export.py) | Original export uses the approved locked snapshot; download reproduces and verifies registered bytes/digests. No export behavior changed. |
| [`hr_payroll_settlement.py`](../../backend/app/services/hr_payroll_settlement.py) | Closure requires original publication and current fully reconciled export/settlement digests, with a closer other than the preparer. It writes a closure receipt without changing period status. Zero-net closure needs no payment export. |
| [`hr.py` models](../../backend/app/models/hr.py) | `HrPayslipPublication` and `HrPayrollClosure` retain original run/digest evidence. No model/migration or replacement receipt was added. |
| [`hr.py` routes](../../backend/app/api/v1/hr.py), [`dependencies.py`](../../backend/app/api/dependencies.py), [`main.py`](../../backend/app/main.py) | Existing GET `/api/v1/hr/me/payslips` and `/{run_id}` use normal authentication and self-employee lookup. HR responses retain `Cache-Control: no-store`. No route or identity override. |
| [`HRPayslips.tsx`](../../frontend/src/pages/hr/HRPayslips.tsx) and [HR guide](../HR_WORKFORCE.md#payroll-verification) | Existing My HR list/detail consumes these original-only contracts. Guide already states that closure keeps the period locked. No UI/publication-authority change. |

## Positive regression and actual verification

The two new cases use fictional `XXX` payroll history with explicit eligible
employment dates/history, independently approved compensation and a synthetic
dual-approved legacy policy fixture. They call actual calculation, independent
run approval, original publication, export reconciliation and closure services.
Original publication/closure receipts are never seeded, forged or patched.

The positive-export case uses Decimal gross/deductions/net
`100.05 / 10.01 / 90.04` and a fictional externally confirmed original payment
reference. The zero-net case closes without a fabricated payment/export.
These inputs establish no real source policy or payment approval.

Each case verifies:

- Unpublished-list invisibility and idempotent original publication/closure.
- Exact publication/closure snapshot digest, CSV and settlement digests,
  distinct preparer/reviewer and approval/publication/closure timestamp order.
- Owner service reads before/after closure, followed by ordinary password/OTP
  login and successful existing list/detail GETs plus bounded next-page reads.
- Exact original response, unchanged monetary values, minimal original response
  fields, `no-store`, unchanged registered CSV bytes, and direct SQL comparison
  of every stored column in run, line, publication, export, settlement and
  closure tables. Original evidence is compared across closure and later reads.
- Three original owner-view audit records without monetary payload per case.

Only exact fictional maker/reviewer capabilities and local DB session
construction are mocked; normal authentication/current-user resolution,
employee ownership, source eligibility, snapshot validation, publication,
closure and audits execute. The role catalogue is compared before/after.
All test commits use savepoints under an outer transaction that rolls back.
There are no new foreign-employee or access-bypass probes.

Evidence directory: `/private/tmp/garr76-hr04-20261128-6gmea6q1/`.
`run.py` clears inherited credentials, disables `.env` loading and rejects all
connections except its own PG19 loopback fixture. `LOG_PURGE_ENABLED=false`;
the scheduled-policy allowlist remains empty. SMTP/rate limiting use in-process
mocks. No Redis, object store, app server, worker, scheduler or external provider
was started. In-process HTTP uses `httpx.ASGITransport`; CLI checks use mock
transports. No external service or real data was accessed.

Executed from repository root:

```bash
backend/.venv/bin/python /private/tmp/garr76-hr04-20261128-6gmea6q1/run.py setup
backend/.venv/bin/python /private/tmp/garr76-hr04-20261128-6gmea6q1/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr76-hr04-20261128-6gmea6q1/run.py pytest \
  -q -rs --tb=short --durations=6 \
  --junitxml=/private/tmp/garr76-hr04-20261128-6gmea6q1/acceptance.xml \
  tests/test_hr_payslip_closed_original.py \
  tests/test_hr_payroll_correction_boundaries.py \
  tests/test_hr_payroll_policy_validation.py \
  tests/test_permissions.py tests/test_openapi_contract.py \
  tests/test_hr.py::test_hr_payroll_cli_confirms_snapshot_digest_and_reads_back \
  tests/test_hr.py::test_hr_payroll_export_cli_checks_exact_private_download \
  tests/test_hr.py::test_hr_payroll_settlement_cli_binds_private_evidence_and_balance \
  tests/test_hr.py::test_hr_payroll_correction_cli_binds_private_proposal_and_independent_review \
  tests/test_hr.py::test_hr_payroll_close_cli_verifies_reviewed_settlement
backend/.venv/bin/python /private/tmp/garr76-hr04-20261128-6gmea6q1/run.py script \
  /private/tmp/garr76-hr04-20261128-6gmea6q1/readback.py
```

Result: **159 passed, 0 failures, 0 errors, 0 skips in 4.61 seconds**:
two new PG19 cases, 34 retained HR-03 boundaries, 76 policy cases, 40 permission
cases, two OpenAPI cases and five existing CLI contracts.

Also passed from `backend/`:

```bash
.venv/bin/ruff check tests/test_hr_payslip_closed_original.py \
  app/services/hr_payroll_snapshot.py app/services/hr_payroll_export.py \
  app/services/hr_payroll_settlement.py
.venv/bin/ruff format --check tests/test_hr_payslip_closed_original.py
.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_payslip_closed_original.py
```

Frontend `npm run api:types:check`, AST-only `graphify update .`, task Markdown
links/anchors and `git diff --check` passed. Scoped typing covers the new module;
no API/schema generation, migration or UI change was needed. No browser or
Computer Use scenario was exercised. This is local API/service verification,
not interactive UI, full-suite, load/concurrency or production acceptance.

Initial new-fixture failures used the wrong compensation proposer field and
a reserved email domain rejected by normal login validation. Both were fixed
only in the new test. A separate preservation guard stopped a run before
collection upon observing an unrelated concurrent leave-test edit, which was
retained. Those failures were not application-defect reproductions.

`acceptance.log`/`acceptance.xml`, `database-readback.json`, network receipts,
source manifests, preservation checks and `disposal.json` retain local evidence.
JUnit SHA-256:
`13a90f3ddc4a09c9a4b999b7c4bc928c8365d6e7a45a3bce843b90793f06a6c6`.
Regression SHA-256:
`b1a357679f1e7be926203a68849502d7d532a260e3714ce46679169cfd250288`.

## Disposal and cumulative work

Read-only SQL verified database `garr76_hr04`, PostgreSQL `19.0 (Homebrew)`,
port `63892`, head `202605310116`, zero rows in all 12 inspected payroll,
employee, user and audit tables after rollback, no payroll role grants and all
three revision-114 unique indexes valid and unique. The task-only PostgreSQL
process was stopped (`pg_ctl status` exit 3), its synthetic data/socket
directories removed and in-process mocks released. No task process or test run
remains; prior task fixtures and real audit history were untouched.

`baseline.json` records 55 initially dirty files and 928 source-file hashes.
Unrelated concurrent edits to `backend/tests/test_hr_annual_block_basis.py`
and `backend/tests/test_site_attendance.py` are retained in
`concurrent-inputs.json`. Other initially dirty files outside the owning ledger
remain byte-identical. Only the 60-finding HR-04 row and
appended GARR-76 receipt changed in the ledger; the 26-finding HR-04 row and
all earlier entries remain unchanged. HEAD remains unchanged. Concurrent
staging changed the index and was preserved; this task performed no staging,
and its new tests/handoff and ledger delta remain unstaged. No branch, worktree,
commit, push, merge, deployment, Plane change or other remote write by this task.

## Missing policy, limitations and next dependency

| Gate | Exact missing input or unverified acceptance |
| --- | --- |
| `BLOCKED_POLICY` — CFG-10 | Restricted approved correction/statement source, version and effective scope; exact positive/negative/zero-net worked examples; explicit payment/recovery disposition; private evidence, historical retention and supersession rules. Ordinary docs should carry only opaque approved reference/version. |
| `BLOCKED_POLICY` — HR-03/HR-01 authority | Approved correction-linked Finance execution/recovery and independent confirmation contract; named independent preparer, approver, Finance executor/reconciler and original/replacement publisher, scope and effective window. No current role title or synthetic actor supplies authority. |
| `BLOCKED_AUTHORIZATION` | Replacement design/issuance, publication receipts, new routes/grants, changed publication authority, policy activation and all live reads/writes were not authorized. No such implementation or activation occurred. |
| Future replacement acceptance | Exact immutable corrected proposal, revision/predecessor/correction digest, latest-version refusal, supersession/history, unpublished privacy, concurrent idempotency and status distinct from settlement remain unimplemented/unverified. Approved corrections do not establish paid/recovered status. |
| Original-read scope | Actual supported service closure passed; no arbitrary historical `period.status="closed"` row was manufactured. No real employee/production or interactive UI claim; no exploit or access-bypass attempt or output. |

The independent original-read acceptance is complete locally. The next
dependency for replacement work is approved restricted policy and named-duty
evidence, followed by a separate explicit implementation authorization.
