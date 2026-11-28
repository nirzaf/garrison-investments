# GARR-75 HR-03 local handoff

Date: 2026-11-28. Scope: **HR-03 in the 60-finding queue only**. The separate
26-finding release thread is unchanged. Work stayed in the existing Mac `main`
checkout at `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`; no branch, worktree,
commit, push, merge, deployment, Plane update or live action was performed.

**Retained safeguards: `Verified` for the bounded checks below. Overall HR-03:
`Partially Verified`, with `BLOCKED_POLICY` and `BLOCKED_AUTHORIZATION`.** Finance
execution remains unavailable. No meaningful application correction was needed
within this authorized verification scope. Changes consist of
[synthetic regressions](../../backend/tests/test_hr_payroll_correction_boundaries.py),
this handoff and the HR-03 row/appended receipt in the
[owning ledger](../HR_COMPLETION_LEDGER.md#garr-75-hr-03-retained-safeguards-local-verification-2026-11-28).

## Existing behavior located

| Source | Inspected behavior and limits |
| --- | --- |
| [`hr_workforce_service.py`](../../backend/app/services/hr_workforce_service.py) | Existing policy/period/run helpers; no correction execution or authority assignment added. Its cumulative edits remain unchanged. |
| [`hr_payroll_correction.py`](../../backend/app/services/hr_payroll_correction.py) | `_closed_line`, `_latest_approved`, encrypted baseline/proposed details, ciphertext digest, signed Decimal `net_delta`, client UUID replay, stale-baseline checks and independent review. Proposals and decisions do not execute payment or recovery. |
| [`hr_payroll_snapshot.py`](../../backend/app/services/hr_payroll_snapshot.py) | `_locked_run` locks the period then run; frozen original snapshot, line ciphertext and employee payslip readback remain separate from corrections. This test run does not qualify concurrent writers. |
| [`hr_payroll_settlement.py`](../../backend/app/services/hr_payroll_settlement.py) | Original-export-bound events and closure; new paid/failed/reversed events are rejected after closure. Identical original event replay returns the existing event. The original summary never becomes a correction balance. |
| [`hr.py` models](../../backend/app/models/hr.py) and [correction migration 057](../../backend/alembic/versions/202605310057_hr_payroll_corrections.py) | `HrPayrollCorrection` retains line, predecessor, original snapshot, encrypted detail and decision identities. `HrPayrollSettlementEvent` belongs to the original export/run and line. No equivalent correction-linked execution/reviewer receipt was located. No model or migration changed. |
| [`hr.py` routes](../../backend/app/api/v1/hr.py), [`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py), [`HRPayrollCorrections.tsx`](../../frontend/src/pages/hr/HRPayrollCorrections.tsx), [`HRPayrollFinance.tsx`](../../frontend/src/pages/hr/HRPayrollFinance.tsx) | Existing proposal/review/history and original Finance handoff paths only. No correction execution routes, UI statuses, grants, receipts, new policy or background execution were added. |

## Supported diagnostics and authority boundary

The actual correction parent is
`/api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections`.
Existing GET diagnostics are listed below; the UUID arguments are the existing
required arguments, not permission to inspect a real record.

| Existing CLI command | Existing GET resource | Required service permission |
| --- | --- | --- |
| `hr payroll correction list --run-id … --line-id … --limit 1 --offset 0` | Correction parent above | `hr:payroll:sensitive` |
| `hr payroll correction show --run-id … --line-id … --correction-id …` | Correction parent plus `/{correction_id}` | `hr:payroll:sensitive` |
| `hr payroll settlement summary --run-id …` | `/api/v1/hr/payroll/runs/{run_id}/settlements` | `hr:payroll:approve` and `hr:payroll:sensitive` |
| `hr payroll settlement events --run-id … --limit 1 --offset 0` | Original settlements resource plus `/events`; optional existing `--payment-reference` filter | `hr:payroll:approve` and `hr:payroll:sensitive` |

`garrisonctl capabilities --json` is supported local-only discovery. Discovery
verified all four commands as nonmutating and the actual correction contract
as GET/POST parent, GET detail and POST decision, without any execution child.
The four CLI tests used `httpx.MockTransport`, each checking one authenticated
resource GET and no write. Read handlers rely on server authorization; they do
not themselves fetch `/auth/me` before the resource GET.

These GET service diagnostics append audit-view records and commit them. They
are domain read operations, **not strictly write-free database transactions**.
Current role definitions grant none of prepare/approve/sensitive payroll
permissions, including to technical Super Admin. Neither the commands nor this
handoff authorizes policy/grant activation or a live read. The only strictly
read-only SQL diagnostic executed was against this task's disposable database.

## Executed checks and receipts

Evidence directory: `/private/tmp/garr75-hr03-20261128-yw6_afao/`. Its `run.py`
clears inherited credentials, disables `.env` loading and permits socket
connections only to its own loopback PostgreSQL 19 fixture. Email and auth rate
limiting use in-process mocks; no Redis, object store, app server, worker,
scheduler or external provider was started. `LOG_PURGE_ENABLED=false`; the
scheduled leave-policy allowlist remained empty.

From the repository root, the executed DB/test commands were:

```bash
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py setup
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py pytest \
  -q -rs --durations=6 \
  --junitxml=/private/tmp/garr75-hr03-20261128-yw6_afao/acceptance.xml \
  tests/test_hr_payroll_correction_boundaries.py \
  tests/test_permissions.py tests/test_openapi_contract.py
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py script /private/tmp/garr75-hr03-20261128-yw6_afao/readback.py
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py script /private/tmp/garr75-hr03-20261128-yw6_afao/diagnostics.py
```

Result: **76 passed, 0 failed, 0 errors, 0 skipped in 2.66 seconds**.

| Cohort | Count | Actual scope |
| --- | --- | --- |
| New database cases | 17 | Positive, negative and zero-net changed-components proposals; encrypted-detail/digest preservation; identical proposal/decision replay; stale snapshot/baseline/review; unchanged or invalid totals; duplicate pending proposal/mismatched replay; existing closure required; self-review denial; rejection and approved successor history; closed-original paid/failed/reversed rejection and identical original replay. |
| New current-role cases | 13 | Four correction service operations reject every current role plus two unsupported roles with 403 before any record/audit lookup. No role catalogue grants changed. |
| New CLI cases | 4 | The four GET diagnostics above, correct paths, bearer forwarding and bounded list arguments using mock transport. |
| Existing permission cases | 40 | Existing catalogue/navigation/permission/contract checks, unchanged. |
| Existing OpenAPI cases | 2 | Current application metadata and canonical committed OpenAPI remain synchronized, unchanged. |

All 17 database cases use savepoints under an outer transaction that always
rolls back. Each compares every stored column directly from SQL in nine
original-evidence tables: period, policy, compensation term, run, line, export,
closure, settlement and payslip publication. The three signed-delta cases also
compare original export bytes/digest, snapshot and payslip/settlement responses.
The fixture seeds already retained fictional `XXX` payroll history; it does
not validate a real policy, named business assignment, payment or recovery.
Exact-actor capability mocks are local test setup, not grants or a bypass
reproduction. No original bytes or approved rows were tampered with for a test.

Also passed, from `backend/`:

```bash
.venv/bin/ruff check tests/test_hr_payroll_correction_boundaries.py app/services/hr_payroll_correction.py app/services/hr_payroll_settlement.py
.venv/bin/ruff format --check tests/test_hr_payroll_correction_boundaries.py
.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_payroll_correction_boundaries.py
```

Scoped typing covers the new module only. `graphify update .` completed AST-only
(HTML skipped by the existing size limit); local Markdown links/anchors,
preservation fingerprints and `git diff --check` passed. No API/schema/type
regeneration was needed. No browser, Computer Use or HTTP API workflow was
exercised; there was no UI change. No full-suite, live, concurrency/load or
Finance-execution acceptance is claimed.

Initial new CLI assertions incorrectly expected an extra identity GET; four
new-test failures were corrected to match the existing one-GET read handlers.
Initial formatting/import and three scoped Mypy diagnostics were fixed in the
new test only. The first sandbox loopback bind was denied by the environment;
the authorized local-tool escalation then succeeded. No approval review was
rejected and no application fix followed these test/environment issues.

`acceptance.log`/`acceptance.xml`, `database-readback.json`, `diagnostics.json`,
`network-receipts.jsonl`, source manifests and `disposal.json` retain exact local
receipts. JUnit SHA-256:
`26b0e0701406c02b91f10d1c5ca48329538ef4363600a1d76e3a060a1fad703c`.
New regression SHA-256:
`2d0b2e66e8e2e528409f8a505b03a0327ca90430a151d10a159aeadce3a2d653`.

## Disposal and preservation

Read-only readback confirmed database `garr75_hr03`, PostgreSQL `19.0`, port
`59352`, single head `202605310116`, zero rows in all 12 inspected payroll,
employee, user and audit tables after rollback, and all three revision-114
unique indexes valid and unique. Payroll role grants remained empty.

Executed `backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/dispose.py`:
task-only PG19 stopped (`pg_ctl status` exit 3), then its `pgdata` and `pgsocket`
directories were removed. Mocks were released; no Redis/mock service remains.
Receipts/harnesses remain; prior tasks' fixtures and all real audit evidence
were untouched. No task process or pending test run remains.

`baseline.json` fingerprints all 52 initially dirty files and 926 source files.
All 51 initially dirty files outside the owning ledger remain byte-identical.
The ledger retains its original text except its one 60-finding HR-03 row and
the appended task entry. No other finding row, including the separate
26-finding HR-03 row, changed. The index and HEAD remain unchanged.

## Specific blockers and next authorized step

| Gate | Required input; current disposition |
| --- | --- |
| `BLOCKED_POLICY` — CFG-10 | Owner-approved controlled source/version/effective scope and exact worked examples for positive additional payments, negative approved recovery, zero net with changed components, partial execution, overpayment and reversal. No negative delta authorizes a future deduction. |
| `BLOCKED_POLICY` — HR-01 duties | Approved named recorder, confirmer/reconciler, correction preparer/approver, scope/effective window and required independence for each action. Current role titles and synthetic actors supply no authority. |
| Unimplemented downstream acceptance | Separate append-only correction-linked execution/recovery receipts and independent confirmation do not exist. Direction, outstanding balances, partial/overpayment, failures/reversal, evidence uniqueness, operation-UUID replay, latest-chain/prior-execution accounting and concurrent execution acceptance remain open. Existing original-event tests do not establish any of them. No zero-net nothing-due receipt was fabricated. |
| `BLOCKED_AUTHORIZATION` | Implementation/activation of execution, receipts, reconciliation, transfer/recovery, replacement statements, routes/grants or policies, and every live action are outside this task. No production state was inspected. |

The smallest next input is the restricted owner-approved correction scenario
matrix and independently approved named-actor duty mapping, referenced only by
opaque identifier/version in ordinary documentation. A subsequent explicit
assignment is needed before any downstream implementation or activation.
