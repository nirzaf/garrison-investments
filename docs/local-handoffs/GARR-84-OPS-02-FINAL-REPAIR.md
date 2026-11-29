# GARR-84 OPS-02 — bounded final candidate repair

Date: 2026-11-29 (Asia/Qatar). Owner-authorized scope: the **60-finding queue,
OPS-02 mobile directory and attendance E2E repair only**, in the existing Mac
`main` worktree at `/Users/qts/Repos/garrison-investments`.

**Status: Verified for this bounded repair and the targeted checks below.**
The repaired source cohort has **3 passed / 0 failed / 0 skipped**, and the
original retained synthetic suite data has a separate **1 passed / 0 failed /
0 skipped** mobile recheck. This is not full OPS-02 qualification. The earlier
failed aggregate receipts in [GARR-84](GARR-84-OPS-02.md) and
[GARR-91](GARR-91-OPS-08.md) remain unchanged. Comprehensive verification is
deferred to the owner's reconciled, frozen source; neither backend test variant
was executed or reconciled here. No queue/ledger status or separate release
thread was changed.

## Changes and confirmed causes

Only three previously clean paths were edited, after matching their baseline
hashes and checking for an active local test/build writer:

- [HRWorkspacePage.tsx](../../frontend/src/pages/hr/HRWorkspacePage.tsx):
  `min-w-0` on the directory and selected-employee grid children. The existing
  table overflow wrapper is now a named, focusable `Employee directory` region
  with the existing project focus-outline convention. Table content remains
  available through horizontal scrolling.
- [hr-data-quality.e2e.ts](../../frontend/e2e/hr-data-quality.e2e.ts): use a
  supported 37-character synthetic employee code (schema maximum: 40), retaining
  all prior DOB, privacy, validation, real revision-conflict, reload, console and
  overflow assertions. Add region focus and actual ArrowRight scrolling checks
  at 390px. The long-code version failed the original overflow assertion before
  the application fix, without needing the previous full-suite database.
- [business-roles.e2e.ts](../../frontend/e2e/business-roles.e2e.ts): register
  response waits before each real attendance mutation. Assert submission 201 /
  `pending_engineer`, engineer 200 / `pending_hr` with HR decision null, and HR
  200 / `approved` with both decisions approved. Decision requests are bound to
  the created record ID and assert the real request's stage and decision. The
  final HR UI assertion targets the worker's summary ending in `approved`.

The attendance test still closes the reviewer pages only after the decision
checks, **reloads the supervisor page**, reselects its project, and asserts both
`Present submitted: 1 · Present confirmed by HR: 1` and
`Submission 1 · Site Engineer: approved · HR: approved`. Those final persisted
UI assertions were preserved. No assertion was disabled, relaxed, retried into
success, or replaced by a mocked response.

The first unchanged two-test execution returned exit 1: attendance failed at
the final confirmed-count assertion, while CE-03 passed on the small fresh
dataset. Readback of that attendance database returned `entry_status=submitted`,
`engineer_decision=approved`, `hr_decision=null` (readback exit 0).

The hash-verified original **synthetic-only** browser archive was restored to
a newly created empty disposable database. The unchanged 390px CE-03 then
failed at its original line-120 overflow assertion (exit 1). Dimension-only
Chrome measurement reproduced the original cause:

| Measurement at 390px | Original source, retained state | DOM-only min-width probe | Final built source, retained state |
| --- | ---: | ---: | ---: |
| Document width | 485px | 390px | 390px |
| Grid available width | 358px | 358px | 358px |
| Both grid-child widths | 469.0625px | 358px | 358px |
| Both computed minimum widths | auto | 0px | 0px |
| Table viewport width | 435px | 324px | 324px |
| Table content width | 435.0625px | 435.0625px | 572.328125px |

The probe changed only temporary DOM styles. Final acceptance used the rebuilt
source without that injection. The wider final table includes this pass's long
synthetic codes and remains contained inside its keyboard-scrollable region.

A separate real-response diagnostic confirmed the attendance race: after the
history query loaded, the old `worker.code + '.*approved'` locator was visible
**before HR clicked**, while the summary was still `pending hr` and HR decision
was null. Awaiting the real 201/200/200 responses produced the expected three
stages; supervisor reload and an authenticated API read both showed confirmed
count 1 and both persisted decisions approved. This diagnoses the test race;
no attendance application or authorization logic was changed.

