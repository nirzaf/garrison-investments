# GARR-88 OPS-05 — frozen local notification verification

Date: 2026-11-29. Scope: OPS-05 only in the Garrisons sequential queue.

**Overall status: Partially Verified — `UNVERIFIED_LIVE`.** Existing behavior was
exercised locally using synthetic accounts and disposable loopback services.
Seven notification messages were independently recorded by a loopback SMTP sink.
This establishes neither external recipient receipt nor delivery using deployed
mail-provider settings. Section 5.1 live acceptance remains open.

## Source and provenance

| Item | Evidence |
| --- | --- |
| Checked-in local HEAD tested | `ab953a46bcb7fa32831af1b400618ba6fa907b44` |
| Commit identity | `test: verify original payslips remain readable after payroll closure`; authored `2026-11-29T06:29:38+03:00` |
| Shared checkout at start | Mac `main`, two commits behind its cached `origin/main`, with peer application/documentation edits and untracked peer handoffs |
| Cached remote-tracking reference, read locally only | `7173e155436ac3986a14699e0cce5e7ef2f9cef0`; not fetched or tested |
| Private evidence root | `/private/tmp/garr88-ops05-8nrhn5zf`, mode `0700` |
| Frozen source | `/private/tmp/garr88-ops05-8nrhn5zf/source` |
| Snapshot creation | `git archive --format=tar ab953a46bcb7fa32831af1b400618ba6fa907b44`, extracted into the private directory; created `2026-11-29T07:14:06.429485+00:00` |
| Archive SHA-256 | `4bd41a286ee1d9322a0c7a27670a4030cc7acfe13e859bfbf9c74b1df1d57a35` |
| Source integrity after execution | All **930 checked-in regular files** compared with the archive: **0 changed** |

Application modules executed from the frozen source. The existing backend venv
provided installed dependencies; frontend `node_modules` was copied privately
with macOS `cp -cR`. No dirty peer application file was copied or qualified.
Dependencies are installed local tools, not a claim of lockfile reinstallation
or exact hosted-CI environment parity. Python was 3.14.7, pytest 9.2.0,
pytest-asyncio 1.4.1.post1, SQLAlchemy 2.1.8, Alembic 1.20.1, asyncpg 0.32.0,
Celery 5.7.0, Redis Python client 8.1.0, httpx 0.28.1, and Vitest 5.1.0.

Only this new handoff is delivered to the shared checkout. No switch, fetch,
stage, commit, application edit, shared-ledger edit, Plane action, remote action,
release action, or interaction with the other release thread was performed.

## Section 2 references and located implementation

The following were read from the **archive at the SHA above**. Links identify
their owning paths; they do not qualify their current shared-working-tree bytes.

- [HR completion ledger](../HR_COMPLETION_LEDGER.md): OPS-05 is `PARTIAL`, with
  approved live recipient/provider and worker/beat readback outstanding. NT-01–03
  and NOT-01 describe the existing notification and outbox work.
- [Operations and deployment](../OPERATIONS_AND_DEPLOYMENT.md): notification
  email is persisted in `task_outbox`; queue acceptance is not mail delivery;
  ambiguous transport/expired-claim outcomes require reconciliation.
- [Post-release actions](../POST_RELEASE_ACTIONS.md): optional formal acceptance
  is distinct from technical deployment. This task ran neither process.

Located source: `backend/app/services/hr_workforce_service.py`
(`create_leave_request`, `resubmit_own_leave_request`, `_notify_leave_event`,
`set_leave_hr_fallback`, `refresh_leave_route`);
`backend/app/services/notification_service.py`;
`backend/app/repositories/notification_repository.py`;
`backend/app/tasks/outbox.py`; `backend/app/tasks/email.py`;
`backend/app/services/email_service.py`; `backend/app/tasks/celery_app.py`;
`backend/app/tasks/worker_heartbeat.py`;
`backend/app/api/v1/hr.py`; `backend/app/api/v1/notifications.py`;
`frontend/src/pages/notifications/NotificationsPage.tsx` and `workflowLinks.ts`.

Existing behavior retains a notification/outbox transaction, revision and
recipient revalidation, a committed worker claim before transport I/O, and
`sent` only after a positive transport acceptance count. Transport uncertainty
becomes `unknown` / `manual_review`. Completed or ambiguous jobs are not blindly
resent. These are observations of existing implementation and execution, not
new contracts or an exactly-once transport guarantee. No application fix was
needed for the successfully exercised cases.

## Isolation and safety boundary

