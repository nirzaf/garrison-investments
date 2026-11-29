# GARR-89 · OPS-06 managed leave readiness handoff

Date: 2026-11-29. Scope: **OPS-06 only**.

**Status: Partially Verified.** The frozen-source synthetic technical checks
passed. OPS-06 live readiness remains **BLOCKED_POLICY**, with separate
**BLOCKED_AUTHORIZATION** gates for actual personnel evidence, configuration and
activation. No live readiness or policy applicability is asserted. This records
the exact blocked inputs allowed by §5.1; it does not close the live finding or
change the completion ledger.

## Exact source and isolation

| Item | Actual value |
| --- | --- |
| Existing checkout | `/Users/qts/Repos/garrison-investments`, local `main` |
| Checked-in HEAD | `ab953a46bcb7fa32831af1b400618ba6fa907b44` |
| HEAD tree | `0cbbdab0621a92cb1e843ff55574ba42a59b8351` |
| Commit | `test: verify original payslips remain readable after payroll closure` |
| Private snapshot root | `/private/tmp/garr89-ops06-hkok0j0j` |
| Source | `source/`, extracted with `git archive` from that exact HEAD; 930 regular files, made read-only |
| Archive SHA-256 | `4bd41a286ee1d9322a0c7a27670a4030cc7acfe13e859bfbf9c74b1df1d57a35` |
| Existing peer paths | 46 modified/untracked paths at the initial checkpoint; excluded from execution inputs |
| Runtime | Existing dependency interpreter `backend/.venv/bin/python`: Python 3.14.7; pytest 9.2.0; SQLAlchemy 2.1.8; Alembic 1.20.1; asyncpg 0.32.0; FastAPI 0.162.4 |
| Disposable database version | PostgreSQL 19.0; fresh upgrades reached `202605310116` |

The existing dependency environment supplied installed packages; application,
test and CLI imports resolved inside the snapshot. Neither the checkout's dirty
source nor its ignored Graphify output was used. No checked-in Graphify index
exists in this snapshot. All 930 source file hashes matched after execution.

Only newly created, task-labelled services were used, with loopback-only ports:

| Disposable service | Local port | Cached image identity |
| --- | --- | --- |
| PostgreSQL | 32783 | `sha256:f8b826440669ad283328d2ac8326682539eddd91867904ad5abf4ec19269d241` |
| Redis | 32784 | `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` |
| Moto S3 | 32785 | `sha256:d8ae5edc2bf080e7e4c13f9bd4b29b53ac3b4427e92956318db3dbe23ec43eb7` |
| Mailpit SMTP sink | 32786 | `sha256:0790692be935ea4420d085694f7985b1f692ca6a8771ab0e0bd8ba75ac180498` |

Containers were named `garr89-ops06-{postgres,redis,s3,smtp}-hkok0j0j`. PostgreSQL
used a new tmpfs data directory; no existing application volume was mounted.
Thirteen initial module databases and three corrected rerun databases were
independently migrated. No shared application database was reused or reset.

The runner constructed an environment without inherited application credentials,
disabled dotenv loading, and guarded test-process connections to the owned
loopback endpoints. The snapshot contains no `.env`. Cloud credential files
were directed to `/dev/null`; no actual credential file was opened. Base test
settings were `APP_ENV=test`, `LOG_PURGE_ENABLED=false`,
`HR_SCHEDULED_LEAVE_POLICY_IDS=[]`, and both HR opt-in flags false. Existing
fixtures temporarily select fictional policy IDs and call the accrual function
in process. Beat registration tests only import configuration in a child
process. **No Celery worker, Beat, real scheduler or activation was run.**

## Located decision references and exact missing inputs

The requested §2 references were inspected at the frozen HEAD:
[HR completion ledger](../HR_COMPLETION_LEDGER.md),
[operations runbook](../OPERATIONS_AND_DEPLOYMENT.md), and
[post-release actions](../POST_RELEASE_ACTIONS.md).
The ledger's OPS-06 row records missing CFG-01–09 approvals, balances, calendar
coverage and live reviewer roster. Historical counts and release statements in
these guides were not reused as execution evidence.

