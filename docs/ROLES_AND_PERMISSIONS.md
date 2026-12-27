# Roles and permissions

Business sign-in accepts the eleven role keys below. Their current portal and HR grants are defined in [the frontend role fixture](../frontend/src/pages/roles/rolePermissions.json)
and [the backend permission definitions](../backend/app/utils/permissions.py). The
independent [business matrix test fixture](../backend/tests/business_role_matrix.json)
records the 160 historical source decisions separately from later, explicitly
requested catalogue additions. HR workflow permissions remain with HR Manager;
the Inventory Catalogue Manager has its own two catalogue permissions. A role grant is only one authorization boundary:
services also check record ownership, project membership, state, and current account
status.

## Supported roles

| Role key | Display name |
| --- | --- |
| `managing_director` | Managing Director |
| `operations_director` | Operations Director |
| `group_project_manager` | Group Project Manager |
| `mep_project_manager` | MEP Project Manager |
| `quantity_surveyor` | Quantity Surveyor |
| `senior_site_supervisor` | Senior Site Supervisor |
| `site_supervisor` | Site Supervisor |
| `hr_manager` | HR Manager |
| `hr_executive_reader` | HR Executive |
| `administrative_executive` | Administrative Executive |
| `inventory_catalogue_manager` | Inventory Catalogue Manager |

The original eight keys (`admin`, `general_manager`, `operation_manager`,
`project_manager`, `civil_engineer`, `civil_supervisor`, `store_keeper`,
`accounts`) and the later `hr_executive` key are retired. They are not aliases, valid login roles,
assignment options, import targets, seed defaults, or worker privileges. Historical
records and explicit rejection/migration tests may still contain those strings.

