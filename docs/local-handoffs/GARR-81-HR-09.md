# GARR-81 HR-09 local CLI parity

**Status: Verified for the authorized local ordinary CLI scope.** Overall
HR-09 remains `PARTIAL` for actual company actor/source and live acceptance.
This handoff covers **HR-09 in the Garrisons 60-finding queue only**. It does
not cover the separate 26-finding release assignment or authorize live work.

Existing Mac checkout: `/Users/qts/Repos/garrison-investments`, `main`,
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. No checkout switch, staging,
commit, push, merge, deployment, Plane access/update or competing task occurred.
Cumulative HR-04 through HR-08 tests/handoffs and all earlier ledger content
are retained. Only the 60-finding HR-09 row and its appended receipt changed
in the owning ledger.

## Located implementation and gates

All six command names already existed in
[`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py). Registration
starts at line 6391 in this local result; no replacement aliases were added.
The earlier supplied line numbers were stale. The handlers reuse
`checked_plan`, `require_preview_permission`, explicit `--dry-run` /
`--apply --expect` and `verified`, following the existing policy/accrual/
rollover command patterns.

| Actual command | Existing API, under `/api/v1/hr` | Retained gate |
| --- | --- | --- |
| `hr leave baseline preview` | POST `/leave/entitlement-baseline/preview` | `hr:leave:approve`; nonmutating preview |
| `hr leave baseline apply` | POST `/leave/entitlement-baseline/preview`, POST `/leave/entitlement-baseline/apply`, GET `/leave/balances/{employee_id}` | Same permission, approved configured source, server digest, explicit matching assent |
| `hr leave reviews list` | GET `/me/leave-reviews` | Current linked business actor and direct-report scheduling scope; no HR approval grant |
| `hr leave reviews decide` | Same self queue, POST `/me/leave-reviews/{request_id}/decision` | Current independent supervisor eligibility and exact revision under existing service locks |
| `hr leave requests fallback` | GET `/leave/requests/{leave_request_id}/decision`, POST `/leave/requests/{leave_request_id}/fallback`, GET decision state | Existing HR approval permission, independent actor, advertised action and current route/reason |
| `hr leave requests refresh-route` | Same decision reads, POST `/leave/requests/{leave_request_id}/route-refresh` | Same HR permission, current revision and advertised refresh/restoration action |

[`hr.py`](../../backend/app/api/v1/hr.py),
[`hr_workforce_service.py`](../../backend/app/services/hr_workforce_service.py),
[`hr_leave_accrual.py`](../../backend/app/services/hr_leave_accrual.py),
[`schemas/hr.py`](../../backend/app/schemas/hr.py), existing regression fixtures,
the baseline UI and frontend API callers were inspected. No route, role grant,
authorization predicate, policy, accounting rule, model, migration, lock order,
scheduler or notification transport was changed. Existing payroll/request/
employee locking, current reviewer checks, Decimal accounting, receipt
uniqueness and commit boundaries remain authoritative.

## Reproduced gaps and bounded changes

The original 11 CLI mock tests passed before changes. Expanded regressions
then reproduced **24 failures / 16 passes**: plaintext baseline references,
incomplete plan binding, missing actor/readback checks, partial route responses
accepted as success and the legacy recommendation shown instead of the final
route. Equivalent working command registrations were preserved.

- Plans now bind API origin, authenticated actor, exact selection/revision,
  full target-response hash and proposed payload hash. Actual `allowed_actions`
  gate local previews; API permissions/eligibility are still rechecked at
  mutation. Changed state never silently selects a newer revision.
- Baseline input uses the existing request schema and exact two-place Decimal
  values. Supporting references, supervisor notes and route reasons are omitted
  or hashed in terminal output. Baseline receipt validation checks exact
  employee/type/year, policy, source hash, dates, recognized credits, approved
  digest, saved actor, receipt ID and independently read balance selection.
- Four additive nullable response fields expose already stored evidence:
  baseline `receipt_digest` and `reviewed_by_id`, supervisor `decided_by_id`,
  and HR decision-state `fallback_recorded_by_id`. Baseline `digest` remains
  null after application as before. Existing API permissions and scheduling
  privacy projections are unchanged; no new endpoint was introduced.
- The original baseline reviewer can inspect the saved receipt with a fresh
  `baseline apply --dry-run` and explicitly replay that exact selection. The
  server returns the same immutable receipt without another adjustment or
  credit; another actor or changed source is refused.
- Supervisor verification checks the API's post-commit, database-refreshed
  scheduling response for status, revision, actor and final actions, then
  rereads the current queue. **There is no supervisor final-detail GET.**
  Queue disappearance alone is not treated as the decision; the response is
  required, and real API tests also query stored state after the application
  commit. An uncertain response is not automatically replayed through HR.
- Fallback verifies the committed recording actor. Route actions compare
  actual actions, revision, route and fallback fields across POST and GET.
  `refresh-route --restoration-reason REASON` now passes the already-supported
  optional restoration field through its existing API and action gate. A
  current-route refresh can preserve its revision. Refresh actor evidence
  remains in the existing audit event, checked by the API fixture; no invented
  refresh-actor response field was added.
- `_leave_requests_decide` now summarizes `approval_route`, `route_status` and
  actions. Legacy `manager_recommendation` remains readable in the API but
  supplies no final decision authority. Accepted writes with incomplete or
  failed readback report `changed: null`, not a verified result.

OpenAPI and generated frontend types were regenerated. The owning
[CLI guide](../CLI_ADMINISTRATION.md#workforce-administration) documents the
actual commands, restoration, receipt replay, redaction and verification limits.

## Executed verification

Evidence: `/private/tmp/garr81-hr09-20261129-bii8olb7/`.
Disposable **PostgreSQL 19.0 Homebrew**, database `garr81_hr09_test`, loopback
port `59601`, existing migrations to single head **`202605310116`**.
`LOG_PURGE_ENABLED=false`; scheduled leave policy IDs empty. The runner clears
inherited provider settings, disables `.env` loading and rejects sockets except
to this fixture. SMTP/rate limiting use in-process doubles. No external
provider, real record or policy activation is involved.

New API fixtures use ordinary password/OTP authentication with distinct active
linked synthetic business users and unchanged role grants. Only network/SMTP/
rate limiting and the test clock are controlled; authentication, current-user
dependencies, permissions and service decisions are not overridden. Fictional
stored employment/calendar/policy/credit rows are test inputs, not company
approval. API session commits run through real services inside an outer test
transaction/savepoints; subsequent API/session queries read the stored result.
New fixtures roll back. Existing baseline tests retain their synthetic history;
existing projection fixtures perform their own synthetic cleanup. No audit is
purged and no direct SQL business mutation is used.

| Final combined checks | Result |
| --- | --- |
| `test_garrisonctl_hr_leave.py` | 40 mock HTTP cases: actor/target/payload changes, stale revisions, explicit assent/permission, partial/wrong actor/digest/action readback, unavailability, dry-run and replay |
| `test_garrisonctl_hr_leave_api.py` | 11 real API cases: final supervisor approval/rejection, ordinary authorization denials, fallback/final HR route, restoration/current-route no-op/stale-assignment refresh, baseline exact receipt/replay and actor/payload/revision/unapproved-policy refusals |
| `test_hr_leave_baseline.py` | 38 existing policy, validation, actor, receipt, digest, exact accounting and concurrent/stale cases |
| Existing leave projection/compatibility, command discovery and OpenAPI checks | 3 + 1 + 2 cases |
| Final combined receipt | **95 passed in 30.28s; 0 failures, 0 errors, 0 skipped.** One existing Celery `queue` deprecation warning |

Executed from repository root:

```bash
backend/.venv/bin/python /private/tmp/garr81-hr09-20261129-bii8olb7/run.py setup
backend/.venv/bin/python /private/tmp/garr81-hr09-20261129-bii8olb7/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr81-hr09-20261129-bii8olb7/run.py pytest -q -rs --tb=short --durations=5 \
  tests/test_garrisonctl_hr_leave.py tests/test_garrisonctl_hr_leave_api.py \
  tests/test_hr_leave_baseline.py \
  tests/test_hr_leave_actions.py::test_scoped_endpoints_final_actor_and_private_self_result \
  tests/test_hr_leave_actions.py::test_decision_state_legacy_consumers_need_no_new_fields \
  tests/test_garrisonctl.py::test_discover_every_command_and_validate_global_arguments \
  tests/test_openapi_contract.py \
  --junitxml=/private/tmp/garr81-hr09-20261129-bii8olb7/final-v3.xml
backend/.venv/bin/python /private/tmp/garr81-hr09-20261129-bii8olb7/run.py script \
  /private/tmp/garr81-hr09-20261129-bii8olb7/readback.py
```

Scoped Ruff and Mypy passed for changed backend runtime/tests; new API fixture
format check passed. OpenAPI export/check, `npm run api:types`,
`npm run api:types:check` and frontend `tsc --noEmit` passed. AST-only
`graphify update .`, task Markdown links/anchors and `git diff --check` are
recorded with the final preservation receipts.

Earlier API fixture failures came from an ambiguous historical credit timestamp
and calendar insert order. A later combined run exposed global count assertions
including retained synthetic baseline receipts. Test setup/count scope was
corrected without deleting audit/history or weakening guards. Receipts retain
the original 94-pass run, the 90-pass/5-failure count-isolation run and the final
95-pass run. The initial sandbox loopback denial was resolved by the approved
fixture-specific tool escalation; no denied business action was rerouted.

Final JUnit SHA-256:
`653a89de6117e7bc13e918e5e9f0eb2b20fb9df4f22b2ff0b41c7ce78d53df5c`.
Readback confirms PG19/head, zero residual HR-09 fixture users/employees,
18 retained synthetic baseline receipts and 562 retained audit rows across
the verification runs, with all three revision-114 indexes unique/valid/ready.
The task-only PostgreSQL process is stopped; data and logs remain retained.

## Handoff and remaining boundary

The authorized local implementation and verification are complete. No further
owner action is needed for this local scope. Review the scoped diff and receipts
without switching checkout or discarding cumulative work.

Actual company actors, approved baseline source/custody, policy configuration
and live readback remain unverified. This task supplies no permission expansion,
company policy approval or authorization to activate reconciliation. The updated
CLI expects the additive receipt fields from the matching server version and
fails closed when it cannot verify them. Any future publication/live use needs
its own explicit authorization through the established process.

No browser/Computer Use, complete backend/frontend suite, release CI,
deployment, production-data or general application acceptance is claimed.
No exploit or authorization bypass was reproduced. The separate 26-finding
assignment and HR-10 remain unchanged.
