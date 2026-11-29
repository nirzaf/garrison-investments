# GARR-85 OPS-01 local evidence and readback specification

Date: 2026-11-29 (Asia/Qatar). Scope: **OPS-01 in the Garrisons 60-finding
queue only**, a local documentation slice. The
[owning register](../HR_COMPLETION_LEDGER.md#60-finding-implementation-closure-register--local-candidate)
remains **`UNVERIFIED_LIVE`**. This handoff locates existing verification entry
points and specifies future evidence; it records no new live observation.

The owner restricts the current release watch to GitHub evidence and prohibits
external access in this assignment. The GitHub results below are supplied
receipts, not remote queries by this loop. No SSH, host, production API, private
service or credential access, authorization request, remote action or Plane
change is permitted. Source runbook instructions do not override this boundary.
The separate active native release thread is outside this assignment.

## Exact known evidence and candidate identity

| Evidence | Exact identity and result | Boundary |
| --- | --- | --- |
| Owner-supplied push CI | [CI `46220601075`](https://github.com/nirzaf/garrison-investments/actions/runs/46220601075), SHA `ab953a46bcb7fa32831af1b400618ba6fa907b44`: all five jobs passed. | Supplied GitHub evidence only; no fresh fetch, job log, attempt or timing read in this loop. The source push gate has five jobs; this does not establish Chrome coverage or cumulative worktree qualification. |
| Owner-supplied deployment receipt | [Deploy production `46221750173`](https://github.com/nirzaf/garrison-investments/actions/runs/46221750173) reported successful for the same full SHA. | A reported workflow/receipt result, not independent current live status. The active host `DEPLOYED` bytes, attempt numbers, UTC, schema, images and current pointer were not supplied or read here. |
| Local revision checkpoint | Mac branch `main`, HEAD `ab953a46bcb7fa32831af1b400618ba6fa907b44`, verified locally. | HEAD does not include the cumulative uncommitted edits. A local ref is not a live or current remote observation. |
| GARR-84 frozen candidate | [GARR-84 OPS-02](GARR-84-OPS-02.md): base `a3698331e041fdc39b1227b0e1c2d1656aee83fe`, 932-file uncommitted payload SHA-256 `3a23de240bf57f1ffa347a78fecffdb922d5c5baab91b9901a42eec84a2f76d6`. Full backend: **2,968 passed / 10 failed / 6 skipped**; Chrome: **100 passed / 1 failed / 1 skipped**. | Recorded full local status **Failed**. These results are retained from its handoff, not rerun here. The independent HR-04 commit `ab953a46…907b44` appeared during that run; neither commit alone represents its cumulative candidate. That local verification loop did not release the candidate, and this loop does not release it. |

The incoming OPS-01 row also contained an undated report of public readiness
HTTP 200 with the database connected. It is retained here as historical reported
evidence, not a fresh observation tied to the supplied SHA or a current health
result.

The five-job push gate in the [CI source](../../.github/workflows/ci.yml)
(`fast-main-v1`) comprises backend lint/types/OpenAPI, frontend
lint/types/unit/build, Compose validation and two backend integration shards.
Chrome shards are selected for pull requests and manual full CI. A successful
five-job receipt for the committed SHA cannot turn GARR-84's failed full local
run into a pass or attest to the uncommitted edits.

## Located source and its limits

These are **repository declarations**, not confirmation of installed host paths,
current topology, deployed code or operator grants. No referenced command,
helper, release launcher or service was invoked.

| Required observation | Located entry point | What it can and cannot establish |
| --- | --- | --- |
| Active release and receipt | [Host bootstrap / active Compose helper](../OPERATIONS_AND_DEPLOYMENT.md#host-bootstrap-and-runner-maintenance) and [post-deploy verification](../OPERATIONS_AND_DEPLOYMENT.md#post-deploy-verification). The documented active receipt is `/opt/garrison-portal/deploy/current/DEPLOYED`; the runbook defines `$release` and `prod`, then uses `cat "$release/DEPLOYED"` and `prod ps --all`. | Reconcile the resolved current release, `SOURCE_COMMIT`, receipt and running services. Do not assume a workflow's historical receipt is still active. Rebind the documented helper after `current` changes; do not guess an SSH host or inspect protected environment/key contents. |
| Live schema versus expected head | [Release source](../../deploy/hostinger-release.sh): `read_live_revision()` reads `SELECT version_num FROM alembic_version`; `image_heads()` obtains Alembic heads from the tested backend image. | Compare the live result, exact image head and receipt. These are internal deployment functions, not a standalone status interface: never execute or source the mutating launcher to obtain readback. A future authorized operator must locate the approved read-only invocation first. |
| Immutable images | [Release source](../../deploy/hostinger-release.sh) compares running `backend`, `celery_worker` and `celery_beat` image IDs using `docker inspect --format '{{.Image}}'` with the candidate backend ID; `DEPLOYED` records backend/frontend image IDs. [Production Compose](../../docker-compose.prod.yml) names the other services. | Record fresh running image IDs and available registry digests, including proxy and required dependencies, against the active release. Source tags/digests and receipt IDs are not live inspection. A locally built image may have no registry digest; record that absence rather than invent one. |
| API/proxy readiness | [Post-deploy verification](../OPERATIONS_AND_DEPLOYMENT.md#post-deploy-verification) documents the portal `/health` and `/health/readiness` reads. [API handlers](../../backend/app/main.py) and [production proxy](../../nginx/nginx.prod.conf) define their behavior. | The source-declared portal origin is `https://portal.garrisons.lk`; it was not contacted. Readiness reports PostgreSQL connectivity only. `/health` explicitly returns Redis `not_checked`. Neither endpoint reports SHA, schema, image, object-store or worker/beat health. |
| Database, Redis, object store | [Technical capabilities](../OPERATIONS_AND_DEPLOYMENT.md#technical-capabilities), [support routes](../../backend/app/api/v1/support.py), [health service](../../backend/app/services/support_health.py): `GET /api/v1/support/health`, requiring an active support session and `health.read`. | The bounded response contains database, Redis and bucket status plus `observed_at`. It preserves normal disclosure audit/session writes; it is not a zero-write probe. Its separate reviewed ingress and grants cannot be inferred from a business account, technical Super Admin label or deployment success. No session/grant was inspected or created. |
| Worker and scheduler | The same [technical guide](../OPERATIONS_AND_DEPLOYMENT.md#technical-capabilities) locates `GET /api/v1/support/monitor/jobs` with `jobs.read`; [monitor implementation](../../backend/app/services/support_monitors.py), [worker heartbeat reader](../../backend/app/tasks/worker_heartbeat.py), [Celery setup](../../backend/app/tasks/celery_app.py) and [production service commands](../../docker-compose.prod.yml) define its evidence. | The monitor projects broker status, worker heartbeat age, bounded job history and configured schedules. It does not report live worker/beat package versions or prove beat execution; configuration and absence of failure events are insufficient. No approved standalone beat/version readback command was located in the scoped guides. |

Static AST inspection of the local migration files found exactly one head,
**`202605310116`**, and no tracked or untracked migration delta against HEAD.
The source chain is
[`202605310114`](../../backend/alembic/versions/202605310114_leave_workflow_indexes.py)
→ [`202605310115`](../../backend/alembic/versions/202605310115_leave_notification_superseded.py)
→ [`202605310116`](../../backend/alembic/versions/202605310116_notification_email_outbox.py).
`202605310114` is the task's reference baseline, not an observed current live
revision. `202605310116` is the current source expectation for this checkout,
not proof that production migrated. Recompute the actual single image head
for any later authorized candidate; never reuse either number as live evidence.
The [backend dependency pin](../../backend/requirements.txt) is Celery `5.7.0`;
that pin also does not establish a running worker or beat version.

## Future readback checklist — unexecuted

This is an evidence specification, not a new API or execution authorization.
Leave every live item `UNVERIFIED_LIVE` until independently observed. Use only
the existing approved read-only transport and least-privilege interfaces after
the applicable owner separately authorizes their exact scope. Keep real receipts
in the approved restricted evidence store; retain only sanitized references here.

- [ ] Bind each observation to UTC, authorized operator/evidence reference and
  the exact release SHA. Confirm the approved target from current authoritative
  configuration without disclosing credentials or guessing host/path/commands.
  Take one set for the then-active release and a separate set for any subsequent
  authorized candidate; do not overwrite the earlier point-in-time evidence.
- [ ] Independently resolve the active release pointer and read its original
  `DEPLOYED` receipt and `SOURCE_COMMIT`. Match `Status`, full `Commit`, `CI run`,
  `CI attempt`, `Deploy run`, `Deploy attempt`, UTC and asset/service-worker
  hashes with the exact authorized release and GitHub receipt. Record a mismatch
  or superseding release explicitly. A retry may leave the old receipt intact.
- [ ] Obtain read-only Alembic current revision(s), exact running/candidate image
  head(s), receipt schema heads and migration outcome/before/after fields when
  present. Require the actual single expected head; record baseline 114 versus
  source 116 without treating either as a measured live result. Reading status
  must not run upgrades, downgrades, repairs or the release entrypoint.
- [ ] Read immutable running image IDs and available digests for backend,
  worker, beat, proxy, PostgreSQL, Redis and object storage; reconcile the
  frontend build image and served asset hashes with the receipt. Locate actual
  service/container identities first. Do not equate tags or configuration with
  observed containers.
- [ ] Exercise the documented API/proxy health and readiness reads through the
  approved origin, capturing UTC, HTTP status and bounded response. Obtain
  distinct authorized PostgreSQL, Redis and object-store observations with
  timestamps. Preserve existing audit behavior and concealment; do not create
  test objects, change data, widen grants or disable security for health evidence.
- [ ] Independently establish worker and beat container/process status, image
  identity and running Celery versions. Pair worker heartbeat freshness with
  bounded scheduler startup/continuity and job-history evidence via a separately
  located, approved read-only interface. A configured beat schedule, container
  existence, worker heartbeat or image match alone does not prove beat health.
  No test task, email, policy job, scheduler restart or heartbeat write is needed
  or authorized as a probe.
- [ ] Reconcile SHA/schema/images/health/worker observations with the release
  receipt in the same observation window. Record stale, unavailable or missing
  components individually as `UNVERIFIED_LIVE`; never close OPS-01 from workflow
  green, static source inspection or GARR-84's disposable-service results.

## Missing authority and separately authorized release

This assignment grants local evidence/documentation work only. It supplies no
authority for host or production reads, private service probes, credential
access, new support grants, release or remote actions. Current readback is
therefore intentionally unexecuted. This loop does not request that authority.
The smallest future dependency is separately scoped owner authorization for an
existing read-only interface/operator, with approved target and evidence custody;
the worker/beat version and beat-health interface still needs to be located.

If the owner separately requests a release later, follow the existing
[fast beta path](../OPERATIONS_AND_DEPLOYMENT.md#fast-beta-release-path) and
[beta policy](../BETA_RELEASE_POLICY.md#routine-beta-release) for that new exact
main candidate: successful push-triggered CI, supported forward schema path,
compatibility and required image/readiness/incident checks. Status-only authority
does not authorize release. Preserve technical safety checks and audit retention;
stateful/destructive operations retain their maintenance requirements. The
[post-release ledger](../POST_RELEASE_ACTIONS.md#operational-and-final-acceptance-gates)
is optional formal acceptance and is not a substitute for technical readback.
Nothing here changes or directs the separate active release thread.

## Timing review and local verification

The [pipeline timing procedure](../OPERATIONS_AND_DEPLOYMENT.md#review-pipeline-time-on-every-release)
requires exact-run queue, CI/job/step, cache, total runner, deployment/migration
and push-to-healthy measurements with comparable coverage. The supplied run IDs
and conclusions contain no such timestamps or durations. Those measurements
remain unavailable in this slice; no GitHub refresh, performance improvement or
demonstrated redundant work is claimed. GARR-84's Mac timings belong to its
failed frozen candidate and are not timings for these GitHub runs. No workflow
or check is changed or disabled. Obtain exact-run timings in a separately
authorized evidence review before considering an optimization.

**Status: `Verified` for this local evidence/specification slice only. OPS-01
live acceptance remains `UNVERIFIED_LIVE`.**

- Markdown checks passed for all 27 relative links/anchors in this handoff,
  all 264 in the owning ledger, and the one changed register-row link. External
  URLs were not fetched. No missing relative target or anchor was found.
- Scoped tracked `git diff --check` and the new handoff's no-index whitespace
  check emitted no diagnostics. The latter's difference exit is expected for
  a new file; it is not a failed whitespace assertion.
- Preservation checks passed: the ledger differs from capture by exactly the
  OPS-01 row replacement, all 20 other incoming modified/untracked files match
  their captured hashes, branch `main`, HEAD and index are unchanged, and the
  only new path from this task is this handoff.
- Private local receipts are under `/private/tmp/garr85-ops01-vo5wkojh/`:
  `baseline.json`, `documentation-checks.json`, `diff-checks.json` and
  `preservation.json`. They are local evidence, not production receipts.

No application, browser, runtime or live test was run for this documentation-only
slice. Existing application edits and test failures remain owned by their
original tasks. No branch, staging, commit, remote write, runtime/configuration
change or action on the separate native release thread was performed.