The first diagnostic attempt used immediate `isVisible()` before history had
loaded and failed its probe assertion (exit 1). That failed diagnostic remains
in `diagnostic-race.*`; `diagnostic-race-loaded.*` explicitly awaited the history
query and passed (exit 0). The failure is not counted as a pass.

## Exact source and preservation

HEAD remains `ab953a46bcb7fa32831af1b400618ba6fa907b44`, branch `main`.
The comparison uses the already-present local `origin/main` ref at
`7173e155436ac3986a14699e0cce5e7ef2f9cef0`; no fetch or remote freshness check
occurred. The current cumulative source is uncommitted and is not represented
by HEAD alone. Before this pass it already differed in 22 payload entries from
the earlier GARR-84 frozen candidate; those incoming differences were preserved.

Private evidence root: `/private/tmp/garr84-final-repair-occkyqt3/`.
All application imports, builds and source tests used this existing Mac main
worktree, not another checkout or the earlier source snapshots. The earlier
fixture archive was a data input only. There were 949 tracked/untracked regular
file entries at capture; all 946 existing files outside this pass's three source
paths retain their bytes and permission modes. This includes every dirty/peer
file, both prohibited backend tests, the owning ledger and both earlier handoffs.
The only new checkout file is this handoff.

The source manifests contain 932 paths each: tracked and nonignored untracked
source/configuration/test files, excluding `docs/HR_COMPLETION_LEDGER.md` and
`docs/local-handoffs/**` to avoid evidence self-reference. Each maps to byte
`sha256` and executable-normalized `mode` (`100644` or `100755`). Hash the UTF-8,
sorted-key, compact JSON plus its final newline. Ignored environment files,
credentials, dependencies, databases, build products and Git internals are not
manifest inputs. The complete 949-file baseline separately preserves evidence
files and their actual permission modes.

| Identity | SHA-256 |
| --- | --- |
| `source-manifest-before.json` | `198afe267528f71a84d3b46b86741e486a53943b6244741774f2fa48ff478faf` |
| `source-manifest-after.json` | `58474ff0c97d12315aa95b61d1a1a5cb8250032e070a11603861da36bcb62561` |
| `repair.diff` | `2c9144853fad4c8e8269515e24b45dd9e7f2db3c3646ca87c1008b975eaeb786` |
| Unchanged Git index | `b9e969a673c86e02f75dd9847cdada671ce7f47b0f2f55ef052ac5cba1b1cca7` |
| Unchanged `git show-ref` output | `131560cb6c32e810214cf15d67ee260e4d32af12780ea528f7a78d4440e6648c` |

The staged diff remains empty. No branch, fetch, stage, commit, push, ref rewrite,
deployment, external account/data access, production probe, message or separate
release-thread coordination occurred. No active matching harness/test/build
writer was found in the approved process inventory. Build and browser artifacts
were redirected to the private evidence root. Existing shared `frontend/dist`
and TypeScript build-info outputs were not used or rewritten. The ignored
Graphify index was queried read-only (exit 0) for navigation and left unchanged
under the owner's file/output boundary; no graph update was run.

| Edited path | Before SHA-256 | After SHA-256 |
| --- | --- | --- |
| `frontend/src/pages/hr/HRWorkspacePage.tsx` | `1ebf97138cba2b622d204902cc866e59cf1e0275f327a866f50067486810b69c` | `7650541c63c85af662f3371d65c9856f520235bb88c94937641dc4b03118e9ac` |
| `frontend/e2e/hr-data-quality.e2e.ts` | `f36e413916bf84b33e84e510f78ebf1ae772fe7d0bddb88cd287ff27776b7976` | `c7835aa255f6c41a22b6df608c88bcaf451da05381396059391c40c1a27e4b0d` |
| `frontend/e2e/business-roles.e2e.ts` | `7e922c59754f7ced48d1bf0399e5756c17b3e1cef5bef2122214d7e959515263` | `717ab3a9d083e230432bf8f27328160843b4efc052e294b3be7d8a21cef27819` |

## Actual checks and exit statuses

Toolchain: Python 3.14.7, Node 26.13.0, installed Google Chrome
158.0.8127.89, and the existing pinned Playwright installation. No dependency
installation or shared dependency-cache mutation was required. The built-in
browser entry point returned `The browser access host is unavailable`; no
built-in-browser or OS Computer Use verification is claimed. Actual UI actions
were executed by installed Chrome through the existing Playwright harness.