- Environment built from an explicit synthetic allowlist, without inheriting
  real application credentials, mail configuration, JWT files, provider tokens,
  recovery settings, or shell proxy settings. No real `.env` was read.
- New PostgreSQL 18 cluster under the private directory; databases `ops05_test`
  and `ops05_delivery`, both migrated from empty to local head
  `202605310116`. No existing database or object-store service was used.
- Only `127.0.0.1` listeners: PostgreSQL `61033`, Redis `61034`, SMTP sink
  `61035`, API `61036`, frontend `61037`. Redis used database 0 for regressions
  and database 1 for the isolated worker/beat experiment; persistence disabled.
- Python `sitecustomize.py` restricted outbound socket connections to those
  five task-owned loopback ports. Its blocked-attempt log was absent after the
  run. No provider/host connection or real email was made by the test workload.
- The loopback SMTP sink is a separate process. It recorded receipt/content
  digests and counts, without logging raw addresses, OTPs, or message bodies.
- Five synthetic business accounts were used for the API experiment. Synthetic
  manager/employee links, a calendar reviewed/published through the existing
  API, and a legacy generic unpaid test leave type supplied local fixtures.
  No real employee, entitlement, balance, policy evidence, or account was used.
- The separate test Celery configuration retained the actual task functions
  and used `task_always_eager=false`, a solo worker, dedicated broker database,
  and only `email,maintenance` queues. Beat was replaced **in private test
  configuration only** with one one-second notification-dispatch entry.
  Backups, retention, recovery, imports, reminders, and accrual jobs were not
  scheduled. `HR_SCHEDULED_LEAVE_POLICY_IDS=[]`; no production policy was selected.
  `LOG_PURGE_ENABLED=false` and exception mail was disabled.

The default sandbox initially rejected a loopback socket bind with
`PermissionError: Operation not permitted`. The loopback-only service/test
executions then used approved tool escalation. No denied action was retried
through an alternative route.

## Exact commands and automated results

These abbreviations expand to the exact paths used. `run.py` and
`delivery-run.py` invoke the supplied command with the private synthetic
environment JSON; they do not load the shared checkout's settings. The retained
commands are evidence of this run, not instructions to use ambient/live services.
The services have now been stopped.

```sh
OPS05_ROOT=/private/tmp/garr88-ops05-8nrhn5zf
OPS05_PY=/Users/qts/Repos/garrison-investments/backend/.venv/bin/python
cd "$OPS05_ROOT/source/backend"

# Initial diagnostic run: 40 passed, 5 failed, 0 skipped (45 cases).
"$OPS05_PY" "$OPS05_ROOT/run.py" "$OPS05_PY" -m pytest -q -rs \
  tests/test_notifications.py tests/test_email_service.py \
  --junitxml="$OPS05_ROOT/logs/notifications-email.xml" \
  > "$OPS05_ROOT/logs/notifications-email.log" 2>&1

# Corrected private sender configuration: 44 passed, 1 deselected, 0 skipped.
"$OPS05_PY" "$OPS05_ROOT/run.py" "$OPS05_PY" -m pytest -q -rs \
  tests/test_notifications.py tests/test_email_service.py \
  -k 'not test_report_submission_and_decision_create_notifications' \
  --junitxml="$OPS05_ROOT/logs/notifications-email-rerun.xml" \
  > "$OPS05_ROOT/logs/notifications-email-rerun.log" 2>&1

# 20 passed, 0 failed, 0 skipped: 14 leave-action + 5 HR + 1 scheduler cases.
"$OPS05_PY" "$OPS05_ROOT/run.py" "$OPS05_PY" -m pytest -q -rs \
  tests/test_hr_leave_actions.py \
  tests/test_hr.py::test_leave_route_refresh_persists_current_routes_and_audit_notifications \
  tests/test_hr.py::test_lm06_manager_changes_reroute_pending_leave_once_and_serialize_with_decisions \
  tests/test_hr.py::test_leave_fallback_eligibility_is_request_specific_and_batched \
  tests/test_hr.py::test_unconfigured_leave_audit_and_refresh_notification_are_idempotent \
  tests/test_hr.py::test_leave_fallback_mutation_requires_the_current_eligible_reviewer \
  tests/test_hr_leave_accrual.py::test_scheduled_leave_accrual_uses_only_selected_reviewed_policies \
  --junitxml="$OPS05_ROOT/logs/hr-lifecycle-scheduler.xml" \
  > "$OPS05_ROOT/logs/hr-lifecycle-scheduler.log" 2>&1

# 1 passed with an explicitly substituted object-store dependency.
"$OPS05_PY" "$OPS05_ROOT/run.py" "$OPS05_PY" -m pytest -q -rs \
  -p ops05_storage_mock \
  tests/test_notifications.py::test_report_submission_and_decision_create_notifications \
  --junitxml="$OPS05_ROOT/logs/report-notification-storage-mock.xml" \
  > "$OPS05_ROOT/logs/report-notification-storage-mock.log" 2>&1

cd "$OPS05_ROOT/source/frontend"
# 1 file / 8 tests passed; 0 skipped.
"$OPS05_PY" "$OPS05_ROOT/run.py" \
  /Users/qts/.nvm/versions/node/v26.13.0/bin/npm test -- \
  src/pages/notifications/NotificationsPage.test.ts \
  > "$OPS05_ROOT/logs/frontend-notifications.log" 2>&1

# TypeScript compilation and production frontend build passed.
"$OPS05_PY" "$OPS05_ROOT/run.py" \
  /Users/qts/.nvm/versions/node/v26.13.0/bin/npm run build \
  > "$OPS05_ROOT/logs/frontend-build.log" 2>&1
```

