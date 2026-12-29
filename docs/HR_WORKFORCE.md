# HR and workforce

Authorized records offer private PDF actions in the existing views. Employees
can print their own published payslips and issued letters. Staff can print
issued letters within their current scope, and eligible recruitment staff
can preview a saved draft offer. Approved payroll summaries still require
sensitive payroll read access. [Business PDFs](PDF_DOCUMENTS.md)

The HR workspace at `/hr` uses the existing portal sign-in. Its API lives under
`/api/v1/hr`. An employee record has its own ID and can exist without a portal
account. The optional account link requires an active user with the same verified
work email. It never grants a project membership or changes a portal role.

## Who can use it

| Actor | Access |
| --- | --- |
| HR Manager | Workforce records, recruiting and onboarding, employment decisions, protected employee data, HR documents, time and leave, service requests, and offboarding. |
| HR Executive | Standard directory, assigned-project dashboard and documents, and site worker operations. |
| Administrative Executive | Site worker registration, categories, profiles and shifts. Private details are write-only during registration for both executive roles. |
| Managing Director and Operations Director | Review pending site-worker salaries independently. Review and fulfill the account handoff using the existing user service. The handoff does not grant access to the HR directory or private files. |
| Linked employee | Own profile and contact updates, attendance, leave, shared active documents, policy acknowledgments, and HR service requests in `/me/hr`. |

HR Manager holds the operational HR grants. User mutations, platform-wide audit access
and generic project-document viewing remain separate permissions. Workflows
that require independent HR review use two distinct accounts with the same
HR Manager role. The original workbook matrix remains a historical fixture.

### HR Executive scope and proposed HR tasks

The source matrix selects four standard permissions in column J of the
[role matrix fixture](../backend/tests/business_role_matrix.json), but the
HR Executive also has the site worker grants described below. Its standard grants remain `users:read`, `dashboard:scoped`, and
`documents:view`. D11 withholds `reports:view` pending owner sign-off. The
worksheet remains pending review. Column I records historical Manager
selections. It includes broad grants that have since been removed from the
Manager role. The in-app matrix shows the [effective permissions](ROLES_AND_PERMISSIONS.md).

| Task | Current authorization and retained HR Manager behavior | Proposed Executive workflow | Spreadsheet evidence and decision needed |
| --- | --- | --- | --- |
| User directory | `users:read` exposes the standard directory. User mutations use the director workflow. | Read the same standard directory under its existing rules. | Column J selects `users:read`. Owner authorized this grant. |
| Dashboard, reports and documents | Company dashboard and report decisions follow their own grants. Report and generic-document record checks use project membership for scoped roles. | Read the assigned-project dashboard and documents. Site-report access remains withheld under D11 pending owner sign-off. | Column J selects `dashboard:scoped`, `reports:view` and `documents:view`; D11 supersedes the `reports:view` selection for the current role. |
| Onboarding preparation and review | HR Manager maintains employee drafts and checklists. Service checks protect case detail, record changes and evidence. Account fulfillment requires a director. | Prepare drafts and evidence for explicitly assigned employees. Submit a version for Manager review. | No HR workflow selection appears in the source. Decide the employee assignment rule, draft fields, evidence categories, activation reviewer and cases requiring an independent reviewer. |
| Attendance and overtime | HR Manager records manual/CSV time and corrections. Existing review and period locks constrain decisions. `hr:attendance:record` also reaches calendars and roster functions. | Prepare source-linked entries and corrections under a narrower grant. The Manager reviews and controls locks. | Approve source, allowed corrections, date/shift rules and who can reopen a period. |
| Leave and balances | HR Manager manages requests; approval, policy and ledger actions have additional boundaries. Self-service uses linked employee identity. | Prepare an assigned employee's request and allowed evidence for independent Manager review, with narrowly scoped balance reads. | Approve evidence and balance visibility, carry-in consumption, expiry and closed-year correction. |
| HR vault | Ordinary, private, payroll and disciplinary categories are checked separately. A different eligible operator reviews uploaded versions. Generic project documents use a separate route. | Upload assigned employees' ordinary evidence for review. Manager retains confidential access, approval and publication under existing policy. | Decide eligible documents, who can see pending versions and approve retention rules. Column J's `documents:view` applies to generic project documents. |
| Payroll inputs | Approved-source adjustments, independent review and frozen snapshots are implemented behind payroll permissions. Current roles have zero payroll grants. Existing preparation permission also reaches runs and calculations. | Consider a separate input-only permission after policy approval. Finance handoff, compensation, sensitive exports, approval and settlement require separate assignments. | HR must approve the controlled policy reference, pay calendar, worked examples, source and reviewer rules, correction procedure and Finance handoff. |

The application uses `hr_executive_reader` for the new role. The historical
`hr_executive` key remains retired, so dormant historical records do not
inherit the new privileges. The role uses the existing string column and
requires no schema migration or account rewrite. An authorized director
must approve any individual assignment. Preserve onboarding and payroll holds.
The user import and `garrisonctl roles list` use this key through the existing
role catalogue. Before rolling back to a build that predates this key, review
any assigned accounts and record their approved disposition so they retain an
authorized sign-in path on that build.

## Core workflows

The status column describes source implementation and role policy, not live
user acceptance. `CODED` means the API/UI path exists; `PARTIAL` means a known
workflow gap remains; `ROLE_GATED` means no current role has the required grant.
Actual use still requires an active authorized account, linked employee data
where relevant, approved policy values, and the workflow's own checks.

