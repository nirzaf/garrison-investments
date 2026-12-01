# GARR-87 OPS-04: legacy finding disposition and evidence handoff

Date: 2026-11-29 (Asia/Qatar). Scope: **OPS-04 only**, Garrisons
60-finding queue, existing Mac local `main`.

**Status: Partially Verified.** This is a local documentation checklist.
Actual finding review, accountable-owner acceptance, correction receipts and
live rechecks remain **BLOCKED_AUTHORIZATION**; the policy dependencies below
also remain open. No actual finding, count, named owner, approval or resolution
is asserted. The checklist fields are proposed documentation fields, not
existing database columns, API fields, runtime statuses or an enabled workflow.

## Source identity and queue section 2 references

The original workflow and permission review used
`git show HEAD:<path>` at
`ab953a46bcb7fa32831af1b400618ba6fa907b44`.
Incoming application edits and dirty shared guides were outside that review.
The shared ledger is left untouched for parent reconciliation.

Reviewer-role descriptions were reconciled locally on 2026-12-01 against the
clean existing Mac `main` at
`def53822960181d19ca6fa8f51e2a41b996e9abb`. Links open local files; the
service-specific line references below identify source at this latter revision.
Original evidence, digests and blocked dispositions are retained. Only this
handoff is edited; no shared-guide reconciliation is asserted.