[D13 in the business decision register](../BUSINESS-ROLE-DECISIONS.md) records
the user-provided supervisor/fallback requirement and explicitly leaves exact
brackets, block basis, additional leave rules and opening balances to HR review.
[The HR guide](../HR_WORKFORCE.md) and the ledger's GARR-51–59 records locate
the existing contracts and missing approval sources. These references establish
decision lineage and implementation conventions, not an approved effective
policy for any actual employee/type/year. No exact approved managed-policy
artifact was supplied or located in this scoped checked-in review. This is not
a claim that no such artifact exists elsewhere. Private policies, staff
appendices, accounts and rosters were not opened or searched.

The owner roles below identify the required responsibility, not a named or newly
authorized person. **No actual owner disposition was received or recorded.**

| Gate | Exact input/evidence still required | Required source/owner and disposition |
| --- | --- | --- |
| CFG-01 | Complete approved 366-date second-year bracket table, exact decimal values, policy/source revision and digest, inclusive effective window, independent decision, and employee/type/year applicability | HR policy owner and independent eligible HR reviewer; `BLOCKED_POLICY`. No fixture table promoted to policy. |
| CFG-02 | Approved calendar-versus-anniversary basis, version/effective dates and matching boundary examples | HR policy owner; `BLOCKED_POLICY`. Existing v1 conventions are not acceptance of that choice. |
| CFG-03 | Approved service/rehire/month conventions and verified current continuous service start, employment periods and category history | HR policy owner and restricted employment-data owner; policy and actual source evidence unavailable. No employment date inferred. |
| CFG-04 | Approved seven-day block basis, effective window and independent decision, with matching completed-block/debit evidence | HR policy owner; `BLOCKED_POLICY`. If closure despite an unmet block is sought, its explicit policy and independent exception authority are separately missing; no waiver inferred. |
| CFG-05 | For each applicable sick/maternity/unpaid type: approved eligibility, allowance/entitlement, pay, evidence, half-day and expiry rules, revision, effective window and independent review | HR policy owner; `BLOCKED_POLICY`. Which additional types apply is unverified; unknown rules remain inactive. |
| CFG-06 | Reviewed private roster/revision binding exact employee UUID, type and year to as-of balance, recognized due dates, approved policy version, existing ledger sums, baseline digest/receipt and exact readback | HR balance/roster owner and authorized reviewer; `BLOCKED_AUTHORIZATION`, with required source data not supplied. No positive baseline credit fabricated. |
| CFG-07 | Approved identity/manager mapping and current active linked business accounts; direct-report relationship and independently eligible HR fallback, including conflict exclusions | HR roster/account owner; actual named owner, roster and eligible reviewer evidence unavailable. Read/application authority is separately `BLOCKED_AUTHORIZATION`. No grant inferred from technical Super Admin. |
| CFG-08 | Approved workweek, timezone, published calendar/holiday revisions and independent decisions; unambiguous employee/project assignment and inclusive coverage for the bounded request range | HR calendar/roster owner; `BLOCKED_POLICY` and missing authorized actual coverage evidence. Synthetic calendars establish no company workweek. |
| CFG-09 | Exact independently approved policy UUID/type/category/effective-window allowlist; CFG-01–08 coverage; separately authorized worker/Beat environment readback and technical acceptance | HR policy owner plus operations owner; policy selection remains `BLOCKED_POLICY`; actual configuration/readback/activation remains `BLOCKED_AUTHORIZATION`. Actual live allowlist contents are unknown. |

Live employee/type/year rows inspected: **0**. Live missing-row, mismatch,
duplicate, balance, calendar, manager and allowlist counts: **unknown**, not
zero. No production query or account inspection was authorized or attempted.

## Commands actually executed

The snapshot creation invoked the following Git argv, saving stdout to the
private archive, then extracted it into the private source directory:

