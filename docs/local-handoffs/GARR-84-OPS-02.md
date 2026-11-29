# GARR-84 OPS-02 exact-candidate local verification

Date: 2026-11-29 (Asia/Qatar). Scope: **OPS-02 in the Garrisons 60-finding
queue only**. GARR-83 / OPS-09 is already Done and is unchanged. The separate
26-finding assignment, company-policy decisions and live acceptance are outside
this task.

**Status: `Failed` for full local verification of this exact candidate.**
Backend: **2,968 passed / 10 failed / 6 skipped**. Chrome: **100 passed / 1 failed /
1 skipped**. Frontend unit, static, build and migration checks passed. OPS-02
remains **PARTIAL** in the owning register; no hosted CI, production or release
acceptance is claimed. All requested local suites finished; source repairs are
documented and left to their owners.

## Frozen candidate and preservation

At snapshot capture the existing Mac checkout was on `main`, HEAD
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. Tests ran from a private APFS
snapshot at:

`/private/tmp/garr84-ops02-20261129-5tb5_k4i/candidate/`

The tested source payload has **932 files** and SHA-256 tree-manifest digest:

`3a23de240bf57f1ffa347a78fecffdb922d5c5baab91b9901a42eec84a2f76d6`

This is an **uncommitted tree digest**, not a new commit or a claim that HEAD
alone contains the candidate. `candidate-manifest.json` in the private evidence
directory maps each sorted relative path to its byte SHA-256 and executable
mode (`100644`/`100755`). Hash the UTF-8, sorted-key, compact JSON plus its final
newline to reproduce the digest. Every tracked source/configuration/test file
is included, including the cumulative incoming HR-09 runtime/schema/CLI and
generated-contract edits. The six intended untracked regressions are included:

- `backend/tests/test_garrisonctl_hr_leave_api.py`
- `backend/tests/test_hr_case_retained_boundaries.py`
- `backend/tests/test_hr_employment_manual_due.py`
- `backend/tests/test_hr_financial_boundaries.py`
- `backend/tests/test_hr_payslip_closed_original.py`
- `backend/tests/test_hr_recruitment_existing_behavior.py`

An independent local HR-04 commit appeared during the run:
**`ab953a46bcb7fa32831af1b400618ba6fa907b44`**, parent `a369833`, recorded at
2026-11-29 03:29:38 UTC. It commits the already-present original-payslip test,
HR-04 ledger content and HR-04 handoff without changing their captured bytes.
The final checkout remains `main` at that new HEAD, with the other incoming
changes retained and an empty staged diff. This task did not create, reset or
rewrite that commit/index. The payslip test was untracked at capture and is
tracked at the final checkpoint. All 932 tested payload files still match;
neither HEAD alone represents the cumulative candidate.

The evidence-only exclusions are `docs/HR_COMPLETION_LEDGER.md` and
`docs/local-handoffs/**` (nine existing files at capture, including the tracked
HR-03 handoff). They prevent evidence self-reference and do not omit application
or regression files. Ignored `.env`, keys, databases, caches, build output,
dependencies and Git internals are never source-payload inputs. No unexpected
untracked source file was silently omitted. The initial file manifest, staged
index hash, HEAD/branch and status are retained in `baseline.json` and
`initial-status.txt`; the incoming ledger is retained separately.