Successful final runs comprise **65 distinct backend cases** and **8 frontend
unit cases**. Do not add the overlapping initial diagnostic passes to that
total. Of the 65 backend cases, 64 ran with their checked-in fixtures; one used
the additional private object-store stub. Existing tests themselves also use
mocked broker, transport, and fake-session outcomes as described below. This is
focused verification, not a full backend/frontend regression suite or release gate.

The five initial failures were traced, retained, and not called passing:

1. Four email-service expectations required the checked-in default sender
   display name. The private harness had set a different synthetic label.
   Only that harness setting was corrected; the 44-case rerun passed.
2. The report-notification case failed at photo upload with `PHOTO_SAVE_FAILED`
   because no S3 service existed. Its separate rerun passed with only
   `PhotoService._client` replaced by private in-memory object storage via
   `ops05_storage_mock.py`. Real photo-object-storage behavior remains unverified.

Backend runs emitted the existing Celery task-queue deprecation warning. The
frontend build emitted a nonblocking large-chunk warning. Neither was hidden
or changed in this documentation-only task.

## Section 3 execution matrix

The independent experiment invoked the frozen `app.main:app` using Uvicorn,
the actual HTTP API, actual Celery worker/beat entry points, Redis, PostgreSQL,
and unmodified `EmailService` SMTP transport. No HTTP API response, notification
eligibility check, broker result, or SMTP acknowledgement was mocked in this
experiment. Private fixture creation, orchestration, and the SMTP sink are test
harness code, not checked-in application changes.

```sh
cd "$OPS05_ROOT/source/backend"
"$OPS05_PY" "$OPS05_ROOT/launch_delivery.py"
"$OPS05_PY" "$OPS05_ROOT/delivery-run.py" "$OPS05_PY" \
  "$OPS05_ROOT/harness/probe.py" seed \
  > "$OPS05_ROOT/logs/probe-seed.log" 2>&1
"$OPS05_PY" "$OPS05_ROOT/start_test_workers.py"
"$OPS05_PY" "$OPS05_ROOT/delivery-run.py" "$OPS05_PY" \
  "$OPS05_ROOT/harness/probe.py" verify \
  > "$OPS05_ROOT/logs/probe-verify.log" 2>&1
"$OPS05_PY" "$OPS05_ROOT/delivery-run.py" "$OPS05_PY" \
  "$OPS05_ROOT/harness/transport_controls.py" \
  > "$OPS05_ROOT/logs/transport-controls.log" 2>&1
"$OPS05_PY" "$OPS05_ROOT/delivery-run.py" "$OPS05_PY" \
  "$OPS05_ROOT/harness/reconcile_controls.py" \
  > "$OPS05_ROOT/logs/reconcile-controls.log" 2>&1
```