```text
git --no-optional-locks archive --format=tar ab953a46bcb7fa32831af1b400618ba6fa907b44
tar -xf /private/tmp/garr89-ops06-hkok0j0j/head.tar -C /private/tmp/garr89-ops06-hkok0j0j/source
```

The actual external runners were:

```text
python3 /private/tmp/garr89-ops06-hkok0j0j/run_verification.py
python3 /private/tmp/garr89-ops06-hkok0j0j/run_verification.py test_hr_leave_policy_brackets.py test_hr_leave_actions.py test_hr_leave_accrual.py
/Users/qts/Repos/garrison-investments/backend/.venv/bin/python -B /private/tmp/garr89-ops06-hkok0j0j/run_entrypoint.py
```

For each module, the verification runner used the existing Python 3.14
interpreter and a source/environment/connection guard, with working directory
`/private/tmp/garr89-ops06-hkok0j0j/source/backend`. Its actual module arguments
were `alembic upgrade head`, followed by:

```text
pytest -p no:cacheprovider -q -rs --durations=5 --junitxml=<private report path> tests/<module below>
```

The report-path and module placeholders above describe the per-module argv;
every expanded command, environment, timestamp, exit code and duration is
retained in the corresponding private `evidence/<run>.json`. Docker run/port
argv and immutable image IDs are in `evidence/service-commands.json` and
`evidence/services.json`. No image pull was needed.

## Automated results

**395 distinct existing cases passed; final failures 0, errors 0, skips 0.**
This combines the successful report for each module, replacing three failed
environment-setup attempts with their corrected reruns. It is not one
uninterrupted green cohort or a full application/CI result. The 13 final JUnit
reports total 74.501 seconds of reported pytest time; all 16 fresh migration
commands exited 0.

Module names below refer to the frozen HEAD above. Local links are navigation
only; the shared checkout may display preserved peer edits:

| Existing module | Passed | Relevant coverage |
| --- | ---: | --- |
| [scheduled accrual](../../backend/tests/test_hr_scheduled_leave_accrual.py) | 22 | Empty selection, independent review, exact/category-specific selection, due dates, recognized-credit suppression, concurrent catch-up, rollback/retry and receipt preservation |
| [policy brackets](../../backend/tests/test_hr_leave_policy_brackets.py) | 29 | Exact coverage, malformed/ambiguous brackets, persisted-rule revalidation, inactive draft/rejection and independent review |
| [year basis](../../backend/tests/test_hr_leave_year_basis.py) | 37 | Join-year and anniversary boundaries, exact due dates and historical receipt preservation; read-only/mock cases are technical convention evidence |
| [service periods](../../backend/tests/test_hr_leave_service_periods.py) | 64 | Ambiguous history, current start, rehire reset, month clamping and synthetic PostgreSQL period/category histories |
| [annual block basis](../../backend/tests/test_hr_annual_block_basis.py) | 47 | Both basis branches, matching debit evidence, inclusive boundaries, unmet/unverified rollover denial and no waiver |
| [additional leave gates](../../backend/tests/test_hr_additional_leave_gates.py) | 31 | Unknown rules stay inactive; managed failures cannot fall back to generic credit; genuinely generic behavior retained |
| [opening baseline](../../backend/tests/test_hr_leave_baseline.py) | 38 | Employee/type/year and actor binding, exact digest/receipt/readback, recognized credits, stale locked-state checks and scope denial |
| [calendar coverage](../../backend/tests/test_hr_work_calendar_coverage.py) | 27 | Published coverage, invalid timezone, holiday/workday exclusions, ambiguous assignments, inclusive windows and one-year bounds |
| [manager/account review](../../backend/tests/test_hr_manager_accounts.py) | 49 | Current mapping/eligibility, cycles, disabled/deleted accounts, sensitive access, pagination/query budget and direct manager routing |
| [leave actions](../../backend/tests/test_hr_leave_actions.py) | 14 | Current reviewer, fallback, stale route/revision, privacy, 403/404 concealment, 409 conflicts, 422 validation and cancellation constraints |
| [leave CLI](../../backend/tests/test_garrisonctl_hr_leave.py) | 11 | Existing parser/preview/apply/readback and stale/foreign receipt gates; HTTP transport is mocked in this module |
| [manager mapping CLI](../../backend/tests/test_garrisonctl_hr_manager_accounts.py) | 14 | Read-only review, exact mapping receipts and malformed/foreign result rejection; mocked transport |
| [accrual/managed approval](../../backend/tests/test_hr_leave_accrual.py) | 12 | Managed approval reconciliation, concurrent final decisions/accrual, manual-credit serialization, zero-carry previews and original-debit preservation |
| **Total** | **395** | Synthetic local scope only |