Task-authored changes are limited to this handoff and this task's OPS-02
row/appended receipt in the
[owning register](../HR_COMPLETION_LEDGER.md#60-finding-implementation-closure-register--local-candidate).
Incoming HR-04–10 and all other files are preserved. No source,
test, migration, workflow or runtime configuration repair is authorized here.

## Actual toolchain and containment

Commands were located in the current [README](../../README.md#verification),
[CI workflow](../../.github/workflows/ci.yml),
[frontend scripts](../../frontend/package.json) and
[Chrome configuration](../../frontend/playwright.config.ts). The current
toolchain is **Python 3.14.7, Node 24.19.0 and Google Chrome 158.0.8127.89** on
Mac arm64. Private APFS dependency copies are used: every pinned Python
requirement matches; **301 installed Node package-lock entries** match the
candidate's versions and integrities. No dependency installation or shared
dependency-cache mutation occurred. This is Mac execution, not Ubuntu hosted
runner qualification.

The task's dedicated Docker bridge has IP masquerading disabled and only
`127.0.0.1` published ports: PostgreSQL **32780**, Redis **32781**, Moto **32782**.
No existing service/network/volume was reused. PostgreSQL uses disposable
tmpfs; containers/network are task-labeled. Images:

- PostgreSQL 19.0, the exact CI digest
  `sha256:8b0ff4cdf221f0c53d7fcda681d3b461be725c492cd881c5ec9c0ad25023f188`.
- Redis **7.4.12** Alpine, cached image ID
  `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe`.
- Moto 5.2.2, the exact CI digest
  `sha256:d8ae5edc2bf080e7e4c13f9bd4b29b53ac3b4427e92956318db3dbe23ec43eb7`.

Each subprocess receives a cleared, explicitly constructed environment and a
private HOME/TMPDIR. The checkout's `.env` is not copied or loaded; inspection
recorded only that its two JWT paths are empty. Both remain empty in `APP_ENV=test`,
using the existing process-local ephemeral RSA behavior. Production fail-closed
signing is unchanged. `LOG_PURGE_ENABLED=false`, scheduled policy IDs are empty,
provider keys are absent, SMTP and the dummy mail URL use loopback port 1, and no
mail/scheduler worker is started. Only synthetic accounts/records are used.

A private Python startup guard restricts socket connections to the owned
PG/Redis/Moto endpoints, application ports and test-created loopback listeners.
The external Playwright configuration imports the unchanged source config,
preserves its Chrome channel/server commands, supplies absolute snapshot paths
and sends non-loopback browser traffic to a rejecting local proxy. These are
transport-containment fixtures, not replacement application authorization or
business logic. Existing browser-fixture payroll/case capabilities remain
process-local to its synthetic loopback server; they establish no company grant
or policy approval. Defensive authorization regressions use existing fixtures;
no exploit was developed or separately reproduced.

## Executed checks

Private receipts and logs:
`/private/tmp/garr84-ops02-20261129-5tb5_k4i/`.

| Check | Observed result |
| --- | --- |
| Ruff, `mypy .`, OpenAPI `--check` | Passed; Mypy checked 496 source files. |
| Frontend lint, generated API type check | Passed. |
| Full Vitest | **17 files / 93 passed**, zero failures/skips. |
| TypeScript/production build | Passed; existing large-chunk advisory retained. |
| Production Compose validation with `.env.example`, `--no-env-resolution`; release-shell syntax | Passed. No production-shaped stack was started. |
| Full backend, no selection/shard/reordering | **2,968 passed / 10 failed / 6 skipped**, zero errors, 18 warnings; **1,028.58 seconds** Pytest / **1,030.593 seconds** command wall time. All 2,984 collected cases accounted for; separate disposable `garr84_backend_test`. |
| Chrome shard 1, source `--test-list` | **39 passed**, zero failures/skips, 205.669 seconds including compilation/server setup. |
| Chrome shard 2, source `--test-list-invert` | **61 passed / 1 failed / 1 skipped**, 284.850 seconds; separate disposable `garrison_browser_test_garr84_2`. |
| Browser collection completeness | **102 cases = 39 + 63**, disjoint and complete; `chrome-selection.json`. |
| Fresh migrations | Five initially empty disposable databases upgraded to the single head **`202605310116`**. |
| Populated predecessor migration | **Passed:** new `garr84_populated_test`, upgrade to 115, seed one synthetic user/notification and two outbox rows, upgrade to 116. All prior values retained, new columns null, old outbox column-shape INSERT succeeds; four relevant indexes valid/ready, including all three unique revision-114 indexes. |
| Source readiness and fixture readback | **Passed:** local API `/health/readiness` returned 200 / `ready` / database connected; Moto returned 200, Redis PONG/version 7.4.12. Readiness itself checks the database only. All six final fixture databases report head 116 and three valid/ready/unique revision-114 indexes. |
| Release-safety modules within that full backend run | **279 passed:** rollback 136, release contract 123, launch evidence 9, observability configuration 11. This subset does not replace the failing aggregate. |

The six intended untracked files were actually executed in that full run:

| Regression module | Full-run result |
| --- | --- |
| `test_garrisonctl_hr_leave_api.py` | 11 passed |
| `test_hr_case_retained_boundaries.py` | 10 passed |
| `test_hr_employment_manual_due.py` | 5 passed / 8 failed |
| `test_hr_financial_boundaries.py` | 77 passed / 2 failed |
| `test_hr_payslip_closed_original.py` | 2 passed |
| `test_hr_recruitment_existing_behavior.py` | 13 passed |

All six backend skips retain their source reasons: five **Disposable Docker
opt-in** cases in `test_forward097_stack.py`, and one **Explicit local Docker
ingress verification** case in `test_maintenance_ingress.py`. Their opt-in
flags were not enabled, matching normal CI execution. They are unexecuted,
not passes or a claim that Docker was unavailable. The eighteen warnings are
the existing HTTPX cookie and Celery queue deprecations.

The populated rehearsal tests the repository's immediate predecessor schema,
not a claimed production schema. It does not exercise a complete previous
application binary or every historical schema/state. No downgrade, production
query, real-data repair or audit purge occurred.

The current Chrome command, for each source shard selection, is:

```bash
npm run test:browser -- --fully-parallel --workers=1 --reporter=list,junit \
  --config /private/tmp/garr84-ops02-20261129-5tb5_k4i/browser.config.ts \
  --test-list e2e/ci-shard-1.txt
# Shard 2 uses --test-list-invert with the same list.
```

`BROWSER_TEST_PYTHON` points to the snapshot's Python 3.14; prebuilt mode uses
the checked production build. Database/Redis/Moto variables point only to this
task's fixtures. `run.py`, `executions.jsonl`, per-check logs and JUnit files
retain exact argv, start time, exit code and wall time. The backend command is
the complete `python -m pytest -q -rs --durations=15 --junitxml=.../backend.xml`.
Automation uses installed Chrome; no manual browser/Computer Use claim is made.

## Diagnosed failures; no source repair

The **ten full-backend failures are test fixture/isolation defects**: six
HR-07 assertions assume no other globally due employment changes, two assume
only one global email-outbox row, and two HR-05 assertions count whole tables.
The full run is not replaced by clean-database selections. The unchanged
HR-07 module passed **13/13** on an unused migrated database (7.27 seconds
Pytest / 8.195 seconds command wall time). The two failing HR-05 cases passed
**2/2** on another unused migrated database (2.86 / 3.787 seconds). Three
representative cases then failed again against retained full-suite state,
inside their existing rollback fixtures:

- HR-07's due-queue assertion expects three total records but sees seven.
  The test assumes its fixture is the only source of globally due changes.
- HR-05's recovery test expects one row across `HrAdvanceRecovery` but sees
  three; its settlement test expects two `HrPayrollSettlementEvent` rows but
  sees eight. These are unscoped whole-table assertions, not duplicated
  fixture-specific recoveries or settlement effects established by this run.
- HR-07's two global outbox assertions see **2,496** retained rows rather than
  one. Their fixture-specific routing/recipient checks completed before those
  assertions. No duplicate publication or transport delivery is established
  by comparing the whole table to one.
- Source locations are
  [`test_hr_employment_manual_due.py`](../../backend/tests/test_hr_employment_manual_due.py)
  (due/global outbox expectations) and
  [`test_hr_financial_boundaries.py`](../../backend/tests/test_hr_financial_boundaries.py)
  (lines 523 and 720 at this digest). The owner must repair fixture isolation
  or assertions before a full-suite pass can be claimed. No ordering override,
  deletion, source/test edit, authorization relaxation or mocked success was
  used to turn the full result green.

Chrome's failed test is
[`hr-data-quality.e2e.ts`](../../frontend/e2e/hr-data-quality.e2e.ts), the
**390 px CE-03** case, at its line-120 no-horizontal-overflow assertion. Its
preceding save/validation/stale-revision/reload assertions completed. A separate
read-only ordinary-login diagnostic reproduced **485 px document width in a
390 px viewport**. The directory/selected-employee grid children expanded to
**469 px**, with computed `min-width: auto`, under `grid gap-6 lg:grid-cols-3`
in [`HRWorkspacePage.tsx`](../../frontend/src/pages/hr/HRWorkspacePage.tsx).
This is observed layout failure; its application repair is outside this
documentation-only assignment. `mobile-layout-metrics.json` contains only
element classes/dimensions, not roster text. Both diagnostic failures and the
original source-test trace are retained separately; they add no passes to the
102-case suite.

The browser skip is the source-gated single-owner protected-action test:
`SUPPORT_CUSTODY_MODE` is not `single_owner`; its explicit reason is
“Run against a dedicated single-owner browser database.” The normal paired
fixture is retained. Overall Chrome result: **100 passed / 1 failed / 1 skipped**.

## Preserved preliminary failures and remaining acceptance

- The first task-owned internal Docker bridge started PostgreSQL but exposed
  no host port under OrbStack/Docker 29. Its empty fixture was replaced by the
  dedicated bridge with masquerading disabled; no user container was touched.
- Initial sandboxed migration attempts failed with `Operation not permitted`
  on loopback TCP. A mistakenly started preliminary backend run was interrupted
  with exit 130: its partial JUnit records **120 passed / 146 database-unavailable
  skips**, not full verification. Those logs/XML remain separately named
  `*-sandbox-*`; all accepted migration/test runs use approved local socket
  access. The failed/aborted run is not aggregated with later results.
- Compose validation first failed because private HOME lacked the CLI plugin.
  Linking the installed Compose executable into that private HOME resolved it;
  no shared Docker configuration or credentials were copied.
- The first private post-run readback script failed to import `app` because
  Python used the external script directory. Adding only the snapshot backend
  import path to that private script resolved it; its original log is retained.
  No application/test source changed and no test result was rerun for this fix.
- Hosted/manual exact-candidate CI was **not dispatched or fetched**. The
  uncommitted source payload has no new hosted commit result. Previous push CI
  that omitted browser jobs is not substituted. The source CI's MinIO admin
  initializer was not executed against a real storage service under the
  mock-only boundary; Compose syntax and the backend safety/configuration
  regressions do not replace that hosted technical gate.
- No push, merge, deploy, production access, Plane action, policy activation,
  staged change or runtime artifact in the original checkout is authorized or
  performed. Optional formal acceptance under
  [post-release actions](../POST_RELEASE_ACTIONS.md) remains separate from the
  mandatory technical gates; neither is inferred from local results.

## Candidate timing review and receipts

These are **local Mac command timings**, not hosted job timings or a claimed
CI speedup. `executions.jsonl` pins the exact commands and UTC starts. The
current source's push matrix omits Chrome; its PR/manual matrix includes both
browser shards. No earlier successful push is used as evidence for this tree.

| Local command | Wall seconds / result |
| --- | --- |
| Ruff / Mypy / OpenAPI | 1.195 / 10.074 / 20.558; passed |
| Frontend lint / API types / Vitest / build | 3.231 / 0.677 / 3.191 / 5.695; passed |
| Full backend | 1,030.593; failed |
| Chrome shard 1 / shard 2 | 205.669 passed / 284.850 failed |
| Populated prior-schema / forward migration | 1.975 / 0.603; passed, with separate successful seed/readback |

The full backend is this local run's critical path. JUnit module totals put
`test_so05_approval_entrypoint` at **355.605 seconds**, capture recovery at
**67.873**, and `test_hr` at **41.619**. SO-05's whole-table effect snapshots
grow with retained suite state; its module is absent from the current measured
weights in `tests/conftest.py`. After owner-approved fixture repairs and a
successful candidate run, use the retained per-module timings to evaluate
shard balance and bounded fixture snapshots without dropping any scenarios.
No workflow/shard/source optimization was made, and this one Mac measurement
does not establish an Ubuntu speedup. The full Chrome shards were run
sequentially because their source server ports are shared, while backend
execution continued independently.

| Core JUnit receipt | SHA-256 |
| --- | --- |
| `backend.xml` | `dc14c2b7cf99b28dd67ad5b72d1d3a8891a2918199231e13e155422084076228` |
| `vitest.xml` | `800bb0568d7903e975df329c671c9baa55b13e9138992f271018a94f3948a9cc` |
| `chrome-1.xml` | `908bf011217983b413adf5a0182f32c99d008265d9ca7099de8094fa0daad006` |
| `chrome-2.xml` | `069a992cb172931109db0ce522a2c736d88c0be8708e3ee2f7bf466b08bd96f1` |

`result-summary.json` preserves all source failures/skips, per-module counts,
diagnostic runs and exit codes. `backend-module-timings.json`,
`populated-migration-receipt.json`, `database-readback.json`,
`readiness-receipt.json`, `isolation-receipt.json` and the original failure
traces/logs remain private. The interrupted preliminary Pytest report has one
unnamed interruption placeholder beyond its 266 named cases; that placeholder
is not counted as a pass. Raw logs, synthetic credential material and database
archives are not committed or copied into this handoff.

## Disposal, preservation and next action

Six synthetic-only database dumps were privately archived before cleanup
(6,523,733 compressed bytes total; exact file hashes in `fixture-archive.json`).
Only the three labeled task containers and their dedicated network were
removed. Ports **32780, 32781, 32782, 4325 and 8425** are confirmed closed.
The pre-existing unrelated PostgreSQL/Redis containers remain running.
`cleanup.json` and `closed-fixture-ports.json` record disposal. No volume prune,
production operation, user-fixture cleanup or audit deletion was used.

The 932-file tested payload remains byte/mode identical to the frozen manifest.
Final preservation verifies the 940 incoming files outside the owning ledger,
the ledger's exact task-scoped row/append delta, branch `main`, the independent
HEAD advance and empty final staged diff, and that only this handoff is newly
added by this task. The new HEAD/index are preserved, not restored to capture
state. Scoped Markdown
links/anchors and `git diff --check` pass. See `preservation.json` and
`documentation-checks.json` in the evidence directory. The private snapshot,
dependency copies and receipts remain for review; they are not active services.

The smallest next action is for the independent source owners to repair the
identified global-state test assumptions and mobile directory overflow, then
repeat full verification on the resulting new tree digest. This assignment
does not authorize that source repair or any remote action. OPS-02 is not
closed; hosted exact-commit/manual qualification and the source CI storage
initializer remain unverified until separately authorized and run. OPS-09 and
all other findings remain unchanged.