The synthetic legacy test route reserves `super_admin` with `platform:access`
and `platform:overview:read`. Business assignments, HR account links, workbook
imports and role cutover use the business catalogue above. The technical portal
defaults to disabled. Its separate operator registry uses an enrolled passkey
followed by a single-use email code and grantable technical capabilities
(`operator.manage`, nine bounded case/custody/view/log grants, and twelve
read-only oversight/monitor grants in [support oversight models](../backend/app/models/support_oversight.py)).
None of those technical capabilities grant any business role or financial or HR
write authority. Browser sessions use a host-only cookie and a separate
server-side session. The [activation procedure](OPERATIONS_AND_DEPLOYMENT.md#super-admin-activation)
describes operator enrollment, ingress, oversight bounds, and production verification.

## Super Admin People & Access

Single-owner activation includes the existing `company.directory.read` grant.
Revision `202605310100` adds it to an already activated, active single owner
with `operator.manage` when missing, records the grant in the audit log, and
revokes that operator's older technical sessions. Sign in again to open
People & Access. Paired operators still receive this grant through the
existing custody workflow. Account changes, session actions, and project
assignments require their own capabilities.

**Change business role** uses the targets returned in the current account
profile. The last usable director can be moved to the other director role while
the anti-lockout rule blocks demotion. The command still requires its existing
review, revision, and passkey checks. Refreshing a profile after access is
denied clears its details and prepared controls.

### Private business accounts

Set `SUPER_ADMIN_ONLY_ACCOUNT_EMAILS` in the private deployment environment to a
JSON array of exact account email addresses. Matching is case-insensitive. These
accounts are omitted from business directory results and totals, project member
lists and manual account pickers. Direct business account lookups and management
requests return the same response as for a missing account. Authorized Super
Admin operators can still find these accounts in People & Access. The account
owner can still sign in and see their own profile. Business workflow summaries
omit the account's display name when it comes from the account directory.
Business audit and log views omit account administration and authentication
events for these accounts. Workflow records, assignments and stored audit
attribution are retained.

## View as User

People & Access offers **View as User** for active accounts to operators with
`company.directory.read` and `simulation.start`. The reviewed preview requires
an open or investigating case assigned to the operator and bound to the
account. Creating a case from the profile also requires `cases.manage`.
Paired custody requires an independent eligible reviewer. Single-owner
custody uses the enrolled owner's passkey in the proposing session.
The preview uses the subject's current business role and the intersection of
the subject's project access and the reviewed case scope. See [the support
preview workflow](LOGGING_AND_REMOTE_CLI.md#view-as-user).

## Feedback access

All authenticated business roles can submit feedback from the portal header.
Inbox reads and status changes require a technical session with
`operator.manage` behind the dedicated support ingress. Status changes also
require the support session's CSRF token and current report revision.
See [feedback and triage](LOGGING_AND_REMOTE_CLI.md#user-feedback-and-triage).

## Project creation boundary

Managing Directors and Operations Directors may create projects with zero or more initial BOQ items and add priced BOQ items later from editable project details. Each later item is validated and audited while the project row is locked; existing items are preserved. Existing director-only CSV/XLSX project and priced BOQ imports remain unchanged. Financial values continue to require `financial:view`.

Group Project Managers may create unpriced projects with milestones in Planning, Active, or On Hold. MEP Project Managers start new projects in Planning. The Projects register and Recent projects dashboard panel show limited summaries of their own projects awaiting first assignment, with the saved status and an assignment notice. These summaries omit financial and client details and remain outside assigned-project dashboard totals. Active membership is required to open project details and edit project status, and explicit revocation removes the entry. Completed and cancelled projects remain read-only. Directors control assignment, budget, and priced BOQ setup.

Directors also choose one of the three nonterminal statuses for an interactive
project creation. Existing terminal records and the separate import path retain
their lifecycle rules. Managing and Operations Directors make direct team
assignments and removals using the current positive project revision. Project
details return scoped action hints for the editor, budget, BOQ, tasks and HR
assignment review. Each write checks current eligibility separately. The Team
view treats approval of a pending HR
assignment request as a separate action. An eligible independent Group or MEP
Project Manager must already be assigned and can act only on the reviewed target
and action. Removing project membership leaves the user account and audit
history in place. [Role parity evidence](role-parity-audit.md)

Rollback: revert the BOQ route/service and matching frontend/API contract changes together using the supported release process. Keep persisted project and BOQ records intact.

## Evidence classification and confidentiality

Document and photo uploads default to `unclassified`; contract and invoice
documents are always `financial`, regardless of casing or whitespace. A user
may explicitly declare new evidence `operational`; this is an uploader
attestation, not automated content inspection. An unclassified or financial
depositor without `financial:view` receives only an opaque upload receipt and
may not read the evidence metadata or content. A separate in-scope director
with `documents:manage` and `financial:view` can review an unclassified item
with a reason; the decision is audited and cannot downgrade known financial
evidence. The owning record's existing project or entity scope still applies.
Operational evidence is visible under those same scope rules. Financial and
unclassified evidence requires `financial:view` for metadata, file links,
originals, previews, lists and exports. Search and count queries apply the same
classification boundary. No role grants were changed. Historical unclassified
evidence requires manual review. Protected file locators return an
authenticated API content path with `requires_auth: true` and
`expires_in_seconds: 0`. The content request and each bounded transfer chunk
check current access. Earlier signed links can remain valid for their original
lifetime of up to 300 seconds. The portal cannot recall bytes already delivered.
D04's business confirmation about company and private document scope remains pending.

Retained document versions, including soft-deleted versions, can only make the
parent's effective classification more restrictive; the stored parent label is
not sufficient to authorize a read. The same restriction covers document media
and history references. SO-04's [restricted evidence diagnostic](CLI_ADMINISTRATION.md#restricted-legacy-evidence-diagnostics)
retains deleted findings as history and flags version-only financial restrictions
without reclassifying anything. An operational copy must be a separately
uploaded redacted file with its own independent content review; never replace
the original or infer a safe classification from its name, MIME type, photo kind
or an actor's role. Actual review/application remains blocked by
[CFG-14 and SO-04 decisions](BUSINESS-ROLE-DECISIONS.md#so-04-review-gate-28-november-2026).

## Permission matrix

| Permission | MD | OD | Group PM | MEP PM | QS | Senior Site Supervisor | Site Supervisor | HR Manager | Administrative Executive | HR Executive | Inventory Catalogue Manager |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `users:manage` | ✓ | ✓ | | | | | | | | | |
| `users:read` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | |
| `projects:manage` | ✓ | ✓ | ✓ | ✓ | | | | | | | |
| `projects:read` | ✓ | ✓ | ✓ | ✓ | | ✓ | ✓ | | | | |
| `audit:view` | ✓ | ✓ | | | | | | | | | |
| `dashboard:company` | ✓ | ✓ | | | | | | ✓ | ✓ | | |
| `dashboard:scoped` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | |
| `reports:view` | ✓ | ✓ | ✓ | ✓ | | | | | | | |
| `reports:submit` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | | | |
| `reports:approve` | ✓ | ✓ | ✓ | ✓ | | | | | | | |
| `inventory:view` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | ✓ | | |
| `inventory:manage` | ✓ | ✓ | | | | | | | ✓ | | |
| `inventory:catalogue:read` | | | | | | | | | | | ✓ |
| `inventory:catalogue:manage` | | | | | | | | | | | ✓ |
| `suppliers:manage` | ✓ | ✓ | ✓ | ✓ | ✓ | | | | ✓ | | |
| `documents:view` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | ✓ | ✓ | |
| `documents:manage` | ✓ | ✓ | | | | | | | | | |
| `financial:view` | ✓ | ✓ | ✓ | | | | | | | | |
| `quotations:view` | ✓ | ✓ | ✓ | ✓ | | | | | | | |
| `quotations:manage` | | | ✓ | ✓ | | | | | | | |

Quotation access is company-wide and read-only for directors, and owner-scoped
for Group and MEP Project Managers. [Quotation Register](QUOTATIONS.md#access)

MD = Managing Director; OD = Operations Director; Group PM = Group Project Manager; MEP PM = MEP Project Manager; QS =
Quantity Surveyor. The grant sets are explicit: a permission does not imply another
permission. Group Project Manager has the 12 MEP Project Manager grants plus
assigned-project `financial:view`. The shared `suppliers:manage` grant covers
supplier registration, updates, compliance and TDS documents.

## HR permissions

HR Manager has permissions for standard employee records,
recruitment, onboarding, attendance recording, leave processing, ordinary HR
documents and compliance, service requests, and HR summaries. Only HR Manager
receives sensitive employee, attendance approval, leave approval, HR policy and
offboarding grants. Directory reads and private documents are separate from
account administration. For leave, the currently linked direct supervisor
makes the final decision through the narrowly scoped self-service review; HR
retains leave visibility and uses the existing leave-approval grant only for
an explicitly recorded fallback or its existing HR workflow. This adds no
role or permission grant. Other manager time recommendations remain advisory
and do not become final decisions. See [HR and workforce](HR_WORKFORCE.md).

[Site Workforce](HR_WORKFORCE.md#site-workforce) has separate permissions.

| Permission under `hr:site_workers:` | Roles and scope |
| --- | --- |
| `read`, `manage`, `allocate` | HR Manager, HR Executive and Administrative Executive. Company site-worker register, trade maintenance, entry of initial identity and salary, project shifts. No staff directory grant. |
| `identity`, `compensation` | HR Manager only. Later passport reads and edits, pay history and proposals for site workers. |
| `compensation_approve` | Managing and Operations Directors. Pending proposals only, independent of the proposer. |

Executives can enter private details at creation only. Their attendance reports
require current project membership. Directors and the HR Manager have company
attendance scope. Project managers and supervisors retain assigned projects.
These grants add no general payroll, technical operator or account privileges.

HR Executive's standard permissions remain `users:read`, `dashboard:scoped`, and
`documents:view`. The source matrix's `reports:view` selection is withheld under
D11 pending owner sign-off; do not restore report access without that decision.
The [HR task assessment](HR_WORKFORCE.md#hr-executive-scope-and-proposed-hr-tasks)
records the source decision and proposed workflows separately.

The backend defines 20 standard and 27 HR permission keys. No current role is
granted `hr:cases:restricted`, `hr:payroll:approve`, `hr:payroll:prepare`,
or `hr:payroll:sensitive`.
HR Manager has `hr:training:manage` for training and `hr:performance:manage` for setting up and calibrating reviews. Linked employees and explicitly authorized current direct managers act only on their own or assigned reviews.
The associated permission-gated workflows cannot be operated by assigning a
current portal role. [Permission definitions and grants](../backend/app/utils/permissions.py)

## Authorization rules

- Administrative Executives can read operational documents on every non-deleted project
  without an assignment. Company documents that belong to no project, and financial or
  unreviewed documents, stay hidden from them. They also manage inventory across all
  projects and shared locations. Neither rule widens their access to project, report,
  approval or finance records.
  [Recorded decision](BUSINESS-ROLE-DECISIONS.md#administrative-executive-access-23-december-2026)
- Only Managing Director and Operations Director have company-wide resource scope.
  Other project-scoped reads and writes require current project membership where the
  owning service enforces it. Quantity Surveyors have effective default scope on
  every non-deleted project with no project-membership history for them; an explicit
  revoked assignment remains an opt-out, and a current active assignment retains
  access. Deleted projects never qualify. An empty membership set does not mean
  unrestricted for other roles. This scope is computed at request time and does not
  create project-membership records. It does not add `projects:read`, expose the
  Projects page, or replace reviewer assignments, confidentiality checks, permission
  gates, or project lifecycle rules.
- The API and service remain authoritative. Hiding a menu or button is not an
  authorization check. Current role, active state, access revision, ownership,
  membership, and workflow state are rechecked on protected actions.
- User management uses target-role ceilings. Directors may manage supported business
  roles directly. HR access requests require HR review and director fulfillment. Self-elevation,
  self-role change, self-deactivation, and self-password reset are blocked. Changes
  to access revoke refresh sessions and pending OTP challenges.
- Imports require `users:manage` and the permission for that import domain. Accounts with
  `inventory:manage` alone can import inventory items and opening stock only, and see only
  their own import history.
  Project and priced BOQ imports require director scope. Queued imports revalidate
  the submitting account before writes.
- Managing Director and Operations Director have company-wide financial read
  access. Group Project Manager can read budgets, priced BOQ, material-request
  costs, invoices and financial summaries for assigned projects. Company-wide
  catalogue costing and finance reconciliation are director-only. Budget edits
  and priced BOQ changes require a director. Invoice and payment writes remain
  unavailable under the current role policy.
- HR Manager retains existing HR permissions, including attendance review.
  Site-report reading and approval are outside the HR Manager grant.
- Managing Director, Operations Director and Administrative Executive hold general
  inventory management. Administrative Executives cannot raise, replace or approve
  material requests, receive delegated approvals or sign off offboarding custody. Stock
  costs stay hidden from them because they lack `financial:view`.
  Quantity Surveyors can submit and correct their own material requests for active
  projects under their default effective scope, or other projects where they have an
  explicit current assignment. A prior explicit revocation opts that QS out of the
  default scope for that project. Material requests retain independent engineering
  and management approval, and financial fields follow the existing read permissions.
  Both supervisor roles can create and correct their own material requests and
  register inventory on assigned projects. They can save and resume private drafts
  and select eligible assets from the registration chain. The assigned site engineer
  verifies a submitted material request. A different assigned Group Project Manager
  then reviews it. When a configured threshold applies, the designated director
  reviews the later stage. Overdue visibility does not confer decision authority.
  Directors and Administrative Executives can process approved requests on any project
  and cancel unfinished ones. Assigned Quantity Surveyors can read submitted registrations,
  and Administrative Executives can read them on every project.
  General catalogue and stock permissions remain separate. Inventory viewers,
  including Quantity Surveyors, can select active shared locations from the
  location-options endpoint and project locations within their current scope;
  revoked-project locations remain hidden. Stock and PDF reads keep their
  project-scoped location check.
  Item options come from the active inventory catalogue and retain existing cost
  masking. The Materials form explains when no active project matches, when a
  project has no active source location, or when the active catalogue has no items.
  It offers project and inventory setup links only to actors with the corresponding
  current management permissions. If no active location or item is configured, an
  inventory manager must maintain that master data; this does not grant QS
  inventory-management access.
  [Inventory routes](../backend/app/api/v1/inventory.py) · [Inventory service](../backend/app/services/inventory_service.py)
- Inventory Catalogue Manager receives only `inventory:catalogue:read` and
  `inventory:catalogue:manage`. Its dedicated catalogue route supports item
  search, active-status filtering, creation, editing, activation, deactivation,
  and safe archival. The supplier lookup returns only active supplier IDs and
  names. Catalogue responses and write schemas omit unit cost; direct access to
  broader inventory, locations, stock, material requests, registrations, supplier
  management, finance, projects, approvals, and user routes remains denied.
  Updates use a locked `expected_updated_at` precondition. Item codes continue
  to use the existing database uniqueness index. Unit changes and archival are
  rejected when inventory history references the item; archived rows are
  soft-deleted, never physically removed.
- Company dashboard access does not imply company-wide project, report, document,
  audit, or financial access. Those paths enforce their own permission and scope.
  Analytics is available with company dashboard, scoped dashboard, or financial
  view access. Company aggregates can include named project rows. Project filters
  require project reading, material analytics requires inventory viewing, and
  costs follow financial read access.
- A deleted project is outside the scope of new document uploads, linked document
  and photo delivery, and inventory registration history. The API filters those
  records before returning list totals or requesting protected bytes. Retained
  records and evidence follow their existing retention policies.
- Submission and viewing are separate report permissions. A submitter without
  `reports:view` may recover only their own allowed work; do not widen the role
  matrix to make a page load.
- Official daily report authoring is available to the two directors, the Group
  and MEP Project Managers, and Quantity Surveyor. The two supervisor roles
  author supervisor updates. Assigned-project scope applies outside the two
  director roles. Daily-report decisions are available to eligible directors,
  Group and MEP Project Managers. The service rejects a
  self-approval and requires project membership for non-director decisions.
  [Role eligibility](../backend/app/utils/permissions.py) · [Report service](../backend/app/services/report_service.py) · [Supervisor service](../backend/app/services/reporting_service.py)
- Quantity Surveyors select an eligible active project in **Site Progress Verification**.
  Default project membership does not create a review assignment: the queue only
  returns submissions assigned to that QS for the current revision. For new
  submissions with completed quantities or areas, an assigned,
  active Group Project Manager confirms after QS verification. Both reviewers
  must be independent of the submitter and of each other. Returns and rejections
  require reasons. In-flight assignments are retained.
- Non-QS site progress, staged inventory and site attendance keep the existing
  technical reviewer order. New technical assignments prefer an eligible MEP
  Project Manager, with an eligible Group Project Manager as fallback. An
  independent HR Manager verifies attendance after the technical reviewer.
  Site attendance access does not grant access to other employees’ personnel
  records or change payroll policy.
- Approval visibility and action eligibility differ. Normal self-approval and
  former global override powers are denied. Each owning workflow service applies its
  own transition and scope checks.

## Verification

Run the source-transcribed role contract and user/auth regressions from
`backend/`:

```sh
pytest -q tests/test_permissions.py tests/test_users.py tests/test_auth.py
pytest -q tests/test_authorization_matrix.py tests/test_scope_authorization.py
```

These database-backed suites require the project's disposable PostgreSQL, Redis and
object-store services. Skipped or unexecuted cases are not release evidence.

The one-time role-data cutover and its external approval requirements are documented
in [Role catalogue cutover](ROLE_CATALOGUE_CUTOVER.md). Production account mapping
and activation are not performed by ordinary role-assignment APIs.

### Material request and approval action responses

Material request records return a typed `allowed_actions` list in the register,
filtered detail, and write responses. Treat it as a snapshot of the current
actor's eligibility. The same API endpoints still enforce current actor,
scope, record state and submitted input at execution time.

| Action | Existing endpoint under `/api/v1/inventory/requests` |
| --- | --- |
| `save_draft` | `PUT /drafts/{draft_id}` |
| `submit_correction` | `POST /drafts/{draft_id}/submit-correction` |
| `resubmit` | `POST /{request_id}/resubmit` |
| `replace_remainder` | `POST /{request_id}/replacement` |
| `reserve` | `POST /{request_id}/reserve` |
| `issue` | `POST /{request_id}/issue` |
| `cancel` | `POST /{request_id}/cancel` |

The register omits requests belonging to a deleted project; history and direct
request operations conceal them. Quantity Surveyors can correct their own
eligible requests in current assigned projects. The assigned Administrative
Executive or existing inventory manager can fulfill after the current submission
has all required independent approvals. Reserve and issue actions reflect
outstanding and reserved quantities. The accepted quantity still depends on
stock, current revision and selected lines under the existing locks.

The material approval inbox advertises decisions for the matching current
submission and open stage of an active project. Decisions for an obsolete
submission, a future stage or a completed project retain their existing service
denial. Generic invoice decisions remain disabled.

### Record actions in reports, registrations, documents and suppliers

Document history shows storage availability only for authorized versions. [Archive retrieval](SHAREPOINT_ARCHIVE.md#copy-only-file-archive) uses a separately approved operator workflow.

These responses include typed `allowed_actions` derived from the current
record and actor. The portal uses the response to show eligible controls.
The action endpoint still checks authorization, record state and revision
where applicable.

| Response | Actions |
| --- | --- |
| Daily report | `edit`, `submit`, `approve`, `reject`, `override`, `export_pdf` |
| Supervisor update | `edit`, `submit`, `review_qs`, `review_engineer`, `correct` |
| Inventory registration | `submit`, `approve`, `reject`, `return`, `correct` |
| Document | `upload_version`, `review_classification` |
| Document version | `approve`, `reject` |
| Supplier | `edit`, `upload_tds`, `deactivate` |
| Recruitment offer | Eligible decision transitions, `convert`, `reissue` |

The possible action names describe the response contract. An empty list means
the response offers no action to this actor in the current state.
Onboarding cases use `can_complete_tasks` for independent checklist review.
See the [recruitment and onboarding workflow](HR_WORKFORCE.md#operational-workflow-guidance)
for the form and file requirements.