| Command receipt / selection | Result | Exit |
| --- | --- | ---: |
| Initial unchanged attendance + CE-03 390px (`before`) | 1 passed / 1 failed / 0 skipped | 1 |
| Unchanged CE-03 390px, retained original synthetic data (`retained-before`) | 0 passed / 1 failed / 0 skipped; overflow reproduced | 1 |
| Dimension-only DOM min-width root-cause probe (`layout-probe`) | 1 passed / 0 failed / 0 skipped | 0 |
| Initial immediate-history race probe (`diagnostic-race`) | 0 passed / 1 failed / 0 skipped; diagnostic timing error | 1 |
| Corrected real-response/history race probe (`diagnostic-race-loaded`) | 1 passed / 0 failed / 0 skipped; authenticated persisted API result checked | 0 |
| Long-code CE-03 390px before UI repair (`long-code-before`) | 0 passed / 1 failed / 0 skipped; original overflow assertion | 1 |
| Final source cohort: CE-03 390px + 1280px, attendance (`repaired-targeted`) | **3 passed / 0 failed / 0 skipped** | **0** |
| Final CE-03 390px on retained suite data (`repaired-retained-mobile`) | **1 passed / 0 failed / 0 skipped** | **0** |
| Final dimension/focus/keyboard acceptance (`layout-accepted`) | **1 passed / 0 failed / 0 skipped**, no DOM style injection | **0** |
| ESLint, exactly the three edited source/test files (`focused-eslint`) | Passed | 0 |
| App TypeScript `tsc --noEmit`, before and after | Passed both | 0 / 0 |
| E2E TypeScript `tsc -p tsconfig.browser.json` (`browser-typescript`) | Passed | 0 |
| Production frontend build, private output, before and after | Passed both; existing >500-kB chunk advisory remains | 0 / 0 |
| New local database creation and migration through head 116 | Passed | 0 / 0 |
| Synthetic archive hash verification, new retained-data DB creation/restore | Passed; psql ON_ERROR_STOP retained | 0 / 0 |
| Read-only Git blob extraction / unified comparison, both backend paths | Extracts succeeded; diffs exist as expected | 0 / 1 each |
| Scoped whitespace, local Markdown links, final preservation | Passed; detailed final receipts named below | 0 |
| Task-only service cleanup and owned-port checks | Passed | 0 |

The CE-03 cases retained future-date rejection 422, valid encrypted save 200,
real stale-revision rejection 409, private `no-store`, minimal issue projection,
persisted reload, zero page errors and zero unexpected private-request failures.
The source 390px case also exercised focus and ArrowRight scrolling; desktop
retained the no-document-overflow check. The separate attendance diagnostic
reported zero page errors and zero failed requests. Expected initial unauthenticated
refresh warnings, disabled email-provider warnings, the deliberate 422/409
responses, and the existing bundle advisory are not hidden as successful email
delivery or whole-application acceptance.

Browser runs used one worker, zero retries, and the configured Chrome channel.
The external configuration retains the existing fixture API and preview flow,
without payroll/case permission-injection flags. It supplies only private output
paths, a private-output Vite config and loopback transport containment. Every
command's expanded argv, UTC start, duration and exact exit status is retained
in `executions.jsonl`. Representative entry points were:

```text
python3 /private/tmp/garr84-final-repair-occkyqt3/harness.py build after
python3 /private/tmp/garr84-final-repair-occkyqt3/harness.py browser repaired-targeted 'CE-03|site attendance remains unconfirmed'
python3 /private/tmp/garr84-final-repair-occkyqt3/harness.py browser repaired-retained-mobile 'CE-03.*390px' garrison_browser_test_ops02_layout
```

No backend regression run, full frontend unit suite, full Chrome suite, hosted
CI or release acceptance was attempted. No API/schema, migration, workflow,
production, permission or security behavior was changed. The two prior backend
global-state failures require reconciliation and later comprehensive checking;
these targeted green results do not replace those failed aggregate receipts.

## Read-only backend variant comparison

Both paths remain untracked relative to local HEAD/index and differ from the
tracked blobs in the cached `origin/main` tree. Both blob reads exited 0; each
`diff -u` exited **1 because the content differs**, not because comparison failed.
Neither original was edited, replaced, cleaned, staged or run. SHA-256 records:

