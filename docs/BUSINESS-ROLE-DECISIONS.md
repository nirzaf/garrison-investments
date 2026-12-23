# Business role policy decisions

This record separates the source checkbox matrix from action and data-scope rules
that the matrix does not define. The source-backed matrix and hashes are in
[`backend/tests/business_role_matrix.json`](../backend/tests/business_role_matrix.json).
The record is a working beta policy reference; formal acceptance status is not
a universal deployment gate. Authorization ambiguities that affect the
candidate remain technical issues under the [beta release policy](BETA_RELEASE_POLICY.md).

## Decision register

| ID | Topic | Current record | Release effect |
| --- | --- | --- | --- |
| D01 | Replace legacy role catalogue | **Directed by the user:** retire the eight legacy roles, including `admin`, and use the source matrix's ten-role set and sixteen standard permissions. That source set included `hr_executive`; later migration `202605310011` retired that role. The current application catalogue has ten business roles and 39 permission keys (18 standard plus 21 HR). HR Executive uses the distinct key `hr_executive_reader` and originally received the four owner-authorized standard grants from column J; see D11 for the report-access change. | The role replacement is implemented in application code. This records source-decision lineage; it is not production account-migration approval. See [current roles](ROLES_AND_PERMISSIONS.md) and [the HR Executive retirement migration](../backend/alembic/versions/202605310011_retire_hr_executive.py). |
| D02 | Report authoring without `reports:view` | Proposed source-aligned behavior: submitters can access only their own drafts and permitted evidence. | Implement narrowly and verify affected authorization behavior; any formal business acceptance is optional beta follow-up. |
| D03 | Project scope and initial commercial setup | Proposed: Managing Director and Operations Director have company resource scope; Group/MEP Project Managers are membership-scoped; initial priced project setup remains director-only. | No company-wide scope for dashboard-only roles. Business confirmation remains pending. |
| D04 | Company and private document scope | Proposed: company-wide director scope; other roles need active project membership. Unclassified evidence remains restricted until reviewed; it requires `financial:view` even for its depositor. Explicitly declared operational evidence uses existing resource scope. Financial evidence requires `financial:view`. | Do not broaden null-project document access. Classification review is implemented, but business confirmation of company/private scope remains pending. |
| D05 | User administration ceilings | Directors approve and apply account changes. HR Managers request changes through the HR workflow and may review requests prepared by a different HR Manager. | Preserve one usable director account and prohibit self-role elevation. HR Manager retains operational HR authority. HR Executive holds the [scoped read grants](HR_WORKFORCE.md#hr-executive-scope-and-proposed-hr-tasks). |
| D06 | Financial confidentiality | PDF gap-closure implementation decision. Managing Director and Operations Director retain company-wide financial reads. Group Project Manager receives `financial:view` for assigned projects only. Withheld amounts are null. | Company-wide financial tools, budget edits and priced BOQ maintenance remain director-only. Invoice and payment writes remain unavailable. This decision does not amend the historical checkbox source or record formal business acceptance. |
| D07 | Operations without a permission key | No implied grants for finance writes, generic overrides, special backdating, purge/configuration, or non-report decisions. | Deny/remove unsupported operations. Business confirmation remains pending. |
| D08 | Separation of duties | Proposed: no submitter self-approval; no override bypass. | Enforce in workflow services. Business confirmation remains pending. |
| D09 | Company dashboard versus resource details | Proposed: company aggregates for directors, HR Manager, and Administrative Executive; each underlying project/report/document/finance endpoint keeps its own grant and scope. | Aggregate access cannot imply record detail or finance access. Business confirmation remains pending. |
| D10 | Account UUID mapping and production cutover | No UUID mapping or signed account manifest is present in this repository change. | A reviewed complete manifest, rehearsal, recovery evidence, and separate production authorization are required before data changes. |
| D11 | HR Executive site-report access | PDF §10 supersedes the D01 site-report grant. Retain `hr_executive_reader` with exactly `users:read`, `dashboard:scoped`, and `documents:view`; withhold `reports:view`. Dashboard and document resource scope still require project membership. | Owner sign-off remains pending (`BLOCKED_POLICY`). Approved HR identity mapping is unavailable; actual account verification is `BLOCKED_AUTHORIZATION` under this task's synthetic-only boundary. See [CFG-13 receipts](#cfg-13-local-verification-28-november-2026). |
| D12 | Optional material director approval thresholds | Operations Director and Managing Director stages use their independently configured cost thresholds. The required stages are fixed when each submission is created. | Management-approved production values are pending. Both settings default to disabled. See [CFG-11 local verification](#cfg-11-local-verification-28-november-2026). |
| D13 | Leave approval and employee celebrations | **User-provided HR requirement (2026-11-25):** the current direct supervisor makes the final leave decision; HR can see requests and is the fallback approver when the supervisor is unavailable. Send portal and email notifications. Show birthdays for seven days and work anniversaries for 30 days with completed service years. | Implemented through the existing scoped manager review and HR leave permissions; no role grants changed. Exact second-year annual brackets and the seven-day-block basis require HR-entered reviewed values. Sick/maternity rules and employee opening balances require HR data and review before policy activation. |
| D14 | Group Project Manager operational extension | The user authorized Group Project Manager to retain its existing capabilities and cover the MEP Project Manager's workflows. Its 13 grants are the MEP role's 12 plus assigned-project `financial:view`. The newly added grant is `suppliers:manage`. New technical review assignments prefer eligible project-assigned MEP Project Managers and fall back to eligible Group Project Managers. | Pending reviewer assignments and historical decisions are retained. Engineer and manager stages of one material submission require different people. Project scope, priced setup, and financial write restrictions remain in force. See [role permissions](ROLES_AND_PERMISSIONS.md). |

## Provenance and limits

The [role parity remediation](role-parity-audit.md) records the later local
implementation contract, its nine decisions, and the separately confirmed
Quantity Surveyor material-request action. It retains this historical register
and the independent source fixture.

The input guideline records source hashes `14908d4dd6137a7fec539f384cbdbf75604575d94369f445ae87a6da1bc4fdcc`
and `facb5c27a718eeeec8ab9329444f3f9681bc11c2b9f7b9bd47c7a381caad6a3b` and an
original review status of **Pending review**. D01 is separately recorded as the
user-directed role replacement. This file does not fill the HTML reviewer or
approval fields and does not identify database accounts by job title or name.

The independent test fixture preserves the original matrix HTML header line and
worksheet coordinates: role/person rows 4–5, decision rows 6–21, review row 22,
and guide rows 5–20 plus 22. The fixture’s person labels are source references,
not verified identities for account assignment.

The D02–D10 entries are implementation proposals, not signed business decisions.
No production account, permission, database, or deployment change is authorized
by this record.

## CFG-11 local verification, 28 November 2026

**Local behavior: Verified on synthetic fixtures. Policy: BLOCKED_POLICY.**
Local and connector-observed remote `main` were
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`; the local Alembic head was
`202605310116`. The 33 pre-existing modified/untracked files were preserved.
The current material implementation was inspected against reference commit
`7203f00f0bf504d563d63b6090c848b8da51a5e0`; no application defect was reproduced.

The checked repository decision register, scope/runbook, configuration examples,
acceptance templates, and targeted repository issue searches did not provide an
approved independent Operations Director/Managing Director pair with currency,
applicability and effective policy. The historical generic
`material_approval_threshold` and its observed values do not approve either
director setting. No amounts or effective scope have been inferred. Both
director settings remain disabled by default; neither key was present in the
local root environment file. No configuration or approval policy was changed.

The focused PostgreSQL 19 run passed **43 tests with no skips**: the settings
validation case and 18 boundary cases in [approval tests](../backend/tests/test_approvals.py),
22 [material stage sequences](../backend/tests/test_inventory.py), and the two
material accounting/unknown-valuation cases in the existing
[reconciliation tests](../backend/tests/test_inventory_reservation_report.py).
These verify inclusive `total >= threshold` boundaries, disabled/Operations-only/
MD-only/both combinations, unknown valuation requiring every enabled stage, and
frozen submitted stages despite later fixture-setting changes. Corrections use
the changed settings for a new revision while retaining the prior submission and
decisions unchanged. All amounts used in these tests are synthetic fixtures.
Focused Ruff and mypy checks passed. Fresh migration of the disposable fixture
to `202605310116` passed; no migration or API contract change was needed.
The optional Ruff formatting check reported two pre-existing formatting hunks
also present at `HEAD`; those unrelated lines were retained.

Real historical request reconciliation remains **BLOCKED_AUTHORIZATION** under
this task's synthetic-only boundary; the existing
[read-only report](OPERATIONS_AND_DEPLOYMENT.md#data-checks-and-repairs) was
verified only through synthetic regression cases. No real records were accessed,
and CFG-11 is not closed by this local evidence. Browser testing was not required
for this tests/documentation-only change. No activation, grants, publication or
deployment occurred.


## CFG-12 local verification, 28 November 2026

**GARR-62: BLOCKED_POLICY. Existing boundaries: Verified with synthetic fixtures.**
SO-05 is context for this finding; no additional category was assigned or enabled.
The signed/approved category-specific decision and fulfillment matrix was not
provided in the authorized sources checked. The existing checkbox fixture's
`Pending review` provenance and D02–D10 implementation proposals are not that
matrix. Repository issue searches for `CFG-12`, `GARR-62`, `approval matrix`, and
`additional request` each returned zero results through the GitHub connector.
This does not establish the contents of unprovided private approval evidence.

### Required policy inputs

Supply one approved, versioned matrix covering every additional category to be
enabled. Keep the actual evidence private; record its approved reference and
exact digest through the current policy mechanism. All of these inputs remain
required; the table supplies no policy values or approval:

| Input | Exact information required from the authorized policy owner |
| --- | --- |
| Approval provenance | Source reference, version/revision and exact digest; approving authority and recorded approval; effective dates and applicability. |
| Category and owner | Exact category/request-type identifier, owning entity and owning service/route; permitted initial and terminal states. |
| Submission | Eligible submitter roles and account/employee linkage, subject/maker identities, required evidence and valid submission states. |
| Scope | Company/project/record scope for submit, read, decide, delegate, cancel and fulfill; current membership and active-account requirements. |
| Ordered stages | Every required stage in order, eligible reviewer and assignment criteria, stage prerequisites, and the stages/scope frozen per submission revision. |
| Thresholds | Exact values, currency, comparison/inclusive boundaries, applicability, and unknown-valuation behavior, or explicit approval that thresholds do not apply. No CFG-11 values are inferred here. |
| Independence and delegation | Eligible substitutes and scope; submitter/subject/maker and prior-stage exclusions; current-role checks, unavailable-reviewer behavior and who can authorize reassignment. |
| Decision transitions | Exact approve/reject/return/cancel transitions, authorized actors, mandatory reasons, correction/new-revision behavior and treatment of prior decisions. |
| Fulfillment | Authorized processor, allowed operation/state, and the complete set of matching independent decisions on the frozen current revision required before fulfillment. |
| Replay and existing work | Duplicate/stale-revision handling, cancellation after fulfillment/stock activity, historical/open-request disposition, audit receipts and portal/email recipients/events. |

D07/D08 remain unchanged. A title, checkbox grant, legacy approver/delegate
assignment, or technical Super Admin account does not authorize a new category,
generic override, invoice decision, payment or other financial write.

### Verified current limits

| Current category/path | Observed limit retained |
| --- | --- |
| Generic creation | Public creation of `material_request`, `daily_report`, `document`, and `invoice` is denied with `APPROVAL_TYPE_FORBIDDEN`. Unapproved category fixtures, including legacy `payment` and `project_change`, are denied even with the internal-creation flag. |
| Material requests | Existing project scope, independent engineer/manager decisions, frozen optional director stages and submission revisions remain in force. Return/correction, stale decisions, reservation/issue gates, cancellation and replay are exercised through existing synthetic regressions. No threshold or workflow was changed. |
| Official daily reports and documents | Existing owning services retain their decision paths. Eligible inbox recipients cannot approve, reject, return or delegate around them: `APPROVAL_REQUIRES_OWNING_WORKFLOW` (409). Owning-workflow approval/rejection, versioning, self-decision/override denial and scope regressions passed. |
| Invoice/payment writes | Invoice creation, edits, attachments and payment writes remain denied across all ten business roles. Seeded invoice approval recipient fields grant no generic decision/delegation/override authority. Technical Super Admin is rejected as `INVALID_ROLE` by business project scoping. |

### Local execution receipts

- Existing Mac `main` and connector-observed remote `main`:
  `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Reference baseline:
  `7203f00f0bf504d563d63b6090c848b8da51a5e0`. Current approval, finance and
  document services are unchanged from that reference; current inventory/report
  code was inspected, including the intervening `7175a69` changes.
- Single repository Alembic head and freshly migrated disposable database:
  `202605310116`; PostgreSQL `19.0`, database `garrison_cfg12_test`.
- **200 passed, zero failed/errors/skips** in **4.76 s**:
  [new defensive service checks](../backend/tests/test_cfg12_approval_boundaries.py).
  These use rollback transactions and compare stored approvals, invoices,
  payments, stock movements, notifications, outbox and audit rows before/after
  denied operations. Both self-submitted and independent historical assignments
  are tested across the ten business roles and the separate technical role.
- **71 passed, zero failed/errors/skips** in **30.18 s**: existing approval and
  delegation suites plus focused inventory scoping/stages/fulfillment/replay,
  finance denial, document versioning and official-report decision regressions.
  The existing CFG-11 tests were executed without edits.
- **4 passed, zero failed/errors/skips** in **6.82 s**: existing foreign-project
  and company-document read/approval boundaries, independent document decisions,
  finalized-version replay denial and dashboard-only report/evidence restrictions.
  Total: **275 passed**, scoped to these local synthetic checks.
- Focused Ruff lint/format and mypy passed for the added test module. The first
  run's eight technical-role expectation mismatches were corrected to assert
  the existing earlier `INVALID_ROLE` denial; no application defect was found.
  The runner emitted a pytest assertion-rewrite warning for already-imported
  `anyio`; it did not skip tests or change their results.
- Exact command, initial-file SHA-256, service ID/loopback endpoint, migration,
  source-search, stdout and JUnit receipts are retained locally at
  `/private/tmp/garr62-cfg12-20261128T044738Z`. Successful JUnit SHA-256 values:
  `cfg12-boundaries.xml` =
  `db80a4b252282adbf07ef444ad4d021393f8f1cae0d5387cf0d0ccb8177c31e2`;
  `current-category-regressions.xml` =
  `a1ddaa3c24cc559b7a904c680ce8a9d43d2aa3132f931b719a7c177d04a1b39d`;
  `current-category-scope.xml` =
  `70a7628f22d7f5deb9c48cebac6c5877223591347b2ac7fe0ee4ecf621c586c1`.

The starting 36 dirty files were preserved; this task adds one test module and
only this section and the CFG-12 ledger cross-reference to existing dirty docs.
No runtime, schema, contract, permission, configuration or UI change was needed.
Browser testing does not apply to this tests/documentation-only change. Only
task-owned synthetic services were used, with outbound mail and task publication
blocked and no worker/beat started. All three fixture containers were stopped
after verifying their task labels and loopback bindings.
`LOG_PURGE_ENABLED=false` was retained. No
actual policy/account activation, real-record access, sending, commit, extra
branch/worktree, push, merge or deployment occurred. CFG-12 remains
**BLOCKED_POLICY** until the approved inputs above are available; these local
receipts do not close the business acceptance gate or independently close SO-05.

## CFG-13 local verification, 28 November 2026

**GARR-63: Partially Verified. CFG-13 remains BLOCKED_POLICY.** Only CFG-13
was reconciled in this iteration; the other 59 finding dispositions, including
CFG-12, remain unchanged. Existing behavior passed isolated synthetic tests.
No application defect was reproduced, so no runtime, permission, migration,
API/schema, generated-contract or UI change was needed.

### Decision evidence and open gates

The actual D11 entry still had **Owner sign-off pending** when inspected. Its
reference to PDF §10 records the report-access restriction; it is not an exact
owner acceptance receipt. The checked decision register, roles guide, HR guide,
completion ledger, accepted scope and historical role-cutover guide did not
provide an authorized D11 acceptance or an HR-approved account mapping. This
finding is limited to those repository sources and evidence supplied for this
task. No private roster, account directory or real employee record was opened.

The independent [source fixture](../backend/tests/business_role_matrix.json)
retains its historical `hr_executive` column and four source selections,
including `reports:view`, with review status **Pending review**. Its source
hashes and coordinates remain intact. The [effective permission tests](../backend/tests/test_permissions.py)
apply D11 to the distinct current key `hr_executive_reader` and remove
`reports:view`. Source person labels and successful fixture tests establish
neither account identity nor owner acceptance. Neither the retired
`hr_executive` key nor legacy `admin` was restored.

| Gate | Status and required evidence |
| --- | --- |
| Exact D11 owner acceptance | `BLOCKED_POLICY`: an authorized decision explicitly accepting the retained role key, three grants, report denial and resource scope, with decision reference, revision, approving authority, date and applicability. Keep the approved evidence private and retain its exact digest/reference through the current evidence mechanism. No acceptance was inferred or recorded. |
| HR-reviewed identity mapping | `BLOCKED_POLICY`: restricted HR evidence binding the intended person/employee to the exact current account UUID, retained role and approved project scope, with source revision and HR verification. Job titles, source labels and synthetic UUIDs cannot supply that mapping. No names or account identifiers were added here. |
| Actual current-account verification | `BLOCKED_AUTHORIZATION`: live account/roster access and reassignment were explicitly excluded. No actual account, active state, role assignment or project membership was inspected or changed. Any later environment readback needs separate authorization; this record grants no role or access. |

### Retained behavior verified locally

The existing [reader scope regression](../backend/tests/test_scope_authorization.py)
exercised normal synthetic password/OTP authentication and confirmed exactly
`users:read`, `dashboard:scoped`, and `documents:view`. Directory reads succeed;
the dashboard has zero active projects before synthetic membership and exactly
one assigned active project afterward. Assigned operational document detail is
readable; foreign-project and company-document downloads return 404.

Report listing returns 403, report detail/PDF and report-photo download remain
denied, and dashboard recent report activity remains empty. HR employee,
private HR document, payroll and audit endpoints, report approval and user
creation remain forbidden. The accompanying permission tests preserve the ten
business roles, frontend/backend fixture parity, navigation gates, rejection of
retired roles and the separate technical Super Admin. Additional existing
scope regressions cover document read paths, company-document concealment,
dashboard-only report/evidence denial and revoked/disabled account access.
These are synthetic technical results, not HR mapping or business acceptance.

### Exact local receipts

- Existing Mac branch: `main`. Local HEAD, cached `origin/main` and
  GitHub-connector-observed remote `main`:
  `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. The supplied reference
  `7203f00f0bf504d563d63b6090c848b8da51a5e0` is ten commits behind. The role
  permissions, independent matrix, frontend role fixture and D11 record were
  unchanged from that reference before this documentation clarification.
  Report/dashboard changes since the reference were inspected. Shell
  `git ls-remote` could not resolve GitHub; the authorized connector supplied
  the current remote SHA without changing any Git reference.
- Single source Alembic head and fresh synthetic database: `202605310116`.
  PostgreSQL `19.0`; dedicated new database
  `garr63_cfg13_test_20261128_prfp9slr`, with zero users before tests.
  Only the identified loopback synthetic services were used: PostgreSQL
  `127.0.0.1:32768`, Redis `127.0.0.1:32769/15` and object storage
  `127.0.0.1:32770`, with bucket `garr63-cfg13-prfp9slr`. The harness disabled
  environment-file loading, used test settings and loopback-only mail, and
  loaded no external mail credentials. No worker or Beat process was started;
  no existing database, bucket, Redis store, container or volume was reset.
- **46 passed, zero failures/errors/skips, in 12.41 seconds**: 39 permission
  cases, five existing scope regressions and two OpenAPI contract tests.
  One hard-coded source-label roster test was intentionally deselected; it
  cannot verify actual HR account mapping. The exact invocation is
  `backend/.venv/bin/python /private/tmp/garr63-cfg13-prfp9slr/run_focused.py`;
  `focused-receipt.json` records every pytest selector and the isolation settings.
  JUnit SHA-256: `de5ecefba00258a15812bc900ae5081e48a12b6cb785a8ac5c857f7395252256`.
- Local receipt directory: `/private/tmp/garr63-cfg13-prfp9slr`.
  It contains `manifest.before.json`, the initial status/diff and guide copies,
  `remote-main-receipt.json`, `policy-source-search.txt`,
  `protected-source-hashes.before.json`, `migrations.log`, `focused.log`,
  `focused.xml` and `focused-receipt.json`. Synthetic database/storage are
  retained; no destructive cleanup was performed.
- Preservation checks confirm 35 initial dirty paths remain byte-identical;
  the two extended guides retain all peer text, including CFG-12. All 556
  protected application/migration/frontend/fixture files retain their hashes.
  Exactly one of the 60 finding rows changed: CFG-13. All 96 relative Markdown
  links/anchors in the two guides and `git diff --check` passed. The exact
  comparison is in `preservation-and-links.json` and the per-guide `.task.diff`
  files in the receipt directory.

All 37 pre-existing dirty paths were checkpointed before editing. This task
only clarifies D11, adds this section and updates the CFG-13 register row in
the already-dirty completion ledger. CFG-11/CFG-12 sections and all application,
fixture and contract contents were preserved. The Graphify query returned
unrelated report nodes; executable sources were inspected directly. With no
code change, no graph update or browser verification was required. No real
records or actual grants/reassignments were accessed or changed. No new
branch/worktree, commit, push, merge or deployment occurred. The harness used
`LOG_PURGE_ENABLED=false`; application defaults and environment files were
unchanged.

## Site workflow role mapping

The PDF gap-closure specification retains the ten business-role keys. A
project-assigned MEP Project Manager is preferred as Site Engineer for the
specified workflows. An eligible project-assigned Group Project Manager may
serve when an eligible MEP Project Manager is unavailable under D14. The Quantity Surveyor is the Site QS. Both supervisor roles
are eligible for site submissions within their project assignments. Secondary
site-attendance checking belongs to HR Manager. HR Manager no longer has
site-report read or approval grants. These are implementation decisions for
the specified flows, with no change to the historical checkbox source.

The project-wise site progress workflow requires an assigned, active Group
Project Manager for new submissions with completed quantities or areas. The
assigned Quantity Surveyor verifies first and can only open one assigned project
at a time. The final reviewer can confirm, return, or reject. An existing
submission snapshot keeps its original assignment. New progress without a QS
stage, inventory registration, materials, and attendance retain their existing
reviewer rules under D14. The workflow adds no permissions to the role catalogue.

A material request has two versions. The submitted requirements and both
decisions share `submission_revision`. A correction creates a new submission
and restarts engineer and Group Project Manager review. The operational
`revision` protects stock commands against stale writes. Reservation and
issue can advance that value while the current approval remains effective.
Users must release reservations or use an authorized stock correction before
amending requests affected by stock activity. Historical decisions remain visible.

Progress, inventory registration, and site attendance retain their respective
submission history. QS and technical confirmation are distinct, and a site
attendance entry needs both the technical decision and the subsequent HR check
before it can enter payroll preparation.

## HR workforce scope

The HR implementation changes the earlier role-only D05 behavior for HR Manager.
Direct platform user mutations remain with the two directors. HR uses the
reviewed account handoff, and generic audit and project-document grants are
separate from the HR workspace. See [HR and workforce](HR_WORKFORCE.md).

## CFG-14 local verification, 28 November 2026

**GARR-64: Partially Verified. CFG-14 remains BLOCKED_POLICY.** This iteration
independently tested the existing classification and retain-only controls.
SO-04 was context only; its workflow and finding disposition were not changed.
No application defect was reproduced. The only engineering addition is
[focused synthetic regression coverage](../backend/tests/test_cfg14_evidence_boundaries.py).
No runtime, permission, migration, API/schema, generated-contract or UI change
was needed.

### Approval evidence and remaining gates

The checked sources were this decision register, the [access guide](ROLES_AND_PERMISSIONS.md#evidence-classification-and-confidentiality),
[audit retention guide](LOGGING_AND_REMOTE_CLI.md#audit-retention),
[operations runbook](OPERATIONS_AND_DEPLOYMENT.md#data-checks-and-repairs),
[post-release decision register](POST_RELEASE_ACTIONS.md#six-owner-decisions),
and the existing unsigned [decision](templates/release-closure/decision_records.json)
and [approval](templates/release-closure/approval.json) templates. Source hashes
and the inspected template fields are in `policy-source-receipt.json` below.
No actual evidence, employee/account roster, private policy artifact store or
production configuration was opened.

D04 still records proposed company/private scope with business confirmation
pending. The post-release guide records owner direction to retain audit data;
it also explicitly leaves the signed policy, class definitions, inventory and
runtime proof outstanding. The D-28 template's revision, approval reference,
approval date, policy ID, mode, classes, unknown disposition, hold decision and
policy reference remain null. The approval template has no approver, authority,
subject digest or approval artifact. These are templates and historical guide
statements, not authenticated approval evidence for CFG-14 or current runtime
readback. No exact-scope approval was supplied or found in these checked sources.

| Gate | Status and missing evidence |
| --- | --- |
| Evidence reviewer responsibilities | `BLOCKED_POLICY`: authorized acceptance of the eligible director duties, uploader independence, project/company scope, current classification/version checks, reason and manual content review responsibilities. Record the decision reference, revision, approving authority, date, applicability and exact private evidence digest through the existing approval mechanism. Role eligibility and synthetic actors do not assign an actual reviewer or establish approval. |
| Evidence retention and holds | `BLOCKED_POLICY`: records-owner approval covering retained document versions, media/originals, audit records and their respective retention/hold responsibilities, including the explicit hold decision, unknown-record disposition, policy ID/revision, reference and digest. Audit hot/archive ages, object/backup lifecycles and the audit-policy parser do not establish approved document/media retention periods. No duration or no-hold decision was invented. A policy requiring holds is refused by the existing loader because the reviewed hold schema is unavailable. |
| Actual evidence review and deployed verification | `BLOCKED_AUTHORIZATION`: actual records, current reviewer/account eligibility, project membership, deployed retention settings and hold inventory were outside this synthetic-only authorization and were not inspected. Approved policy and separate authority are required before a real review/apply. No reviewer assignment, disposition, reclassification, purge, policy installation or activation was performed. |

### Existing controls verified on synthetic fixtures

The new tests independently expect only Managing Director and Operations
Director to pass reviewer eligibility, and deny their own uploads. The other
eight business roles, technical Super Admin, retired `admin` and an unknown
role cannot review. Unsupported roles retain `403 INVALID_ROLE`; other
reviewer denials retain `403 PERMISSION_DENIED`. No grants were added.

Authenticated API tests use normal synthetic password/OTP login. Assigned
operational metadata succeeds with `Cache-Control: no-store`. Foreign-project
and company-document detail/downloads and attached-photo downloads return
404 for project-scoped readers, including Group Project Manager with
`financial:view`. Lists include only the actor's assigned, classification-eligible
documents. Uploader status does not grant restricted read access.

Fresh fixtures confirm the database defaults for document, version and photo
are `unclassified`. Operational parents with a retained superseded, soft-deleted
unclassified or financial version remain restricted. Non-financial readers
receive 404 for parent metadata, current/historical version downloads and
attached-photo metadata, originals and thumbnails; history-ID filters omit
the restricted documents and photos. An assigned financial reader can inspect
the retained version metadata. No signed object URL was issued by these tests.
Existing URLs outside this run were not inspected or revoked.

Both classification routes recheck uploader independence, director eligibility,
resource scope and expected update timestamp. Self/non-director attempts are
denied; stale director attempts return `409 EVIDENCE_CLASSIFICATION_CONFLICT`.
Independent director attempts to downgrade a financial parent, retained
financial version or its attached media return
`422 EVIDENCE_CLASSIFICATION_INVALID`. These are rejected synthetic attempts;
no successful classification review or content approval was executed.

With `LOG_PURGE_ENABLED=false`, the purge method returns zero before policy
loading or database execution. Expired synthetic archived audit rows remain
present. The policy loader rejects a wrong digest and a hold-requiring fixture;
unknown records keep their existing deadline or null, and a longer existing
deadline is preserved. Synthetic JSON is parser input only, not an approved or
activated policy. Fixture teardown checks every seeded parent/photo
classification and update timestamp, retained version classification/path/deletion
marker, and archived audit retention fields remain unchanged, with no
classification-review audit event. No retention extension, archive task or purge
write was executed.

### Exact local receipts

- Workspace: existing Mac `main`, checkpointed at
  `2026-11-28T07:25:14.400442+00:00`. Local HEAD, cached `origin/main` and
  authorized GitHub-connector remote `main` all matched
  `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. The supplied
  `7203f00f0bf504d563d63b6090c848b8da51a5e0` reference is ten commits behind.
  The classification/document/photo/audit-policy/audit services are unchanged
  from that reference. Alembic 115/116 are existing notification migrations;
  the actual single source and fresh database head is `202605310116`.
- Fresh PostgreSQL `19.0` database:
  `garr64_cfg14_test_20261128_87bv1euf`, zero users after migration before the
  first test. Loopback test services: PostgreSQL `127.0.0.1:32768`, Redis
  `127.0.0.1:32769/13` without flush, object endpoint `127.0.0.1:32770` with
  isolated bucket name `garr64-cfg14-87bv1euf` (no objects uploaded). The harness
  clears inherited service credentials, disables environment-file loading,
  uses test settings and loopback-only SMTP `127.0.0.1:1`, and starts no worker
  or Beat. No existing database, bucket, container or volume was reset.
- **42 passed, zero failures/errors/skips, in 5.33 seconds** (5.554 seconds
  around pytest): 40 new CFG-14 cases and two existing OpenAPI contract cases.
  Exact invocation:
  `backend/.venv/bin/python /private/tmp/garr64-cfg14-87bv1euf/run_focused.py --tests-only`.
  The initial invocation without `--tests-only` created and migrated the fresh
  database. The first run had 38 passes and four incorrect test expectations
  for unsupported-role exception types. Correcting only those expectations
  preserved the existing `INVALID_ROLE` contract. Both attempts are retained;
  no fixtures were deleted for the rerun.
- Final JUnit SHA-256:
  `40cdac725dcd07299d3ea8674ae8b168c3197e9fd03314692c8cc292469c094c`.
  Final test-file SHA-256:
  `b1b60fe7468ce5aa487a8299372a5102dfb9225a536e973ee5e01af45c9ebb19`.
  Ruff check passed for the new tests and five reviewed services; Ruff format
  check passed for the new tests. Mypy passed for
  `app/services/{evidence_classification,audit_retention_policy,document_service,photo_service,audit_service}.py`.
  The OpenAPI checks compare the current dirty contract to the application;
  no contract was regenerated. No UI changed, so no browser/build run was needed.
- Receipt directory: `/private/tmp/garr64-cfg14-87bv1euf`. It contains
  `baseline.json`, `tracked-hashes.before.json`, `status.before.txt`, initial
  guide copies, `findings.before.txt`, `remote-main-receipt.json`,
  `reference-history.txt`, `reference-scope-diff.txt`, `policy-source-receipt.json`,
  `database-created.json`, `database-initial.json`, `migrations.log`,
  `run_focused.py`, `focused.log`, `focused.xml`, `focused-receipt.json`, and
  the preserved `attempt-1.*` outputs. `static-checks.json` stores each exact
  lint/format/typing command and result. `synthetic-readback.json` records a
  final read-only counts check: zero classification-review events and all ten
  expired synthetic archived audit fixtures retained across both runs.
- Graphify query succeeded but returned broad audit/evidence nodes; the
  executable services were inspected directly. `graphify update .` completed
  in AST-only mode: 10,816 nodes and 140,990 edges, with HTML skipped by its
  existing size limit. `graphify-update-receipt.json` records the ignored cache
  update; no tracked generated artifact was added or changed.
- `preservation-and-links.json` verifies 35 pre-existing dirty paths are
  byte-identical, the original decision guide is an unchanged prefix, and
  only the CFG-14 row changed in the ledger. All 899 other tracked paths are
  unchanged. The 104 relative Markdown links/anchors and `git diff --check`
  passed. Task-only documentation diffs are saved beside the receipts.

All 37 initial dirty files were checkpointed. This section only appends to the
existing decision guide; the only finding-row edit is CFG-14 in the completion
ledger. All CFG-13 text, the other 59 finding dispositions, application,
migration, frontend, fixture and contract bytes are preserved. SO-04 reporting,
review queues and workflows are unchanged. No branch/worktree, commit, push,
merge or deployment was created or executed. These local technical checks do
not close the policy or authorization gates above.


## CFG-15 local verification, 28 November 2026

**GARR-65: Partially Verified. CFG-15 remains BLOCKED_POLICY. Existing synthetic
case boundaries: Verified.** HR-06 was context only. No scoped application defect
was reproduced. The engineering addition is [focused regression coverage](../backend/tests/test_cfg15_case_boundaries.py);
no runtime, permission, assignment, approval, migration, API/schema, generated
contract or UI change was needed.

### Checked sources and policy/authority gaps

The authorized repository references checked were this decision register,
[HR case behavior](HR_WORKFORCE.md#restricted-employee-relations-cases),
the [completion ledger](HR_COMPLETION_LEDGER.md), [role grants](ROLES_AND_PERMISSIONS.md#hr-permissions),
[HR schema](schema/hr.md), [CLI case behavior](CLI_ADMINISTRATION.md#workforce-administration),
the [post-release decision register](POST_RELEASE_ACTIONS.md#six-owner-decisions),
[beta policy](BETA_RELEASE_POLICY.md) and [operations runbook](OPERATIONS_AND_DEPLOYMENT.md).
`policy-source-receipt.json` records exact working-file and HEAD hashes. Dirty
guide text, historical test receipts, generic role-source provenance and optional
formal-acceptance references do not establish case-specific management/HR
approval. The role matrix's person labels were not inspected or used as operator
identities. No actual case evidence, employee/account roster, real names,
private policy artifact store or production configuration was opened.

No qualified approval for CFG-15 was supplied or located in those checked
references. This is a bounded source finding, not a claim that private approvals
do not exist elsewhere. Optional general release paperwork is not the missing
authority to operate this restricted business workflow.

| Gate | Status and minimum missing input |
| --- | --- |
| Governing case policy and authority | `BLOCKED_POLICY`: management/HR-approved, versioned source identifying the approving authority, approval reference/date, applicability/effective window, exact source digest, case scope, terminology/status mapping, escalation and exceptional/conflict handling. Use the existing approval mechanism; this record supplies no approval. |
| Investigator, decision maker and appeal reviewer | `BLOCKED_POLICY`: explicit responsibilities, separate independent decision and appeal authority, current actor eligibility, conflict/recusal rules, replacement/reassignment and the exact case scope each operator may access. Do not infer authority from HR title, opener status or a synthetic test capability. |
| Evidence, privacy and retention | `BLOCKED_POLICY`: approved case-to-evidence/version relationship, permitted reads/downloads and disclosure boundaries, confidentiality, retention and hold responsibilities, history/addendum preservation and escalation. Existing encryption and retain-only audit mode do not select a retention duration or authorize document sharing. |
| Actual named operators and access | `BLOCKED_AUTHORIZATION`: HR-approved private operator/account UUID mapping and case-specific authority, plus separate permission to verify or apply actual access. Real names, a roster and actual cases were outside this task and were not fetched. No blanket HR Manager grant or other access change was made. |
| HR-06 implementation gate | Remains gated on CFG-15/16 and HR-01. Investigation findings, independent decisions, reassignment, appeals, case-linked evidence receipts, stale decision digests and retained decision history were not added or claimed verified. The existing opener update digest and closed-case controls are a narrower verified scope. |

### Existing boundaries exercised

The tests independently enumerate all ten business roles, technical Super Admin,
retired `admin` and an unknown role. All four case service entry points reject
them before database lookup under the unchanged catalogue. Unsupported roles
retain `403 INVALID_ROLE`; other service denials retain `403 PERMISSION_DENIED`.
Normal synthetic password/OTP login for every business role confirms that list,
create, detail and update HTTP calls all return 403. Anonymous calls return 401.
No token, authentication, production configuration or role catalogue was changed.

To exercise the otherwise dormant opener path, the tests temporarily replace
only the case-capability predicate for exact disposable fixture UUIDs; the CLI
uses the same exact-actor test predicate. This is test instrumentation, not a
stored grant, approved assignment or policy activation. Every other permission
uses the normal checker. Teardown asserts that all catalogue sets are identical
and no role has `hr:cases:restricted`. The existing global HR Manager browser
fixture override was not enabled.

PostgreSQL/API probes verify opener-only bounded lists and totals, excluded
subjects even when they are also openers, orphan/foreign-case concealment,
empty lists, and 404 reads/updates with the same body as an unknown case. Invalid
paging remains 422. Subject association is evaluated from current synthetic
employee links; a separate service probe exercises the employee-lock recheck.
Inactive or deleted synthetic actors remain denied even under the test predicate.
These checks establish the current boundary, not an approved investigator model.

Existing synthetic create/update calls reject an opener's own employee record,
encrypt narratives and new resolution notes, reject missing/malformed digests
with 422 and stale digests with `409 HR_CASE_REVIEW_STALE`, and preserve an
omitted note. Two concurrent closures produce one success and one conflict,
with one close audit event. Closed cases reject later mutations with
`409 HR_CASE_CLOSED`; prior closed content remains unchanged. Audit fields and
captured application output omit the narrative and resolution markers.
All six preseeded cases per fixture retain their stored state and ciphertext
through reads and denied writes.

Lists omit narratives/resolution notes. Detail and error responses retain
`Cache-Control: no-store`. Missing/wrong HR encryption keys fail closed with
503 and existing `HR_ENCRYPTION_UNAVAILABLE`/`HR_DECRYPTION_FAILED` errors,
while metadata lists still work without decryption. Disciplinary vault metadata
and download requests, including the existing version query, return 404 before
URL signing. No evidence bytes were uploaded, opened or downloaded. CLI reads
omit title, case code, employee ID, narrative and resolution from stdout/stderr;
the exact private detail copy is written mode 0600 and an existing copy is not
overwritten. CLI default-catalogue access is denied, and foreign-case reads
remain concealed under the fixture predicate.

### Exact local receipts

- Existing Mac `main`, checkpointed at `2026-11-28T07:50:18.733911+00:00`.
  Local HEAD, cached `origin/main` and the authorized GitHub connector's remote
  `main` readback all match `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`.
  Remote readback was repeated at `2026-11-28T07:56:16.778Z`.
  The supplied `7203f00f0bf504d563d63b6090c848b8da51a5e0` reference is ten
  commits behind. All eight restricted-case service method AST hashes match
  that reference, HEAD and the initial dirty working copy.
- The actual single repository head and fresh synthetic database head are
  `202605310116`; 115/116 are existing notification revisions. No migration was
  added or applied to an existing application database. Fresh PostgreSQL `19.0`
  database `garr65_cfg15_test_20261128_w_0wimpi` had zero users and cases after
  migration, before the first test. No existing database or test data was reset.
- **74 passed, zero failures/errors/skips, in 8.14 seconds** (8.352 seconds around
  pytest): 72 CFG-15 cases and two existing OpenAPI contract checks. Exact command:
  `backend/.venv/bin/python /private/tmp/garr65-cfg15-w_0wimpi/run_focused.py --tests-only`.
  Initial invocation without `--tests-only` created and migrated the fresh database.
  Final JUnit SHA-256: `24c7744bf9010a864b80856354b879bd62be3fa03000b27a1ab3560b33800aa7`.
  Final test-file SHA-256: `7ce09436bb9fb0571a3eb1cd5c2e3a3438bb129a20a6de8c21873204ee839fdd`.
- The first attempt had 72 passes and two new-test mistakes: a synthetic relink
  violated the existing unique account/employee constraint, and a nonexistent
  GET document-version list route returned 405. Only tests were corrected: release
  the prior synthetic link before relinking, and use the real download version
  query. Attempt 2 passed all 74 checks. The final run adds an explicit assertion
  that denied disciplinary reads never reach signing. All attempts and their
  receipts remain saved; no application change or fixture deletion masked a failure.
- Ruff passed for the new tests and reviewed workforce/crypto/permission sources;
  Ruff format check passed for the new tests. Focused mypy passed for those three
  sources. `static-checks.json` records exact commands and outputs. OpenAPI checks
  compare the current dirty contracts with the application; nothing was regenerated.
  No UI changed, so no browser, frontend build or interactive case scenario was run.
  This is not full application, release or live-operator acceptance.
- Harness isolation: inherited service credentials cleared, environment-file loading
  disabled in the harness only, test mode, loopback PostgreSQL `127.0.0.1:32768`,
  Redis `127.0.0.1:32769/14` without flush, object endpoint `127.0.0.1:32770` and
  separate unused bucket name `garr65-cfg15-w-0wimpi`. SMTP is loopback port 1;
  external mail credentials are not loaded. No worker/Beat was started and
  `LOG_PURGE_ENABLED=false`. Only the identified existing synthetic fixture
  services were reused; containers and volumes were preserved.
- Receipt directory: `/private/tmp/garr65-cfg15-w_0wimpi`. It contains
  `baseline.json`, `initial-dirty.json` (all 38 initial dirty paths),
  `tracked-hashes.before.json`, `status.before.txt`, initial guide copies,
  `remote-main-receipt.json`, `remote-main-final.json`,
  `case-service-baselines.json`, `policy-source-receipt.json`,
  `database-created.json`, `database-initial.json`, `migrations.log`,
  `run_focused.py`, final `focused.log`, `focused.xml`, `focused-receipt.json`,
  `attempt-1.*`, `attempt-2.*`, `static-checks.json`, `readback_synthetic.py`,
  `synthetic-readback.json`, `finding-reconciliation.json`,
  `graphify-update-receipt.json` and `preservation-and-links.json`.
- Final readback of that database only found 84 synthetic accounts and 111
  synthetic cases across the three preserved attempts, zero plaintext narrative
  or resolution markers at rest, and three close audit events. These are
  disposable-test counts, not company data or actual case evidence.
- Preservation check: 898 of 901 initially tracked paths are byte-identical;
  the three changed paths are the intended guides. All 35 initially dirty paths
  outside those guides, including the CFG-14 tests, are byte-identical. The
  decision register retains its entire prior prefix, the workforce guide adds
  one linked note, and only CFG-15 changes in the 60-finding table. All other 59
  finding rows, including HR-06 and CFG-14, are unchanged; their implementations
  were not re-audited outside this task. All 11 added relative links/anchors and
  the scoped `git diff --check` passed.
- Graphify queries ran before source tracing. The final `graphify update .`
  completed in AST-only mode: 10,840 nodes and 141,048 edges; HTML was skipped
  by the existing size limit. Only the ignored cache changed; no tracked
  generated artifact was added or modified.

Only CFG-15's finding row is updated. HR-06 and all other finding dispositions,
including CFG-14, are preserved. Missing policy and actual authority remain open;
no branch/worktree, commit, push, merge, deploy or destructive operation occurred.

## CFG-16 local verification (28 November 2026)

GARR-66 is limited to the existing account, employee, business-role/project and
technical-operator separation at `main` / `b2e3a30`, including the preserved
dirty checkout. This is synthetic verification and scoped source/design review.
No actual roster, account record, identifier or restricted source was accessed.
No actual preview, apply, readback, account grant, activation or deployment was
performed. The fixtures below supply no approved mapping or operator authority.

### Located interfaces and existing input format

| Purpose | Existing interface and source reviewed |
| --- | --- |
| Account and role reads | `users list`, `users show --user-id` / `--email`, `roles list`, `roles permissions`; [CLI handlers](../backend/scripts/garrisonctl_access.py), [user routes](../backend/app/api/v1/users.py), [user service](../backend/app/services/user_service.py) and [current role policy](ROLES_AND_PERMISSIONS.md). Exact-email lookup requires one exact match; it does not select an ambiguous identity. |
| Account and project comparison | `finance reconcile --expected-file PATH --project-id PROJECT_UUID`; [reconciliation handler](../backend/scripts/garrisonctl_data.py) and [existing format](CLI_ADMINISTRATION.md#imports-and-reconciliation). Despite the command group name, the `users` and `members` datasets require their existing directory/project permissions, not a new finance grant. |
| Employee/account/manager review | `hr employees manager-account-review`; [scoped HR guide](CLI_ADMINISTRATION.md#manager-and-account-reconciliation), [HR route](../backend/app/api/v1/hr.py) and [HR service](../backend/app/services/hr_service.py). This bounded sensitive-HR report has no apply mode and returns mapping/revision/issues rather than names, emails or compensation. |
| Existing account and employee handoff | `users set-role`, `hr employees link-account` and HR access-request decisions; [CLI access handlers](../backend/scripts/garrisonctl_access.py), [HR CLI](../backend/scripts/garrisonctl_hr.py) and [HR service](../backend/app/services/hr_service.py). The existing link check requires matching verified work email, an active supported business account and no conflicting account/employee link. HR access requests retain separate requester, HR decision and director fulfillment controls. |
| Project access and HR handoff | `projects members list/assign/revoke`; [project service](../backend/app/services/project_service.py) and [HR project-assignment service](../backend/app/services/hr_project_assignment.py). HR requests do not themselves create membership. Project decisions check scope, independent actor, current employee/account link and project revision. A primary-project field or duty label does not confer access. |
| Technical operator custody | Separate [operator/session models](../backend/app/models/support_identity.py), [typed actor and command policy](../backend/app/services/support_admin_policy.py), [administrative command guards](../backend/app/services/support_admin_commands.py) and [technical CLI](../backend/scripts/garrisonctl_support.py). A technical actor is not converted into a business `User`. Explicit administrative capabilities can manage approved business access through their own bounded workflow; they do not become business HR/payroll/case permissions. Commands bind operator, session, grant epoch, custody mode and current capability, with the existing action assurance. No enrollment or custody change was attempted. |

The located account/project controls are a JSON object with these existing
datasets; placeholders below require separately approved private values:

```json
{
  "users": {
    "<approved-business-account-uuid>": {
      "role": "<approved-supported-business-role-key>",
      "is_active": true
    }
  },
  "members": {
    "<approved-business-account-uuid>": {
      "role_in_project": "<approved-project-duty-label>"
    }
  }
}
```

`members` requires the selected project UUID. `users` compares the entire
authorized directory returned by the existing paginated read; `members` compares
the selected project's returned membership set. Extra records are reported as
unexpected, so a partial controls file is not proof of a complete reconciliation.
Duplicate JSON keys and duplicate returned identities fail closed. Only `role`
and `is_active` are account comparison fields; only `role_in_project` is a
membership comparison field. That label is not a business role grant.

No combined approved account/employee/operator roster format was supplied or
located in this scoped review. The executable comparison format above is not
such an approval. Employee links and technical operator identities remain
separate, restricted evidence references. Do not invent roster columns, assign
accounts from job titles or names, convert operator UUIDs to account UUIDs, or
infer intended roles from existing access. Full reconciliation output includes
identifiers and must remain restricted; shared receipts contain sanitized totals
and restricted references only.

### Missing decisions and acceptance gates

| Required evidence | Disposition in this task |
| --- | --- |
| HR-approved identity mapping | `BLOCKED_POLICY`: no versioned private source binding each intended employee UUID to the exact business-account UUID, verified identity, active status, source revision/digest, effective scope and named HR verifier was supplied. The expected population and mismatch/duplicate dispositions are unknown, not zero. No mapping was inferred or fetched. |
| Approved role/project and business duties | `BLOCKED_POLICY`: exact approved role keys, project UUIDs/memberships, duty labels, effective scope and named independent decision/fulfillment responsibilities remain missing. Existing grants describe software policy, not approval for a person. No HR/payroll/case/financial permission was added. |
| Separate technical operator custody | `BLOCKED_POLICY`: no approved restricted operator-registry reference, operator duties, exact technical capabilities, applicable custody mode and required independent review or owner assurance was provided. A business-role assignment cannot supply this evidence. |
| Actual reconciliation and application authority | `BLOCKED_AUTHORIZATION`: real roster/account reads and all live preview/apply/readback were expressly excluded. Any later work requires the approved restricted mapping and action-specific authority through the existing interfaces. No production mismatch count, active-account verification or persisted assignment is established here. |
| Relevant workflow acceptance | CFG-16 remains open. The configuration register's HR-01/05/06 assignment gates and live workflow acceptance require their relevant verified assignments and independent duties. Existing HR-06 policy gaps also remain open. Unrelated software fixes, synthetic fixtures and optional beta acceptance artifacts cannot supply these assignments. |

### Executed verification and limits

Added only [CFG-16 defensive CLI tests](../backend/tests/test_cfg16_account_reconciliation.py).
They call the actual `garrisonctl.run` entry point through `httpx.MockTransport`:
the HTTP responses and all identities are synthetic. Every test in the new
module blocks socket connections. The focused run additionally blocked outbound
connections for all selected tests and set database/Redis destinations to an
unused local port, with `APP_ENV=test` and `LOG_PURGE_ENABLED=false`. It used no
database, application server, signed-in browser, mail service or real session.

| Focused checks | Observed result |
| --- | --- |
| New CFG-16 tests | 27 passed: local capability discovery; exact role/active/membership comparisons; missing/unexpected/mismatched and duplicate identities; duplicate/unsupported controls; no reconciliation apply mode; exact-email ambiguity; actor/state-bound stale-plan rejection before writes; technical capabilities denied at the business CLI handoff. Reconciliation projections omit unrelated synthetic private fields. |
| Existing CFG-07 CLI mapping tests | All 14 passed from [the preserved peer file](../backend/tests/test_garrisonctl_hr_manager_accounts.py): bounded read-only sensitive review, permission denials, exact employee/manager/account receipts and unknown change status for uncertain receipts. |
| Existing account and technical CLI checks | 11 passed from [the CLI suite](../backend/tests/test_garrisonctl.py): role plan/hash and matching receipt, rejection of all nine retired keys, separate technical-session credentials and origin handling. All apply/readback responses were simulated. |
| Existing business account service checks | 17 passed from [the service suite](../backend/tests/test_business_role_transitions.py), selecting only assignment ceilings, reserved technical accounts, HR/director authority, self-change/last-director guards, required preconditions and retired-role rejection. These use in-memory repository/session doubles. |

Total: **69 passed, zero failures/errors/skips**. Focused Ruff lint/format,
Mypy and Python compilation checks cover the new test file. Local receipts are
`/private/tmp/garr66-cfg16-tests.xml` and
`/private/tmp/garr66-cfg16-run.py`; they contain no application records. The
existing production implementation was not changed: this review did not
establish a scoped runtime defect requiring a fix. The existing unique employee
account/email model and migration constraints were reviewed in source, not
exercised against PostgreSQL.

**Status: Partially Verified** for CFG-16. Source tracing and mocked transport
tests do not establish real authentication, database transactions, concurrency,
deployed custody/permissions, private mapping completeness or persisted readback.
No browser workflow was exercised; there is no UI change in this slice. Missing
approved mappings, operator duties, exception dispositions and live authority
remain open. `.env` is preserved; audit purge remains disabled by the existing
configuration default and the explicit test setting. No branch/worktree change,
commit, remote write, activation or deployment is authorized by this record.

Final receipts: the 69-test rerun passed in 3.60 seconds with zero outbound
connection attempts. All 39 initially fingerprinted peer/environment files
outside the two intended guides are byte-identical; the decision register's
entire prior prefix is intact and only CFG-16's ledger row changed. All 23 added
relative links/anchors and scoped whitespace checks passed. `graphify update .`
completed AST-only extraction (10,856 nodes, 141,071 edges); only ignored graph
outputs changed, with no tracked generated artifact. The preservation receipt
is `/private/tmp/garr66-cfg16-preservation-and-links.json`; the network/selection
receipt is `/private/tmp/garr66-cfg16-run-receipt.json`.

## SO-02 policy gate, 28 November 2026

**GARR-68: BLOCKED_POLICY for historical reassignment.** No approved
attendance-substitution policy was supplied or found in the checked local
decision register, [HR guide](HR_WORKFORCE.md#site-attendance),
[completion ledger](HR_COMPLETION_LEDGER.md#60-finding-implementation-closure-register--local-candidate),
or [role guide](ROLES_AND_PERMISSIONS.md#authorization-rules).
The existing D07/D08 proposals and unrelated leave fallback do not authorize
attendance delegation. No external/private approval evidence, actual accounts,
rosters or attendance records were inspected.

The GARR-68 successor design is a proposed contract awaiting owner approval,
not an enabled workflow or approved policy. These decisions and evidence remain
missing; this table assigns no new authority or policy values:

| Missing decision | Required approved input |
| --- | --- |
| Policy authority and applicability | Approving owner, private source reference, version and exact digest, recorded approval, effective dates, applicable projects/work dates and permitted unavailable-recorder/reviewer conditions. |
| Alternate submitter | Explicit eligible business roles and account/employee linkage, current active/project-assignment requirements, and whether/how historical work-date evidence authorizes a particular current substitute. A peer supervisor is not automatically the original recorder. |
| Proposal and confirmation | HR's authority to initiate a reasoned proposal, the independent project-scoped person authorized to confirm it, current eligibility checks, conflict/recusal rules, and separate authorization for actual identity/assignment mapping. |
| Substitute reviewer | Exact eligible MEP reviewer and assignment evidence, frozen-reviewer replacement authority, unavailable-reviewer escalation, and what HR must retain pending when nobody is eligible. HR's leave fallback is not attendance-review authority. |
| Work-date evidence | Approved employment and project-specific roster/shift sources, provenance and frozen evidence digest; disposition of missing/conflicting evidence without inferred dates or project resurrection. |
| Revision and successor | Current entry/submission revision and expected revision, exact proposal/decision preconditions and expiry/staleness handling, authorized successor creator and treatment of returned/approved entries. Prior decisions must remain historical evidence, not copied successor approval. |
| Independence | Approved exclusions among subject, original maker, proposer, confirmer, substitute submitter and each review stage; current role/scope checks and who resolves conflicts. No self/subject/maker review or silent ownership transfer is authorized. |
| Receipts and retention | Whether the existing submission history suffices or an append-only reassignment receipt is required; old/new actors, reasons, proposed/decided actors/dates, revision/digest binding, concurrency/idempotency, cancellation and notification rules. No audit purge or historical-decision rewrite. |

Until that authority exists, retain the current recorder and frozen MEP checks
and the pending/returned state. The existing ordinary owner correction can
create a successor only through its current evidence, project, period and
reviewer checks; that is not reassignment. If its reviewer resolution finds no
eligible MEP, `409 APPROVER_NOT_CONFIGURED` leaves the entry and history intact.
Existing sessions for inactive actors receive `401 INVALID_TOKEN`; loss of
project scope retains the existing project/entity denial conventions rather
than granting a replacement actor access.

HR can retain the entry reference, work date/project, current revision and
observed exception privately, then request the missing policy and separately
authorized eligible-person verification. Actual reassignment, a new receipt
schema, workflow activation and live account/data changes remain outside this
slice. See the [SO-02 execution receipt](HR_COMPLETION_LEDGER.md#garr-68-so-02-local-execution-2026-11-28)
for the bounded synthetic verification; it does not close this policy gate.

## SO-03 policy gate (28 November 2026)

**GARR-69 / SO-03 remains `BLOCKED_POLICY`.** The inspected repository decisions,
[payroll operating-source register](HR_WORKFORCE.md#cfg-10-approved-source-and-operator-evidence),
correction/snapshot/export/settlement services, attendance guards, API/CLI and
restricted legacy-workflow report did not supply an approved evidence-linked
correction or locked-period recovery contract. No live payroll, roster,
private policy record or account mapping was inspected. Existing implementation
conventions and synthetic fixtures do not approve business consequences.

| Required decision/evidence | Missing authority and resulting boundary |
| --- | --- |
| HR-03/04 and CFG-10 controlled contract | HR and Finance must supply the actual source/version, effective scope, independent approval and authorized named operators. Existing role titles and the correction proposal mechanism supply no additional authority. |
| Historical attendance linkage | Approved work-date/project evidence, attendance UUID, record/submission revision, affected original run/line, exact snapshot/correction baseline digests and the independent decision must be bound by the approved contract. The diagnostic supplies references only. |
| Calculation consequences | The approved contract must identify the actual supported calculation inputs, exact consequences and reviewed results. No hours, rates, amounts, credits, debits or financial policy may be inferred to clear a diagnostic. |
| Locked but unclosed period | No supported unlock/recovery operation was located. An approved lifecycle with eligibility, scope, independence, concurrency and immutable receipts is needed before implementation. Keep the current lock; no direct status update. |
| Closed-run execution and HR-04 statements | Approved external settlement/recovery evidence, independent Finance authority and replacement-statement rules remain missing. Retain the original attendance, debit, snapshot, payslip, export and closure evidence. Proposal approval alone does not execute these steps. |

The existing restricted report now has a minimal `locked_site_attendance`
projection, selected with `--category`; it grants no portal or database access.
The existing attendance UI continues to show the lock conflict and retain its
form/history. Current repository permission definitions still give no roles
payroll prepare, approve or sensitive grants. Isolated stale-baseline tests use
only the existing in-process synthetic operator convention, never persisted
grants or policy activation. See [local verification](HR_COMPLETION_LEDGER.md#garr-69-so-03-local-execution-2026-11-28).

## SO-04 review gate (28 November 2026)

**GARR-70 / SO-04 remains `BLOCKED_POLICY`; actual review/application remains
`BLOCKED_AUTHORIZATION`.** This local iteration verifies defensive classification
boundaries and extends only the existing restricted report. The
[CFG-14 decisions](#cfg-14-local-verification-28-november-2026) remain unavailable;
synthetic fixtures do not approve reviewer duties, a retention policy or a real
evidence disposition. No real evidence, identity mapping or provider was queried.

| Required decision/evidence | Boundary retained |
| --- | --- |
| CFG-14 reviewer and retention responsibilities | Approved authority, scope, independent reviewer duties, exact evidence/version references and retention/hold decisions remain required. No reviewer or grant was created for actual use. `LOG_PURGE_ENABLED=false` is preserved. |
| Real item-by-item content review | A currently eligible in-scope business director must be independent of the uploader and inspect the exact current original plus all retained versions. No classification may be inferred from a name, MIME type, photo kind or role. No actual content review or successful classification write was exercised. |
| Version-only unresolved evidence | Effective reads already include all retained version classifications, including soft-deleted versions. The parent review method checks its parent uploader; no per-version review endpoint or separate version-uploader independence check was located. Repeating an operational parent classification returns `409 EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED` and leaves its retained unclassified version unresolved. This iteration establishes neither completion of that review nor an authorized service change. |
| Financial evidence and operational copies | Preserve every financial restriction and original. A required operational copy must be separately uploaded as a redacted file and independently content-reviewed; do not overwrite the original, automatically redact or relabel financial evidence. Actual upload/review requires separate authority. |
| Production acceptance | Current reviewer eligibility/project membership, real dispositions, storage access, signed-link expiry and deployed cache/retention behavior remain unverified. No production query, account assignment, policy activation, application or release was authorized. |

The [restricted report](CLI_ADMINISTRATION.md#restricted-legacy-evidence-diagnostics)
now marks deleted findings `historical_only`, identifies financial restrictions
from retained versions and supplies the existing project reference for document
media. Historical disposition never relaxes the parent's access classification.
The report grants no new access and makes no persisted disposition. Keep its
minimal identifiers inside the existing authorized internal workspace. See the
[SO-04 execution receipt](HR_COMPLETION_LEDGER.md#garr-70-so-04-local-execution-2026-11-28)
for exact local checks, source fingerprints and limitations. CFG-14 and all
SO-03 finding text and tests are retained.


## SO-05 category gate (28 November 2026)

**GARR-71 / SO-05 remains `BLOCKED_POLICY`.** CFG-12 still lacks a verified,
approved category matrix. This task checked local source and synthetic fixtures;
no provider, Plane, private approval source or production state was queried.
The [CFG-12 required inputs](#required-policy-inputs) remain the contract to
supply. D07/D08 and all existing categories retain their boundaries. There is
no authorized additional category, transition, override, permission or dormant
activation path to implement from this assignment.

The independent trace starts at the configured `app.main:app` and
[approval routes](../backend/app/api/v1/approvals.py), then follows
[ApprovalService](../backend/app/services/approval_service.py):
`ENTITY_BACKED_REQUEST_TYPES` denies generic creation of entity-backed work;
`_resolve_approver` rejects unapproved types, including internal creation;
`_get_actionable`, `_can_act` and `_ensure_entity_actionable` retain category,
current role/project scope, assignment and owning-workflow decision gates.
Legacy recipient, delegate and escalation fields do not grant category or
finance authority. Generic overrides remain denied. Authenticated HTTP attempts
retain both request and handled-exception audit records.

Material submission stages remain specific to material requests: the database
check and submission FK reject revision/stage metadata on other categories.
Existing material submission snapshots, frozen valuation/stages, independent
ordered decisions, correction revisions and fulfillment/stock guards remain
in their owning services. Official-report and document decisions remain in
their existing owning routes. No application, permission, schema, contract,
threshold, policy or route change was needed.

[SO-05 execution receipts](HR_COMPLETION_LEDGER.md#garr-71-so-05-local-execution-2026-11-28)
record 404 passing focused synthetic tests and 21 denied business requests over
real loopback HTTP. These verify the existing defensive slice; they cannot
approve missing category semantics or establish an additional category's allowed
lifecycle. Category-specific allowed stages, thresholds, delegation, independent
decisions, reject/return/cancel, correction and fulfillment acceptance remain
blocked until CFG-12 supplies its approved matrix. No policy values were inferred.

## SO-06 activation and disposition gate (28 November 2026)

**GARR-72 / SO-06 remains partially verified. Threshold activation is
`BLOCKED_POLICY`; actual reconciliation/disposition is `BLOCKED_AUTHORIZATION`.**
CFG-11 still lacks the independently approved Operations Director and Managing
Director values, currency, applicability and effective policy. OPS-03/04 and
live operator authorization are also missing. The synthetic local checks do
not close any of these gates. Both optional director settings remain disabled
by default, and no setting, role, financial amount or live record was changed.

The existing inventory snapshot already records `valuation_complete`,
`valuation_status` and the internal known subtotal. Unknown valuation passes
`None` to the existing stage calculation, which includes every enabled optional
director stage. Submitted stages and approved history remain frozen, including
after later setting changes; a supported new revision gets its own snapshot.
The local diagnostic change only surfaces absent/invalid frozen stages and
distinguishes historical, unfulfilled, reserved, partially issued and unresolved
cases. It creates no cost, stage, approval, backfill or reservation release.

Before any future activation, an authorized operator must reconcile real
preexisting requests using the [existing report and disposition meanings](CLI_ADMINISTRATION.md#restricted-material-reconciliation-so-06),
retain original issued/reserved quantities and evidence, and obtain reviewed
task-specific authority before using existing correction/replacement services.
Cancelled requests with residual reservations and inconsistent/unsupported
states remain manual review; no direct stock edit or automatic repair is
authorized. Fully issued historical records stay untouched. See the
[local execution receipts](HR_COMPLETION_LEDGER.md#garr-72-so-06-local-execution-2026-11-28)
for the exact verified scope and remaining limits.

## Quotation Register

For the standalone register, the client-requested Project Manager and Engineer
writers map to Group Project Manager and MEP Project Manager respectively. The
MEP mapping follows the existing Site Engineer role mapping. Writers work on
records they own. Managing Director and Operations Director receive company-wide
read and PDF download access. The feature uses dedicated quotation permissions,
free-text client names, the configured business currency and no project
association. These are feature implementation decisions alongside the
historical role matrix. [Quotation Register](QUOTATIONS.md)

## Administrative Executive access (23 December 2026)

The portal owner approved two changes for everyone holding the Administrative
Executive role.

- **Inventory:** the role receives `inventory:manage`. It covers stock movements,
  locations, assets, reading submitted registrations, request fulfilment and
  cancellation, and imports of inventory items and opening stock.
- **Documents:** the role can read operational documents on every project. This changes
  the D04 proposal for this role only. Documents with no project, financial documents
  and unreviewed documents stay hidden.

The following stay with the directors because the owner did not ask for them: other
import types, material request approval and delegation, offboarding custody sign-off,
document uploads and cost visibility. The original source matrix is unchanged; the
extra grant is recorded separately in the permission tests.