The existing managed approval test uses actual in-process application routes
and the normal synthetic login/OTP helper. Its two concurrent final approvals
returned one 200 and one 409. A subsequent scoped query of its retained
synthetic employee/type/year observed:

| Synthetic approval ledger item, year 2099 | Rows | Exact delta |
| --- | ---: | ---: |
| Existing fixture opening balance | 1 | `5.00` |
| Reviewed baseline adjustment | 1 | `-1.00` |
| Accrual | 1 | `14.00` |
| Taken debit | 1 | `-1.00` |
| **Ledger sum** | **4** | **17.00** |

The request was `approved`, revision 2, with **1 baseline receipt** and
**1 accrual receipt**. Mismatches against the existing fixture's oracle: **0**.
These are fictional fixture values, not personnel balances or approved rates.

## Configured HTTP/CLI entry point and rollover

The additional external harness reused the existing managed year-end fixture
left by `test_managed_leave_profiles_require_review_and_use_service_year_events`;
it introduced no new policy rules or personnel fixture. It served the frozen
`app.main:app` with Uvicorn on `127.0.0.1:64135`, including application
startup/shutdown. This was actual loopback HTTP, not browser verification.

Observed: readiness 200 with the disposable database connected; anonymous leave
listing 401; two existing synthetic actors completed normal login and OTP
verification. A stale rollover digest returned 409 without changing the scoped
ledger. The real CLI then executed `hr leave rollover post` for the existing
synthetic employee/type and source year 2025: dry-run exited **0**,
`--apply --expect <returned plan hash>` exited **0**, and a repeat CLI apply
exited **4** without another write. Expanded synthetic-only argv is retained in
`evidence/entrypoint.json`; no access token or OTP is in this handoff.

| Scoped synthetic rollover state | Before | After apply and all retries |
| --- | ---: | ---: |
| Source-year ledger sum | `7.00` | `0.00` |
| Destination-year ledger sum | `0.00` | `0.00` |
| Original taken rows | 1 | 1, original identity/delta digest unchanged |
| Expiry rows | 0 | 1 (`-7.00`) |
| Carry/transfer rows | 0 | 0 |
| Rollover receipts | 0 | 1, carried `0.00`, expired `7.00` |
| Total scoped ledger rows | 2 | 3 |

Two concurrent exact API receipt replays returned **200/200** and the same
receipt. Replay by the other authenticated HR actor returned **409**. Final
ledger/receipt mismatches: **0**. This demonstrates a fixture's qualified
zero-carry rollover and idempotent receipt replay; it does not approve any
company rule or waive an unmet block.

Read-only final SQL grouping in that disposable database found **0 duplicate
debit/reversal groups**, **0 duplicate accrual due-date groups**, **0 duplicate
leave-notification event groups**, and **0 duplicate rollover groups**. The three
revision-114 indexes (`uq_hr_leave_request_ledger_decision`,
`uq_hr_leave_accrual_due_date`, `uq_leave_notification_event`) were present,
unique and valid. Exact queries/results are retained privately. This does not
assert exactly-once email transport delivery or exhaustive concurrency coverage.

## Reversible setup issues and remaining limits

- Initial Docker metadata access hit one sandbox socket permission error.
  Authorized execution then used only new disposable services; no automatic
  approval rejection or production access occurred.