| Path | Unchanged worktree SHA-256 | Cached origin/main Git blob | Cached origin/main byte SHA-256 |
| --- | --- | --- | --- |
| `backend/tests/test_hr_employment_manual_due.py` | `a1d16c4cd38157719fdf02c1297bd3673931aaebb9e82f1bf9f49218d9d14fd1` | `e11d65355b309605cab6a27700eb5ddd51580a89` | `e486cfed14de94e06d725f6ae342c9dcca1ed750503c49987fcaf9d76f1ebfe0` |
| `backend/tests/test_hr_financial_boundaries.py` | `4fc91342d311ea91b94c32e332636cb8352aa5207302af8d8fb46e0f2440d7c6` | `6658d8923e0f56ea8b08a40844f14e50c1a4908e` | `3f6c33e9c4b15a52b3d8f4e18ac83ba4e5f445de733f7d6eac4c7572fe7eeb05` |

The peer HR-07 variant already contains these scoped-state corrections:

- `due_changes()` requests 50-item pages, asserts 200 and collection completeness,
  and traverses all offsets. The due-queue test snapshots existing due rows at
  the evaluation date, combines them with its three new rows in stable date/UUID
  order, checks global totals against that combined set, and verifies one-item
  pagination at fixture offsets and the terminal offset. Minimal projection
  checks cover the returned rows; `revision_matches=True` applies to its own
  fixture rows. The current file assumes exactly three global rows and four
  offsets.
- Apply/nonapproved/stale tests check their own change IDs across the complete
  due collection, rather than asserting globally empty/singleton queues. The
  stale/healthy test filters its two IDs when comparing revision eligibility.
- `leave_email_outbox()` maps the request's Notification IDs through the existing
  `notification_email_outbox_dedupe_key()` and compares those TaskOutbox rows.
  Routing/replay assertions stay exact for the fixture request. The rollback
  test additionally retains a before/after **global outbox count** invariant.
  The current file selects all `send_email_notification` rows and expects one
  globally, including after retry.

The peer HR-05 variant already contains these scoped-state corrections:

- Recovery row count is filtered by `advance.id` (still exactly one); settlement
  event count is filtered by `run.id` (still exactly two).
- Both workflows snapshot existing Invoice/Payment counts and assert those
  counts remain unchanged, instead of requiring global zero.
- Advance/reimbursement ActivityLog checks are filtered to `(advance.id,
  claim.id)` as well as their action prefixes. The current file selects all
  matching action-prefix audit rows globally.

Those are the complete differing hunks, rendered with zero unchanged context
below. They are
comparison evidence, **not an applied patch**: `-` is cached `origin/main`, `+`
is the preserved current untracked file. The peer corrections therefore appear
on the minus side. They have not been established as a passing reconciled
candidate by this task.

Safe next reconciliation steps, for a separately authorized source owner:

1. Bind review to the two byte-hash pairs and cached commit above. Preserve both
   originals and these comparison receipts. Recheck file hashes, source identity
   and active-writer state before authoring any later edit.
2. Review and port the scoped due-queue, notification-dedupe, recovery/run,
   no-new-finance-effect and audit hunks into the explicitly owned test files,
   preserving all fixture-specific exact counts, statuses, immutable-state,
   rollback, replay and privacy assertions. Do not blindly replace a variant or
   clean/reset either path; do not assume cached origin/main is remote-current.
3. Run those reconciled tests both with isolated fixtures and retained unrelated
   due changes, notifications, finance rows and audit state. Verify pagination
   and unchanged global-effect baselines as well as scoped counts. Do not delete
   retained rows, impose ordering, disable tests or treat isolated reruns as the
   aggregate pass.
4. Freeze and hash the reconciled cumulative source before the owner's later
   comprehensive run, including these frontend repairs and all peer changes.
   Retain its complete outcomes and skips; the previous and this pass's source
   manifests are historical identities, not that future qualification.

### Employment manual due — exact comparison

