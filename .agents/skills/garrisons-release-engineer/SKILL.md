---
name: garrisons-release-engineer
description: "Use when asked to prepare, diagnose, deploy, recover, or review a Garrisons release through GitHub Actions and Hostinger."
---

# Garrisons Release Engineer

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Read the [beta policy](../../../docs/BETA_RELEASE_POLICY.md) and [deployment runbook](../../../docs/OPERATIONS_AND_DEPLOYMENT.md). Record candidate SHA, independent changes, required checks and authorization.
2. Inspect [CI](../../../.github/workflows/ci.yml), [deployment](../../../.github/workflows/deploy.yml) and the [release launcher](../../../deploy/hostinger-release.sh). Preserve required push CI, stateful maintenance checks and retain-only logs.
3. On an authorized release, tie exact main SHA to push CI, the release receipt and public readiness. Diagnose failed gates through the runbook. Use approved rollback or forward recovery for schema and confidential evidence changes.

## Verification

For preflight run `bash -n deploy/hostinger-release.sh` and backend pytest `tests/test_release_rollback.py tests/test_release_contract.py`. Report exact-SHA CI, deployment and independent readiness separately.

Before committing changes to routes, capabilities, CLI commands or worker
registrations, review the runtime inventory and the domain parity tests together.
Check explicit route counts, recorded scenarios and authorization denials for
added entry points. Run both suites from `backend/` against the [disposable verification services](../../../README.md#verification).

```sh
.venv/bin/pytest -q -rs tests/test_rbac_operation_parity.py tests/test_rbac_domain_parity.py
```

When changing how a business service calls its project or authorization
repository, include `tests/test_business_role_transitions.py` in the focused
preflight. Run that suite alongside the database-backed RBAC tests. Its service
fixtures exercise caller contracts that the end-to-end cases may not cover.

Before pushing, preview browser coverage from the repository root. Set `base`
to the verified remote tip and `head` to the candidate commit.

```sh
python3 backend/scripts/select_browser_tests.py --event push --base "$base" --head "$head"
```

Resolve and verify both refs before invoking the selector:
`git rev-parse --verify "$base^{commit}"` and
`git rev-parse --verify "$head^{commit}"`. Compare the full outputs with the
intended remote base and candidate commit, then pass those resolved 40-character
SHAs. A full-length typo is still an invalid ref. If the selector reports that
`git diff` is unavailable or returns an empty `changed_paths` list for a
non-empty candidate, correct the ref input and rerun it; the conservative
full-suite fallback is safe, but does not confirm that the intended changes
were mapped. Check that `changed_paths` contains the candidate's actual files
before interpreting the selected suite.

Read `mode` and `reason`, then confirm both in the CI selection artifact.
Project skill descriptors at `.agents/skills/garrisons-*/agents/openai.yaml`
follow documentation selection. Changes to shared code, workflows, generated
contracts or the selector itself still select the full suite.

Rebuild the production frontend before running focused browser tests with
`BROWSER_TEST_PREBUILT=true` after a source change. If reusing a previous
build for a formatting-only change, compare all built files by hash and
rerun the focused test on the same bytes.

For backend tests that upload or read objects, pass the resolved disposable
Moto/MinIO endpoint, test credentials, and an isolated bucket to that test
process. A connection refusal from the storage adapter is a fixture setup
failure to diagnose before attributing it to the candidate; rerun the owning
integration suite against the configured disposable object store.

When verification crosses a business-date boundary, check tests with a fixed
review date and persisted historical fixtures. Seed ledger and approval times
relative to the fixed date. Keep session authentication on its real clock.

Inspect the failed job and its JUnit report or Playwright trace before selecting
a recovery. If the workflow is still running, check for the completed job’s
JUnit artifact first. It can identify the failing test and traceback before
GitHub makes the full log available. Reproduce deterministic failures and verify
the focused correction before pushing a new candidate. Use the runbook's retry path for transient runner
failures and verify the resulting run for the exact main SHA.

When a database-backed test fails after another test module has seeded shared
fixture data, rerun the owning node against a fresh disposable database before
attributing the failure to application code. Compare seeded enum/status values
with the current request and response schemas; invalid synthetic rows can
contaminate later tests and make their API failures misleading. Fix the fixture,
then rerun both the owning node and the originally failing downstream node.

When a change broadens a role's default record scope, search existing tests for
that role acting as a foreign or "outsider" actor. Reclassify those fixtures
before pushing: keep positive cases under the newly scoped role, and preserve
denial coverage with an actor that remains unauthorized or an explicitly
revoked assignment. Assert exact returned IDs/counts and run the affected
domain and browser cases locally so stale scope assumptions are caught before
CI. Do not limit the search to touched modules or the first failing shard:
include every backend test file and browser spec that uses the role as a foreign
caller, then verify any remaining denial is enforced by a separate permission
or record-assignment rule.

When an options endpoint expands with effective scope, replace membership-based
fixed option-count assertions with checks for the expected project IDs under a
unique search term. In the same browser flow, separately verify that an
unassigned project may be selected as a filter while its owner-scoped records,
review assignments, and action controls remain unavailable. This avoids
mistaking newly visible eligible projects for a leaked record or review duty.

When widening a domain query to make an option visible, inspect every caller of
the owning service method, including PDF, export, and protected-delivery paths.
Keep the broader result opt-in at the selector endpoint if other callers require
strict record scope. Pair the positive option test with a valid-record denial
through each protected downstream caller before pushing; a selector fix alone
does not prove that the shared query remains safe for exports.

When several deployment runs list the candidate SHA, match the host log's
`Deployed <sha> from CI run <id>` receipt to the successful push CI. A skipped
deployment listing can carry the newer default-branch SHA. After the receipt,
check public readiness and the frontend asset named in the receipt.

For photo-processing changes, include a synthetic phone JPEG with EXIF
orientation in the variant-generation regression and inspect both display and
thumbnail outputs. A successful upload, stored variant path, or thumbnail URL
does not prove that portrait photos render upright. Run storage and browser
integration checks only against the documented disposable services.

## Learn from each release

Review every release and any failed attempt using the actual CI, deployment and
live verification receipts. Identify failures and checks that could have caught
them earlier. Compare [pipeline timings](../../../docs/OPERATIONS_AND_DEPLOYMENT.md#review-pipeline-time-on-every-release)
with runs that exercised the same checks. Identify the slowest verified job or
step.

For documentation-only policy or terminology requests, trace matching
runtime-script text to an actual guard before changing it. If it is only
informational receipt wording, keep the change in the owning documentation
unless the request explicitly includes that record text. An unmapped change to
`deploy/hostinger-release.sh` conservatively selects all browser specs; check
the selector's mode, reason and `changed_paths`, and preserve the full suite
when that fallback applies.

Turn each reusable lesson into a focused check in this skill or an existing
regression. State when to apply it and how to verify the result. Preserve the
same authorization and required CI coverage. Record release-specific facts in
the owning release notes or runbook. Carry any skill follow-up in the next
planned release.

When adding a business role, search for hard-coded role catalogues and
role-denial matrices across backend tests, not only the independent permission
fixture. Update the `/api/v1/users/roles` exact-set assertion and include the
new role in relevant least-privilege matrices (such as finance and inventory
workflow denials). Run `tests/test_users.py`, `tests/test_permissions.py`, and
the affected domain suites before pushing; this catches stale role lists that
otherwise fail only in a full CI shard.

When a role change affects shared portal navigation, preserve the established
Dashboard home for roles that have a visible Dashboard entry. Use a role's
first authorized workspace only when Dashboard is absent. Verify the Portal
breadcrumb after a recoverable workflow, as well as direct role entry, so a
new role's landing preference does not redirect existing users unexpectedly.

For stream tests that intentionally expire a JWT while the stream is idle,
allow for whole-second JWT expiry precision and request startup before the
first response. Use a short but deterministic expiry that leaves time to open
the stream, and bound the test beyond the stream poll interval. Keep asserting
an initial `200`, a keep-alive, and closure after authorization expires; do not
weaken the authorization check or substitute a mocked stream.

For retried browser multipart uploads, compare parsed fields, target/revision,
idempotency key, filename, and file bytes or digest. Browsers generate a new
multipart boundary per request, so byte-comparing the serialized request body
does not verify retry equivalence. Keep the regression against the real upload
request and assert that retries preserve the server-visible intent.
