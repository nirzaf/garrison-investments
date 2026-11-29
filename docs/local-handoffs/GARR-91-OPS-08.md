# GARR-91 OPS-08 — local synthetic role acceptance

Date: 2026-11-29. Scope: **OPS-08 only, checked-in local HEAD**.

**Status: Partially Verified for OPS-08.** The bounded backend cohort passed,
and the synthetic leave chain below was exercised through Chrome, the API,
PostgreSQL and a local SMTP sink. The selected unchanged Chrome tests retain
**one reproduced failure**; their cohort status is **Failed**. A separate
attendance diagnostic passed without changing that failed receipt. Live UAT
and business acceptance remain pending their own authority and inputs. Optional
formal acceptance is separate and is not a universal beta blocker.

## 1. Exact candidate and execution boundary

| Item | Value |
| --- | --- |
| Existing checkout | `/Users/qts/Repos/garrison-investments`, local `main` |
| Frozen checked-in HEAD | `ab953a46bcb7fa32831af1b400618ba6fa907b44` |
| Git tree | `0cbbdab0621a92cb1e843ff55574ba42a59b8351` |
| Private snapshot root | `/private/tmp/garr91-ops08-u7cayt04` |
| Source archive | `checked-in-head.tar`, extracted to `source/`; 930 regular source files |
| Archive SHA-256 | `4bd41a286ee1d9322a0c7a27670a4030cc7acfe13e859bfbf9c74b1df1d57a35` |
| Initial checkout state | 30 modified and 18 untracked paths; 948 tracked/untracked file entries inventoried; no staged changes |
| Execution inputs | Frozen HEAD source and tests, installed Python dependencies, and a private copy of installed frontend dependencies |
| Runtime | Python 3.14.7, Node 26.13.0, desktop Google Chrome `158.0.8127.89` |
| Database | New PostgreSQL 19.0 service; fresh task databases migrated through `202605310116` |
| Local authorization | Current task request authorizes synthetic fixtures and bounded local acceptance only; operator: Codex |
| Business UAT owner | **Not supplied.** No real-account session, actual policy approval or business sign-off is inferred |

The archive was made with `git archive --format=tar` against the full SHA above.
It contains neither the preserved dirty source nor untracked peer tests and
handoffs. No fetch or other remote Git observation was made: **remote freshness
is unknown**. Results do not qualify the cumulative dirty checkout.

The temporary root was created private with a restrictive umask. No existing
file permissions or application grants were changed. Application/test imports
were guarded to resolve within the snapshot; dotenv and inherited application
credentials were excluded. Python connections were restricted to owned
loopback endpoints. Chrome automation used a dead local outbound proxy with
loopback exceptions. No worker or Beat service was activated; the existing
bounded notification dispatcher and email task were invoked explicitly for the
synthetic leave events.

Only newly created task-labelled services were used:

| Service | Loopback port | Cached image ID |
| --- | --- | --- |
| PostgreSQL | 32787 | `sha256:f8b826440669ad283328d2ac8326682539eddd91867904ad5abf4ec19269d241` |
| Redis | 32788 | `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` |
| Moto S3 emulator | 32789 | `sha256:d8ae5edc2bf080e7e4c13f9bd4b29b53ac3b4427e92956318db3dbe23ec43eb7` |
| Mailpit SMTP sink | 32790 | `sha256:0790692be935ea4420d085694f7985b1f692ca6a8771ab0e0bd8ba75ac180498` |
| Fixture API / built frontend | 8425 / 4325 | New processes using frozen source; no existing server reused |

Services used a new Docker bridge, fresh PostgreSQL tmpfs storage and a new
Redis anonymous volume, with no existing application data mounts. An initial
internal-network attempt could not publish its port on this daemon; only that
new container/network was replaced. All task services were removed afterward.

## 2. Existing evidence and owning records