| Scenario | Independently observed local result | Boundary |
| --- | --- | --- |
| Immediate submission | API created submitted revision 1 and one supervisor portal event | Worker was deliberately started later |
| Draft submission | Draft produced zero notification events; actual own-submission API produced submitted revision 2 | Draft validation/service notification was not mocked in this experiment |
| Reject, resubmit, approve | Existing supervisor decision and own-submission APIs produced rejected revision 3, resubmitted revision 4, approved revision 5 | Older revisions were stale when the worker ran |
| Cancel | Actual own-cancellation API produced cancelled revision 2 | Original pending event was stale |
| Fallback and reroute | Actual fallback API produced HR fallback revision 2; route-refresh restoration produced current-supervisor revision 3 | Intermediate fallback notification became stale before transport |
| Muted current event | Actual notification mute API set the revision-1 event muted; worker recorded `skipped` | No corresponding SMTP receipt |
| Current terminal/rerouted events | 3 approved, 3 cancelled, and 1 restored-supervisor notification became `sent`; outboxes `completed` | Exactly 7 matching subject/body digest receipts in the independent sink |
| Stale events | 9 total skips: 1 cancelled request's old submission; 5 earlier rejected/resubmitted request events; 2 earlier fallback/reroute events; 1 current muted event | All 9 outboxes completed without matching delivery receipts |
| Completed-job replay | Real Celery task returned ineligible; no extra sink receipt | Local duplicate suppression, not exactly-once external transport |
| Controlled SMTP refusal | Sink rejected the synthetic recipient; actual task recorded `unknown` / `manual_review`, with zero matching receipts | Conservative transport uncertainty; not `sent` or automatic resend |
| Replay after refusal | Real Celery task again returned ineligible after the sink was restored | Zero extra receipt; operator reconciliation remains required |

The 16 lifecycle notification rows were compared individually with their actual
request revisions, event revisions, current recipient roles/eligibility, muted
and superseded flags, email status, and outbox state. Readback matched **7 sent /
9 skipped**, with all 16 outboxes completed. A separate refusal-control row
remained `unknown` / `manual_review`. Addresses and private request/decision/
fallback sentinels are absent from the retained projections in this handoff.
Generic notification bodies were asserted to omit all private sentinels.

The refusal-control command initially exited nonzero **after** its duplicate,
refusal, and replay assertions: its final harness assertion expected heartbeat
label `healthy`. The frozen repository returns `operational`. The follow-up
read-only reconciliation checked that actual contract and persisted outcomes,
without repeating the domain actions; it passed with **1 operational worker**.
The initial failed command remains in the evidence.

After shutdown, logs recorded **333 beat dispatches**, **333 dispatcher task
successes**, and **19 email-task successes**: 16 lifecycle jobs, one refusal
control, and two no-delivery replays. There were **0 failed Celery tasks** and
**0 unexpected started task names**. A successful Celery task can return a skip
or reconciliation outcome; it is not itself a delivery receipt. Only the
independent sink/readback establishes the seven local transport acceptances.

### Existing defensive checks: mocked versus database-backed

The 44-case notification/email run covers database-backed transaction rollback,
outbox dispatch/backoff/exhaustion, concurrent single claim, expired claims,
pagination/unread parity, and route-sensitive reads, alongside fake-session
recipient tests. Fake-session/mocked checks exercise stale revisions/statuses,
expired temporary fallback, returned supervisors, revoked HR role, subject/maker
exclusion, unavailable employees, disabled employee/HR recipients, muted events,
valid terminal recipients, generic content, and ambiguous transport handling.

The 12 email-service cases mock SMTP/useSend/Cloudflare outcomes, including
primary failure, acknowledgement/rejection, partial SMTP refusal, fallback and
single-transport behavior. They made no provider connection. The 20-case HR run
also checks current authorization, concealed foreign cancellation, stale/revision
denials, reroute serialization and idempotency, reviewer eligibility, and selected
reviewed scheduler policies. The scheduler regression uses a fixed synthetic
business date, synthetic policy approvals, and a patched test-only selection;
it is not deployed beat/policy-selection evidence.

The loopback lifecycle sequence did **not** separately transport its intermediate
rejected or fallback events while current: they were deliberately made stale
before dispatch. Pending supervisor/HR eligibility and terminal-recipient variants
also have mocked coverage; real-provider transport for every variant is untested.

### Actual UI entry point and observation limits

The built-in browser host returned `The browser access host is unavailable`;
browser inventory was empty with the same error. Computer Use then exercised
native Chrome in a separate, single-tab loopback test window. No existing tab
was navigated or modified. Observed interactions:

1. Synthetic manager sign-in through the actual login/OTP UI; password saving
   declined. The OTP was generated in the disposable environment.
2. Opened Notifications and saw seven manager-scoped rows: current, muted, and
   superseded events. Superseded rows showed `No longer actionable` and no
   actionable workspace link.
3. Muted and unmuted the current reroute row; observed `muted`, then `read`.
4. Used Mark all read and Refresh; read state persisted in the rendered result.
5. Followed the current Open leave workspace link to the actual My HR page.
   Direct-report review rows showed scheduling/status/revision, without the
   subject's private reason or leave category.
6. Chrome Network inspection during Refresh showed the actual paginated
   notification request returning **200** from the loopback API.
