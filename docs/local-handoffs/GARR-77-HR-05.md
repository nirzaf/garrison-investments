# GARR-77 HR-05 local handoff

Date: 2026-11-29. Scope: **HR-05 in the 60-finding queue only**. Existing Mac
`main`: `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding
release thread and every other finding row are unchanged. The incoming HR-04
ledger delta, regression and handoff are preserved.

**Scoped synthetic safeguards: `Verified`. Overall HR-05: `Partially Verified`;
approved duty reconciliation remains `BLOCKED_POLICY`, and actual assignment,
HR-01 activation and live verification remain `BLOCKED_AUTHORIZATION`.**

Changes are limited to
[HR-05 regressions](../../backend/tests/test_hr_financial_boundaries.py), this
handoff and the [owning ledger row/receipt](../HR_COMPLETION_LEDGER.md#garr-77-hr-05-financial-safeguards-local-verification-2026-11-29).
The authorized repository evidence supplies no approved CFG-10/16 named-duty
matrix. There is therefore no approved assignment against which to reconcile
actual operators. No application mismatch requiring a runtime fix was
established. Runtime services, routes, schemas, grants, financial rules,
salary-letter behavior, models and migrations were unchanged.

## Located route, service, CLI and UI constraints

Routes below are under `/api/v1/hr`. `S` means existing
`hr:payroll:sensitive`, `A` means `hr:payroll:approve`, and `P` means
`hr:payroll:prepare`. These are software permission keys, not approved duties.
All three still have **zero role grants**, including HR/document readers and
technical Super Admin. Current HTTP actors come through
[`dependencies.py`](../../backend/app/api/dependencies.py) and the
[authentication service](../../backend/app/services/auth_service.py).
[`permissions.py`](../../backend/app/utils/permissions.py) and the actual
[HR router](../../backend/app/api/v1/hr.py) remain authoritative.

[`HrService`](../../backend/app/services/hr_service.py) inherits the existing
[`HrWorkforceService`](../../backend/app/services/hr_workforce_service.py).
The located matrix is:

| Capability and actual entry point | Existing enforcement and retained evidence |
| --- | --- |
| Compensation: GET `/compensation/{employee_id}`, POST `/compensation`, POST `/compensation/{term_id}/decision` | Read/propose route and service require S; decisions require A and S. Proposals encrypt salary/allowances, permit one pending proposal and retain an effective date. Decisions exclude proposer and employee account. Approval takes `lock_payroll_periods` before the employee lock and rereads history; a change intersecting approved locked payroll is refused. Current projection uses the latest eligible approved date at `business_today()`, excluding future terms. |
| Benefits: `/benefits/types`, `/benefits/types/{benefit_type_id}/approve`, `/benefits/assignments` | Catalogue/assignment routes require S; approval route requires A and its service also requires S. Capped policies require an independent proposer/approver. Assignments lock the employee, require approved active coverage, an end date and no inclusive overlap. `_ensure_benefit_coverage` checks employee, type, date, currency, approved Decimal ceiling and existing reserved claims/advances. List helpers do not accept an actor; their protection is at the existing route boundary. They are not proof of service-level named scope. |
| Advances: `/advances`, `/advances/{advance_id}` and its `/decision`, `/disburse`, `/repayments` actions | Reads/submission require S; decision/confirmation services require S and A. The employee lock serializes the affected advance writers; the record is reloaded. Approval excludes submitter/subject. External funding and repayment confirmation exclude submitter, approver and subject. Funding binds approved digest, exact amount/currency and date. Recovery records external evidence references and Decimal principal; replay is idempotent and `uq_hr_advance_recovery_reference` remains intact. No automatic salary deduction or transfer is performed. |
| Reimbursements: `/reimbursements`, `/reimbursements/{claim_id}` and its `/decision`, `/payable` actions; `/me/reimbursements` | Operator and self routes remain restricted; self submission also resolves the linked employee. Submission requires S, actor/route-bound idempotency, approved coverage and the employee's current active `compensation` receipt version. Existing same-document/checksum checks prevent duplicate claims. Decision requires A and excludes submitter/subject; paid confirmation additionally requires S, a different confirmer from the approver, exact payable digest, amount/currency and external reference. Approval and settlement remain separate. |
| Payroll handoff and external receipts: `/payroll/runs/{run_id}/payment-export[/preview]`, `/settlements[/events]` | [Export service](../../backend/app/services/hr_payroll_export.py) and [settlement service](../../backend/app/services/hr_payroll_settlement.py) require A and S, approved locked snapshot integrity and registered CSV digests. Settlement locks period then run, records encrypted amount/evidence with an evidence digest and audit, and bounds payment/reversal totals with Decimal. A reversal references an original paid event and cannot exceed its unreversed amount. Closed originals refuse new events. These paths record externally executed activity; they do not execute bank payments. A dedicated named Finance executor/reconciler assignment contract is not established by these broad keys. |
| Salary letters: `/letters/render`, `/letters/drafts`, `/employees/{employee_id}/letters[/.../decision]` | Generic routes retain their existing request-processing permission. Salary rendering/drafting additionally requires the actual HR Manager role and S, sources current independently approved compensation, and refuses caller replacement of employee/compensation fields. Draft text is encrypted and bound to employee revision, source term and preview digest. Issuance independently rechecks source/revision/recipient. Staff list/detail conceal salary letters without S; existing owner-issued-letter behavior is preserved. No letter was issued by the new tests. |

The monetary routes and HR response middleware retain `no-store`. Existing
domain audit actions commit with their associated successful state changes;
the new cases check sanitized advance/claim events, encrypted payroll receipt
amount/evidence and replay without duplicate receipt/recovery audits. This is
not exhaustive failure-injection, transport or concurrency verification.

[`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py) already owns
`hr compensation`, `hr benefits types/assignments`, `hr advance`,
`hr reimbursement`, letter and payroll operations. It checks the authenticated
identity projection, uses private input/output files and existing preview,
actor/state digest, assent and readback flows. No CLI or parallel screen was
added. The
[HR workspace](../../frontend/src/pages/hr/HRWorkspacePage.tsx) gates its existing
compensation, benefit, advance and reimbursement panels with S and review
controls with A; the payroll tab uses P/S/A. Existing
[letters panel](../../frontend/src/pages/hr/HRLettersPanel.tsx) filters salary
templates using the HR Manager/S flag, and
[retained letters](../../frontend/src/pages/hr/HRLetterRecords.tsx) use server
projections. The UI is a source trace only: no browser/Computer Use session,
responsive workflow or identity-switch/cache scenario was exercised.