```diff
--- origin/main:backend/tests/test_hr_employment_manual_due.py
+++ worktree:backend/tests/test_hr_employment_manual_due.py
@@ -33 +33 @@
-from app.models.task_outbox import TaskOutbox, notification_email_outbox_dedupe_key
+from app.models.task_outbox import TaskOutbox
@@ -189,27 +188,0 @@
-async def due_changes(context) -> list[dict]:
-    async def page(offset: int) -> dict:
-        response = await context.client.get(
-            DUE, headers=context.reviewer_headers, params={"limit": 50, "offset": offset}
-        )
-        assert response.status_code == 200
-        return response.json()
-
-    first = await page(0)
-    changes = first["items"]
-    for offset in range(50, first["total"], 50):
-        changes.extend((await page(offset))["items"])
-    assert len(changes) == first["total"]
-    return changes
-
-
-async def leave_email_outbox(context, request_id: UUID) -> list[tuple]:
-    ids = await context.session.scalars(
-        select(Notification.id).where(Notification.reference_id == request_id)
-    )
-    return await stored(
-        context.session,
-        TaskOutbox,
-        TaskOutbox.dedupe_key.in_([notification_email_outbox_dedupe_key(id_) for id_ in ids]),
-    )
-
-
@@ -218,3 +190,0 @@
-    c.clock.today += timedelta(days=1)
-    existing = await due_changes(c)
-    c.clock.today -= timedelta(days=1)
@@ -236,2 +206 @@
-        [*existing, *(row for _, row in cases[:3])],
-        key=lambda row: (row["effective_date"], UUID(row["id"])),
+        (row for _, row in cases[:3]), key=lambda row: (row["effective_date"], UUID(row["id"]))
@@ -242,6 +211,3 @@
-    assert page.json()["total"] == len(expected)
-    listed = await due_changes(c)
-    assert [row["id"] for row in listed] == [row["id"] for row in expected]
-    assert page.json()["items"] == listed[:50]
-    fixture_ids = {row["id"] for _, row in cases[:3]}
-    for row in listed:
+    assert page.json()["total"] == 3
+    assert [row["id"] for row in page.json()["items"]] == [row["id"] for row in expected]
+    for row in page.json()["items"]:
@@ -256,4 +222,2 @@
-        if row["id"] in fixture_ids:
-            assert row["revision_matches"] is True
-    fixture_offsets = [index for index, row in enumerate(listed) if row["id"] in fixture_ids]
-    for offset in [*fixture_offsets, len(expected)]:
+        assert row["revision_matches"] is True
+    for offset in range(4):
@@ -264,2 +228,2 @@
-        assert response.json()["items"] == listed[offset : offset + 1]
-        assert response.json()["total"] == len(expected)
+        assert response.json()["items"] == page.json()["items"][offset : offset + 1]
+        assert response.json()["total"] == 3
@@ -290 +254,2 @@
-    assert change["id"] in {row["id"] for row in await due_changes(c)}
+    due = await c.client.get(DUE, headers=c.reviewer_headers)
+    assert [row["id"] for row in due.json()["items"]] == [change["id"]]
@@ -324 +289 @@
-    assert change["id"] not in {row["id"] for row in await due_changes(c)}
+    assert (await c.client.get(DUE, headers=c.reviewer_headers)).json()["total"] == 0
@@ -340 +305 @@
-    assert change["id"] not in {row["id"] for row in await due_changes(c)}
+    assert (await c.client.get(DUE, headers=c.reviewer_headers)).json()["total"] == 0
@@ -359,5 +324,2 @@
-    fixture_ids = {old["id"], current["id"]}
-    assert {
-        row["id"]: row["revision_matches"]
-        for row in await due_changes(c) if row["id"] in fixture_ids
-    } == {
+    queue = (await c.client.get(DUE, headers=c.reviewer_headers)).json()
+    assert {row["id"]: row["revision_matches"] for row in queue["items"]} == {
@@ -377,2 +339,2 @@
-    remaining = {row["id"] for row in await due_changes(c)}
-    assert remaining & fixture_ids == {old["id"]}
+    remaining = (await c.client.get(DUE, headers=c.reviewer_headers)).json()
+    assert remaining["total"] == 1 and remaining["items"][0]["id"] == old["id"]
@@ -452 +414 @@
-    outbox = await leave_email_outbox(c, request.id)
+    outbox = await stored(c.session, TaskOutbox, TaskOutbox.task_name == "send_email_notification")
@@ -461 +422,0 @@
-    assert await leave_email_outbox(c, request.id) == outbox
@@ -462,0 +424,4 @@
+        await stored(c.session, TaskOutbox, TaskOutbox.task_name == "send_email_notification")
+        == outbox
+    )
+    assert (
@@ -490,3 +455 @@
-    outbox = await leave_email_outbox(c, request.id)
-    count_outbox = select(func.count()).select_from(TaskOutbox)
-    outbox_count = await c.session.scalar(count_outbox)
+    outbox = await stored(c.session, TaskOutbox, TaskOutbox.task_name == "send_email_notification")
@@ -511,2 +473,0 @@
-    assert await leave_email_outbox(c, request.id) == outbox
-    assert await c.session.scalar(count_outbox) == outbox_count
@@ -513,0 +475,4 @@
+        await stored(c.session, TaskOutbox, TaskOutbox.task_name == "send_email_notification")
+        == outbox
+    )
+    assert (
@@ -525 +490,4 @@
-    assert len(await leave_email_outbox(c, request.id)) == 1
+    assert (
+        len(await stored(c.session, TaskOutbox, TaskOutbox.task_name == "send_email_notification"))
+        == 1
+    )
```