| Required source | Use in this handoff |
| --- | --- |
| [docs/HR_COMPLETION_LEDGER.md](../HR_COMPLETION_LEDGER.md#60-finding-implementation-closure-register--local-candidate) | Checked-in OPS-04 authorization boundary and SO-02/03/04/06 dependency states; historical test statements are not execution evidence here. |
| [docs/OPERATIONS_AND_DEPLOYMENT.md](../OPERATIONS_AND_DEPLOYMENT.md#data-checks-and-repairs) | Existing restricted diagnostic, repair authorization and preservation boundaries. |
| [docs/POST_RELEASE_ACTIONS.md](../POST_RELEASE_ACTIONS.md#operational-and-final-acceptance-gates) | Restricted evidence, separate decisions/execution/readback and optional formal-acceptance boundary; no release or remediation authority is inferred. |
| [GARR-86 OPS-03 handoff](GARR-86-OPS-03.md) | Local synthetic report observations and incomplete-report handling only. Its inspected byte SHA-256 is `c3749a1e46d90cc5de69bf27a177b370d5065ad52d21d653a3ed6c3951b7ff9e`. |

The checked-in [report](../../backend/scripts/report_legacy_site_workflows.py)
has SHA-256
`1e4e10bf9bf46ac2a8065018be7c430d1da272da101dbfcd0d17ef60ea976f7e`.
It emits six OPS-03 categories plus the separately selectable SO-03
`locked_site_attendance` diagnostic. Report dispositions are suggestions for
review, not persisted or owner-approved decisions.

**Synthetic evidence boundary:** OPS-03 describes disposable synthetic
PostgreSQL tests and CLI runs. Those observations were not rerun here and are
not a live baseline, personnel mapping, owner acceptance or OPS-04 resolution.
No fixture counts are copied into an actual-finding register.

## Current authority and scope to verify before assignment

The [role catalogue](../ROLES_AND_PERMISSIONS.md#supported-roles),
[permission definitions](../../backend/app/utils/permissions.py),
[authentication dependency](../../backend/app/api/dependencies.py) and
[object/project authorization](../../backend/app/services/authorization.py)
define technical eligibility. A role title does not appoint an accountable
owner or approve a business consequence.

| Review lane | Current checked-in boundary; proposed routing only |
| --- | --- |
| Material valuation and stock activity — SO-06 | Route to an explicitly authorized inventory/management reviewer. Only `managing_director` and `operations_director` currently have `inventory:manage` and company resource scope. `group_project_manager` has financial reads for assigned projects; `mep_project_manager` has no financial read authority. A new technical-stage assignment prefers an eligible assigned MEP Project Manager and allows a Group PM fallback, excluding the submitter. The separately selected Group PM second stage excludes both submitter and technical reviewer. An eligible supervisor acts on its own scoped request; the service also supports an eligible director correction. Required stages and first-/second-stage reviewer IDs are frozen per submission; decisions require independent actors, any configured director stages and the material-specific action/delegation checks below. Assigned Administrative Executives may process their frozen approved fulfillment assignment, not cancel, replace, classify or take general stock authority. |
| Historical attendance/employment — SO-02/03 | Route employment evidence to `hr_manager` and project/date evidence to the assigned project reviewer. The engineer decision requires the exact frozen `engineer_id`, whose current role may be `mep_project_manager` or `group_project_manager`, still currently eligible and assigned. New engineer assignments prefer MEP and allow Group PM fallback, excluding submitter and linked subject. The subsequent `hr_manager` needs `hr:attendance:approve` and independence from maker, subject and engineer; this is a separate HR check, not a Group PM second stage. Ordinary historical correction belongs to the original recorder, with unchanged employee/project/work date and fresh revision/reviews. HR Executive, a peer supervisor, a director title or a leave-supervisor fallback supplies no substitute attendance authority. HR attendance access does not grant project-report, financial or payroll authority. |
| Confidential evidence — SO-04 | Route to an independently appointed, currently eligible `managing_director` or `operations_director` with both `documents:manage` and `financial:view`, after owning-record scope checks and uploader-independence verification. Financial read access alone, including Group PM access, does not permit classification. Exact originals and all retained versions require approved content review; separate version-uploader independence is not established by the existing parent review check. |

[InventoryService](../../backend/app/services/inventory_service.py),
[ApprovalService.require_project_reviewer](../../backend/app/services/approval_service.py),
[HrSiteAttendanceService](../../backend/app/services/hr_site_attendance_service.py)
and the [classification reviewer checks](../../backend/app/services/evidence_classification.py)
are the located service boundaries, not new contracts proposed by this handoff.
The [auth service](../../backend/app/services/auth_service.py) validates current
business role, active state and access revision; current project reviewer
resolution checks nondeleted active actors and membership. Future operators must
verify the actual actor, required employee linkage, scope, current assignment,
independence, record revision and evidence digest at the authorized action.
A stale mapping or approval is insufficient.

### Reconciled selector and decision evidence

These are local source observations at `def53822960181d19ca6fa8f51e2a41b996e9abb`,
not executed workflow tests, an actor appointment or a policy/grant change.

| Source, symbol and lines | Exact service boundary |
| --- | --- |
| [permissions.py](../../backend/app/utils/permissions.py), `PROJECT_ENGINEER_REVIEW_ROLES`, lines 185–186; [approval_service.py](../../backend/app/services/approval_service.py), `ApprovalService.require_project_reviewer`, lines 1140–1177 | The ordered roles are MEP then Group PM. New selection ranks eligible active, nondeleted project members by role, then assignment time and user ID. With an explicit `approver_id`, the selector validates that actor without reranking or substituting a newly available MEP. Missing eligibility returns `409 APPROVER_NOT_CONFIGURED`. |
| [inventory_service.py](../../backend/app/services/inventory_service.py), `InventoryService._submit_material_requirements`, lines 829–836 and 925–932; [approval_service.py](../../backend/app/services/approval_service.py), `MATERIAL_STAGE_ROLES`, lines 62–66 | Material first-stage selection excludes the submitter; second-stage selection is Group PM only and additionally excludes the selected first reviewer. Both IDs are stored with the submission. A fallback Group PM cannot fill both stages; no distinct eligible second reviewer means submission cannot proceed. |
| [approval_service.py](../../backend/app/services/approval_service.py), `ApprovalService.create_approval`, lines 150–166; `delegate`, lines 547–568; `_ensure_delegate_eligible`, lines 1337–1395; `_can_act`, lines 1430–1444; `_apply_material_submission_decision`, lines 1542–1598 | Material stage creation validates the frozen first-/second-stage IDs. Decisions require the assigned approver or a recorded eligible delegate, current stage role/project scope and independent earlier decisions. Existing guarded material delegation is distinct from automatic reviewer substitution and supplies no attendance delegation. |
| [hr_site_attendance_service.py](../../backend/app/services/hr_site_attendance_service.py), `HrSiteAttendanceService._save_submission`, lines 501–524; `_hr_reviewers`, lines 746–765; `decide`, lines 390–430 and 439–460 | Attendance freezes only the selected engineer ID after excluding submitter and linked subject, and separately requires an available independent active, nondeleted HR Manager. Engineer action requires that exact frozen ID and current eligible project membership, even if a MEP becomes available after Group PM assignment. HR action follows engineer approval, checks `hr:attendance:approve`, excludes submitter, subject and engineer, and records `hr_id` at decision time rather than freezing a named HR reviewer at submission. |
| [permissions.py](../../backend/app/utils/permissions.py), `ROLE_PERMISSIONS`, lines 188–237 and `COMPANY_RESOURCE_ROLES`, lines 239–242; [evidence_classification.py](../../backend/app/services/evidence_classification.py), `ensure_evidence_classification_reviewer`, lines 69–80; [document_service.py](../../backend/app/services/document_service.py), `DocumentService.classify_document`, lines 600–656; [photo_service.py](../../backend/app/services/photo_service.py), `PhotoService.classify`, lines 467–523 | The reviewer-role allowance adds no inventory-management, classification or HR grant. Classification still requires company-resource director role, `documents:manage`, `financial:view` and owning-record scope. Document review checks the document uploader; photo review checks the photo uploader. Document review does not separately check each retained version uploader; repeating an operational parent label still returns `409 EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED`. The version-only review and version-uploader independence gaps remain open. |

`super_admin` has technical permissions only. No current role has
`hr:payroll:prepare`, `hr:payroll:approve`, `hr:payroll:sensitive` or
`hr:cases:restricted`. Do not use technical accounts, new grants or broad HR,
Finance or project access to fill a missing owner. Raw database reporting needs
its own explicit operator authorization; a portal role does not confer it.

## Required restricted finding packet — blank checklist

Apply this checklist separately to **each verified finding/category**, with
cross-references when one record appears in multiple categories. No actual
finding rows or accepted owners have been populated.

- [ ] **Baseline provenance:** authorized environment and operator, actual deployed
  source/schema identity, UTC, exact argv/category selection, exit status,
  stderr/completion result and restricted stdout reference/digest. Partial or
  failed reports remain unverified.
- [ ] **Finding identity:** exact category, record/evidence UUID and type,
  project/date where relevant, current record/submission revision, emitted
  disposition and missing-evidence/reason/blocker references. Preserve the
  original observation and its evidence digest separately from later decisions.
- [ ] **Preserved evidence:** approved private references to original quantities,
  submissions, frozen stages, decisions, employment/roster evidence, locks,
  payroll snapshots/closure or document versions as applicable. Do not overwrite
  originals, backfill approvals, infer employment dates/costs, or purge history.
- [ ] **Named accountable owner:** approved account/person mapping, exact duty and
  category/project/date scope, effective window, current eligibility and conflict
  checks, authenticated acceptance reference and independent verification.
  Record proposer, approver, executor and readback reviewer separately where the
  workflow requires independence. All actual appointments remain missing here.
- [ ] **Reviewed disposition:** retain the report label verbatim; separately record
  the owner-reviewed checklist label, rationale, evidence/version/digest,
  supported workflow and unresolved policy/authority dependencies.
- [ ] **Owner-approved resolution reference:** retain the exact approved proposal,
  version, scope, reason and approval provenance. This is a decision record,
  separate from authorization to execute and separate from evidence of execution.
- [ ] **Authorized correction receipt:** record action-specific authority,
  executor, UTC, exact source/target revision or predecessor/successor, result,
  persisted receipt/audit reference and evidence digest. A proposal approval,
  attempted request or success message alone is insufficient. For approved
  historical/no-change handling, explicitly record that no correction was
  performed and why a correction receipt is inapplicable; never invent one.
- [ ] **Separate readback and recheck:** record authorized reader, UTC, exact
  persisted state/history, response/evidence reference/digest, expected-versus-
  observed comparison and complete post-action report identity. Keep exceptions,
  failed reads and missing receipts visible; do not equate authorization denial
  or absent output with a resolved finding.

Store raw rows, UUID/person mappings, hours, financial details, policy contents,
approvals and file evidence only in the approved restricted evidence store.
This Git handoff is sanitized design guidance. No real records, personal data,
object paths, signed URLs, credentials or private evidence contents belong here.
Preserve access classification, originals, audit history and retain-only policy.

## Per-category disposition and evidence checklist

### 1. `legacy_material_request` — SO-06

- [ ] Verify the actual non-draft request lacks a submission revision and retain
  `missing_evidence`, request/project IDs, status, record/submission revisions,
  requested/reserved/issued quantities and supporting original approvals.
- [ ] Use the material disposition mapping below with the authorized
  inventory/management owner. An old approved status is not evidence of
  independent current-submission decisions.
- [ ] Require the resolution, authorized action receipt where applicable and
  scoped request/history readback; preserve original issued lines and decisions.

### 2. `incomplete_material_valuation` — SO-06

- [ ] Bind evidence to the actual current submission and its requirements:
  incomplete valuation, null unit cost, absent current submission, or missing/
  invalid frozen stages. A previous submission, known subtotal or current
  threshold setting does not establish the missing current evidence.
- [ ] Apply the same material mapping after joint review with category 1 and
  stock activity. Keep unknown values unknown; do not assign zero costs,
  retrofit approved rates/stages or recalculate old decisions.
- [ ] Any supported new submission needs its own truthful valuation evidence and
  frozen stages under the approved applicable policy. CFG-11 values, currency,
  effective scope and threshold authority remain missing; no activation follows
  from this checklist.

### Material disposition mapping for categories 1–3

| Emitted label | Reviewed checklist handling and required evidence |
| --- | --- |
| `historical_only` | Historical-only: verify cancellation without residual reservations or consistently fully issued state as applicable; preserve original quantities/history. Owner must approve why no correction applies. Do not retrofit valuation or approvals. |
| `eligible_for_resubmission` | Pending controlled resubmission: verify no issued/reserved quantities, supported state, eligible actor, same project and fresh expected revision. Use only the existing correction/resubmission service after explicit authorization; preserve prior revisions and obtain fresh required decisions. A diagnostic label alone does not satisfy service preconditions. |
| `requires_reservation_release` | Reservation release required: retain exact line/stock evidence and obtain explicit cancellation/replacement authority. Check the service-supported state before action. Already-cancelled residual reservations require manual reconciliation; repeating cancellation does not release them. No direct balance edit is permitted. |
| `requires_unissued_remainder_replacement` | Pending controlled replacement of the unissued remainder: preserve issued quantities and previous approvals; verify original revision, supported state and per-item remainder. The existing replacement path requires `inventory:manage`, a reason and predecessor linkage. Reconcile released reservations and the new submission separately; never amend posted issues. |
| `manual_reconciliation` | Manual reconciliation: retain inconsistent quantities/status, missing decisions or unsupported-state evidence and an owner-reviewed exception. Keep it unresolved until an approved supported resolution exists; do not force a transition. |
| `current_fulfillment` | Current stock activity only: correlate request/revision with the other categories. Do not manufacture a defect, repair or fulfillment approval from this observation. Any no-change conclusion requires reviewed evidence. |

### 3. `current_material_stock_activity` — SO-06

- [ ] Preserve actual request/project IDs, status/revisions and reserved/issued
  quantities; correlate by request UUID with categories 1–2 without double-counting
  distinct requests.
- [ ] Distinguish ordinary `current_fulfillment` from cancelled residual stock
  labelled `requires_reservation_release`. Reconcile line, stock and prior
  movement evidence using exact Decimal quantities; no fictitious movements.
- [ ] Require the approved inventory/management resolution and, if authorized,
  cancellation/replacement receipt plus independent quantity/history readback.
  Group PM financial visibility or Administrative Executive fulfillment eligibility
  does not supply general stock remediation authority.

### 4. `legacy_site_attendance` — SO-02/03

- [ ] Preserve entry/employee/project references, work date, status, record and
  site-submission revisions, `missing_evidence` and the original review history.
  Raw report output includes worked hours and must remain restricted.
- [ ] Route to HR and the assigned project reviewer to verify both current
  submission decisions, effective employment/project evidence and period locks.
  The report labels `historical` entries historical-only; approved entries are
  historical-only only with a covering closed period and no overlapping
  nonclosed period. Otherwise it emits `manual_reconciliation`.
- [ ] Historical-only preserves the exception and originals; it does not prove
  attendance accuracy or repair missing reviews. For other entries, ordinary
  owner correction is only a candidate if the existing submission/state,
  identity, date evidence, reviewer and open-period checks allow it. Missing
  submissions, unavailable recorder/frozen reviewer or unsupported reassignment
  remain manual/policy exceptions. Never copy old approvals onto a successor.

### 5. `historical_attendance_eligibility` — SO-02/03

- [ ] Retain every emitted reason, including combined reasons:
  `employment_period_overlap`, `employment_period_unresolved`,
  `legacy_employment_start_unresolved`, `legacy_employment_date_conflict`,
  `daily_roster_overlap`, `daily_roster_project_conflict`,
  `project_shift_overlap`, `project_shift_conflict` and
  `assignment_evidence_missing`.
- [ ] HR reviews approved effective employment evidence; the assigned project
  reviewer verifies dated roster/shift evidence and project scope. Missing or
  conflicting dates/assignments stay unresolved; do not infer employment,
  reinstate a project, transfer ownership or invoke a leave fallback.
- [ ] Preserve the actual diagnostic: approved attendance with only closed-period
  coverage is `historical_only`; other attendance with only closed-period
  coverage is `locked_period_review`; other cases are
  `manual_reconciliation`. Check SO-03 blockers as well: this label alone does
  not prove an editable period.
- [ ] **Locked-period correction** is a proposed review lane, not an available
  unlock command. Before any correction, retain affected attendance revisions,
  timesheet/period/run/closure references, original snapshots and exact evidence
  digests. HR-03/04 and CFG-10 must authorize calculation consequences, independent
  duties, Finance execution/recovery and replacement-statement handling.
  Proposal approval alone is not execution or settlement.

The supplemental SO-03 `locked_site_attendance` diagnostic emits
`blocked_policy`, with one row per blocker. Retain each actual
`locked_timesheet`, `locked_payroll_period`, `closed_payroll_period`,
`approved_run` or `closed_payroll_run` reference and period bounds; a
timesheet-only row may have no payroll-period UUID. No supported locked-but-
unclosed recovery operation is established. Preserve locks, originals, posted
payroll, statements and audit evidence. No direct status update or reopening.

### 6. `unclassified_evidence` — SO-04

- [ ] Preserve evidence type/UUID, parent/entity and project linkage, creation
  reference, exact current original and every retained version/classification.
  Verify deleted-parent/version status and financial restrictions privately.
- [ ] `historical_only`: retain deleted evidence/history and its restriction.
  `financial_restriction_review`: preserve financial classification imposed by
  parent, canonical contract/invoice type or retained version.
  `manual_classification_review`: require authorized independent item-by-item
  content review. These are classification-review lanes, not permission to
  downgrade or publish evidence.
- [ ] Obtain CFG-14 responsibilities, retention/hold decisions, named director
  acceptance, scope and uploader-independence evidence before any application.
  Existing document/photo classification routes require fresh
  `expected_classification`, `expected_updated_at` and a nonblank 3–500
  character reason; retain the authorized decision and audit receipt separately
  from subsequent metadata/history/access readback.
- [ ] Keep version-only unclassified evidence under an already-operational
  parent unresolved: repeating that parent label returns
  `409 EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED`. No separate version-review
  endpoint or version-uploader independence is established. Do not edit versions
  directly or choose a financial label merely to clear the report.
- [ ] Never relabel financial evidence operational or overwrite bytes. A required
  operational copy needs a separate authorized redacted upload and independent
  content review, preserving the original and all retained restrictions.

Use the existing [SO-06 diagnostic guide](../CLI_ADMINISTRATION.md#restricted-material-reconciliation-so-06),
[historical attendance workflow](../HR_WORKFORCE.md#site-attendance),
[locked-attendance boundary](../HR_WORKFORCE.md#locked-attendance-and-so-03-diagnostics)
and [SO-04 guide](../CLI_ADMINISTRATION.md#restricted-legacy-evidence-diagnostics).
The [document](../../backend/app/services/document_service.py) and
[photo](../../backend/app/services/photo_service.py) services remain authoritative
for classification preconditions. None of their mutation paths was invoked.

## Later authorized readback and report recheck — not executed

1. Obtain separately approved read scope, restricted evidence destination,
   named actor/duty mapping and the applicable policy inputs below. Reverify the
   actual candidate/schema and current service contract before acting. This task
   authorizes no account discovery, live reads or mutations.
2. Capture a complete authorized baseline before remediation. The database report
   has category selection but no project/date filter or overall row limit;
   authorize its actual projection/scope explicitly. It uses repeatable-read,
   read-only transactions and a 30-second timeout **per statement**, without a
   complete-report envelope or total-run deadline.
3. Review and accept each finding-specific disposition; obtain separate
   action-specific authorization before using any supported correction path.
   Record execution receipts in the restricted register. If a path/policy is
   unsupported, retain the exception and stop that action.
4. With separately authorized readers, use existing read endpoints to verify
   persistence, revisions, original history and expected permissions. The
   checked-in [OpenAPI](../openapi.json) and
   [inventory routes](../../backend/app/api/v1/inventory.py) /
   [HR routes](../../backend/app/api/v1/hr.py) locate:
   - `GET /api/v1/inventory/requests?request_id={request_id}&limit=1&offset=0`
     and `GET /api/v1/inventory/requests/{request_id}/submissions`;
   - `GET /api/v1/hr/site-attendance?entry_id={entry_id}&limit=1&offset=0`
     and `GET /api/v1/hr/site-attendance/{entry_id}/history`;
   - `GET /api/v1/documents/{document_id}`, its `/versions` GET, and
     `GET /api/v1/photos/{photo_id}`, under existing entity/classification scope.
   Keep returned details private. Account for new replacement IDs/predecessors.
   Do not treat 403/404, an empty scoped list or a new signed URL as resolution;
   preserve denial/conflict evidence without bypassing the checks.
5. After authorized remediations, rerun the same six-category read-only report
   under the established operations procedure. The following existing command
   is documentation only; it was **not executed**:

```bash
prod exec -T backend python scripts/report_legacy_site_workflows.py \
  --category legacy_material_request \
  --category incomplete_material_valuation \
  --category current_material_stock_activity \
  --category legacy_site_attendance \
  --category historical_attendance_eligibility \
  --category unclassified_evidence \
  --i-understand
```

`--i-understand` is an acknowledgement, not authorization. If separately
authorized for attendance-lock review, select `--category locked_site_attendance`
and retain comparable before/after results separately. Omitting category flags
selects all seven and changes the comparison scope.

Capture stdout/stderr digests, UTC, argv, source/schema identity and exit status
for **both** runs. A nonzero exit, timeout, missing category or truncated capture
is incomplete; earlier streamed rows cannot establish a full count or an absent
category's zero. Accept an empty result as zero only after complete successful
execution and verified capture. No report execution occurred in this task.

| Comparison category | Actual before | Actual after | Delta / unresolved explanation |
| --- | --- | --- | --- |
| `legacy_material_request` | Not supplied | Not run | Unavailable; retain each reviewed identity/disposition. |
| `incomplete_material_valuation` | Not supplied | Not run | Unavailable; retain missing valuation/stage evidence. |
| `current_material_stock_activity` | Not supplied | Not run | Unavailable; reconcile reservations/issues and replacement linkage. |
| `legacy_site_attendance` | Not supplied | Not run | Unavailable; retain missing reviews and historical/locked exceptions. |
| `historical_attendance_eligibility` | Not supplied | Not run | Unavailable; retain each unresolved employment/assignment reason. |
| `unclassified_evidence` | Not supplied | Not run | Unavailable; retain historical, financial and version-only restrictions. |

Compare counts by category **and emitted disposition**, then match identities,
revisions, replacements and reason/blocker references. Explain resolved,
retained historical, still-unresolved and newly observed findings individually.
Category rows overlap and are not a distinct-record total. A lower count is not
proof of correction; historical and current-activity rows may properly remain.
Missing evidence or unexplained differences keep the finding open. Maintain
the approved restricted register and an owner-approved next step for every
unresolved item; do not hide it to meet a target count.

## Missing inputs and queue section 5.1 acceptance

| Missing input | Consequence / required next authorized evidence |
| --- | --- |
| Complete actual OPS-03 baseline and protected register | No verified live finding, actual count or per-finding proposal can be populated. Supply authorized run identity, complete capture/digest and approved restricted destination. |
| Named accountable owners and accepted action duties | No owner is assigned or accepted. Supply authenticated finding-specific acceptance, account/employee/project mapping where required, current eligibility, independence and effective scope; read authority and mutation authority are separate. |
| [SO-06 / CFG-11](../BUSINESS-ROLE-DECISIONS.md#so-06-activation-and-disposition-gate-28-november-2026) | Approved material threshold source/values/currency/effective scope, reviewed real stock/valuation evidence and explicit disposition/action authority remain missing. Do not activate settings or repair stock. |
| [SO-02](../BUSINESS-ROLE-DECISIONS.md#so-02-policy-gate-28-november-2026) | Approved work-date sources and actual mappings are missing. Any unavailable-recorder/frozen-reviewer substitution additionally needs approved delegation, independent confirmation, revision/digest/receipt and escalation rules. Ordinary owner correction supplies no reassignment authority. |
| [SO-03 / CFG-10 / HR-03/04](../BUSINESS-ROLE-DECISIONS.md#so-03-policy-gate-28-november-2026) | Controlled correction/recovery policy, independent named HR/Finance duties, original snapshot linkage, calculation consequences, execution/settlement and replacement-statement rules remain missing. Keep locks and originals; no supported unlock is supplied here. |
| [SO-04 / CFG-14](../BUSINESS-ROLE-DECISIONS.md#so-04-review-gate-28-november-2026) | Approved reviewer/retention/hold responsibilities, real content/version review and independent actor mapping remain missing. Version-only review support and separate version-uploader independence remain unestablished. |
| Authorized correction and separate readback/recheck | No resolution, correction or recheck receipt exists for this task. Supply action-specific approval, persisted result/audit evidence, independent authorized readback and comparable successful reports after actual action. |

Section 5.1 is satisfied only for a verified finding with a reviewed
finding-specific owner/disposition, an owner-approved resolution reference,
an authorized correction receipt where correction is required, and separate
persisted readback plus report recheck. An approved historical/no-change
decision must explicitly retain the exception and explain the absent correction;
it cannot stand in for a required correction receipt. Unsupported actions and
unresolved dependencies remain open. This document does not close OPS-04.

Only approved sanitized summaries belong in the parent reconciliation.
The optional formal-acceptance ledger does not authorize production changes
and is not a new release prerequisite. No production modification, remediation,
policy activation, release or Plane change is authorized or performed.

## Local verification and preservation checkpoint

Source/document review was local and read-only. No application, test, schema,
API, permission, UI or runtime change was made or qualified. No application
tests, browser session, live report, account use or remediation was executed.

Original draft checks passed for 27 relative links, 12 heading/explicit anchors
in both checked-in and local guides, seven existing readback GET paths/query
fields, static role grants/report categories, whitespace and fenced commands. These
are documentation/source checks, not application or live verification.

At the original draft preflight, the new-file target was absent; existing
tracked/nonignored untracked file bytes/modes, HEAD/branch, local refs and
index/staged contents were fingerprinted for preservation. Final link, diff and preservation results
are recorded in the task completion report. No branch switch, ref update,
staging, commit, remote access or shared-ledger edit is part of this handoff.

**2026-12-01 reconciliation: Verified for local documentation only.** Preflight
was clean at the exact `main` revision above. `git diff --check` and all 37
relative-link occurrences (27 distinct targets), including 12 heading/explicit
anchors in working files and `HEAD`, passed. Cited symbols, relevant static
permission boundaries and both retained OPS-03 digests were checked locally.
Only this handoff differs; the other 1,033 tracked/nonignored files retain their
bytes/modes, and HEAD, branch, source refs and index remain unchanged. All
disposition/checklist sections and the overall `Partially Verified` status are
retained. Actual finding review and live corrections remain
**BLOCKED_AUTHORIZATION**.