## Executed synthetic verification

Evidence directory: `/private/tmp/garr77-hr05-20261129-3fjtf0c0/`.
Fresh PostgreSQL **19.0 (Homebrew)**, database `garr77_hr05`, random loopback
port `52639`, upgraded to the actual single head **`202605310116`**.
`run.py` clears inherited credential/configuration environment variables,
disables `.env` loading and rejects socket connections outside that fixture.
`LOG_PURGE_ENABLED=false`; scheduled-policy selection stays empty. Rate limiting
and SMTP use in-process doubles. No app server, Redis, object store, worker,
scheduler, bank or other external provider was started or contacted.

New tests use outer transactions with savepoints and rollback. Positive cases
use exact fictional actor capability doubles, including the unchanged HR-04
fixture for payroll preparation; no role catalogue is modified and no actual
grant/activation facility is introduced. Normal password/OTP authentication,
current-user lookup and HTTP route dependencies execute. Receipt metadata and
external references are explicitly fictional. The claim test seeds retained
active receipt metadata; it does **not** verify file upload, original bytes,
storage authorization, authenticity or real custody. `XXX` values are test
inputs, not approved payroll policy or imported payroll-sensitive records.

Final run: **276 passed, zero failures/errors/skips in 12.79 seconds**:

- **79 new cases:** 28 restricted monetary route/method combinations plus a
  salary-render denial for each of 10 business roles; six CLI command families
  denied at identity checking for all 11 valid roles; three supported positive
  service/API scenarios. The route assertions are grouped within ten cases.
- Positive scenarios cover independent compensation/benefit decisions,
  current/future compensation dates, salary preview and revoked preview/draft
  denial, inclusive coverage and out-of-range/currency/ceiling refusal,
  independent advance funding and claim confirmation, exact digest/amount/
  currency refusal, receipt and repayment replay, and revoked service reads.
- The payroll scenario uses actual calculation and independent approval before
  testing the locked-period compensation refusal. It registers the original
  export, records and reverses a synthetic external receipt through the existing
  API, replays the reversal, checks exact outstanding/net-paid Decimal values,
  unchanged export bytes and retained approved/locked state. No artificial
  closed status or production receipt was manufactured.
- **72 existing HR-01 cases:** permission/route helpers, denial before service
  queries, HR vault projection, unusable identities and current database role
  revalidation. **76** existing payroll-policy validators, **40** permission
  cases, **two** canonical OpenAPI cases, **five** mocked CLI contracts and the
  **two unchanged HR-04 regressions** also passed.

Exact command (repository root):