### Financial boundaries — exact comparison

```diff
--- origin/main:backend/tests/test_hr_financial_boundaries.py
+++ worktree:backend/tests/test_hr_financial_boundaries.py
@@ -421,4 +420,0 @@
-    financial_counts = {
-        model: await session.scalar(select(func.count()).select_from(model))
-        for model in (Invoice, Payment)
-    }
@@ -527,5 +523 @@
-    assert await session.scalar(
-        select(func.count()).select_from(HrAdvanceRecovery).where(
-            HrAdvanceRecovery.advance_id == advance.id
-        )
-    ) == 1
+    assert await session.scalar(select(func.count()).select_from(HrAdvanceRecovery)) == 1
@@ -620,2 +612,2 @@
-    for model, expected_count in financial_counts.items():
-        assert await session.scalar(select(func.count()).select_from(model)) == expected_count
+    for model in (Invoice, Payment):
+        assert await session.scalar(select(func.count()).select_from(model)) == 0
@@ -625 +616,0 @@
-                ActivityLog.entity_id.in_((advance.id, claim.id)),
@@ -627 +618 @@
-                | ActivityLog.action.like("hr.reimbursement.%"),
+                | ActivityLog.action.like("hr.reimbursement.%")
@@ -643,4 +633,0 @@
-    financial_counts = {
-        model: await session.scalar(select(func.count()).select_from(model))
-        for model in (Invoice, Payment)
-    }
@@ -733,5 +720 @@
-    assert await session.scalar(
-        select(func.count()).select_from(HrPayrollSettlementEvent).where(
-            HrPayrollSettlementEvent.run_id == run.id
-        )
-    ) == 2
+    assert await session.scalar(select(func.count()).select_from(HrPayrollSettlementEvent)) == 2
@@ -747,2 +730,2 @@
-    for model, expected_count in financial_counts.items():
-        assert await session.scalar(select(func.count()).select_from(model)) == expected_count
+    for model in (Invoice, Payment):
+        assert await session.scalar(select(func.count()).select_from(model)) == 0
```

## Harness containment, cleanup and receipts

This pass reused the existing synthetic fixture/server workflow and installed
dependencies. It created only a fresh task-labelled PostgreSQL 19.0, cached Redis
7.4.12 and Moto service on a new bridge with IP masquerading disabled. Published
service ports were bound to 127.0.0.1: 32791, 32792 and 32793. PostgreSQL storage
was disposable tmpfs; no existing data mount or service was reused. Exact cached
image IDs and container IDs are in `services.json`; no image was pulled.

Each subprocess received a cleared environment, private output/cache directories,
the existing Python import/connection guard adapted to this main worktree, and
only owned loopback service endpoints. Dotenv loading was disabled for the test
processes before settings were read; existing checkout environment files were
not loaded or edited. Vault keys stayed in process memory, production signing
was unchanged, provider credentials were absent, email endpoints were loopback
port 1, `LOG_PURGE_ENABLED=false`, policy IDs empty and no mail/scheduler worker
started. Browser outbound traffic used a rejecting local proxy. The supported
fixture's process-local switches are synthetic test behavior, not a production
policy or permission activation.

The restored input was the earlier recorded synthetic archive
`garrison_browser_test_garr84_2.sql.gz`, SHA-256
`fca765f8e0ec6bd023c1582fa3987f8a6e3a3da9e9b9c742421ad63d08f31d7e`.
It was verified before restoration into a **new empty** task database; there was
no clean/overwrite restore. Earlier archives and evidence were left untouched.

Cleanup removed only the three exact-ID task-labelled containers, their new
disposable storage and task network (every removal exit 0). No task container
remains. All owned service ports plus 4325/8425 returned connection-refused
`connect_ex=61`; no unrelated process or service was stopped. `cleanup.json`
records the identities and checks. No real data, personnel details or balance
was accessed. Screenshots are synthetic-only private files, not checkout files.