| Owning path / existing evidence | Disposition in this task |
| --- | --- |
| [HR completion ledger](../HR_COMPLETION_LEDGER.md) | OPS-08 records synthetic role/browser regression and `BLOCKED_AUTHORIZATION` for a named UAT owner and authorized representative acceptance. Read only; no ledger status changed. |
| [Operations and deployment](../OPERATIONS_AND_DEPLOYMENT.md#focused-beta-user-checks) | Locates sample-data Chrome checks and role/scenario recording. Source instructions and README claims were not counted as executed evidence. No host, production endpoint, SSH or release operation was used. |
| [Post-release actions](../POST_RELEASE_ACTIONS.md#six-owner-decisions) | D-27–D-33 formal acceptance remains in its existing optional owner register. No approval registry, signatory or acceptance-bundle record was populated. |
| [GARR-85 OPS-01](GARR-85-OPS-01.md) | Reports owner-supplied CI `46220601075` (five jobs passed) and deployment `46221750173` for this same SHA. This is existing reported hosted evidence, not a receipt independently verified here. Original host receipt bytes, attempts, images and current activation were not provided/read in this task. No current hosted or Chrome qualification is claimed from it. |
| [GARR-84 OPS-02](GARR-84-OPS-02.md) | Earlier cumulative-worktree cohort recorded 2,968 backend passes / 10 failures / 6 skips and 100 Chrome passes / 1 failure / 1 skip. Different source identity: retain its Failed status; do not replace it with this bounded HEAD result. |
| [GARR-89 OPS-06](GARR-89-OPS-06.md) | Existing managed-policy readiness evidence and missing CFG-01–09 inputs were inspected, not rerun wholesale or treated as actual policy/configuration approval. |

No new exact hosted receipt was verified. Local refs and historical
documentation do not establish a current remote, installed schema, deployed
configuration, live account roster or successful business UAT.

## 3. Role-based local acceptance

All outcomes in this section bind to the full frozen SHA in section 1. The
approved scenario scope is the current synthetic-only request. **Named business
UAT owner and approved real-account matrix: pending for every row.** Fixture
reviewers and their recorded decisions are synthetic test inputs, not owners'
policy approvals.

| Role / scenario | Executed local outcome and evidence | Acceptance boundary |
| --- | --- | --- |
| Employee (`quantity_surveyor`) | **PASS:** own browser request for one scheduled day, persisted own final result, scoped self reads and cancellation/revision boundaries. | Synthetic linked account only; no real employee or balance. |
| Current direct supervisor (`group_project_manager`) | **PASS:** scheduling-only queue, final browser approval, actual deciding actor bound to the signed-in supervisor. Supervisor projection had only the ten existing scheduling/action fields. | No leave category, reason, attachment or compensation fields in that queue. |
| HR Manager | **PASS:** current reviewer/route visibility; attempted normal HR override of the supervisor route returned 403; independent reversal retained the original debit. HR could read the final decision in its browser workspace. | HR visibility did not become supervisor authority or Finance/payroll/case access. |
| HR Executive (`hr_executive_reader`) | **PASS:** existing identity permissions, scoped dashboard/documents and permitted directory reads; HR, payroll, audit, report mutation and inaccessible evidence denied. Chrome navigation/action gates passed. | The canonical read role was used; retired `hr_executive` was not granted replacement access. |
| Project/site roles | **PASS:** assigned-project balances, project-scoped role matrix, historical attendance scope/independence/stale-review and work-date evidence checks. | Synthetic memberships from supported fixtures; no live project access changed. |
| Managing / Operations Directors | **PASS:** role navigation and own/other project matrix; ordinary directors denied the Super Admin portal. HR operational/vault separation checked. | No actual account administration or business authority was inferred from navigation. |
| Technical `super_admin`, unsupported and ineligible actors | **PASS:** existing service/projection, manager-review and payroll-denial cases reject business authority; disabled/deleted/unlinked/current-reviewer boundaries exercised in the selected cases. | No real technical session or exploit workflow; no business permission grants. |
| Existing read-only Finance roles | **PASS:** only source-configured `managing_director`, `operations_director`, `group_project_manager` obtained their existing read scopes; other roles denied, foreign project access concealed, financial attachment response `no-store`, writes denied. Valuation responses masked prices while persisted `Decimal` cost remained unchanged. | Source configuration is not an approved live Finance roster. No financial execution or settlement. |
| Payroll and restricted cases | **SKIP — positive activation paths not authorized/configured.** Source capability receipt has no roles for payroll prepare/approve/sensitive or restricted cases. Thirteen payroll-denial cases passed; HR case creation denial passed in HR RBAC. | The browser fixture's permission-injection flags were deliberately omitted. No positive payroll/case run or authorization claim. |
| Fallback, manager reassignment, stale decisions and reversal | **PASS:** selected existing route/revision tests, current reviewer checks, serialized manager changes and exact original-debit reversal. | API/service/PostgreSQL proof; not a real reviewer roster or policy decision. |
| Birthdays / anniversaries | **PASS:** 27 selected cases cover minimal business-role projections, privacy, pagination/order, calendar, employment/termination/rehire and inactive/nonbusiness boundaries. | Synthetic dates only; no actual DOB, age, join-date inventory or personnel remediation. |
| Historical site remediation | **PASS:** ten selected backend cases retain original decisions, require current eligible project reviewers and work-date evidence, reject stale/out-of-scope changes and preserve period locks. | No locked actual timesheet, closed payroll or historical approval was changed. See the separate browser failure below. |

### Observed leave chain and both alert channels

The existing `_create_portal_user`, `_create_legacy_leave_type` and
`_publish_leave_calendar` test helpers supplied a disposable linked employee,
current supervisor, two independent HR actors and a reviewed synthetic work
calendar. The leave type was **legacy generic unpaid**. No managed policy,
company entitlement, accrual scheduler or payroll configuration was activated.
This does not establish managed annual/casual readiness.

1. Employee submitted `1.00` scheduled day in Chrome; the API returned 201 and
   selected the current supervisor route. HR's attempted ordinary approval
   returned 403, `LEAVE_SUPERVISOR_DECISION_REQUIRED`.
2. Current supervisor approved in Chrome; the actual decision response was
   awaited. PostgreSQL contained exactly one `taken` row, **`Decimal('-1.00')`**.
   HR's API decision view bound the actor to the signed-in supervisor. Employee
   My HR and HR's Leave workspace displayed the persisted final result.
3. Independent HR cancellation/reversal returned 200. The original `taken`
   row remained and exactly one `reversal` row of **`Decimal('1.00')`** was added.
4. The supported outbox dispatcher and email worker processed committed
   events against owned Redis and the SMTP sink:

| Event | Portal events / recipient roles | SMTP sink acceptances | Additional acceptances on tested replay |
| --- | --- | --- | --- |
| Submitted | 1 / direct supervisor | 1 | 0 |
| Approved | 3 / employee and two HR Managers | 3 | 0 |
| Cancelled/reversed | 3 / employee, direct supervisor and independent HR | 3 | 0 |

These are persisted portal events and local transport acceptance, **not external
email delivery, mailbox reading or an exactly-once transport guarantee**. The
selected existing notification tests additionally cover stale/muted/ineligible
recipients, commit/rollback, broker retry, single claims and ambiguous delivery.

The focused leave run continued across retained external-harness setup and
locator corrections; it was not one uninterrupted green run. The employee
submission and supervisor decision were not repeated to hide those corrections.
The final receipt contains four PASS checkpoints and no observed page errors
or failed requests. Screenshots are private, synthetic-only, and are not Git
artifacts.

## 4. Executed verification and exact failures

### Automated backend cohort

Each row ran on a fresh dedicated database in the new cluster. Selection and
expanded argv are retained in `test-selection.json` and the corresponding
private command receipts. `case-results.json` records every selected test and
parameter outcome: **243 passed / 0 failed / 0 errors / 0 skipped**. Eleven
unselected cases in the two `-k` modules were deselected, not skipped or passed.

| Receipt / existing selection | Pass | Fail | Skip |
| --- | ---: | ---: | ---: |
| `leave-actions.xml` — `test_hr_leave_actions.py` | 14 | 0 | 0 |
| `leave-chain.xml` — five selected `test_hr.py` RBAC/ledger/routing/manager/fallback cases | 5 | 0 | 0 |
| `manager-scope.xml` — `test_hr_manager_accounts.py` | 49 | 0 | 0 |
| `celebrations.xml` — `test_dashboard.py -k celebration` | 27 | 0 | 0 |
| `notifications.xml` — selected leave/outbox/claim cases | 25 | 0 | 0 |
| `historical-site.xml` — selected historical attendance/SO-02 cases | 10 | 0 | 0 |
| `hr-executive-scope.xml` — existing scoped HR Executive access case | 1 | 0 | 0 |
| `valuation.xml` — two existing price-masking/persisted-cost cases | 2 | 0 | 0 |
| `finance-read.xml` — `test_finance.py` | 5 | 0 | 0 |
| `role-matrix.xml` — `test_authorization_matrix.py` | 92 | 0 | 0 |
| `payroll-denial.xml` — current-role correction-denial parameters only | 13 | 0 | 0 |

All eleven backend cohort migrations exited 0. Browser/manual databases were
also newly migrated before use. No unavailable database case was counted as a
pass. This is bounded local verification, not full CI or release acceptance.

### Existing Chrome tests

Initial execution: **10 passed / 2 failed / 0 skipped**. A fresh-database
recheck of only the failures, with the supported HR fixture vault key correctly
supplied: **1 passed / 1 failed / 0 skipped**. Thus **11 distinct tests passed
and one remains failed**, across 14 attempts; not one green cohort.

| Existing scenario | Initial | Targeted recheck |
| --- | --- | --- |
| Directors cannot open the Super Admin portal | PASS | Not rerun |
| Group Project Manager reads only assigned project balances | PASS | Not rerun |
| HR Manager creates a draft and it persists across reload | PASS | Not rerun |
| HR independently reviews legacy leave work dates | FAIL: fixture key omitted; API `HR_ENCRYPTION_UNAVAILABLE` | PASS after external runner configuration correction |
| Site attendance remains unconfirmed until assigned engineer and HR verify it | FAIL | FAIL |
| Managing Director navigation, manual and action gates | PASS | Not rerun |
| Operations Director navigation, manual and action gates | PASS | Not rerun |
| Group Project Manager navigation, manual and action gates | PASS | Not rerun |
| Quantity Surveyor navigation, manual and action gates | PASS | Not rerun |
| Senior Site Supervisor navigation, manual and action gates | PASS | Not rerun |
| Site Supervisor navigation, manual and action gates, 390px viewport | PASS | Not rerun |
| HR Executive navigation, manual and action gates | PASS | Not rerun |

The retained failure is
`frontend/e2e/business-roles.e2e.ts:4935`, at its line 4970 assertion for
`Present submitted: 1 · Present confirmed by HR: 1`. Readback of that failed
run's own database found `entry.status=submitted`, engineer decision approved,
HR decision null, and confirmed count 0. This was not silently labelled a pass
or dismissed as a display-only defect.

A separate supported-fixture diagnostic awaited the actual site submission,
engineer decision and HR decision responses (201, 200, 200), verified their
stages, then read the API and browser: **PASS**, confirmed count 1 and persisted
HR decision approved. No console page errors were observed. The unchanged
test closes its HR page after a text assertion whose `approved` expression can
also match the earlier engineer decision. The observations are consistent with
premature page closure; this is a diagnostic inference, not a repaired test.
Its original failure remains open for the checkout owner. No shared test or
application source was edited.

The built-in browser entry point returned `The browser access host is
unavailable`. No built-in-browser or OS Computer Use verification is claimed.
The repository's installed Playwright/Chrome tooling supplied the actual
browser executions above; no browser automation dependency was installed.

### Other checks and harness limitations

- Frozen frontend `npm run build` passed (TypeScript and Vite). Its existing
  greater-than-500-kB bundle warning remains; no performance acceptance claim.
- All 930 archived regular source files matched their archive bytes after
  execution. Private generated build/test artifacts were not source edits.
- The snapshot has no checked-in Graphify index. Its query reported that
  absence; a read-only query against the existing checkout's ignored graph was
  used only for navigation. No graph output became acceptance evidence and no
  graph update was needed for this documentation-only change.
- Setup errors were retained separately: internal-network port publishing,
  sandbox loopback access, one external seed-script string literal, login/name/
  navigation expectations, and invoking the email worker before its required
  dispatcher. These were corrected outside shared source, without changing
  grants, policy or domain state manually. They are not successful scenarios.
- Automatic approval review rejected the first manual setup because it would
  persist a generated vault key and fixture credentials in a file. That command
  did not run. The accepted safer setup retained the generated key only in
  process memory; private environment/command receipts were sanitized. No
  rejected operation was retried through another route.

## 5.1. Remaining owner inputs and separate acceptance tracks

| Track | Exact status / smallest missing input |
| --- | --- |
| Bounded local role proof | Verified slices above, with the unchanged browser cohort **Failed** for its one retained attendance case. Checkout owner must review/fix the asynchronous browser assertion in its own source slice and rerun that exact case; this task does not change shared ownership or code. |
| Actual configuration and access scope | **UNVERIFIED_LIVE / pending business inputs.** Supply approved exact candidate/configuration evidence, effective policy/type/evidence/calendar scope and an approved representative role/project/reviewer roster. Synthetic fixture approvals do not satisfy CFG-01–09 or prove live allowlist/settings. No activation was performed. |
| Live role-based UAT | **BLOCKED_AUTHORIZATION for live execution only.** Named UAT owner, owner-approved scenario matrix, authorized representative accounts, approved environment and separate live-session authority were not supplied and are expressly outside this request. Record the actual owner, candidate/config digest, role, scenario, result and restricted evidence reference when separately authorized. |
| Payroll / case business paths | **Not activated; positive scenarios skipped by scope.** Require actual independent business approval and an approved least-privilege operator roster before any future activation/UAT. Default denial checks do not approve policy, execution, recovery or settlement. |
| Hosted technical evidence | Existing same-SHA CI/deploy reports are historical supplied assertions here. Verified original receipts and any authorized readback must be independently bound to candidate, attempt, schema, images and UTC; none was obtained now. |
| Formal acceptance | **Pending separately** under [D-27–D-33](../POST_RELEASE_ACTIONS.md#six-owner-decisions). No invented sign-off or closure. Optional ceremony is not a local blocker and does not universally block unrelated beta iterations; see [beta policy](../BETA_RELEASE_POLICY.md). |

The current task requests no live permission, deployment or formal acceptance.
No approval question is needed to deliver this local handoff. No real balance,
personnel roster, owner-approved policy values or financial/case evidence was
inspected, changed or inferred. No production freshness, rollout readiness or
universal application correctness is asserted.

## 6. Receipts, preservation and disposal

Private receipts are under `/private/tmp/garr91-ops08-u7cayt04/evidence/`.
The source archive and local harness remain in the private root for review;
this is temporary local storage, not a durable restricted evidence repository.
No screenshots, source archive, credentials or raw personnel evidence were
added to Git.

| Receipt | SHA-256 |
| --- | --- |
| `case-results.json` — every backend scenario/parameter | `959d8c07617e951dc4bc17365ab43ca507ea609ed23355c3cf953e6a6eb1f97a` |
| `initial-browser-results.json` | `5308fb30c861c4cdf397477002a686b54ec7d658f82cdfd1cfbe5b9277117f87` |
| `browser-recheck-results.json` | `ad45238b985c96d2af6977f66fecabb60067cd3e46d707e73d745cbc913f386a` |
| `leave-browser.json` — staged complete leave chain | `6bc1b91edcfbe59f8daf0fd1174be5bc34220f66ccced3152a6c53c39fb348ad` |
| `site-response-wait-diagnostic.json` | `9f8496b0fbf70ac534ca879785a3c69f4423f2d233e8e73ea17d3297344c784d` |
| `source-capabilities.json` | `fb9dc8bcb19a113444139153a0cf5f9d38b65dd87e407dd9cc850c812a8374d5` |
| `cleanup.json` | `23ae921e5f470c67dc95833a782da30c375abc0c79547837bf52c1586d77131c` |

Other receipts include the eleven JUnit files and command logs, initial and
recheck browser logs/error contexts, `site-diagnostic.json`, source integrity,
frontend build, service image/port identities, and private synthetic screenshots
`leave-supervisor-pending.png`, `leave-employee-approved.png`,
`leave-hr-visible.png` and `site-response-wait-diagnostic.png`.

Actual external-runner entry points, all outside shared source, were:

```text
python3 /private/tmp/garr91-ops08-u7cayt04/run_verification.py
python3 /private/tmp/garr91-ops08-u7cayt04/run_browser.py
python3 /private/tmp/garr91-ops08-u7cayt04/run_browser_recheck.py
python3 /private/tmp/garr91-ops08-u7cayt04/run_leave_browser.py
python3 /private/tmp/garr91-ops08-u7cayt04/run_site_browser.py
```

The backend runner used the existing interpreter with `-B`, source/environment/
connection guards, `alembic upgrade head`, then `pytest -p no:cacheprovider -q
-rs --durations=3 --junitxml=<private report>` and the exact selection in
`test-selection.json`. Chrome used an external configuration pointing at the
existing frozen test files, one worker and zero automatic retries; its API
command was `python -B -m tests.browser_fixtures serve`, without either
permission-injection flag. Generated keys and sign-in tokens are not receipts.

Cleanup verified removal of the four exact-ID task-labelled containers, their
new disposable storage and task network. No task containers remained, and
ports 4325/8425 no longer listened. Pre-existing services were not stopped.
Final workspace preservation, Markdown-link/whitespace and source-integrity
results are retained in `preservation.json` and `document-validation.json`.
The only authorized checkout addition is **this file**; all existing dirty,
staged, untracked files and refs are preserved. No fetch, staging, commit,
push, deployment, external send, separate thread or Plane action was performed.