| Area | Status | Available path or boundary |
| --- | --- | --- |
| Organization and employee directory | CODED | HR workspace departments, positions, reporting lines, work locations, primary membership status, employment history and project assignment requests. Approval remains with an authorized project manager or director. |
| Sensitive records | CODED | HR Manager private profile and category-gated documents. Encrypted fields require a dedicated `HR_ENCRYPTION_KEY` and approved key custody. |
| Recruitment and onboarding | CODED | HR workspace requisitions (including requested headcount and persisted HR-authorized rejection reasons), applications, interviews, offers (with optional validity deadlines, `expired` transitions, and immutable versioned terms on reissue), candidate CVs, onboarding checklists and probation decisions. Production account onboarding remains pending. |
| Portal access handoff | CODED | HR request and independent HR review followed by fulfillment through an authorized director account. |
| Personnel workbook | CODED; MAPPING REQUIRED | HR workspace and CLI preview and reconcile employee drafts. Sign-in identity, verified work emails, job-title mappings and account approval require separate verification. |
| Personnel documents | CODED | HR upload, review, version history and authorized download. Linked employees can download ordinary active versions shared with them. |
| Calendars and shifts | CODED | HR workspace review and publication before assignment. Existing approved calendars determine scheduled days and timezones. |
| Workforce roster | CODED | In Attendance, HR can plan one published workday or shift per employee and allocate it to a project. The roster retains cancellations and rejects overlaps, including overnight shifts. |
| Attendance | CODED | HR entry and CSV import, employee correction requests, HR review and period locks. |
| Timesheets and overtime | PARTIAL | HR entry and decisions are available. Employee submission and advisory manager review require the corresponding settings. Payroll processing has no active role grant. |
| Leave and self-service | CODED | HR catalog, policy and ledger functions. Linked employees can view balances, submit requests and use authorized cancellation. |
| Service requests | CODED | Employee submission, explicit HR handoff, response and completion with an optional issued letter, and owner reopening. Overdue reminders require a configured SLA threshold and supporting release. |
| Letters and acknowledgments | CODED | HR Managers can create templates, retain drafts and independently issue letters to linked employees. The workspace also supports policy publishing and My HR acknowledgments. |
| Offboarding | CODED | HR workspace clearance and closure, director fulfillment for linked-account deactivation, and inventory-owner custody receipts. Local revisions 028–032 add store custody, independently reviewed rehire, IT handover and Finance settlement evidence. |
| Reporting | CODED | HR aggregates and filtered CSV, XLSX and PDF exports. |
| CLI | CODED | Registered remote commands use the same API permission boundaries. See [workforce CLI commands](CLI_ADMINISTRATION.md#workforce-administration). |
| Training | CODED | HR Manager manages courses and enrollments and verifies approved employee certificate versions. My HR shows each linked employee their own training and expiry status. Local revisions 033 and 034 retain verification receipts and configure mandatory training by position or site. |
| Performance | CODED | HR Manager opens narrative review cycles. The employee and authorized direct manager acknowledge goals and submit their assessments. HR calibrates the result, the employee acknowledges it, and corrections are retained as addenda. |
| Benefits, reimbursements, compensation and payroll | ROLE_GATED | Benefits, both reimbursement entry points, compensation and payroll require payroll permissions with no current role grant. Compensation and payroll approvals require independent actors. Calculations require an approved policy. |
| Restricted employee cases | ROLE_GATED | The current catalogue grants no restricted-case permission. |

Source references are the [registered HR routes](../backend/app/api/v1/hr.py),
[domain workflows](../backend/app/services/hr_workforce_service.py),
[workspace and self-service views](../frontend/src/pages/hr/), and
[role grants](../backend/app/utils/permissions.py).

### Bounded implementation follow-ups

HR-008 (requisition rejection reasons and requested headcount) and HR-010
(offer validity deadlines, `expired` transitions, and immutable versioned
reissue via `POST /api/v1/hr/offers/{offer_id}/reissue`) are implemented in
code alongside Alembic revision
[`202605310014`](../backend/alembic/versions/202605310014_hr_recruitment_followups.py),
[`HRHiringPanel`](../frontend/src/pages/hr/HRHiringPanel.tsx), and
[`HRWorkspacePage`](../frontend/src/pages/hr/HRWorkspacePage.tsx). These
workflows are included in production and await authenticated acceptance.

### Production deployment and available access

The first HR production deployment was verified on 2026-11-15 at SHA
`be61f5b74ce9701ba83f70261b03fe6219bd2d72`, with Alembic head
`202605310013`. The exact candidate passed [self-hosted CI](https://github.com/nirzaf/garrison-investments/actions/runs/43708858463)
and [production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/43717032813).
Readiness returned `ready` with PostgreSQL connected; sign-in and the service
worker returned HTTP 200. Anonymous HR directory and assignment requests
returned HTTP 401, confirming the authentication boundary only.

The latest verified HR deployment is `21750a2a425f91b4d5811e8ac77f0e3ddec9deb8`.
On 2026-11-17, the live release receipt and a read-only PostgreSQL query both
reported Alembic `202605310061`. Public readiness returned `ready` with the
database `connected` and the unauthenticated HR request queue returned 401.
That historical deployment exposed the four HR Executive grants selected by
the source matrix; current code withholds `reports:view` under D11 pending owner
sign-off. Payroll access was granted to zero roles. No account held the new role and the
live backend registered the HR request CLI commands. No migration ran.
[Production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/44031348063)

The read-only count taken with the first HR deployment showed zero active HR
Manager accounts and zero `hr_employees` rows. Authenticated production
acceptance still requires authorized HR and employee test accounts and an
approved source roster and field mapping. Use restricted references for the
roster and evidence.

### Operational workflow guidance

- **Directory.** Create a draft and record verified work details. Employee edits
  use the displayed record revision. Reporting lines reject cycles and never
  determine project access. An HR Manager reviews activation.
- **Project assignments.** Inspect a linked employee in **Directory & Org** to
  request adding or removing project team access. A project manager with access
  to that project, or a director, reviews the request in **Projects → Team**.
  Approval uses the normal project membership service. HR can follow the
  decision in **My requests**. The organization chart shows work location and
  whether the employee's primary project membership is active.
- **Reviewed employment changes.** In **Directory & Org**, inspect an employee
  and open **Reviewed employment changes**. Propose a transfer (department,
  reporting manager or work location), promotion (position), category
  amendment, or profile name correction. Another HR Manager reviews the
  specific fields and effective date.
  Open **Due employment changes** in **Directory & Org** to find approved
  changes on or after their effective date. Select **Inspect employee** to
  review and apply the exact change. The list flags changes when the current
  employee record differs from the version reviewed.
  HR can apply the approved proposal once the server's business date reaches
  its effective date. Future changes appear as scheduled. An intervening employee
  edit requires a fresh proposal. Application adds one dated history entry,
  checks available position headcount, and clears the former manager's review
  authority when the reporting manager changes. Reporting changes leave portal
  roles and project membership unchanged. Current employees' first, last and
  full names use **Profile name correction**. Contact updates use the directory
  or My HR. Private-vault and self-service saves require the revision from
  their last read. After a conflict, reload the latest values before saving.
  Name corrections affect the current employee record and employment history.
  Previously issued letters retain their recorded contents, and linked portal
  accounts keep their existing identity and permissions.
- **Manager and account reconciliation (CFG-07).** An authorized HR Manager can
  inspect current mappings with `hr employees manager-account-review` in the
  existing CLI. The read-only API is `GET /api/v1/hr/manager-account-review`.
  It returns current employee/manager/account IDs, employee code, revision,
  current account roles and issue codes, with counts independent of pagination.
  Use `--employee-id ID` for a representative report; pages are limited to 100.
  Missing/ineligible managers, cycles, missing/inactive/deleted accounts,
  unsupported roles, identity mismatches and pending leave maker/subject
  conflicts require review. Counts include current employees only; a missing
  manager is a fact for HR to resolve or explain, including top-level positions.
  The report emits no email, name, employment dates, compensation or leave
  reason/type and inherits the HR API's `no-store` response policy. Ordinary
  access auditing remains enabled.
  A clear technical report does not approve the roster or authorize a change.
  Real reconciliation remains `BLOCKED_POLICY` until a versioned HR-approved
  private source and verified identity mapping are supplied; application remains
  `BLOCKED_AUTHORIZATION` until the named operator has explicit authority.
  Use the existing employee update or independently reviewed employment-change
  workflow and separate director account-link handoff only after those gates.
  Reporting relationships grant no role or project membership. Final leave
  routing needs neither `line_manager_reviewer_id` nor the advisory feature flag.
  See the [CFG-07 execution record](HR_COMPLETION_LEDGER.md#garr-57-cfg-07-local-execution-2026-11-28)
  and [CLI readback guidance](CLI_ADMINISTRATION.md#manager-and-account-reconciliation).
- **Contract renewals.** For an employee in the contract employment category,
  upload the current contract and renewal as separate dated contracts in the HR
  vault. Each needs an approved version. In **Reviewed employment changes**,
  choose the exact versions and a start date one day after the current contract
  expires. The new end date comes from the renewal document. A different HR
  Manager reviews the proposal and can open the exact evidence. When due,
  apply the approved renewal to append the term and evidence to employment
  history. The next renewal starts from the last recorded contract term. If a
  newer renewal-document version is approved before application, submit a fresh
  proposal. Dates in this workflow record reviewed terms. Contract expiry itself
  does not change employment status, payroll or portal access.
- **Account handoff.** One HR actor requests a provision, link, role change,
  deactivation, or reactivation. A different HR Manager approves it. A director
  completes it. Provisioning requires a verified work email, employee code,
  work phone, approved role, and securely issued temporary password. For an
  existing account, confirm its ID and matching work email before linking.
- **Workbook.** Preview the CSV/XLSX in the restricted workspace.
  Check missing emails, existing matches, and role mappings. For rows requesting
  a new portal account, the preview also flags missing Employee ID and Mobile
  Number without displaying or storing the supplied values. Confirm the work
  phone and employee code separately in the director's approved account handoff.
  Import applies only
  to employee drafts and optionally the HR access queue. The queue still
  requires approval and director fulfillment. Do not store real workbook rows
  in this repository.
- **Recruitment.** Open an approved requisition before adding applications.
  Record interviews and evaluation, then draft and approve the offer. Convert
  an accepted offer once to an employee onboarding case while the requisition
  is open and has a vacancy. The final conversion marks the requisition filled
  in the same transaction. Retrying a successful conversion returns the same
  onboarding case. Use **Mark closed** to end recruitment with vacancies still
  open. Record checklist
  evidence and finish the checklist before activating that employee.
  In **Candidate CVs**, select a candidate and upload the confidential file.
  Another HR Manager can download the pending version for review and approve or
  reject it. A replacement keeps the last approved version available until
  review is complete.

  The recruitment API records requisition state changes, records the approval
  actor, and persists `rejection_reason` on the requisition record (omitted
  from `ActivityLog.new_values` so confidential narrative is not exposed in
  broadly visible audit feeds). Offers support an optional `valid_until`
  deadline (valid through `business_today() <= valid_until`), transition to
  `expired` after `valid_until`, enforce optimistic `expected_version_number`
  checks on decisions, and support immutable versioned reissuance
  (`version_number`, `supersedes_offer_id`, `superseded_by_id`, `superseded_at`)
  via `POST /api/v1/hr/offers/{offer_id}/reissue`.
  Offer list, detail, and mutation responses use `allowed_actions` for decisions
  on the current terms, conversion, and reissue. **Reissue offer** is available
  when the application can proceed, the source offer can be superseded, and no
  other open or accepted offer blocks a replacement. A source with an approved
  PDF also requires permission to attach a replacement. An eligible expired or
  declined offer can be reissued. The portal disables submission during refresh
  and sends the offer timestamp. After a conflict, it reloads the actions and
  keeps entered values when the same source remains eligible.
  Conversion is available for an accepted offer while its application can proceed
  and the requisition is open with a vacancy. The service checks current state and
  supplied decision preconditions under the existing locks.
- **Onboarding checklist.** A reviewer sees **Complete task** when the open
  case's response permits checklist completion for that reviewer. An employee
  with HR access can read their linked case through the authorized workspace.
  Completion requires an independent reviewer and checklist evidence. The
  portal sends the task timestamp so a reviewer can reload after another update.
- **Probation.** Set the agreed end date on the direct-hire case or supply the
  approved probation duration when converting an offer. After the checklist is
  complete, start probation from the case. An HR Manager records a reason and
  either extends the period or confirms employment. Confirming an employee
  whose category is still Probation requires an explicit category choice. The
  employment history records the decision and actor. Use Offboarding to handle
  a separation.
- **Application shortlist.** Under **Recruitment → Applications and
  interviews**, find applications by candidate name or code and optionally
  filter by stage. Move an applied application to screening, then select
  **Shortlist application** to record the decision. The selected page supplies
  eligible choices in the interview and offer forms. An interview can be
  scheduled after shortlisting. Evaluation requires a completed interview,
  and offer drafting requires evaluation. Open **Application stage history**
  for recorded stage decisions and actors. Existing records already at
  interview or evaluation keep that stage and their earlier history.
  When scheduling, search for an active **Portal interviewer** by name or
  exact employee code. The results display employee codes where recorded
  so you can distinguish people with the same name. Verify the account
  before sending the in-app invitation. The notification asks the interviewer to
  contact HR for details. It contains no candidate, date, or feedback and
  opens no recruitment record. Cancelling an assigned interview sends a
  similarly limited notice to the interviewer. Leave **No invitation**
  selected for a round without an assigned portal account.
  Use **Candidate offer files** to upload a confidential PDF for a candidate.
  A different HR Manager reviews the upload. Select the approved PDF on the
  offer form. **Download offer file** opens the exact approved version
  attached to that offer. To reissue an offer with a file, approve a
  different PDF and select it for the new offer. The superseded offer keeps
  its original file.
- **Application withdrawal.** Under **Recruitment → Applications and
  interviews**, open **Withdraw application** on the relevant application.
  Record the reason and either the approved retention policy reference and
  review date or the need for a retention policy review. Withdrawal cancels
  scheduled interviews and closes outstanding offers for that application.
  An accepted offer requires a separate disposition. Completed interviews,
  historical offers, the candidate record, the CV and the candidate's other
  applications remain available under their existing permissions. The review
  date is for follow-up. Files remain retained until the authorized records
  process decides their disposition.
- **Candidate rejection correspondence.** Create a **Candidate rejection**
  template under **Policies & Requests** using the approved wording and
  optional `{candidate_name}` and `{position_title}` placeholders. In
  **Recruitment**, reject the application with an internal reason. This
  closes its scheduled interviews and open offers. An accepted offer
  requires separate resolution. Open **Candidate correspondence** to
  prepare a draft. Another HR Manager reviews and approves the retained
  text for manual handoff. Rejected drafts remain in history. The internal
  rejection reason, interview feedback, and candidate contact details are
  outside the template. Approval records a decision without sending mail
  or recording delivery.
- **Files.** An upload creates a pending version. A different HR Manager
  reviews it. Active versions stay available while a replacement awaits
  approval. The API authorizes every download and issues a short-lived URL.
  My HR personnel documents show active ordinary versions explicitly shared
  with the linked employee.
- **Company policy editions.** In **Docs & Compliance**, select
  **Upload company policy file** for a company-wide ordinary file. Another
  HR Manager approves the file version. In **Policies & Requests**, publish
  an edition with its own policy code, edition label, effective date and
  summary. Select the exact approved file or publish a text-only policy.
  To replace an existing edition, select it under **Replaces policy edition**.
  The new edition becomes current on its effective date. Uploading a new
  file version leaves existing publications pinned to their original files.
  Employees acknowledge each required edition in **My HR** and can reopen
  earlier editions they acknowledged. For an old file link with an
  unknown version, HR republishes the approved version after review.
- **Time and leave.** HR staff prepare calendars with actual workdays, effective
  dates, an IANA timezone and holidays. A different HR Manager approves, then
  an HR Manager publishes the calendar. A published calendar cannot be edited.
  Use a new code for the next calendar in the same scope. It can follow the
  current one or [replace it from a future day](#rest-days-and-the-last-working-day).
  Submit, approve and publish revalidate the stored timezone. Submitted or
  approved calendars with an invalid timezone can return to draft under the
  existing review rules for correction and another review. Published records
  remain immutable; invalid published data requires authorized reconciliation.
  Assign shifts within a published period and correct them as described in
  [Correcting a shift](#correcting-a-shift). The employee schedule lookup prefers
  an assigned shift, then an applicable employee or site calendar, then the
  explicit company default. New attendance records retain the schedule used and
  validate clock-in dates in its timezone. Manual entries can be recorded when
  there is no schedule, with workday and shift information left unknown.
  Attendance CSV import validates the file before applying all rows. The
  preview shows both validated timestamps with their supplied UTC offsets.
  For overnight work, use the check-in date in the applicable calendar's
  timezone as the work date, and the actual next-day date in the check-out
  timestamp. A row with only one clock time blocks the batch. Leave both
  fields blank only for an entry without clock times. An
  authorized supervisor can recommend entries when the policy applies. An
  independent HR Manager approves or returns entries. Review attendance,
  pending corrections and overtime before locking a timesheet period.
  The same import is available through
  [garrisonctl](CLI_ADMINISTRATION.md#workforce-administration).
  Staff can submit their own
  leave. Paid balances use an auditable ledger and the approval transaction.
  A cancellation after approval reverses the debit. An employee can cancel their
  own draft or submitted request from My HR before the approval decision.
  For a draft or rejected request they submitted, they can choose **Edit leave
  request** in My HR, correct the fields and resubmit the same record.
  Rejected requests show HR's reason before editing. Resubmission rechecks
  attachment eligibility, date overlap and the current reporting assignment.
  The assigned current direct supervisor makes the final decision. HR can see
  leave requests and acts as the final approver only after the request has been
  explicitly routed to HR for a recorded supervisor-unavailable reason. If no
  active HR approver is configured, the request remains pending and the portal
  reports that routing issue instead of approving it automatically.
  Leave projections expose actor-specific `allowed_actions` and current route
  status; HR decision, fallback and route-refresh receipts use the same projection.
  The leave queue pauses decisions and routing changes while it refreshes. A
  supervisor restoration confirmation stays open with its reason while the
  request refreshes at the same revision. When the revision or eligibility
  changes, the confirmation closes so HR can review the current assignment.
  HR sees final actor/time and the current eligible supervisor's display name.
  Self-service shows only the employee's result/time; supervisor queues contain
  scheduling fields, status and revision, without leave type, reason or attachments.
  **Needs rerouting or setup** filters current route/setup issues before pagination.
  `reconciliation_status` flags approved legacy cross-month requests missing their
  historical work dates; it does not certify entitlement or balance reconciliation.
  Rejection and approved-leave reversal need a reason. Final approve/reject
  decisions and cancellation of already approved leave require the displayed
  revision. Draft and submitted self-cancellation remain compatible without a
  request body; if a revision is supplied it is still checked. A 409 reloads
  current records without replaying the write.
  Historical manager advisory fields remain available as history and never gate
  a supervisor's final leave decision. HR responses retain `no-store`, and browser
  query keys bind to the actor and are cleared when the account changes.
  My HR previews the leave days from the published work schedule. A shift's
  calendar takes precedence for its dates, followed by the employee calendar,
  site calendar and company default. Only workdays that are free of holidays
  count. A permitted half day counts as 0.50 on a single scheduled workday.
  My HR offers active leave types applicable to the dates entered; managed
  types need approved policy coverage for every selected date. Changing the
  dates refreshes availability. Without selected dates, it checks availability
  for the current business date. The server checks coverage again when quoting
  and submitting. HR's leave catalog continues to show inactive types, and
  historical requests retain their leave-type label. If the original type is
  inactive or unavailable for the selected dates, choose a currently available
  type before resubmitting; the original request details remain available for review.
  Requests need calendar coverage for every date and must stay within one
  calendar year. Missing coverage or an invalid stored calendar timezone blocks
  quotes, submission and final approval with `LEAVE_SCHEDULE_MISSING` (409),
  identifying the first unresolved date. Multiple effective shift assignments
  block with `LEAVE_SCHEDULE_AMBIGUOUS` (409). An invalid assigned calendar does
  not fall back to another calendar. A schedule lookup with no coverage retains
  unknown (`null`) workday information and displays the uncovered date.
  HR must supply approved workdays, holidays and effective coverage before
  publication; no standard weekend or actual holiday list is inferred.
  The server recalculates on submit or resubmit and stores the resulting units.
  Existing submitted requests and ledger entries retain their recorded units.
  Leave request updates are delivered through the portal and email where the
  recipient has an eligible active account and email delivery is configured.
  Notification delivery does not change the request decision. New email-enabled
  notifications and their `task_outbox` dispatch rows commit together. Celery
  beat submits queued work every minute; a broker acceptance is not a delivery
  receipt. The notification becomes `sent` only after provider acceptance.
  Ambiguous transport outcomes are marked for manual reconciliation and are not
  automatically resent; old notification records are not backfilled.
  Final approve, reject and approved-leave reversal actions require the revision
  displayed with the request. A stale decision must be reloaded and reviewed;
  it is never retried against a freshly fetched revision automatically. Route
  changes are explicit and audited. A leave action alert for an earlier route or
  revision stays in notification history with a neutral no-longer-actionable
  state and is excluded from the actionable unread count.
  A valid temporary HR fallback can be restored to the current supervisor only
  through the advertised, revision-bound action with a recorded reason. The
  server rechecks the route and excludes the employee and request submitter from
  reviewer actions.

  **Company leave rules and activation.** The managed annual profile implements
  zero annual entitlement in the first calendar year of service, a second-year
  entitlement selected from an HR-approved joining-date bracket, and 14 days
  from the third service year. The approved profile must cover all 366
  month/day values exactly once; the portal intentionally supplies no
  second-year bracket values. HR must enter and independently approve the
  company's exact 4–14 day bracket before posting. Annual entitlement is due
  at the beginning of the calendar year. The profile records whether the
  required seven-day block is measured in calendar days or chargeable workdays;
  that basis also needs an approved value. Managed casual leave posts 0.50 day
  per completed service month in the first year and seven days at the beginning
  of each later year. The managed rules do not carry unused leave forward.
  The accrual preview and year-end workflow use the approved policy and ledger;
  they do not fill missing historical balances automatically.

  Before deciding a managed annual proposal, review its **Rule source / revision**,
  inclusive effective window and **Second-year annual entitlement brackets** table.
  The table shows every supplied range and exact decimal entitlement, including
  February 29 and ranges that continue through year-end. Approval revalidates
  the stored profile under the existing leave-type decision lock; incomplete,
  overlapping, out-of-range or unsourced rules return
  `LEAVE_POLICY_CONFIGURATION_INCOMPLETE` (409) without activation or posting.
  A proposal cannot approve itself, and review alone never posts a credit.
  The [CFG-01 execution record](HR_COMPLETION_LEDGER.md#garr-51-cfg-01-local-execution-2026-11-27)
  remains `BLOCKED_POLICY`: authorized repository sources contain no approved
  versioned company bracket table or associated effective window and independent
  decision. Synthetic regression values establish technical behavior only.

  **Seven-day annual block (CFG-04).** The approved policy must explicitly supply
  `calendar_days` or `chargeable_workdays`; a missing or unknown stored basis is
  unverified. Calendar assessment joins adjacent full-day request intervals.
  Workday assessment counts distinct frozen scheduled dates and can join requests
  across a gap only when the published calendar proves it contains no workdays.
  Half-day requests do not establish a full-day block, and an ordinary annual
  request can be shorter than seven days. A completed qualifying block needs
  matching employee/type/year debits for the exact request units. Other unresolved
  or future requests cannot undo that evidenced block. A block ending today
  remains scheduled under the existing inclusive-end convention. Year-end
  closure uses the same assessment and still rejects an unmet or unverified
  block; no closure waiver or independent exception authority is configured.
  The [2 December 2026 responses](HR_COMPLETION_LEDGER.md#policy-clarification-intake--2-december-2026)
  confirm that the employee must take the leave and that exceptions are
  inapplicable. Approval of the block basis and effective window remains open.
  The [CFG-04 execution record](HR_COMPLETION_LEDGER.md#garr-54-cfg-04-local-execution-2026-11-28)
  records the earlier synthetic boundary checks.

  Newly configured managed leave types stay inactive and marked
  `policy_required` until an approved policy is available. HR must reconcile
  each employee's opening balance and due accrual history with a reviewed
  baseline before applying a managed policy to live balances. The service uses
  current continuous employment periods and recorded category history; a
  rehire is treated as a new service period. Where period records exist, the
  single open period must match the current profile's verified joining date;
  all recorded starts must be known and periods must not overlap. A rehire
  must follow the previous period's inclusive last working day. Missing or
  inconsistent history remains unresolved (`LEAVE_ACCRUAL_EMPLOYMENT_PERIOD`),
  and balance projections report it as unverified. Managed category lookups
  for the current service year begin at that verified current start, so a
  pre-rehire category or separation cannot determine the new period's credit.
  The completed-month convention clamps each offset from the original start:
  a January 31 start reaches February 28/29 and then March 31; a February 29
  start reaches March 29. These are implementation conventions requiring HR
  acceptance, not an approval receipt. The [CFG-03 execution record](HR_COMPLETION_LEDGER.md#garr-53-cfg-03-local-execution-2026-11-27)
  remains `BLOCKED_POLICY` pending a versioned HR decision, effective window,
  independent review and verified employment-period evidence. Different
  approved rules require a new reviewed version and preserve posted history.
  Sick, maternity and unpaid leave remain pending approved eligibility,
  entitlement/allowance, pay, evidence, half-day and expiry rules, with a source
  revision, effective window and independent reviewer. The
  [policy intake](HR_COMPLETION_LEDGER.md#2-sick-maternity-and-unpaid-leave)
  records the proposed terms, jurisdiction discrepancy and first-year casual
  accrual difference. New types and policy drafts remain inactive.
  Availability, quotes and requests validate the selected stored
  managed profile; a generic fallback cannot conceal an incomplete profile or
  skip managed credit reconciliation on a legacy type. Genuinely applicable
  generic rules retain their existing category precedence. See the
  [CFG-05 execution record](HR_COMPLETION_LEDGER.md#garr-55-cfg-05-local-execution-2026-11-28)
  for the missing inputs and disposable synthetic evidence. These tests do not
  establish company policy, payroll deductions or statutory entitlements.

  **Opening balance reconciliation (CFG-06).** HR must provide a reviewed
  source revision with verified employee UUIDs, leave type/year, balance,
  as-of date and already recognized due dates. Resolve missing, duplicate and
  conflicting source rows privately before staging an adjustment. Names and
  emails do not select employees. The existing baseline preview/apply validates
  the complete approved managed policy, binds the digest and receipt replay to
  the reviewing actor, and refreshes locked state before comparing the digest.
  Existing approved leave debits remain in the ledger snapshot; recognized
  annual or service-month credits are not posted again. A baseline cannot
  create positive entitlement; an additional credit requires the approved
  accrual path. The CLI checks both the receipt and exact balance readback.
  No authoritative roster or application authorization is supplied by the
  repository records. Actual reconciliation remains `BLOCKED_AUTHORIZATION`;
  local synthetic verification in the
  [CFG-06 execution record](HR_COMPLETION_LEDGER.md#garr-56-cfg-06-local-execution-2026-11-28)
  is not approval to change employee balances.

  Direct supervisors can review only their currently linked direct reports in
  **My HR → Leave reviews**. HR retains company-wide leave visibility under its
  existing HR permissions and can record an explicit, reasoned fallback when a
  supervisor is missing, ineligible, on approved leave, or temporarily
  unavailable. Routing changes are revision-checked and audited. No business
  role or permission grant is added by this workflow.

  **Employee data quality review.** HR Managers with sensitive employee access
  can use **Directory & Org → Employee data quality review** to page through
  missing or future birth dates and unresolved employment start evidence. The
  read-only projection also flags missing historical starts, overlapping service
  periods, and disagreement between the current profile and its service history.
  Consistent completed separations and rehires are retained without a spurious
  current-start finding. Issue rows contain employee references, issue codes and
  correction guidance, without source dates. `issue_counts` returns sanitized
  totals for each issue code across all findings, independent of the selected
  page; one employee can contribute to more than one count. These counts retain
  the same restricted HR permission for OPS-03/06 follow-up.

  **Inspect employee → Encrypted Private Vault → Verified date of birth** uses
  the existing employee-scoped private-profile API. HR must consult its reviewed
  source record before saving. Future birth dates are rejected; unresolved dates
  stay unset. A successful correction advances the profile revision, records the
  actor and changed field names without the date in the audit payload, and
  refreshes findings. A stale save returns a revision conflict; **Reload private
  vault** retrieves the current profile. Name changes still use the independent
  reviewed employment-change workflow, and recorded service periods cannot be
  overwritten through the ordinary profile editor. There is no bulk correction
  or inferred-date backfill.

  **Live CE-03 gates:** Local synthetic verification is not a live employee audit.
  Live counts, owner dispositions and corrections require explicit authorization
  for restricted HR access, an HR-owned verified source roster and supporting
  source records, and named owner review (including independent review wherever
  the existing correction workflow requires it). None was supplied or executed
  for this local change. See the [CE-03 execution record](HR_COMPLETION_LEDGER.md#garr-50-ce-03-local-execution-2026-11-27).

  **Celebrations.** The dashboard lists birthdays occurring from today through
  the next six days, showing employee name and month/day only. It lists work
  anniversaries from today through the next 29 days with completed service
  years. February 29 birthdays and anniversaries are displayed on February 28
  in non-leap years. Results are paginated, require an authenticated active
  business role, and are returned with private no-store caching. Existing
  employee data is not backfilled by these read-only views.
  In **Leave → Leave policy proposals**, an HR Manager enters an inclusive
  effective window and entitlement terms. A different HR Manager approves or
  rejects the proposal. Approved windows for the same leave type and
  employment category cannot overlap. A category-specific policy takes
  precedence over the all-categories fallback. An approved policy must permit
  a negative balance for every date in the requested interval before approval
  can overdraw it. Existing undated approvals remain visible as legacy
  fallback rules and carry no independently reviewed effective dates.
  In **Leave → Post approved leave accrual**, preview an employee, paid leave
  type and closed calendar year or month. A dated, independently approved
  policy must cover the entire period, and employment history must show
  continuous eligibility in one category. Monthly accrual uses differences
  between rounded cumulative totals so twelve months equal the annual
  entitlement. Set **Catch-up end month** to review a range of closed months
  in the same year. The preview shows posted ledger references and days still
  due. An ineligible month prevents posting the range. Confirmation credits
  all missing months together, and an identical retry returns the same ledger
  references.
  Reconcile years with opening balances or manual accruals before using this
  workflow. Policies default to full periods. HR can propose calendar-day
  proration for monthly or annual accrual, subject to independent policy
  approval. The prorated credit is the full period's credit multiplied by the
  fraction of calendar days employed and eligible, rounded to two decimals.
  The join date counts. The last working day counts unless HR turns off
  **Count the last working day** when proposing the policy. One
  approved policy still has to cover the full requested period. The employee
  must have continuous eligible history in one category for the credited
  dates. The preview and receipt show the credited date range.

  Scheduled posting is disabled by default. After HR has approved and
  selected dated policies for automation, configure
  `HR_SCHEDULED_LEAVE_POLICY_IDS` as a JSON array of those policy UUIDs in
  both Celery worker and beat. At 05:15 UTC, generic policies consider the
  latest closed business month and the prior calendar year. Managed profiles
  consider the current calendar year: annual credit and later-year casual
  credit are due on January 1; first-year casual credit is due only on the
  completed service-month date. A later run catches up missed managed due
  dates within that year. These are existing implementation conventions;
  synthetic tests do not establish HR acceptance of the year/service rules
  or bracket table.
  The job applies the same eligibility and reconciliation checks as manual
  posting. An existing positive legacy credit requires a valid reviewed
  baseline for the exact employee, type, year and policy; recognized due
  dates are not credited again. Each applicable category-specific policy
  must be selected by its own UUID. An approved, unselected policy remains
  outside the schedule. Older missing periods use the existing reviewed
  catch-up workflow. Existing manual and scheduled receipts survive retries.
  The job reports aggregate posting and blocked counts. Each credit has
  a ledger receipt and a scheduled audit event. Set the array to `[]` to
  disable future automatic credits.
  Actual managed-policy selection remains blocked on approved CFG-01–08
  inputs, independent policy decisions, baseline/calendar/reviewer coverage,
  and separate environment authorization. Keep
  `HR_LINE_MANAGER_REVIEW_ENABLED` and `HR_SELF_TIME_SUBMISSION_ENABLED`
  unchanged unless separately approved. See the
  [CFG-09 synthetic verification record](HR_COMPLETION_LEDGER.md#garr-59-cfg-09-local-execution-2026-11-28).
  In **Leave → Review year-end leave rollover**, reconcile posted accrual,
  outstanding leave and both years' balances before previewing the transfer.
  The dated policy effective on 31 December sets the carry cap. Excess days
  expire only when that policy explicitly authorizes year-end expiry. The
  preview uses the posted ledger and does not calculate missing accrual.
  Confirming the preview posts the transfer and expiry together and closes
  the source year for the selected employee and leave type. A later change
  to a closed year requires an audited correction workflow.
  In **Leave Requests**, filter by request status. The queue loads 25
  records at a time and reports the total matching count.
  An HR reviewer can choose **Reverse approved leave** on an approved request
  and enter a reason. The portal checks the original debit and posts one
  offsetting credit, preserving the original. The employee can see the
  cancelled status and reason in My HR. When approved payroll covers the
  employee and request dates, the portal directs HR to the payroll correction
  procedure instead.
  If an HR approval or cancellation response is interrupted, reload the request
  and check its saved status and balance. Replaying a committed decision with
  the old revision returns a conflict and leaves the ledger intact.
- **Performance reviews.** HR creates the review cycle and drafts the goals in
  **Performance**. Before opening the draft, link the employee and authorize
  their current direct manager through the employee directory. The employee
  and manager use **My HR → Performance reviews** to acknowledge the retained
  goals, record progress and submit their respective assessments. HR calibrates
  the review. The employee sees the assessment at that stage and acknowledges
  the final text. HR can append corrections to the closed record. This workflow
  uses narrative assessments by default. To use ratings, enter the agreed
  scale when creating the cycle. The employee, manager and HR choose from those
  labels. HR records the final label during calibration. The portal applies no
  default weights or scoring formula.

  If the direct manager changes before calibration, authorize the replacement
  in the employee directory, then use **Hand off to current manager** on the
  review and record the reason. The replacement acknowledges the goals and
  submits a separate assessment. The employee’s submission is retained and
  the former assessment stays in HR history. Published reviews keep the
  original handoff and assessment history.
- **Training.** In **Training**, create a course and enroll a current
  employee. Use **Update enrollment** on an open enrollment to record
  progress, a no-show, or cancellation. A conflicting update requires a
  reload. Upload their ordinary training-certificate PDF with the issue date
  and optional expiry. A different HR Manager approves the file version in
  **Docs & Compliance**. Choose that exact approved version and the completion
  date, then verify the enrollment. Refresh the training view if approval was
  recorded in a separate session. A renewal uses a new enrollment and new
  approved evidence. Existing receipts retain the exact version used at
  verification. **My training** shows the linked employee’s own completion
  and expiry dates.
  Open **Mandatory training rules** to require a course for a job position,
  primary project site, or both. A combined rule requires both to match. Rules
  show the current requirement to HR and to the linked employee. Overlapping
  rules show one requirement per course. A valid verified certificate meets it,
  an open enrollment shows Enrolled, and an expired certificate without a new
  enrollment shows Expired. Rule changes leave enrollment and certificate
  history intact.
- **Offboarding.** Record a real separation date and clearance references.
  Where the employee has a linked user, fulfill the deactivation through the
  account queue before closing the case. Closure verifies the director's
  recorded action and that the account is inactive. Open **Inventory custody
  evidence** and give the inventory owner, who must be a director, the case ID. The owner records receipts
  against posted stock returns, then attests that custody is cleared or explicitly
  waived. A flag or newly recorded return requires fresh sign-off. Use **Refresh
  custody evidence** to reload the receipts and clearance before closing. Legacy
  completed cases keep their history. Open cases with legacy clearance require
  the inventory owner's attestation. The inventory owner verifies the physical
  handover and records exceptions under the approved operating process.
  For IT clearance, give a director the case ID from **IT handover evidence**.
  The director opens **Access & Workbook → Offboarding IT handover** and records
  an opaque evidence reference for each returned or outstanding device.
  An unresolved device requires a return or a documented exception specific to
  that device. The director signs off after all devices are resolved and any
  linked portal account has a verified deactivation. This sign-off attests
  to external credentials and custody handled by the operator. HR can inspect
  the receipts and close the case after sign-off.
  For Finance clearance, open **Finance settlement evidence** and give a
  director with Finance access the case ID. In **Access & Workbook**, open the
  case, then propose the externally verified outcome and enter an opaque
  evidence reference. A different director approves or rejects the current
  proposal with a review reference. An approved outstanding balance, a rejected
  record or a pending proposal blocks closure. An approved reconciled settlement
  or nothing due clears Finance. A newer proposal reopens that clearance and
  requires review. HR can view the receipt before closing. Keep monetary
  calculations, advance details and payment proof in the controlled Finance
  record. The portal retains the reviewed outcome and its references.
- **Rehire.** At offboarding closure, record the approved rehire eligibility.
  In **Directory & Org**, inspect the former employee and open **Reviewed
  employment changes**. Propose rehire against the latest eligible separation
  with a new start date and category. A different HR Manager approves it. Apply
  the approved proposal on or after its start date. The returning employee retains
  their employee code and historical records and starts a fresh onboarding
  checklist. Review their current assignment and any remaining portal project
  memberships before initiating a new access request for director fulfillment.
  The recorded periods show the original end date and the new start. A missing
  historical start remains unrecorded.
- **Letters.** In **Policies & Requests**, save a template, search for the
  employee by name or code, and preview the letter. Employee name, code, join
  date, and employment status come from the employee record. Save the preview
  as a draft for independent review. A different HR Manager selects the employee,
  opens the saved letter and issues it or rejects it with a reason. If employee
  data changed, prepare a new draft. Issued letters appear in **My HR → My issued
  HR letters** for the active linked recipient. Saved text and rejection reasons
  are encrypted with the HR key. Salary confirmation requires an HR Manager
  with payroll-sensitive access to prepare it and a different authorized
  HR Manager to issue it. Include `{base_salary}`, `{salary_currency}` and
  `{pay_frequency}` in the template. The portal takes those values from
  the current independently approved compensation term and binds the letter
  to that term. If a different term becomes effective before issuance, prepare
  a new draft. Only the linked employee can retrieve the issued letter in
  My HR. The company still needs to approve its production template and
  authorize its operators. Portal issuance creates no electronic signature
  or external delivery.
- **Service requests.** In **My HR**, choose the request type before
  submitting. Employees can request documents or corrections and ask about
  leave or policies. HR sees the type on the request card.
  In **Policies & Requests**, filter by service-request status and use the
  page controls when more than 25 requests match. Starting an unassigned
  review claims it. Use **Assign request** or **Reassign request** to hand an
  open, in-review or approved request to an active HR user. Enter an operational
  reason without employee details. The audit saves the actor, previous and new
  assignees, and reason. Handoffs preserve the current status and response.
  The current assignee starts review or completes an assigned request. Use
  **Attach issued letter** to preview and attach an already-issued letter for
  the same employee during completion. In **My HR**, the employee can open
  that exact letter from the request and reopen a completed or rejected request.
  Reopening returns it to the unassigned queue and keeps any previously shared
  document or letter and the audit trail.

Run `python -m scripts.garrisonctl hr --help` for available commands. See the
[CLI guide](CLI_ADMINISTRATION.md) for authentication and mutation previews.

## Restricted employee-relations cases

The case permission remains unassigned in the production role catalogue.
The API lists only cases opened by the requesting actor and omits the
case narrative and resolution from list responses. The opener can use
the audited case detail endpoint unless the case concerns their own
linked employee record. Case responses use `Cache-Control: no-store`.

New resolution notes are encrypted with the HR vault key. Scoped detail
still reads historical plaintext notes, and changing case status without
submitting a new note preserves the stored note. Closed cases reject later
mutations. The general document vault does not expose disciplinary files
through the case permission. Evidence upload and access need an explicit
case relationship and confirmed participant authority.

**Employee relations** in the navigation opens a dedicated workspace for
operators with the restricted case permission. It lists cases they opened,
loads the narrative only when they review a case, and retains typed notes
when a newer case update needs review. Close a case only after verifying
the latest resolution. Case details stay in the page's current session.

The CLI can open, list, inspect and update cases under the same
opener-only rule. It keeps the narrative and resolution in private
files. A reviewed CLI update includes a state digest. The service
checks it while holding the case lock, so updates made after the
review cannot be silently overwritten.
[CLI commands](CLI_ADMINISTRATION.md#workforce-administration).

The [CFG-15 local verification record](BUSINESS-ROLE-DECISIONS.md#cfg-15-local-verification-28-november-2026)
lists the checked policy references, missing management/HR authority and executed
synthetic access/privacy tests. Existing opener controls passed those checks;
CFG-15 remains `BLOCKED_POLICY`, and actual operator access remains
`BLOCKED_AUTHORIZATION`. The [policy response](HR_COMPLETION_LEDGER.md#5-employee-relations-and-disciplinary-cases)
names the reporting person and HR. Case-level investigator, independent
decision, evidence and reassignment authority still require confirmation.

## Payroll verification

Open **Payroll** in the HR workspace. In **Payroll policies**, enter a
code, name, calculation basis, currency, rounding method and employee
deduction fraction for the monthly calculation. Share the proposed policy
ID with a separate authorized reviewer, who can open the exact saved rules
and approve them. Use a new code when proposing changed rules.

Create a period and prepare a run using an approved policy. If the policy
permits adjustments, open the draft run in **Payroll adjustments**. The
preparer can propose an earning or deduction in the policy currency with
the employee ID and an opaque reference to approved evidence. A separate
reviewer approves or rejects the exact entry. Resolve pending adjustments
before calculating and include every employee with an approved entry.
The policy fraction applies to base salary and the result uses the
approved rounding method.
Reviewed earnings increase gross and reviewed deductions increase total
deductions. Use approved amounts already calculated under your business
rules. The portal does not calculate a statutory or overtime amount from
an evidence reference.

Enter the employee UUIDs for the
intended roster and calculate the snapshot. Share the run ID through the
restricted payroll handoff. An independent authorized reviewer opens
that ID, inspects the frozen totals and employee lines, then approves and
locks the reviewed snapshot. Approval verifies that each employee still
qualifies for the period and that the exact compensation terms used for
calculation still apply. If an approved term changes, prepare a new run
in the same open period. The earlier snapshot stays available for review.
The approver can publish payslips from the same view. Linked employees
then see their own statement in **My HR**.

If the portal can no longer read the selected snapshot, it clears the
amounts, source evidence, and record-specific guidance from the view.
Select **Retry snapshot** to reopen the review after a successful read.

Before calculation, select **Review time and leave inputs** with the
intended roster. The portal shows unresolved source records or the
reconciled regular hours, approved overtime, paid leave and unpaid leave
for the selected period. A clean source can be downloaded as a verified
CSV. Editing the roster clears the prior review and downloads are
rechecked against the preview checksum. When both previews reconcile,
select **Attach reviewed time and leave evidence to the snapshot** to
retain both files and totals. Calculation rejects a changed or unresolved
source until the preparer reviews it again. At approval the portal checks
the attached digests against the current time and leave records for the
same roster. Resolve any outstanding records. If the evidence has changed,
prepare a new run for the same open period. An authorized reviewer can
still download the earlier frozen files. Wage calculation uses the approved
policy and separately reviewed adjustments.

From the approved snapshot, select **Open Finance handoff** to review the
payment count, net total and CSV checksum. The original approver registers
the reviewed export. Authorized payroll reviewers can download the file
after the portal verifies its bytes against the registered checksum.
Select an exported payment reference to review its balance and event
history. Record a confirmed payment, failure or reversal after checking
the external evidence. A reversal references an original payment event
from that history. The portal records outcomes from the external payment
system. Review [CLI administration](CLI_ADMINISTRATION.md#workforce-administration)
for terminal workflows.

After payslips are published and every exported payment is reconciled, a
reviewer other than the run preparer can confirm the reconciliation and
select **Close payroll period**. A zero-net run can close without a
payment export. Closure records the approved snapshot, CSV and settlement
checksums. The period stays locked and published payslips, CSVs and event
history remain readable. New settlement events are blocked after closure
and the closed run keeps its original payment history.

Open the closed snapshot and choose an employee under **Closed payroll
corrections**. An authorized preparer can propose revised gross and
deductions with an opaque evidence reference. A different reviewer
approves or rejects the exact proposal. The panel shows the prior and
proposed net and their difference. An approved correction becomes the
baseline for any successor. The original snapshot, payslip and payment
file remain the records of the closed run. A correction review does not
book a payment, recover an overpayment or publish a replacement payslip.
Those steps need the agreed HR and Finance procedure.

### Payroll decisions for live operation

HR is Garrisons' designated payroll business owner. HR defines, maintains,
validates and approves payroll policies, calculation rules, eligibility,
the pay calendar, overtime, unpaid leave, proration, statutory
contributions and employer contributions. HR also owns worked examples
and documented independent review responsibilities, and agrees the
Finance handoff and correction process with Finance.

The approved policy and its restricted storage location are unconfirmed.
When HR supplies them, enter the opaque document reference, version,
effective date, approved decision reference and worked examples in the
payroll policy form. Each example gives a synthetic base salary, any
applicable reviewed earnings or deductions, and the expected gross,
deductions and net. The portal uses the same calculation as a payroll
run to check every example before approving the policy.
If the examples or draft rules need correction, the original preparer
opens the policy by ID and selects **Edit policy draft**. The independent
reviewer reopens the policy to see the revised version before approving.
Approved policies retain their reviewed contents.
The independent reviewer checks these references against the restricted
source before approving the calculation policy. A run cannot use a
referenced policy that takes effect after the period starts. The approved
run retains the same reference in its snapshot. Legacy policies without
this metadata remain readable and existing API clients can still omit it.
Use synthetic employees in fixtures. Keep actual
salary, banking information and credentials in the authorized restricted
system.

| Decision | Values and evidence to record |
| --- | --- |
| Employer and pay calendar | Employing entity and jurisdiction, covered employment categories, currency, cutoff, pay frequency and pay-date rules. |
| Earnings and deductions | Component definitions, effective dates, included bases, rounding order, allowances, overtime rates and eligibility, unpaid time, proration and retroactive changes. Include expected gross, deductions and net for representative cases. |
| Statutory and employer costs | Applicability by employee category, official tables or policy references, effective dates, employer versus employee treatment and the required reporting or remittance output. |
| Operator duties | Authorized compensation proposer and reviewer, payroll preparer and approver, Finance executor and reconciler, and correction authority. State which duties must be independent and whether assignment is individual or role-wide. |
| Finance and corrections | Restricted reference-to-beneficiary mapping, payment and accounting handoff, settlement evidence, and disposition of underpayments, overpayments, reversals and corrected statements after close. |
| Release evidence | Approved sample calculation results, explained variances from a parallel run, key and backup recovery readback, and the deployed application and migration versions. |

#### CFG-10 approved source and operator evidence

The repository-only review on 2026-11-28 did not locate an owner-approved
payroll source, its controlled version, approved worked examples or named
independent operators. The [2 December payroll intake](HR_COMPLETION_LEDGER.md#3-payroll-calculation-and-attendance)
adds proposed Sri Lankan scope, monthly terms, review duties and components.
HR and Finance still need to reconcile the pay date with period close and
approve the exact rules and examples. **CFG-10 remains `BLOCKED_POLICY`.** The HR ownership
statement above identifies a business function, not a named policy approver or
Finance authority. Portal currency defaults, historical implementation notes,
synthetic fixtures and job titles do not supply those approvals.

| Required restricted evidence | Current repository evidence |
| --- | --- |
| Controlled source identifier, version, effective date and approved decision reference | Absent. The existing `HrPayrollPolicy.controlled_record` can retain these references and examples; no actual source or version was supplied. |
| Employing jurisdiction/entity, covered categories and payroll currency | Sri Lanka, permanent/probationary/fixed-term employment and LKR or USD were proposed. Effective entity/category and currency assignments are pending. |
| Period boundaries, cutoff and pay-date rules | The proposed month-end cutoff and 25th–28th pay date need a defined earning period and approved ordering. The calculator supports a completed calendar month with a pay date on or after its end. |
| Overtime, unpaid time, proration, statutory/employer contributions and deduction rules | No approved rates, bases, eligibility, caps, rounding sequence or worked examples were located. |
| Named compensation proposer/reviewer and payroll preparer/approver | Names, verified account mapping, scope and independent duty assignments are absent. |
| Named Finance executor/reconciler, beneficiary mapping and transfer evidence authority | Names, scope, restricted mapping ownership and approved handoff procedure are absent. An internal export does not establish payment authority. |
| Named correction/recovery and corrected-statement authority | The [correction response](HR_COMPLETION_LEDGER.md#4-corrections-and-revised-payslips) gives proposed duties and requires a numbered replacement with the original retained. Exact approvals, payment/recovery rules and publication authority remain pending. Existing correction approval records the delta for follow-up. |

The approved operating record must name the individuals and their verified
accounts, permitted duties and scopes (entity/category, employee/project and
period where applicable), effective dates and required independence. Keep that
record and any beneficiary mapping in the authorized restricted store; retain
only opaque references here. HR and Finance must supply the actual policy and
authority assignments. A role label or technical Super Admin access is not a
substitute, and this record grants no access.

The existing `validate_payroll_rules` supports exactly monthly
`base_salary_only` or `base_salary_with_reviewed_adjustments`, a three-letter
uppercase ASCII currency, `half_even` or `half_up` cent rounding, and a
string-valued employee deduction fraction from zero through one with at most
eight decimal places. Gross is base plus reviewed fixed earnings; the fraction
applies to base, rounds to cents, and then adds reviewed fixed deductions. Net
is gross minus deductions. `validate_payroll_policy` checks each controlled
example's exact Decimal gross, deductions and net using that same calculation.
The source reference/version and examples are retained in the frozen snapshot.

This engine does not derive overtime/no-pay rates, partial-period proration,
category-specific statutory tables, employer contribution amounts, deduction
caps or correction/recovery payments. Additional rule keys are rejected. If
the eventual approved source requires any of these, record its exact required
input, calculation/rounding and output as an unsupported capability before
HR-02; do not encode a worked example as a guessed formula or assume a fixed
adjustment implements the full rule.

Legacy policies without controlled metadata retain their existing compatibility.
Successful technical validation of such a policy is not CFG-10 business
acceptance. All current role definitions remain without payroll prepare,
approve and sensitive grants. Actual policy activation, account grants and
environment readback are separately **`BLOCKED_AUTHORIZATION`** and were not
performed. The synthetic validation evidence and local scope are recorded in
the [GARR-60 completion entry](HR_COMPLETION_LEDGER.md#garr-60-cfg-10-local-execution-2026-11-28).

Compensation terms start as encrypted proposals. A different authorized
reviewer approves the exact proposal or rejects it with an encrypted reason.
Payroll considers only approved terms and rejects ambiguous effective dates.
The current term in HR history uses the business date, so an approved future
term does not displace today's term. Approving a change that would affect a
locked payroll period returns a conflict. The masked history is the default.
Explicit sensitive history access reveals the terms and creates an audit
event without the amounts or review reasons.

In **Directory & Org**, inspect an employee and open **Compensation
history**. The panel loads amounts only when an operator explicitly reveals
one term. Closing the panel or changing employees clears the private view.
The proposal form sends encrypted records to independent review through the
API. Review controls appear after a permitted reviewer reveals the proposal.

Reimbursement claims use the existing restricted payroll permissions. Each
claim pins a current, approved `reimbursement_receipt` document version in
the compensation vault for that employee. Clients submit an
`Idempotency-Key` and send the same key on retries. The claimant and the
submitter cannot review the claim. Only submitted claims can be approved or
declined. After external settlement, an authorized actor other than the
approver records the transaction reference. The approval stays in the
claim history and the confirmation has its own audit event.

In **Directory & Org**, inspect the employee and open **Reimbursements**.
Upload a private receipt. A different authorized reviewer can open the exact
pending version and approve it. Select approved coverage and an approved
receipt to submit the claim. The claim reviewer opens the pinned receipt
version before recording a decision. After approval, the panel provides a
payable download for the restricted Finance location. A separate authorized
operator verifies the external settlement reference, amount and currency.

The CLI supports the same claim submission and independent decision
workflow. It saves the reviewed claim in an owner-only file and verifies
the saved claim after each write. The review endpoint records an audit
event and sets `Cache-Control: no-store`. Use the pinned version to
inspect the receipt through the existing restricted document workflow.

An approved reimbursement is available as a protected Finance payable
reference. The reference binds the original claim, opaque employee ID,
approved amount, currency and approval time. Settlement requires its
reviewed digest, the actual external amount and currency, and an external
reference. The application matches these values before marking the claim
paid. The same payable reference remains available for readback after
settlement. Only the unpaid obligation can be exported by the CLI.
[CLI commands](CLI_ADMINISTRATION.md#workforce-administration).

Reimbursements require a benefit assignment covering the expense date. The
benefit type sets an explicit ceiling and currency, and a different
authorized actor approves that configuration before HR assigns it. A
capped assignment has inclusive start and end dates. Submitted, approved
and paid claims count against that assignment's ceiling. Rejection or
cancellation frees the reservation. The API rejects overlapping assignments
for the same employee and benefit type. New claims and approvals require
coverage. Previously approved claims retain their existing evidence.

In **Directory & Org**, inspect an employee and open **Benefit policies and
coverage**. Enter the policy code, category, ceiling and currency. Select
**Allow advances** if the policy permits them. A different authorized
operator reviews and approves the policy. Refresh the panel to select the
approved policy and assign dated coverage to the employee.

Advances are available through the restricted HR API when the approved
benefit type explicitly enables them. An authorized operator submits an
advance with an idempotency key against its employee's dated assignment.
An independent reviewer approves it. Another authorized operator records
the external disbursement against the payable digest, exact amount and
currency. Repayments retain their external references and dates, update the
outstanding balance, and are safe to retry with the same details.

Open advances reserve the full principal against the same coverage ceiling
used by reimbursements. Full repayment releases the reservation. The
advance workflow records external payments and repayments. The
[CLI guide](CLI_ADMINISTRATION.md#workforce-administration) covers
submission, independent review, private export and reconciliation.
In **Directory & Org**, inspect the employee and open **Employee advances**.
Select approved coverage to request an advance, or open a record to review
it. The panel offers payment confirmation to a separate authorized actor
after approval. Save payable downloads in the restricted Finance location.
Payroll deductions and repayment schedule policy remain separate work.

Legacy claims without a verified receipt version and submitter require
reconciliation before further decisions. The API does not activate
reimbursement policies or create Finance invoices, payments or transfers.

An authorized payroll preparer can preview time inputs for an explicit roster
and payroll period of up to 31 days, then download the reconciled CSV using
the preview digest. One row represents one locked timesheet. Attendance is
checked for outstanding review and retained schedule evidence. Approved
overtime must match the hours on its timesheet and is counted once. The
preview lists blocking record IDs and issue codes. It does not infer missing
days from a partial timesheet or calculate pay. Review roster and date
coverage before using the extract, and investigate legacy locked records
with inconsistencies through the approved correction process.
[CLI commands](CLI_ADMINISTRATION.md).

Site obligations use employment evidence for the work date. Noncancelled daily
roster rows take precedence over effective project shifts; shifts include both
date boundaries and an open-ended `effective_to`. More than one candidate row,
including duplicates for the same project, produces `site_assignment_conflict`
once per affected project with the employee, date and total candidate count.
The preview omits time totals and the CSV digest while any issue remains. CSV
download and attached source evidence at calculation or approval are rechecked
and refused on conflict. Ambiguous assignments do not also produce a misleading
missing-attendance issue; missing employment evidence is reported separately.
Use the references to review the assignment records. Source review does not
select or change an assignment. See the [SO-01 local verification receipt](HR_COMPLETION_LEDGER.md#garr-67-so-01-local-execution-2026-11-28).

The payroll preparer can also export reconciled leave inputs for an explicit
roster. Every included approved request must match its original leave ledger
debit. Previously approved cancellations must reconcile to a reversal before
being omitted. New submissions retain the scheduled work dates, and approval
checks that those dates still match the published schedule. After approval,
the retained dates determine each period's allocation, even when the
calendar changes. Pending requests, overlapping approvals, inconsistent
evidence and legacy cross-period approvals without retained dates block the
export. The reviewed CSV gives payroll paid and unpaid units, allocated dates
where available and traceable record IDs. Deductions and adjustments remain
part of payroll policy and calculation.

When a preview flags a legacy cross-month approval without retained dates,
open **Legacy leave work dates** in the HR workspace's **Leave** tab. Enter
the request ID from the preview or use **Find leave with missing work dates**.
The list flags requests already covered by approved payroll. Open the
request and propose the exact historical work dates
with an opaque reference to the original evidence. A different HR reviewer
checks the dates and decides the proposal. Approval retains the dates while
preserving approved units, status and the original ledger debit. Refresh
payroll source review afterward. Requests overlapping an approved payroll
for that employee require the payroll correction process.

Payroll permissions have no active portal role grant. The protected run API
supports review of a monthly base salary calculation with optional
independently reviewed adjustments. A policy must explicitly declare
`calculation_basis` as `base_salary_only` or
`base_salary_with_reviewed_adjustments`, `pay_frequency: monthly`, a
three-letter uppercase `currency`, `rounding` as `half_up` or `half_even`,
and `employee_deduction_rate` as a decimal string from zero to one. A
second actor must approve the policy. These fields are configuration inputs,
and approved worked examples are still required for live adoption.

Calculate a draft for a closed month using the explicit employee
roster. Each employee needs complete eligible employment history and a
whole-period approved monthly term in the policy currency. Mid-period
changes, missing or ambiguous terms, and allowances outside this formula
stop calculation. The run preserves the approved policy reference, source
term IDs, reviewed adjustments and encrypted lines. An authorized reviewer reads the protected
snapshot and reconciles gross, deductions and net. A different approver
confirms the same snapshot digest. Approval locks the period against a
competing run. Protected readbacks are audited.

After approval, the reviewer can explicitly publish payslips for that exact
locked snapshot. The linked employee opens their own statement in
**My HR → My payslips**. Before publication, the run is absent from the
employee's list. The statement shows the scheduled pay date and the
published gross, deductions and net. It does not acknowledge payment or
send email. Access is checked on every request and each statement view
is audited.

The approver can register a Finance handoff from the locked snapshot after
reviewing the totals and exact CSV digest. The protected CSV contains opaque
payment references, currency and positive net amounts. Zero-net lines are
counted in the preview and excluded from the file. The protected payroll
snapshot retains the employee-to-reference mapping for an authorized
reconciliation. Retain the receipt and verify the checksum at handoff.

After payment execution outside HR, an authorized operator records the
result against the exported payment reference and approved CSV digest.
Each source event needs a stable UUID and a unique opaque evidence
reference. A failed attempt records zero. A successful event can cover
part or all of the outstanding amount. A reversal references the original
successful event and can only reverse its unreversed balance. Retries
return the same event and cannot duplicate the recorded payment. The
summary reports recorded net paid and outstanding amounts. A reversal
can reopen a previously reconciled balance.

The CSV is an internal handoff. Bank format selection, recipient mapping,
operator authorization, actual execution, closure sign-off, and approval
of earning or deduction rules for allowances, time or statutory items
remain pending.

## Reporting and reminders

The HR overview and `hr reports summary` accept a primary site, department and
inclusive activity dates. Workforce and open queues reflect current records.
The dates apply to attendance exceptions and deadlines. With activity dates
blank, attendance covers the past 30 calendar days including today, and due
items cover today through 30 days ahead. An attendance exception counts a
recorded absence or half day unless its schedule marks it as a non-working day.
The report uses the configured business timezone and current employee assignments.

CSV, XLSX, and PDF downloads use the same filters and contain aggregate counts
and report dates. They omit department and site names, employee values, and
restricted document categories. Scheduled training stays hidden until the
viewer has the separate training permission.

Credential reminders are opt-in. After the lead time and recipients are
approved, set `HR_REMINDER_WINDOW_DAYS` in the worker and scheduler configuration.
The daily task sends active authorized HR users one generic in-app reminder per
business date when a credential is due in that window. It reads ordinary
credential records and sends no email, document link, employee detail, or count.
An unset value leaves the task disabled.

Service-request reminders are also opt-in. Set `HR_SERVICE_REQUEST_SLA_DAYS`
in the worker and scheduler after HR approves the threshold. Open, in-review
and approved requests count as overdue once that many 24-hour days have passed
since submission. Reassignment and reopening preserve the original
submission time. The named active, authorized assignee receives reminders for
their assigned requests. Unassigned requests and those with an unavailable
assignee remain in the shared reminder queue for eligible HR users. The task
sends at most one in-app reminder per recipient per business date, with no
email, request details or links.

Probation reminders are opt-in through `HR_PROBATION_REVIEW_REMINDER_DAYS`.
The worker and scheduler use the approved lead time and remind active
authorized HR Managers once per business date when a review is approaching or
overdue. The notice contains no employee details. Recording a probation
decision remains a manual action.

## Site Workforce

Open **HR & Workforce → Site Workforce** at `/hr?tab=site`. The
[worker register](../frontend/src/pages/hr/SiteWorkforce.tsx) uses the
[existing employee and pay services](../backend/app/services/site_workforce.py).
Only employees explicitly registered as site workers appear in it. An office
employee without a login stays in the ordinary directory.

Administrative Executives with site-worker access can also open **HR & Workforce**
from the mobile quick links. **My HR** is for personal services. If the signed-in
user has no linked employee record, **Open Site Workforce** takes authorized
users straight to the register. No personal employee link is required for this.
The menu follows current server permissions when a session renews. If an older
admin session lacks site-worker access, the portal checks the server profile
before showing the link.

1. Check **Worker categories** first. Set authorized capacity before registering a team.
   New categories use the position default of one unless changed. A trade such as
   Mason is independent of employment type such as permanent or daily wage.
2. Search by worker ID, name or trade. Use **Register worker** for a new worker.
   Enter a unique ID or leave it blank for an SW number. Enter the full name, trade,
   start date, employment type, active or probation status, passport, two-letter
   issuing country, basic amount, currency and salary frequency. No email or phone
   is required. The system never creates an invitation or account for this class.
3. Choose a project and a published calendar now or open the profile later to
   **Assign a shift**. Registration saves the identity, employee history, initial
   salary proposal and any requested shift together. A failed allocation rolls
   everything back. An unallocated employee stays off the supervisor sheet.
4. To transfer a worker, expand the existing allocation and enter the date,
   new project and reason. Earlier days remain at the old site. Stop the shift
   and assign a new one if a project-specific calendar must change. Existing
   attendance and payroll locks remain binding. Use ordinary HR employment
   changes and offboarding for lifecycle decisions.
5. HR Managers can open and edit identity details and propose subsequent
   effective-dated pay. A Managing or Operations Director reviews pending
   proposals in **Salary decisions**. The proposer cannot decide. The HR Manager
   can see past terms in **Salary register**. No automatic deductions are made.

**Bulk registration** accepts the first sheet of an XLSX file or a UTF-8 CSV
using the downloadable headings, up to 100 rows and 2 MB. Use text for IDs,
passports and ISO dates (`YYYY-MM-DD`), active category codes, positive decimal
amounts, three uppercase currency letters and `monthly`, `biweekly`, `weekly`
or `daily`. Employment types are `permanent`, `contract`, `probation`,
`daily_wage`, `intern` and `consultant`. Use `active` or `on_probation`.
For Supervisor, enter `SUP` in `category_code` unless your existing category
uses a different code. This category does not grant supervisor portal access.
Validate, then register the whole batch. Validation rolls back and may leave
gaps in generated numbers. Applying rechecks all rows. Assign shifts separately.
Protect the local file as a sensitive HR record.

### Attendance dashboard and local drafts

In **Site attendance**, open **Workforce attendance dashboard**. Executive
operators reach the scoped dashboard from the worker register. Choose a day,
a month or a range of at most 31 days. Filter by project code or name, trade,
worker, submitter, employment status, attendance and review stage. Select a
project, trade, day, person or stage in the breakdown to inspect its rows.
Project movement flags compare observations for that employee inside the
selected scope. Employment status and trade use the current employee record.
Project and review state come from dated assignments and the submitted revision.

Totals count worker-days. An unmarked day is missing, never an inferred
absence. Rest days count only when explicitly rostered, required by calendar
policy or recorded. Submitted includes all recorded stages. Confirmed requires
the independent engineer and HR approvals on the current revision. Use
**Full Excel** (10,000 worker-days) or **Full PDF** (1,000) for fresh filtered
exports. Print the full PDF from the viewer. The older project PDF labels its
current page. No pay or private identity fields belong in attendance exports.

On the supervisor sheet, **Mark unmarked present** applies only to visible
scheduled workers. Confirm each actual duration or type an exception. Absence
records zero hours. Unsent marks and times are saved in the current tab for
that sign-in, project and date. Names and notes are excluded. Keep the tab open.
After a reload, select the same date and project and verify the saved marks.
Restore and submission need connectivity. Review skipped or changed rows,
re-enter notes and submit explicitly. The server rechecks permissions,
eligibility, duplicates and locks. The daily reminder job alerts assigned
supervisors in the portal for yesterday’s outstanding active sites.

## Site attendance

In **Site attendance**, an assigned supervisor can record daily attendance for
an active worker with an eligible roster allocation or effective project shift.
Use **Add attendance project** repeatedly to open several project sheets for
one date. Project codes distinguish sites with similar names. Each sheet has
its own worker search, submission, counts, review records and PDF. Search by
name or employee code. The supervisor has no access to the HR directory.

For current attendance, mark Present, Absent, Leave or Off day. Unmarked rows
are excluded. Present workers need worked hours. Expand **Times & notes** for
business-timezone arrival and departure. Marked rows stay visible across
searches and pages. Submit once per project. Each worker is saved separately
and successful rows leave the sheet. Correct failed rows before resubmitting.
If a response is lost, refresh and check the recorded entries first. Clear a
mark if the worker is already recorded. Historical entry still requires dated
evidence and a reason.

An empty sheet states its reason. **No workers are rostered** means no eligible
worker has a roster allocation or project shift for that date, so zero expected
workers is not completed attendance. **No workers can be marked** means HR must
correct employment dates or conflicting assignments. The sheet reports
attendance as recorded only when every expected worker has an entry. The roster
does not depend on which authorized supervisor opens it. Joining the project
team, or having it as a primary project, does not roster a worker.

For a missing worker, HR can select the date and project, choose **Add worker
to roster**, search the directory and allocate the published shift. The same
workday eligibility and overlap checks apply as in Workforce roster. The
supervisor then chooses **Refresh roster**. The optional `missing_only=true`
worker filter uses the same project/date access and excludes recorded site
entries before pagination. The original unfiltered worker lookup is unchanged.
A submitted entry shows the worker,
attendance date and status, arrival and departure when recorded, worked hours,
overtime, and any exception notes.

The assigned Site Engineer reviews the current submission before an independent
HR Manager can verify it. For new submissions, an eligible project-assigned MEP
Project Manager is preferred, with an eligible Group Project Manager as fallback. Each reviewer can return it with an explanation.
A correction creates a new version with a fresh review sequence. The site view
shows submitted and HR-confirmed manpower counts separately. Ordinary HR
attendance entry and import paths cannot skip the checks for a site worker.
Payroll preparation admits site attendance only after the current version passes
both checks and the existing period controls. Payroll activation is governed
separately. The project/date completeness view compares eligible roster or shift
workers with the recorded and independently confirmed entries. Reviewers can
page missing workers without changing their attendance status. Missing site
attendance or a mismatch with approved overtime blocks time preparation. Workers
on a scheduled rest day are counted separately, as described in
[Rest days and the last working day](#rest-days-and-the-last-working-day). [Site attendance service](../backend/app/services/hr_site_attendance_service.py)

For a present worker with a recorded check-in, the site submission freezes the
applicable scheduled start and exact signed arrival variance when one
unambiguous roster, shift, or published calendar schedule applies. The page
describes an arrival before or after that start as a factual time difference;
it does not apply a grace period, disciplinary rule, or payroll deduction.
Corrections require a reason and create a new reviewed submission revision.

For a past date, an assigned supervisor may record an explicitly reasoned
historical entry against an active or completed project only when effective
employment dates and an unambiguous project-specific roster allocation or shift
assignment support that date. A current former-employee status does not reject
an otherwise evidenced date. The current account and project membership must
still be authorized. Historical entries require independent MEP Project
Manager and HR Manager reviews. Locked timesheet or payroll periods remain
read-only; the workflow does not infer attendance, reopen a project, or bypass
an unavailable reviewer. Unresolved employment dates, conflicting project/date
assignments, duplicate entries, or missing source evidence require HR
reconciliation.

Historical correction remains restricted to the original recorder; MEP review
remains restricted to the reviewer frozen on that submission, with current
project membership and account eligibility still required. There is no approved
historical reassignment policy in the checked local record. An unavailable
recorder/reviewer does not authorize a peer or HR to take over, and the existing
pending/returned record and earlier decisions must be retained. A normal owner
correction starts a fresh review revision; prior approvals do not approve it.
If no eligible project reviewer can be resolved for that correction, the page
shows the existing `APPROVER_NOT_CONFIGURED` explanation and retains the prior
revision. HR should retain the entry reference, project/work date, current
revision and exception privately for policy/assignment review. See the
[SO-02 missing policy decisions](BUSINESS-ROLE-DECISIONS.md#so-02-policy-gate-28-november-2026)
and [local synthetic verification](HR_COMPLETION_LEDGER.md#garr-68-so-02-local-execution-2026-11-28).

### Locked attendance and SO-03 diagnostics

Site submission, correction and staged review retain the shared payroll-period
lock and attendance-period guard. A locked timesheet, non-open payroll period
or approved run covering the work date rejects the write with the existing
`409 APP_ERROR`. The current correction form displays that conflict and retains
its inputs; the earlier attendance revision and review history remain intact.
Payroll closure records a separate `HrPayrollClosure` receipt while retaining
the locked period. Neither an approved run nor that receipt authorizes an
attendance edit. No supported operation to reopen or recover a locked but
unclosed period was found in the inspected API, services or CLI; retain the lock.

An already-authorized restricted operator can select only the attendance-lock
projection from the existing read-only report:

```bash
python scripts/report_legacy_site_workflows.py --category locked_site_attendance
```

Each issue contains the attendance UUID, project/work date, record revision,
blocker kind/UUID and affected period UUID/bounds where a payroll period exists.
A timesheet-only blocker uses its actual date bounds and a null payroll-period
UUID. Multiple blockers produce separate links. An approved run with a closure
receipt is identified as `closed_payroll_run`; legacy `status=closed` periods
are also covered. The projection contains no hours, monetary values, names,
policy contents or calculated consequences. It uses the report's existing
repeatable-read, read-only transaction, streamed results and statement timeout.
`--category` is repeatable; omitting it retains all report categories.
Production inspection still requires separately authorized operator access and
the existing `--i-understand` acknowledgement; none was exercised for this slice.

SO-03 remains **`BLOCKED_POLICY`**. Evidence-linked attendance/payroll correction,
recovery, Finance execution and replacement statements require the actual
approved HR-03/04 and CFG-10 contracts; an opaque evidence reference or a
synthetic test is not that approval. The existing proposal/independent-decision
service is retained without new activation or payroll grants. See the
[missing decisions](BUSINESS-ROLE-DECISIONS.md#so-03-policy-gate-28-november-2026)
and [bounded local checks](HR_COMPLETION_LEDGER.md#garr-69-so-03-local-execution-2026-11-28).

## Workforce roster

In **HR & Workforce → Attendance → Workforce roster**, search for an employee
and project, enter the allocation date, and select **Allocate shift**. The
employee's published calendar determines whether the date is a workday. A
published shift provides its scheduled interval and elapsed hours. Without a
shift override, the roster uses the calendar's start, end, and configured
daily hours. The selected project is the planned work location.

Use **View roster** with a date range of up to 31 days to review active and
cancelled allocations. To correct an allocation, cancel it with a reason and
create the replacement. Each row retains its originally planned times, hours,
calendar, and shift. The roster records planning only. Project access,
attendance, stock transactions, and payroll remain separate workflows.

## Correcting a shift

In **HR & Workforce → Attendance → Work calendars, holidays and shifts**, an HR
Manager chooses the **Site project** when adding an employee shift. If it is
left blank, the shift uses the calendar's project, then the worker's primary
project. The shift list names the worker and project, and shows **No project**
for a shift that puts nobody on a site attendance roster. Search for
`no project` to find them.

Use **Change shift** to correct a saved shift from a chosen day onward:

- **Move to another project** keeps the calendar and hours. A shift on a
  project calendar cannot move to a different project. Stop it and add one from
  a calendar for the new project.
- **Stop this shift** ends it the day before. To correct the hours, dates,
  calendar or worker, stop the shift and add the right one.

Days before the chosen date keep their original shift. Starting from the first
day changes or removes the whole shift. The change is refused if it would cover
a day in a locked timesheet or closed payroll period. A move is refused if
attendance is recorded for another project on those days. A stop is refused if
attendance was recorded from that shift. The message gives the last recorded
date. A whole shift that roster history still uses, including a cancelled
allocation, can only be stopped from a later date. Every change needs a reason,
and the audit log keeps the shift as it was before.

`POST /hr/shifts/{shift_id}/change` requires `hr:policy:manage`, as adding a
shift does, and rejects a stale `expected_updated_at`.

## Rest days and the last working day

These defaults follow the legal texts listed below. HR can change them through
the existing review steps. They are not legal advice. HR with employment counsel
confirms which law covers each worker, especially construction workers under a
Sri Lankan Wages Board.

| Setting | Default | Where HR changes it |
| --- | --- | --- |
| Weekly rest days and holidays | The workdays and holidays on the published calendar | **Work calendars, holidays and shifts**. The Sri Lanka and Maldives buttons fill in a starting point. |
| Attendance on rest days | Not required | **Require attendance on rest days and holidays** on the calendar |
| Leave credit for the last working day | Counted | **Count the last working day** on a generic leave policy |
| Attendance on the last working day | Can always be recorded | Set by the last working day on the offboarding case |

**Rest days.** Someone who is on site only through a shift is not expected on a
rest day or holiday in that shift's calendar. They stay on the attendance sheet,
marked **Rest day**, so work on that day can still be recorded and reviewed. A
daily roster allocation always makes the worker expected. If the calendar no
longer covers the date, the worker stays expected. Payroll time preparation
still asks for attendance on every shift day, so mark **Off day** before using
it.

**Changing rest days.** Prepare a new calendar that starts on the change date and
runs at least to the end of the current one. After approval, **Publish and
replace** ends the current calendar the day before and moves its later shifts.
The start must be in the future. A company calendar must be the company default,
and every published holiday after the start must be on the new calendar. Roster
allocations and approved leave keep the days recorded when they were made.
Review leave that spans the change. An employee pinned to the old company
calendar uses their project's calendar from the change date if one is published,
otherwise the new default.

**Last working day.** Attendance and roster allocation include the last working
day, even if offboarding was completed earlier. A worker who leaves on the last
day of a month earns that month's credit. Posted credits do not change. Someone
who joins and leaves on the same day needs a reviewed manual adjustment. Managed
annual and casual profiles keep their own due-date rules.

| Country | Rule used | Source |
| --- | --- | --- |
| Maldives | At most 48 normal hours a week, and 24 hours of rest after six consecutive days. Resorts, tourist vessels and industrial islands may agree to accumulate rest days. | Employment Act 2/2008, section 32 |
| Maldives | Fridays are public holidays. No other fixed rest day is named. | Sections 38 and 97 |
| Maldives | Employment includes the date it ends. | Section 16(a) |
| Sri Lanka | Shop and office employees have one and a half rest days a week, and at most 8 hours a day and 45 a week. No fixed day is named. | Shop and Office Employees Act, sections 3 and 5 |
| Sri Lanka | On termination, annual leave is earned for each complete month. The Act does not say whether the last day counts, so the default counts it. | Section 6(6) |
| Sri Lanka | Each Wages Board sets the weekly holiday for its trade. The Board decision for construction was not checked. | Wages Boards Ordinance, section 24 |

Checked on 23 December 2026 against the [Maldives Labour Relations Authority
consolidation](https://lra.gov.mv/employment-act-2-2008-english), an unofficial
translation updated to September 2022, and unofficial copies of the
[Shop and Office Employees Act](https://www.srilankalaw.lk/shop-and-office-employees-regulation-of-employment-and-remuneration-act/)
and [Wages Boards Ordinance](https://www.srilankalaw.lk/wages-boards-ordinance/).
Later amendments were not checked.

## Line-manager review and employee time submission

`HR_LINE_MANAGER_REVIEW_ENABLED` and `HR_SELF_TIME_SUBMISSION_ENABLED` both
default to `false`. Enable only the workflows approved for the deployment.
An HR Manager uses **Authorize line-manager review** on a workforce profile to
grant review to its current direct line manager. The manager needs a current
employee profile and a linked active account. Changing the reporting line
clears the authorization. A new manager must be authorized separately.

When review applies at submission, the manager sees the employee name, dates
and requested units in **My HR → Line-manager reviews** and can recommend the
request or flag it for HR. Leave types, reasons, attachments, notes and rates
remain outside that view. An independent HR Manager makes the final decision.
If an authorized reviewer is no longer available, HR can decide directly. A
previous review cannot satisfy a different reviewer's assignment. Pre-existing
requests keep their original routing.

When employee time submission is enabled, linked staff can submit their own
timesheets and overtime from **My HR → My time requests**. A returned timesheet
can be corrected and resubmitted in the same period. Resubmission clears the
previous recommendation and creates a new review when the policy applies.

## Migration and key custody

Migration [202605310007](../backend/alembic/versions/202605310007_hr_workforce_management.py)
creates HR tables without touching existing account, project or finance records.
Migration [202605310008](../backend/alembic/versions/202605310008_hr_calendar_publication.py)
preserves existing calendars as drafts. Review their dates and timezone before
submission. Migration [202605310009](../backend/alembic/versions/202605310009_hr_attendance_schedule.py)
adds schedule references to new attendance entries and leaves historic records
without a schedule association unless they had one at capture.
Migration [202605310010](../backend/alembic/versions/202605310010_hr_line_manager_review.py)
adds review authorizations and request revisions. Existing requests begin with
no line-manager recommendation requirement.
[202605310011](../backend/alembic/versions/202605310011_retire_hr_executive.py)
guards retirement of the HR Executive role. The cutover does not automatically
promote accounts. [202605310012](../backend/alembic/versions/202605310012_hr_attendance_review.py)
tracks attendance review and correction revisions. The historical marker
preserves entries in already-locked periods without inventing an approval.
[202605310013](../backend/alembic/versions/202605310013_hr_project_assignment.py)
adds the project assignment request table with no backfill and preserves
existing memberships.
[202605310014](../backend/alembic/versions/202605310014_hr_recruitment_followups.py)
adds `hr_requisitions.rejection_reason`, offer validity and versioning columns
(`valid_until`, `version_number`, `supersedes_offer_id`, `superseded_by_id`,
`superseded_at`), self-referential offer foreign keys, and
`ck_hr_offers_version_positive`.
Use the [production maintenance procedure](OPERATIONS_AND_DEPLOYMENT.md#production-maintenance)
to prepare and apply approved revisions. Production HR release `fa73693` uses
[`202605310061`](../backend/alembic/versions/202605310061_hr_payroll_policy_record.py).
Check the live revision before choosing the migration range in the
maintenance plan. Retain the existing schema and HR records on an
application rollback. A schema downgrade drops HR tables and must never serve
as a routine production rollback.

Set `HR_ENCRYPTION_KEY` to a dedicated Fernet key through the private deployment
environment before recording restricted identifiers. Keep the existing value
in protected key custody, separate from the database and object backup. Key
absence or decryption failure rejects access to encrypted values. Do not derive
the key from the database password, JWT material or object-store credentials.
An isolated recovery must restore the database and the referenced HR object
versions and demonstrate decryption with the recovered key.
A synthetic loopback rehearsal captured and published an authenticated format 2
backup set, then fetched and restored it with the source object service stopped
and the source database closed to new connections. It verified the bytes of
active and superseded HR document versions, authorization after restore, and
decryption of a synthetic identifier. The revision 042 drill also recovered
distinct receipts and exact PDF bytes for current and superseded policy editions
and decrypted independently approved candidate correspondence. A wrong HR key
and a tampered backup artifact were rejected. Release acceptance still requires the approved off-host
destination, production key custody and an operator-led exercise described in
the [recovery runbook](OPERATIONS_AND_DEPLOYMENT.md#3-operations-backup-restore).

The retention default preserves HR rows and versions. The local candidate
includes compensation, benefits and reviewed payroll workflows. Live
payroll needs the controlled policy and operating decisions described under
[Payroll decisions for live operation](#payroll-decisions-for-live-operation).
The calculation assumes no statutory rates or entitlement schedule.

## Remaining acceptance work

Authenticated HR acceptance, operator enrollment and live payroll approval
remain open after the [latest production deployment](#production-deployment-and-available-access).

The last pre-cutover configuration inspection was against production SHA
`1399710589f8f2d82bac2e79326bc9b88bbb888d` on 2026-11-15. It showed
line-manager recommendations, employee time submission, and the three
opt-in HR reminders disabled; the scheduler registered none of those optional
reminder jobs. The backend reported an HR encryption key configured. These
settings were not re-read from the deployed candidate in the post-deployment
acceptance check; verify them before enabling or claiming current behavior.
Key custody and recovery remain separate evidence requirements.

- Provision an approved HR Manager account through the authorized account
  process and confirm a secure credential handoff. No HR Manager account was
  active at the last production count.
- Provide the approved employee roster/workbook in the restricted evidence
  store. Resolve missing verified work emails, approve explicit position/job
  title mappings, and review the preview before reconciliation. Link employee
  accounts only through verified work-email identity.
- Name the HR Manager and employee test accounts, define the expected HR
  scenarios and record persisted outcomes. The last recorded production
  count had zero HR employee rows. Authenticated production UAT for HR
  Manager workflows and linked employee self-service is still pending.
- Approve the attendance source format, line-manager/time-submission settings,
  calendar/timezone/holiday and leave values, reminder windows/recipients,
  retention and clearance owners, and the relevant letter templates.
- Approve key custody and an off-host database/object recovery exercise; retain
  the existing isolated synthetic rehearsal as rehearsal evidence only.
- Run focused authenticated HR acceptance checks against `21750a2` when
  authorized HR and employee accounts are available. The exact main commit
  passed self-hosted CI and deployed without a migration.
  [Main CI run](https://github.com/nirzaf/garrison-investments/actions/runs/44029735679)
