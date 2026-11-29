# GARR-86 OPS-03 isolated legacy-workflow report verification

Date: 2026-11-29 (Asia/Qatar). Scope: **OPS-03 in the sequential 60-finding
queue only**, on the existing Mac `main` with its cumulative incoming edits.

**Status: Partially Verified overall; Verified for the disposable local scope.**
The existing report passed **65 focused existing tests, zero failures/skips**,
Ruff, and actual CLI checks against fresh synthetic PostgreSQL. No report,
test, migration, permission, API or runtime change was needed. Only this handoff
and the owning OPS-03 ledger row are task-authored repository changes.
**Live authorization and live execution remain unexecuted.** No live schema,
business records, accounts or production status were checked. The separate
release thread and other queue findings remain outside this task.

## Source identity and exact baseline

The initial checkpoint was **2026-11-29T04:47:11.215750Z**:

| Identity | Recorded value |
| --- | --- |
| Branch / HEAD | `main` / `ab953a46bcb7fa32831af1b400618ba6fa907b44` |
| HEAD Git tree | `0cbbdab0621a92cb1e843ff55574ba42a59b8351` |
| Incoming working-file manifest | 943 tracked/nonignored untracked files; SHA-256 `b6aae66639494a29ed9e717ae247eaae2c1f14ec97dbefda631aef37e290a75f` |
| Incoming index listing digest | `92bf9b65a40961e4db7a498c630e4c7c82d06758af6a0626481911c36ac1418c` |
| Incoming tracked binary diff digest | `a6f99ca18bac76647a4b9fb6478de99eda5fd21bee3b3c4f9d40c8176352e444` |
| Frozen backend payload | 546 files; `candidate-manifest.json` SHA-256 `b13f3a3ea4f3c35dc7c2aa28df92c69145cadf63af0f973fa38f2679dee9c68e` |
| Unchanged report bytes | `1e4e10bf9bf46ac2a8065018be7c430d1da272da101dbfcd0d17ef60ea976f7e` |

These working-file digests describe cumulative **uncommitted** input, not a
new Git commit/tree or qualification of HEAD alone. `baseline.json` maps sorted
relative paths to byte SHA-256 and permission mode; hash compact sorted-key JSON
of its `files` object without a trailing newline to reproduce the working-file
digest. The backend manifest uses compact sorted-key JSON with a final newline.
No checkout, staging, commit, fetch, push or deployment was performed.

At the **2026-11-29T05:01:47.306396Z** preservation checkpoint, HEAD, its Git
tree, branch and index digest still matched capture; the ledger differed from
its saved incoming bytes only at OPS-03 line 2217. All 546 **frozen-copy** backend
files still matched their captured digests. Concurrent changes appeared in
other worktree paths during this task and were left untouched. In particular,
the original worktree configuration had changed before the direct-main CLI
run. That run verifies the observed CLI behavior, while the frozen payload is
the source identity for the controlled tests and fixture checks. These results
do **not** qualify the evolving cumulative worktree or the separate release
candidate. `final-workspace-checkpoint.json` records the observed drift and
`final-transaction-log-check.json` records the direct CLI's actual server
transaction sequence; both are outside the earlier sealed evidence manifest.

Section 2 sources were inspected at these exact incoming byte digests:

| Source | SHA-256 |
| --- | --- |
| [Owning ledger](../HR_COMPLETION_LEDGER.md#60-finding-implementation-closure-register--local-candidate) | `77e000282c9aef0f07589ee1625850ad781a77a6cd31d82c47f9bb0009f16855` before this row update |
| [Operations procedure](../OPERATIONS_AND_DEPLOYMENT.md#data-checks-and-repairs) | `0dc5d36d32ec2feaee111cacdbf126574199c94024aa550214d80f09e12c8c33` |
| [Post-release evidence boundary](../POST_RELEASE_ACTIONS.md#operational-and-final-acceptance-gates) | `75b54fcb8f0402c94765285768931dc7c4a1ecce8eea6bc195bdeec361f0d7a0` |

The two guides remain unchanged. Their historical observations are not execution
evidence for this task. The report already contains the six requested findings
and the additional `locked_site_attendance` diagnostic. Explicit repeated
`--category` arguments select the requested six; the default retains all seven.
Existing material and evidence tests cover the required missing-valuation,
frozen-stage and retained-classification findings. No focused report mismatch
was reproduced, so no additional findings or parallel engine were introduced.

## Disposable environment and commands

Owner-only evidence directory: **`/private/tmp/garr86-ops03/`** (mode `0700`).
The dotenv-free backend copy is `candidate/backend/`. A separate check invoked
the **original Mac-main script path** and original backend imports directly;
its stdout matched the frozen-copy runs byte for byte.

PostgreSQL **19.0 Homebrew**, arm64, was initialized in fresh `pgdata/`, bound
only to **`127.0.0.1:53649`**, with its Unix socket under the same directory.
No existing database, Docker service, external connector or credentials were
used. Trust authentication applies only to this synthetic disposable cluster;
there is no password. Fixture preparation used its dedicated setup role; report
CLI runs used a dedicated role granted schema usage and table SELECT only.

The empty template completed `alembic upgrade head`. Actual disposable
`alembic_version` and the source's single head were **`202605310116`**. The
listener query returned `127.0.0.1/32`, port `53649`. This is proof about the
disposable database only. Separate databases held existing-test fixtures, empty
results, seeded results, the concurrent writer, timeout and query-error cases.

Each application subprocess received an explicitly constructed environment,
no inherited provider credentials, no copied `.env`, `APP_ENV=test`, retain-only
audit mode, disabled exception email and empty scheduled-policy IDs. Private
Python transport instrumentation rejected socket connections outside the owned
PostgreSQL endpoint. No application server, worker, mail transport or browser
was started.

Commands executed from the repository root (private harnesses are retained):

```bash
backend/.venv/bin/python /private/tmp/garr86-ops03/setup.py
backend/.venv/bin/python /private/tmp/garr86-ops03/existing_checks.py
backend/.venv/bin/python /private/tmp/garr86-ops03/verify_cli.py
backend/.venv/bin/python /private/tmp/garr86-ops03/verify_cli.py --resume-after-seed-failure
backend/.venv/bin/python /private/tmp/garr86-ops03/verify_cli.py --resume-after-address-check
backend/.venv/bin/python /private/tmp/garr86-ops03/remaining_checks.py
backend/.venv/bin/python /private/tmp/garr86-ops03/stop_and_seal.py
```

`existing_checks.py` ran `python -m pytest -q -rs --junitxml=...` over all of
`tests/test_so06_material_reconciliation.py`, the four legacy-report tests in
`tests/test_inventory_reservation_report.py`, and the eight diagnostic/contract
test functions in `tests/test_so04_evidence_report.py`. Parameterization produced
65 passes in **2.67 seconds**. Exact node arguments, cwd, exits and timings are
in `receipts/existing-pytest.json`; `existing_checks.py` preserves the selection.
It also ran `python -m ruff check scripts/report_legacy_site_workflows.py`.

The actual direct-main CLI argv was:

```bash
/Users/qts/Repos/garrison-investments/backend/.venv/bin/python \
  /Users/qts/Repos/garrison-investments/backend/scripts/report_legacy_site_workflows.py \
  --category legacy_material_request \
  --category incomplete_material_valuation \
  --category current_material_stock_activity \
  --category legacy_site_attendance \
  --category historical_attendance_eligibility \
  --category unclassified_evidence
```

This argv ran from the dotenv-free private backend directory, with the cleared
environment described above and the synthetic loopback database URL. It is not
a command to run against the checkout's default environment. The exact argv,
cwd, UTC, exit and digests are in `receipts/direct-main-cli.json`; environment
construction is in `setup.py` and `remaining_checks.py`. The owned server is
now stopped. A replay requires a new isolated directory/cluster and the retained
synthetic fixture setup; the setup script rejects reuse of existing `pgdata`.

Preliminary blockers are retained rather than counted as passes: the initial
sandbox denied loopback binding; narrowly scoped tool approval allowed the same
owned setup. A duplicate synthetic fixture ID caused a transaction rollback
(`seed-fixtures-attempt1.*`); its generator was corrected. The next harness
checkpoint incorrectly compared CIDR text to a bare IP. The first concurrency
observer assumed asyncpg honored `PGAPPNAME`; installed driver inspection and
owned-session observation disproved that assumption. The final observer used
the dedicated database, synthetic reader and actual lock wait. The uncoordinated
attempt is `harness_failed_unverified`, with no concurrent write executed.
Only private harness code changed; none of these was a report regression.

## Counts and observed functional results

The finite batch contained 517 material requests, 1,031 lines (including an
excluded deleted line), three attendance entries, four documents, four versions
and two photos. Draft/deleted material and non-site attendance controls were
included. Missing costs and missing frozen snapshots stayed unresolved.

Direct-main execution started **2026-11-29T04:57:19.576233Z**, exited **0** in
**0.292 seconds**, with empty stderr:

| Requested finding | Synthetic finding rows |
| --- | ---: |
| `legacy_material_request` | 513 |
| `incomplete_material_valuation` | 514 |
| `current_material_stock_activity` | 2 |
| `legacy_site_attendance` | 2 |
| `historical_attendance_eligibility` | 2 |
| `unclassified_evidence` | 6 |
| **Total category rows** | **1,039** |

Categories can overlap; the total is not a count of distinct business records.
Legacy quantities summed exactly with `Decimal`: requested **1795.500**,
reserved **192.375**, issued **320.625**. The evidence category contained three
manual classification reviews, two financial restriction reviews and one
historical-only result. The synthetic attendance category contained one
historical-only and one manual result. No raw rows or employee/evidence IDs are
included here.

| Scenario actually exercised | Observed result |
| --- | --- |
| Fresh empty schema | Exit 0, no stdout; all six fixture counts zero. |
| Repeated six-category CLI, direct-main CLI, default seven-category CLI | Exit 0; identical complete stdout digest. The extra locked category had no fixture findings. |
| Real settings before each of six queries | PostgreSQL `SHOW` returned `transaction_read_only=on`, `transaction_isolation=repeatable read`, `statement_timeout=30s`; all six probes shared snapshot `814:814:`. Private observation wrapped `AsyncSession.stream` to add only these reads. Plain CLI runs had the same stdout. Server logs also record the report's actual BEGIN/SET/query/ROLLBACK sequence. |
| Default settings contrast | Disposable defaults were read committed, read-only off and statement timeout 0; the observed transaction settings came from the report. |
| Concurrent writer | Held the second query's table lock, observed the reader waiting, then committed one synthetic request/line from a separate connection. The active report retained 1,039 rows and its original digest. The next run saw 1,040 rows, with incomplete valuation increasing to 515. |
| Bounded aggregation and projections | Streamed JSONL was tallied with fixed category/disposition/quantity counters and last-order keys; a fixture ceiling of 1,100 rows was enforced. Exact field sets, strict stable order, finite Decimal quantities and absence of private fixture sentinels passed. The existing report streams rows; it has no global LIMIT or total-run deadline. This verifies bounded fixture aggregation, not a production cardinality bound. |
| No report data changes | All 156 public-table row-count/content digests matched before and after seeded report runs; timeout and query-error clones also matched their respective pre-run contents. Deliberate fixture setup/concurrent insertion/schema fault are separate from report effects. |
| Actual 30-second timeout | An exclusive lock on `documents` blocked category six. Start `2026-11-29T04:57:20.586588Z`; exit **1** after **30.347 seconds**; PostgreSQL SQLSTATE **57014**, statement timeout. Earlier five categories emitted 1,033 rows. |
| Incomplete-query failure | Renamed `photos` only in a separate disposable clone. Start `2026-11-29T04:57:51.049023Z`; exit **1** in **0.311 seconds**; SQLSTATE **42P01**, undefined table. Earlier five categories emitted 1,033 rows. |
| CLI argument and environment guard | `--help` exited 0; invalid category exited 2. Simulated `APP_ENV=production` without `--i-understand` exited 2 with the documented acknowledgement error; with the flag, the same synthetic loopback report exited 0 and matched the complete digest. This exercised the guard, not production access. |
| Cleanup | Owned `pg_ctl stop` succeeded; status exit 3, PID file absent and port 53649 closed. Evidence and disposable data were retained; nothing was deleted. |

Both expected negative runs are **failed, partial and unverified reports**. Their
earlier-row counts are diagnostic prefixes, not successful complete reports.
`unclassified_evidence` is **unverified**, not zero, in both runs. A statement
timeout is per statement; six statements may exceed 30 seconds overall. The
unchanged CLI emits JSONL without a completion envelope, so consumers must keep
exit status/stderr with stdout and accept zero only after complete success.

## Receipts, skipped paths and remaining gate

| Retained artifact | SHA-256 |
| --- | --- |
| `evidence-manifest.json` (113 evidence files; compact JSON plus newline) | `f7a7301774bf12bda1a8fa628d23e51632596cf3fb0651371a3bb5a0d3f8e977` |
| `receipts/cli-verification.json` | `0ae9d1a04e128ec6583834bd0aa8d13891acc43d4fbfb6d0541093e379d44a5a` |
| Complete stdout (`six-first`, repeat, direct-main, guard and observed-settings runs) | `aeb426e08c895ca48b8e64730087582ddf11198f8d265ffa4d9d0c7682bfc166` |
| Partial stdout (both negative runs) | `966fbad259ec3320375a56c8fa6d319edc79f65f32634f44d0d9158a552c1a99` |
| `receipts/timeout-partial.stderr` | `590d0bdbf4d49d4cc3a1f882f98ad4637a019ff7f9a6acfd4c02dd966f547d5d` |
| `receipts/query-error-partial.stderr` | `c2a9a275330a20a3761586425b2a41655f79362ac6aff93329c619c6ddac0731` |
| `receipts/existing-pytest.xml` | `046e898203814168f85906bf2af526f824bc21b703a9070f7a00295683a82558` |
| `receipts/transaction-settings.jsonl` | `a3dd00eae2bb28d9635134729659640575e7145bae9f044947c49fa4df456df2` |
| Seeded public-table count/content manifest | `b44b2bb00bf8c2f8a212eca7caf76453951a6ccc274c59ea525070469a80a7c5` |

The aggregate verification finished at **2026-11-29T04:57:51.458366Z**. The
sealed directory contains synthetic evidence only; no production evidence
reference or digest exists for this task. Final workspace/link checks are
recorded separately after sealing to avoid a self-referential evidence digest.

Skipped by scope: authenticated API/account checks, other SO-03 mutation tests,
UI/browser/Computer Use, full application suites/build, hosted CI, release
readback, live database/schema/business queries, live credentials, restricted
production-evidence capture, repair/disposition/activation and Plane writes.
There were **zero pytest skips** in the selected report suite. No exploit
workflow was developed or exercised. No staging, commit, fetch, push, merge,
deployment or release-thread action occurred.

**Unexecuted live authorization gate:** the current instruction expressly
prohibits live access. A future, separately authorized operator must use the
existing [read-only production procedure](../OPERATIONS_AND_DEPLOYMENT.md#data-checks-and-repairs)
and its documented `--i-understand` guard, retain all six counts plus run errors,
UTC, actual authorized candidate SHA and schema, and the approved restricted
evidence reference/digest. Preserve nonzero exits and partial output as
unverified. The flag itself does not confer authorization. OPS-04 ownership or
actual disposition requires its own authority. No access/account discovery or
authorization check was attempted here; live verification remains open.