7. Signed out, confirmed disposable local-session cleanup, observed the login
   page, and closed only the test window.

Console inspection showed an initial pre-login `/auth/refresh` **401**, an error
from a `chrome-extension://.../share-modal.js` script, and asynchronous-listener
errors. No claim of a clean console or attribution of every listener error is
made. No failed notification request was observed in the scoped Refresh check.
No screenshot containing browser-profile UI or account identifiers was retained.
Responsive/mobile layouts, UI failure/empty states, and every lifecycle transition
through the UI were not separately exercised.

## Evidence, preservation, and Section 5.1 acceptance

Private evidence remains under `/private/tmp/garr88-ops05-8nrhn5zf`; it is local,
ephemeral evidence, not a remote acceptance bundle. Important fingerprints:

| Private artifact | SHA-256 |
| --- | --- |
| `logs/notifications-email-rerun.xml` | `0134771ed6e36fad6c8054487126567374263f0b2c18d2c50279d02f9c2b5bc6` |
| `logs/hr-lifecycle-scheduler.xml` | `227dadde44852c8d79b6ec27fbe049db4e7251c5b6733e24ede42f34bcc4d2cf` |
| `logs/report-notification-storage-mock.xml` | `624f537dc847d6dd0744b4cb9927af244d75ca169630418825b002f2d16e48bb` |
| `delivery-results.json` | `32160e0d45a81a40871fbba89cff168e4eb8ae0b308ca2622d152ab1d71fd578` |
| `transport-controls.json` | `f0915ca0a88fc2784c610dfd4e1350f0661439af6f4617459411218fe220d7fd` |
| `smtp-receipts.jsonl` | `418b1d37eca239ee0fe8cc367b8ec0961da10158861d8b7adb8dfe1643ee1825` |
| `source-integrity.json` | `3ecd3e549f4c60fb4c954cc38dbc2c82f8f9e301a3c7734cd767b57ab30ec9a8` |
| `harness/probe.py` | `3f0543ebd2c04583d3792e3615cb874af9f6b7ec31c0e92459cdda0578b0b837` |
| `harness/isolated_celery.py` | `593613004cb2d3a68176155b6d3e94b0bab23d844f860d17bf23bd80bb1351f7` |
| `final-worker-counts.json` | `e5e0d42348b6f216f357582ae4e76c278c676a5a06151ccd7df6a0aa3324bbd8` |
| `cleanup-receipt.json` | `2656d2225705c291298efa2ad4ad93b8bdb86205cd470f2db80ffddbc7896ad0` |

Privacy checks found zero raw fixture addresses or private sentinels in the
scoped API/worker/beat/probe/control logs. This is an allowlisted synthetic
fixture check, not a general privacy/security audit. No real credentials, private
roster, policy evidence, real addresses, or signed object URLs were accessed or
placed in this document.

`cleanup.py` stopped only this run's test beat, worker, frontend, API and SMTP
sink, then its dedicated Redis and PostgreSQL. All five loopback ports were
checked closed. Private synthetic data/evidence was retained; audit history was
not purged. No live worker or scheduler was started.

| Acceptance item | Status for this scope |
| --- | --- |
| Frozen-source local defensive lifecycle and notification checks | **Verified**, with the mocks and scenario limits recorded above |
| Independent isolated SMTP transport acceptance, stale/muted suppression, and refusal/replay controls | **Verified locally** |
| Synthetic portal interactions against the real local API | **Verified** through Computer Use fallback |
| Actual externally approved recipient receipt using current deployed mail settings | **`UNVERIFIED_LIVE`** — access/sending prohibited by this assignment; settings not inspected |
| Deployed worker/beat, approved policy-ID selection, and absence of unexpected live tasks | **`UNVERIFIED_LIVE`** — no host/provider readback or live scheduler execution |
| Whole application, hosted CI, deployment, and business acceptance | **Not qualified by this handoff** |

No broader authorization is needed to finish this local documentation task.
Closing live Section 5.1 acceptance requires a separate authorized exercise with
approved synthetic/test actors and destination, current deployed worker/beat and
policy-selection readback, independently confirmed recipient/provider outcomes,
and a reviewed failed-delivery reconciliation path. The local passes and SMTP
sink receipts do not close those items. The shared ledger remains unchanged.

Final document checks passed: three relative Markdown links resolve, code fences
are balanced, and no trailing whitespace was found. Local HEAD remained the
recorded SHA; the sole added Git-status entry was this untracked handoff, with no
status entries removed. The archive comparison and scoped log-privacy checks
also passed after service shutdown. No stage or commit was created.