Private evidence is temporary local storage. The durable sanitized receipts are
this handoff, including exact backend diffs and hashes; raw screenshots, logs,
database material and generated credentials are not added to Git. Selected
artifact hashes:

| Receipt | SHA-256 |
| --- | --- |
| `baseline.json` | `46e0331f59515c9038ba66436d6bf18c3f639d1843a45317235fc5d7620a8b32` |
| `executions.jsonl` | `a0270b97332b7f22ff85510e7dd7e4720dcac17af1a4e65792d7a5c97291e2b3` |
| `before.xml` | `815b4974fc446f289df4f4d7508cb4665b7e42edfc41376d118da029c665c14a` |
| `retained-before.xml` | `a8964757e52874cdfccf665ca9241b0ae18cbd7db9a0f746127422c049a2100b` |
| `long-code-before.xml` | `0d05725923c9af24ed36194fe5dfa8534152aefa83e9e69abdd9a02c77a66537` |
| `layout-probe-metrics.json` | `07bd1de6eb1b525bd7d363460bfeb7f95229cc509330ab1c228e29a833faa027` |
| `attendance-race-diagnostic.json` | `b8cf61a25f18b1e032c63d8a3cad4d26a20230c80c21c5f4927650b8fb7ae250` |
| `repaired-targeted.xml` | `4806b67e55aaa770ad6d80e429de10ce24e679aecbd9c011ad6f027c7075bbda` |
| `repaired-retained-mobile.xml` | `a155aaa42ce80b45f1035fd94832365a6e1e3c17ac3f30dc127c101245a1bcad` |
| `layout-accepted.xml` | `80859a31de8ada653d083d6f5776711d3c9ab2a50d05426474034d33c1b6a0cd` |
| `layout-accepted-metrics.json` | `43829d6cd8e34186cd21f61e753bbd18f8f77bb04246b7824840c930b758e5db` |
| `mobile-directory-accepted.png` | `5256949fbadca4f408b0107ba41ccab9dedb7284ae15dabcc753c69d002bb4d1` |
| `mobile-directory-scroll-region.png` | `32a6a8a00da01a58bf57c354e76004ff33e315f504c76fb7ae99b37c9de009d5` |
| `incoming-vs-prior-candidate.json` | `0b1a43d1ba0db4e80395c61e4377aee629a052a640fc0a10ad044d3a741bb2ff` |
| `source-preservation.json` | `bbcf0333d4f873fcbe679f3141c602958ad601d3a7b5cc25f928440048e17b7c` |
| `test_hr_employment_manual_due.py.diff` | `665a1d49082125ca42015f2f53efdaf6bf99029f38de1ed3ebacefe34c1fee99` |
| `test_hr_financial_boundaries.py.diff` | `312954643e576f5ad6be18d9c07e8a716527fa3c61babbc8a52778143028fb1c` |
| `cleanup.json` | `e0d992bdf232167a36b3005723a1a31869355b29f4be7984e9414a34fe390bc1` |
| `test_hr_employment_manual_due.py.u0.diff` | `1f49f34862106f1d829ca21f3d129d64529f9d0c62f8e729f90caccda2dc2ac6` |
| `test_hr_financial_boundaries.py.u0.diff` | `9075229e43270f3834295a813016144edc6176780f6b4f90254f385d42fbb554` |

The first document whitespace check exited 3 because blank unchanged context
lines in verbatim three-context diffs retain their space marker. The complete
zero-context diffs above avoid that Markdown whitespace issue; original raw
three-context diffs and both zero-context comparisons remain private and hashed.
The final whitespace wrapper exits 0; its no-index Git comparison exits 1
because this document is a new file, with no whitespace-error output.

`final-preservation.json` and `document-validation.json` record the final scoped
whitespace/link checks, unchanged incoming files/index/refs/graph, the three
expected source edits and this single new document. Their final receipt hashes
are retained in `final-receipt-hashes.json` outside the checkout to avoid
self-reference. Existing untracked and dirty files remain in place.

The broader OPS-02 candidate remains **Partially Verified** pending the owner's
backend variant reconciliation and later comprehensive verification. The
bounded repairs above have no remaining observed targeted failure. Neither
production readiness, release acceptance, external business UAT nor closure of
the full 60-finding queue is claimed.