```bash
backend/.venv/bin/python /private/tmp/garr77-hr05-20261129-3fjtf0c0/run.py pytest \
  -q -rs --tb=short --durations=6 \
  --junitxml=/private/tmp/garr77-hr05-20261129-3fjtf0c0/acceptance.xml \
  tests/test_hr_financial_boundaries.py \
  tests/test_hr_restricted_permissions.py::test_hr01_permission_helpers_and_route_dependency_keep_gates_disabled \
  tests/test_hr_restricted_permissions.py::test_hr01_service_gates_deny_before_any_record_or_audit_lookup \
  tests/test_hr_restricted_permissions.py::test_hr01_existing_hr_vault_access_does_not_reveal_payroll_fields \
  tests/test_hr_restricted_permissions.py::test_hr01_unusable_current_identity_invalidates_ordinary_fixture_token \
  tests/test_hr_restricted_permissions.py::test_hr01_current_database_role_overrides_the_ordinary_tokens_earlier_role \
  tests/test_hr_payroll_policy_validation.py tests/test_hr_payslip_closed_original.py \
  tests/test_permissions.py tests/test_openapi_contract.py \
  tests/test_garrisonctl_hr_compensation.py::test_compensation_cli_steps_and_protects_private_terms \
  tests/test_hr.py::test_garrisonctl_advance_operations_bind_private_input_and_verify_readback \
  tests/test_hr.py::test_garrisonctl_reimbursement_exports_and_binds_the_reviewed_payable \
  tests/test_hr.py::test_hr_payroll_export_cli_checks_exact_private_download \
  tests/test_hr.py::test_hr_payroll_settlement_cli_binds_private_evidence_and_balance
```

Setup, migration and readback used the same harness's `setup`, `alembic upgrade
head` and `script .../readback.py` actions. Scoped Ruff passed for the new test
and workforce service; Ruff format and Mypy with `--follow-imports=silent
--check-untyped-defs` passed for the new test. AST-only `graphify update .`,
task Markdown links/anchors and `git diff --check` passed. No API/schema or
frontend contract changed; no regeneration was needed. Initial failures were
an omitted required CLI test argument and reused test-loop variable typing;
both were corrected only in the new test, not the application.

`acceptance.log`, `acceptance.xml`, execution/source manifests,
`network-receipts.jsonl`, `database-readback.json` and preservation/disposal
receipts remain local. Final JUnit SHA-256:
`5fa5a8ecfe0fe053624dd784fa5857ede5833afe5d79fdad36cc12ea2a3efe52`.
Final regression SHA-256:
`4fc91342d311ea91b94c32e332636cb8352aa5207302af8d8fb46e0f2440d7c6`.

Read-only SQL found **zero rows in all 18 inspected financial tables after
rollback**, no restricted role grants and all three revision-114 unique indexes
valid/unique. These are fixture observations only. The task-only PostgreSQL
process was stopped and its generated data/socket directories removed;
unrelated fixtures and real audit history were untouched.

## Exact missing inputs and unverified acceptance

| Gate | Required restricted input / remaining acceptance |
| --- | --- |
| CFG-10 policy (`BLOCKED_POLICY`) | Approved source identifier, version/digest, decision reference, effective window, employing entity/jurisdiction, covered categories/currency and period/calendar; approved compensation/benefit/advance/reimbursement eligibility and ceilings; calculation/rounding examples; payment, repayment, recovery, reversal and salary-letter rules. Existing defaults and synthetic values supply no approval. |
| CFG-10/16 duties (`BLOCKED_POLICY`) | Named, independently approved compensation proposer/reviewer, benefit/coverage owner and approver, advance/claim preparer/reviewer, external Finance executor, receipt reconciler/reversal authority, and salary-letter preparer/issuer. Specify permitted entity/employee/project/period scope, effective dates, independence, conflicts/delegation, revocation and evidence ownership. Keep actual names and mapping outside Git. |
| CFG-16 account evidence (`BLOCKED_POLICY`) | Restricted verified employee-to-business-account UUID mapping, active/link/deleted-state evidence, authorized scope and source revision; separate technical-operator custody. A job title, current role or Super Admin is not a named business assignment. |
| HR-01 (`BLOCKED_AUTHORIZATION`) | Approved compatible scoped-capability mechanism and explicit authorization to apply only approved named duties, followed by authorized current-state readback. No blanket S grant to HR/document readers. No grant, route, assignment or activation was added or inferred. |
| External evidence/custody | Approved beneficiary/handoff source and external receipt/reversal authenticity procedure, authorized evidence custodian, exact retained versions/digests, privacy/retention and independent reconciliation. No real evidence, bank execution or payroll-sensitive import was accessed. |
| Unsupported / unverified behavior | Advance repayment is supported; advance-funding reversal and paid-claim reversal are not exposed by the located request schemas/routes. No substitute workflow was invented. Full named positive/negative API/CLI duty coverage, fully positive CLI-to-API financial E2E, active policy revocation, every stale/evidence failure, concurrent receipts/rollback and interactive UI remain unverified. The executed CLI positives are mock-transport contracts; synthetic capability removal is not proof of a persisted revocation facility. |

All independent existing behavior and retain-only audit configuration remain
intact. Baseline preservation compares 930 incoming files, the Git index and
HEAD; every incoming file except the owning ledger is unchanged. The ledger
comparison permits only the 60-finding HR-05 row and the appended GARR-77
receipt; all HR-04 content and the 26-finding addendum are preserved.
No staging, commit, push, merge, deployment, production access/payment,
Plane change, bypass development or other remote write occurred.

The remaining dependency is the restricted approved policy/duty/account record,
then separate HR-01 implementation/activation authorization. This handoff
completes the authorized local safeguard review, not financial business
acceptance.