- The first test cohort had **377 passed, 9 failed, 9 setup errors, 0 skipped**.
  All 18 nonpasses traced to the connection guard rejecting the default SMTP
  endpoint during existing login fixtures: 9 bracket setup errors, 3 leave-action
  failures and 6 accrual failures. A new disposable Mailpit sink and explicit
  local SMTP settings resolved them; the three unchanged modules passed all
  **55 cases** on fresh databases. No application/test source was edited and no
  authentication dependency was bypassed.
- The first extra HTTP harness command, `python3 /private/tmp/garr89-ops06-hkok0j0j/run_entrypoint.py`,
  used system Python 3.13 and stopped on missing `webauthn` before starting a
  server. Running it with the same existing Python 3.14 interpreter as the
  passing fixtures resolved this setup error without dependency installation.
- Four exploratory probes reported absent paths: `backend/pytest.ini`,
  `docker-compose.test.yml`, `backend/tests/test_hr_annual_block.py`, and
  `backend/app/services/hr_leave_baseline.py`. Actual entry points were resolved
  from the file inventory: `backend/pyproject.toml`, the existing test modules,
  and baseline methods in `hr_workforce_service.py`. No missing path was used
  as execution evidence or introduced into the repository.
- An immediate inspection after a successful disposable PostgreSQL stop raced
  Docker's asynchronous `--rm`. Bounded inspection confirmed removal; cleanup
  then completed for all four exact task-owned container IDs.
- Four final module reports retain an existing Celery `queue` task-attribute
  deprecation warning. It is not a failed assertion; no out-of-scope runtime
  change was made.

Final unresolved setup errors and synthetic assertion failures: **0**. No UI,
browser, frontend build, full backend suite, hosted CI, deployed-source identity,
production configuration, real reviewer eligibility or live business acceptance
was verified. No runtime defect requiring an in-scope source fix was reproduced.

## Preservation, receipts and owner handoff

Before writing this file, shared HEAD, refs, index and complete status matched
the initial checkpoint exactly. A pre-handoff byte checkpoint covered all 46
peer paths, including the dirty HR ledger. Final checks confirm those files are
unchanged, all 930 frozen source files remain unchanged, and the only additional
repository path is this new handoff. No staging, fetch, commit, ref change,
push, merge, deployment, Plane write, actual policy/account inspection or
activation was performed.

Handoff validation checked all **18 relative links** against the frozen tree
and found no trailing whitespace or missing final newline. The executed
`git diff --no-index --check /dev/null docs/local-handoffs/GARR-89-OPS-06.md`
emitted no whitespace diagnostics; its exit 1 records the new-file difference.

The local HTTP process was terminated after its checks (explicit SIGTERM,
recorded exit `-15`). All four disposable containers were stopped and their
automatic removal was verified by exact ID; no task-owned service remains.
The private snapshot and evidence are retained under
`/private/tmp/garr89-ops06-hkok0j0j`:

- `evidence/initial-state.json`, `source-sha256.json`,
  `pre-handoff-peer-sha256.json`, and `preservation.json`;
- expanded per-run command JSON, migration/pytest logs, 16 JUnit reports,
  `final-test-summary.json`, `outcomes.json`, and `outcomes-recheck1.json`;
- `entrypoint.json`, `entrypoint-server.log`, `final-database-invariants.json`,
  `final-invariant-queries.json`, service receipts and `cleanup.json`;
- external runners `run_verification.py` and `run_entrypoint.py`.

These are local temporary artifacts, not published or durable acceptance
storage. Their substantive sanitized results are recorded above.

The next owner disposition is to provide the controlled approved CFG-01–09
sources, exact named responsibilities and restricted roster/evidence mapping,
then separately authorize read-only verification for each actual
employee/type/year. Record measured mismatch/setup counts and owner decisions
from that authorized exercise. Policy selection or scheduler activation needs
approved applicable data **and** technical acceptance plus its own authorization;
passing code checks supplies none of those approvals. Keep unapproved rules
inactive. OPS-06's missing inputs do not reclassify or block unrelated beta work.
