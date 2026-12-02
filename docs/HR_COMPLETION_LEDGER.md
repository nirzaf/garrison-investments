# HR completion ledger

This ledger reconciles the two HR completion prompts by capability (P01–P16).
The historical HR IDs below refer to the matching requirements in the local
*Garrisons HR Atomic Implementation Spec*, section 7. The separately named
`Garrisons_HR_Full_Atomic_Implementation_Spec.md` was unavailable. The local
spec is restricted because its appendix contains staff data. Its earlier
two-role proposal is superseded by the single HR Manager decision.

## Baseline

### 60-finding implementation preflight (2026-11-26)

- Preflight started from local `main` at
  `7203f00f0bf504d563d63b6090c848b8da51a5e0`; `origin/main` matched this SHA at
  preflight and still matched at final review. The initial single Alembic head
  was `202605310114`.
- The pre-existing local changes were the user's `docker-compose.yml` edit and
  Celery schedule `-shm`/`-wal` sidecar files. They were preserved. At that
  review, the feature candidate was uncommitted and added schema revision
  `202605310115`. No production account, data or host was accessed from this
  implementation task.
- The Slice 102 paragraphs below are historical evidence for their stated
  revision and test environment. They are not exact-candidate or live
  production verification for this work.

- Historical baseline for Slices 1–101: clean main worktree at
  `ec298833ccffccabf65916202894736f494a72a4`, matching
  the local `origin/main` reference and the supplied GitHub baseline. No staged,
  unstaged or untracked work was present before the changes below.
- Alembic source head `202605310014`. An empty loopback PostgreSQL 18 test
  database upgraded to head with Python 3.14.7. The frontend tooling ran on
  Node 26.13.0 locally. The hosted CI definition pins its own tool versions.
- Slice 102 resumed on `main` at `60836daac4b77fe8cf6ba7fff206bfcc6bb343a0`
  with an existing uncommitted HR implementation and migrations 113–114.
  The unrelated local Compose edit and Celery schedule sidecar files were
  preserved. The Slice 102 candidate remains uncommitted and local.
- Production activation and business acceptance are separate from the local
  engineering work below. See the [workforce guide](HR_WORKFORCE.md) for the
  last verified deployed revision and the [maintenance runbook](OPERATIONS_AND_DEPLOYMENT.md#production-maintenance)
  for the next deployment.

## Requirement register

| Packet and historical source | Local evidence and engineering status | Remaining behavior or input and acceptance check |
| --- | --- | --- |
| P01 · HR-001–004, HR-007 · organization and employee records | **Implemented and locally verified for directory, profile and name-correction workflows.** Current employees' name corrections use independent review. Private-vault and My HR edits verify the same employee revision. See Slice 27. | Verify business use of older employment periods with missing start dates. Operational use requires authorized accounts and dedicated encryption key custody. |
| P02 · HR-005/006 · workbook and access | **Implemented paths; unverified live.** `hr_workbook.py` previews and applies drafts, and the HR access workflow uses the user service for director fulfillment. Browser and CLI expose the workflow. See `test_hr_c_three_party_access_requests_and_session_revocation` and `test_hr_d_workbook_preview_and_idempotent_apply`. | The recovered account-role workbook matches the supplied digest. Its identity and role dispositions remain in the restricted reconciliation plan. Verify the approved personnel roster, account identities and final access outside Git. Verify retry creates no duplicate draft/request and neither linking nor a reporting line adds project access. |
| P03 · HR-008–011 · recruitment and onboarding | **Portal and CLI workflows verified locally.** Requisitions, CVs, applications, interviews, offers and onboarding are available in both interfaces. Offer versions can pin reviewed confidential PDFs. Internal interview invitations and cancellations use generic in-app notices. The terminal also records onboarding checklist and probation decisions. See Slices 28–30 and 33–41. | Verify with approved release test records. Confirm operational retention and correspondence wording. |
| P04 · HR-002/011 · employment changes | **Partial.** Reviewed transfers, promotions, category amendments and version-bound contract renewals apply on or after their effective date with one history entry. The portal and CLI list due changes and flag mismatched employee revisions. Manager transfer clears the former review authority. `HRProbationReview` handles confirmation and extensions. | Reviewed rehiring now records a new period and onboarding checklist. An approved automatic activation schedule and production business acceptance remain open. |
| P05 · HR-007/013 · workforce planning | **Implemented and locally verified for whole-shift allocations.** `HRWorkCalendar` resolves published calendars and shifts. The portal and CLI allocate the resolved shift to a project and keep cancellation history. `hr_project_assignment.py` handles project access separately. See Slices 25 and 71. | Verify representative rosters with the business before production activation. The local workflow assigns a single published workday or shift per employee and date. |
| P06 · HR-014/015 · attendance and time | **Implemented and locally verified for time capture, review and locked time export.** The payroll preparer can preview and export reconciled time for an explicit roster. Pending overtime prevents timesheet lock. The CSV preview shows overnight clock offsets and blocks incomplete clock pairs. See Slices 26 and 100. | Confirm the company's attendance feed and approved missing-punch handling before rollout. Employee submissions and manager recommendations need approved opt-in settings and verified links. Production payroll authorization and roster coverage review remain open. |
| P07 · HR-016/017 · leave | **Implemented in source; locally verified on Slice 102.** Managed annual/casual profiles enforce first/second/third service-year rules, the reviewed 4–14 day annual bracket contract, zero carry-forward, annual block accounting and opening-balance reconciliation. The assigned current direct supervisor is the final reviewer; HR retains visibility and uses reasoned fallback only when eligible. Portal/email events are revision-scoped. See Slices 42–45, 66, 69, 73 and 102. | No managed policy is active by default. HR must supply and independently approve the 366 second-year annual bracket values, confirm the calendar-year/service-start and rehire conventions, approve the seven-day-block basis and effective windows, set leave-type paid/evidence rules, publish work-calendar coverage, reconcile employee opening balances and configure any sick/maternity rules. Local automated verification passed; the candidate remains uncommitted, and production deployment/readback and business acceptance are unverified. |
| P08 · HR-012/018 · documents, policies and letters | **Versioned files and policy editions implemented and locally verified.** Policies link to the exact approved files and maintain separate acknowledgement receipts after replacement. `HRLettersPanel` keeps encrypted drafts for independent issuance. Salary confirmations bind the current independently approved compensation term. See Slices 31 and 72. | Reconcile any legacy policy file links. Confirm the production templates, compensation records and authorized reviewers, retention and any delivery to former employees. |
| P09 · HR-018 · service requests | **Implemented and locally verified for handoffs and response letters.** HR can assign active requests, the assignee can complete one with a same-employee issued letter, and overdue reminders follow the eligible assignee. My HR keeps the exact letter visible on reopening. | Confirm the live SLA threshold and routing. Verify representative sensitive responses and templates with business UAT. |
| P10 · HR-021/022 · compensation and obligations | **Implemented for restricted operator workflows.** The directory supports capped policies, dated coverage, private receipt review, reimbursement approval and external settlement. Advances track external disbursements and repayments through the API, CLI and directory. Compensation has independent review and effective-date history. See Slices 46–55. | Verify business policy and duties, reconcile legacy claims, and confirm payout mapping and recovery policy before activation. |
| P11 · HR-023 · payroll and settlement | **Partial and role gated.** The payroll portal proposes and independently approves monthly policies tied to a controlled record with validated worked examples, captures reviewed earnings and deductions, prepares an explicit-roster run, and rechecks compensation and attached time and leave evidence when approving the frozen snapshot. The portal, API and CLI publish or expose payslips, register an internal Finance export and reconcile external outcomes. A separate reviewer closes the locked period after payslips and reconciliation. See Slices 56–64 and 74–77. | Supply the actual approved policy and worked examples. Agree and implement Finance execution, recovery and replacement statement handling for reviewed corrections. Verify payout mapping, currency, authorized operators and production reconciliation. |
| P12 · HR-019/020 · development and learning | **Implemented and locally verified.** HR configures mandatory training, verifies exact certificate versions and opens participant-scoped reviews with optional cycle ratings. Employees and authorized managers acknowledge goals and submit assessments. HR records handoffs, calibrates and appends corrections. See Slices 21–24. | Supply the company’s approved cycle labels where ratings are required. Verify production reminder routing and business acceptance. |
| P13 · HR-024 · employee relations | **Partial and role gated.** Case reads and updates are opener-scoped, linked subjects cannot handle their own case, and new resolution notes use the HR vault. | Confirm investigator, reviewer and appeal authority before adding those workflows. Case-linked evidence and business acceptance remain open. No production role is granted the case permission. |
| P14 · HR-025 · separation and custody | **Implemented and locally verified.** Offboarding requires director access cutoff, IT handover, inventory custody and independent Finance settlement review. Explicit rehire preserves prior periods and uses independent approval. See Slices 17–20. | Verify physical handover, settlement evidence policy, director assignments and authorization in business UAT. Production activation remains open. |
| P15 · HR-026–028 · reporting and CLI | **Partial.** `hr_reporting.py`, `HRSummaryPanel` and `garrisonctl_hr.py` cover aggregate exports and multiple HR administrative workflows, including recruitment, time records, document decisions, work calendar review, roster allocation and reviewed compensation. See Slices 65 and 68–71 for recent coverage. | Compare the remaining terminal coverage with the accepted lifecycle workflows. Verify read/preview/apply/readback, actor-bound plans, export totals and field scope. |
| P16 · HR-029/030 · reliability and handover | **Synthetic recovery verified; operational acceptance pending.** HR reminders use existing tasks. Isolated restores at revision 042 and 057 recovered encrypted HR records, exact file versions and payroll evidence. See Slices 32 and 64. | Run the recovery and migration procedure with the approved off-host destination, key custody, retained data and measured recovery targets. Record retention policy and business acceptance separately. Preserve retain-only audit mode and technical CI/CD. |

Paths in the [workforce guide](HR_WORKFORCE.md#core-workflows) lead to the router,
services, frontend and role definitions. [CLI administration](CLI_ADMINISTRATION.md#workforce-administration)
owns the command reference.

## Authority to preserve

| Duty | Current boundary |
| --- | --- |
| Employee | Active linked account acts on its own eligible records. |
| Leave decision | The current linked direct supervisor makes the final leave decision for their direct report. HR Manager has leave visibility and uses the existing HR approval grant for an explicitly reasoned supervisor-unavailable fallback. Other time recommendations remain advisory. |
| HR processing and independent review | HR Manager acts under the existing action-specific grants. Where independent approval applies, the second actor must be distinct. Directors fulfill approved account handoffs through the user service. |
| Payroll preparation, approval and settlement | Separate duties require approved actor assignments and policy. Current roles have no payroll grant. |
| Confidential case participation | No active role grant. An approved design also needs record-level participant and conflict checks. |

## Policy clarification intake · 2 December 2026

The supplied HR and payroll responses resolve the question of an annual-leave
exception and give directions for the other workflows. They supply no approved
company policy reference, effective date, named independent approver, or
reviewed worked examples. The dates on the statutory sources below identify
those sources. Company applicability and activation still require business review.
This intake supersedes older requests in this ledger for an annual-block waiver
decision. Historical test receipts retain their original dates and scope.

### 1. Annual leave exceptions

| Question | Policy response and current portal behavior | Owner and remaining evidence |
| --- | --- | --- |
| 1.1 Outstanding block | Employees must take the required annual leave. The managed profile already rejects year-end rollover when an applicable block is unmet or unverified. | HR assigns the approved calculation basis (`calendar_days` or `chargeable_workdays`), effective window and category coverage, and publishes the work-calendar and balance inputs. |
| 1.2 Exception applicant, reviewer and evidence | **Not applicable.** The response permits no exception. The existing denial and absence of a waiver control fit that decision. | HR confirms the no-waiver instruction in the controlled annual-leave policy. |
| 1.3 Exception effects and historical cases | **Not applicable.** There is no exception carry-forward, expiry or next-year adjustment to implement. Existing managed zero-carry rules and historical records are retained. | HR supplies any separately reviewed legacy-balance reconciliation under the existing workflow. |

The [rollover guard](../backend/app/services/hr_leave_rollover.py) uses the same
block assessment as the balance view. [Annual block guide](HR_WORKFORCE.md#core-workflows).

### 2. Sick, maternity and unpaid leave

| Question | Policy response and current portal behavior | Owner and remaining evidence |
| --- | --- | --- |
| 2.1 Eligibility | The response describes Sri Lankan Shop and Office Act coverage, a separate reference to Maldives sick leave, maternity for covered employees, and discretionary no-pay leave. | HR with employment counsel confirms the legal entity, work jurisdiction, applicable enactment, covered categories, service or probation conditions and effective dates for each type. |
| 2.2 Entitlement and pay | The response describes Sri Lankan paid casual leave for illness, a proposed Maldives sick entitlement, paid maternity with pre- and post-birth periods, and no salary for approved unpaid days. Additional types stay inactive until reviewed. | HR and Finance approve each category's allocation, limits, qualifying event, pay treatment and how to record a distinct sick category if applicable. Finance approves the unpaid-leave divisor and payroll mapping. See the statutory cross-check below. |
| 2.3 Calendar, evidence and approval | The response identifies Friday as the weekly rest day and excludes weekends and applicable public holidays from the count. It leaves holiday coverage, evidence and approval authority open. | HR with employment counsel confirms eligible calendars, weekly rest and half-holidays, which declared holidays apply, certificate thresholds/timing, half-day treatment and each authorized reviewer. Preserve existing scoped supervisor and HR fallback decisions for the current leave workflows. |
| 2.4 Accrual, payroll and carry-forward | The response refers to applicable law and company policy. No accrual, expiry or payroll formula was supplied for these types. | HR and Finance approve the effect of each leave type on accrual, deductions, retention of original records, expiry and carry-forward. |

The Sri Lankan Department of Labour describes paid casual leave for illness and
other qualifying reasons, capped at seven days, with the first employment year
earned at one day per completed two months. The existing managed casual profile
credits half a day per completed month, which changes when a balance becomes
available. HR must reconcile that difference before activating a policy on the
basis of this statute. The same government guidance describes weekly and
declared holiday rules. [Sri Lanka Department of Labour](https://labourdept.gov.lk/salary-wages-leave/).

The Maldives Labour Relations Authority's published English consolidation of
Employment Act section 42 describes 30 paid sick days. It does not substantiate
the 21-day figure in the response. Confirm the applicable jurisdiction and any
controlling later amendments before choosing an entitlement. [Maldives Employment Act, section 42](https://lra.gov.mv/wp-content/uploads/2020/07/Employment-Act-Unofficial-English-Translation.pdf#page=27) · [Labour Relations Authority amendment register](https://lra.gov.mv/dv/category/gaanoon/).

For employees covered by Sri Lanka's Shop and Office Act maternity provisions,
the Department describes 84 working days for a live birth and 42 days for a
stillbirth. The response specifies full remuneration and the 14-day pre-birth
period followed by 70 or 28 days. The 2018 amendment supplies the 70/28-day
split. HR must confirm the governing coverage, holiday treatment and evidence
for the portal. [Department of Labour maternity benefits](https://labourdept.gov.lk/child-labour-night-work-maternity-benefits-2/) · [Sri Lanka Shop and Office Employees (Amendment) Act, No. 14 of 2018](https://www.parliament.lk/uploads/acts/gbills/english/6094.pdf#page=2).

The current leave policy schema supports fixed allowances and managed annual
and casual profiles. The maternity outcomes and pre-/post-birth split require
an event-based rule after HR confirms the policy. [Leave policy schema](../backend/app/schemas/hr.py).

### 3. Payroll calculation and attendance

| Question | Policy response and current portal behavior | Owner and remaining evidence |
| --- | --- | --- |
| 3.1 Entity, scope, currency and calendar | Sri Lanka, permanent/probationary/fixed-term employment, LKR or USD and monthly payroll were proposed. The 25th–28th payment window precedes a same-month end-of-month cutoff. The current period guard requires the pay date on or after period end. | HR and Finance approve the entity, category and currency mapping, effective date, and the exact earning period, verified-input cutoff and payment date. |
| 3.2 Gross and net | The response lists basic salary and fixed allowances, with approved overtime, incentives and commissions as variable earnings. Net subtracts lawful employee deductions. The current calculator supports base pay and reviewed fixed adjustments. | Finance with HR approves the component map, deduction bases, ordering and rounding. |
| 3.3 Overtime | Proposed sequence is manager or site supervisor request, department head verification, HR eligibility and attendance review, Operations Director decision, then Finance calculation validation. | HR, Finance and Operations Director confirm accountable actors, independence, rates and hourly bases by employee category and normal/rest/public-holiday day type. |
| 3.4 Absence, late time and proration | The response proposes deductions for verified authorized adjustments and proportional join/exit pay. The current calculator does not derive a daily/hourly rate or proration from attendance and leave. | HR and Finance approve divisors, part-day units, late rules, proration boundaries, rounding and management review. |
| 3.5 Statutory amounts | Sri Lankan EPF guidance gives minimum employee 8% and employer 12% contributions. ETF is an employer 3% contribution. The response also lists applicable APIT, approved advances and authorized loans or other deductions. | Finance confirms the applicable earnings bases, exemptions, caps, current APIT tables, ordering, source dates and reconciliation outputs with HR. The current single employee deduction fraction cannot represent these distinct liabilities. |
| 3.6 Authoritative inputs | Site supervisor/assigned engineer verification, manager confirmation, HR review, Finance validation and unresolved escalation to Operations Director were proposed. Written confirmation and a correction audit trail were requested. Current payroll review binds locked time, reconciled leave and applicable site-attendance evidence. | HR and Finance identify exact eligible records and revisions, required written evidence, deadlines and independent review for disputed inputs. Operations Director confirms escalation authority. |
| 3.7 Responsibility and worked examples | The response specifies a monthly review calendar and source documents. It does not assign distinct preparer/reviewer/payment operators or provide the examples. Existing policy review requires independent decision and checks supplied examples. | HR, Finance and Management approve duties and names through restricted records. Supply approved anonymized cases for normal pay, overtime, unpaid leave and joins or exits mid-period. |

[Payroll decisions and model limits](HR_WORKFORCE.md#payroll-decisions-for-live-operation) ·
[Central Bank EPF guidance](https://www.cbsl.gov.lk/en/node/147) ·
[Employees' Trust Fund Board](https://etfb.lk/employer-details/) ·
[Inland Revenue APIT guidance](https://www.ird.gov.lk/en/Type%20of%20Taxes/SitePages/Advance%20Personal%20Income%20Tax%20%28APIT%29.aspx).

### 4. Corrections and revised payslips

| Question | Policy response and current portal behavior | Owner and remaining evidence |
| --- | --- | --- |
| 4.1 Intake, review and approval | Employees, reporting managers, HR or Finance may report discrepancies. The response proposes HR/Finance initiation, HR evidence verification, Finance impact review, Operations Director approval and additional Managing Director approval where required. Existing restricted correction review records a delta against the closed snapshot. | HR, Finance and Management approve intake routes, evidence, independence, exact authority and the threshold for additional approval. |
| 4.2 Underpayment and recovery | Separate settlement is preferred for verified underpayment, with documented next-cycle settlement as an alternative. Overpayment recovery requires communication and agreement, and may use installments. | Finance and HR approve settlement triggers, consent, lawful caps, installment timing, external receipts and remainder reconciliation. Current correction review moves no money. |
| 4.3 Locked attendance and leave | HR initiation, authorized site/manager verification and Operations Director approval where applicable were proposed. The original remains immutable, with a distinct audited adjustment. | HR, Finance and Operations Director approve evidence, conditions, independent correction and the exact downstream payroll adjustment and replay contract. |
| 4.4 Revised payslip | The response requires a new numbered statement for an approved pay or deduction correction, with HR verification, Finance validation, approved publication, employee notice and retention of the original. | HR, Finance and Operations Director confirm the publisher, authorization source, revision identity, approval link, publication timing and confidentiality. Replacement publication is not implemented by the existing correction review. |
| 4.5 Finance handoff | Finance is proposed to confirm settlement or recovery. HR maintains the correction and reconciles employee balances. Operations Director oversees exceptions. | Finance and HR agree the handoff, actor independence and receipt fields for original, corrected and adjustment amounts, dates, remaining balance and final settlement. Supply an approved underpayment and overpayment example through the restricted channel. |

The existing [correction service](../backend/app/services/hr_payroll_correction.py)
and [closed-payroll regression](../backend/tests/test_hr_payroll_correction_boundaries.py)
preserve the original snapshot and review boundary. These directions provide
inputs for the settlement and replacement workflows. Approval and implementation
for those workflows remain pending.

### 5. Employee relations and disciplinary cases

| Question | Policy response and current portal behavior | Owner and remaining evidence |
| --- | --- | --- |
| 5.1 Participants and independent duties | The response names the reporting person and HR. It does not distinguish reporting, opening, investigating, review and decision. | HR and Management define the roles, case-level scopes, eligible investigators and independent decisions. |
| 5.2 Access and reassignment | The answer names the same parties. Existing authorized access is opener-scoped and excludes a linked subject's own case. No current role has the restricted case grant. | HR and Management confirm whether “reporting person” means the reporter or the reporting manager and define evidence, reassignment, revocation and case-type eligibility. |
| 5.3 Stages, escalation and appeal | **Not applicable in the supplied response.** No new workflow stages or appeal mechanism were specified. | HR and Management confirm the minimum current lifecycle and authority before use. |
| 5.4 Retention and confidentiality | **Not applicable in the supplied response.** Existing encrypted content, record scope and audit protections remain in place. | HR with Legal/records owner confirms retention, lawful access and confidentiality before activation. |

[Current restricted-case scope](HR_WORKFORCE.md#restricted-employee-relations-cases).

### Implementation disposition

The existing no-waiver behavior meets the supplied annual-block decision.
The annual day basis, additional leave setup (CFG-05), payroll and corrections
(CFG-10 and SO-03) and case authorization (CFG-15) remain pending the inputs
above. This intake changed documentation. Runtime settings, data, role grants
and workflow transitions retain their existing values. Keep approved examples,
named assignments, evidence and employee records in the authorized restricted
channel, with only controlled references in the repository.

On source `faae42eca666433cc6aea6827fa0c2e359047bc1` with a fresh disposable
PostgreSQL database at `202605310122`, the following checks ran from
`backend/` using Python 3.14.7. **241 passed**, zero failed or skipped, in
35.00 seconds. The one warning was the existing Celery queue deprecation.

```sh
python -m pytest -q -rs tests/test_hr_annual_block_basis.py \
  tests/test_hr_additional_leave_gates.py tests/test_hr_payroll_policy_validation.py \
  tests/test_hr_payroll_policy_versions.py tests/test_hr_payroll_correction_boundaries.py \
  tests/test_hr_case_scope.py tests/test_hr_case_retained_boundaries.py tests/test_permissions.py
```

The selection exercised the rollover denial, additional-leave setup gates,
independent controlled-policy review, closed-payroll correction boundaries and
restricted case denials. It establishes the existing technical behavior with
synthetic records. A separate service check rejected each 25th–28th payday
for the same calendar month ending on the 30th with 422 before any database
call. The supplied company inputs still require the business decisions above.

## Slice 1 · enforce vacancies at offer conversion

P03 / historical HR-008 headcount consistency and HR-010 one-time conversion.
Use the existing conversion endpoint and browser action. Serialize decisions
on the requisition row after taking the application and offer locks in the
order used by reissue. Count persisted hired applications. A successful final
hire changes the requisition to filled and records an audit event in the same
transaction as the employee and onboarding case. Held or closed requisitions
reject conversion, and an early manual filled decision is rejected. A retry
of a converted offer returns its existing case.

The service is in `backend/app/services/hr_workforce_service.py` and the browser
action is in `frontend/src/pages/hr/HRHiringPanel.tsx`. The additive offer-detail
endpoint uses the same recruitment permission as the existing offer list.
`garrisonctl hr offers status` and `convert` use it for a minimal status view,
an actor-bound plan, and readback after conversion. See the
[CLI guide](CLI_ADMINISTRATION.md#workforce-administration). Conversion clients
keep the same request and response fields. This slice requires no new migration. Existing
historical over-capacity rows or incorrectly filled requisitions need a reviewed
read-only reconciliation before any correction.

Acceptance requires one success and one capacity conflict on concurrent
authenticated conversions for the final vacancy, one hired application,
identical case and employee IDs on replay, a 403 for a non-HR actor, and a
Chrome reload that still shows filled and converted.

The pre-fix API regression reproduced two HTTP 200 conversions for one
vacancy. The post-fix test also exercises premature filled, hold/reopen and
authorized status readback. The CLI regression covers stale plan refusal,
private note omission and confirmed status after apply with a mock transport.

Local verification on 16 November 2026 used isolated PostgreSQL 18.6,
Redis 8.10.1, Moto 5.2.2 and Google Chrome 157.0.8103.79:

- `pytest -q -rs tests/test_hr.py tests/test_hr_attendance_import.py tests/test_permissions.py tests/test_openapi_contract.py --tb=short`
  passed 50, with zero skips and a Celery deprecation warning.
- Backend Ruff lint, mypy and OpenAPI check passed. Frontend ESLint,
  generated API type check and build passed. `npm test` passed 50.
- `npm run test:browser -- --grep 'multi-headcount requisition' --workers=1`
  passed in Chrome. The scenario converted an accepted offer, verified the
  filled requisition after reload and checked the real CLI status before
  and after conversion through the isolated API.
- Full repository CI, populated backup upgrade rehearsal and production
  acceptance have no execution result for this uncommitted slice.

## Slice 2 · employee leave correction and resubmission

P07 / HR-017. My HR edits employee-submitted drafts and rejected requests
through `PUT /api/v1/hr/me/leave-requests/{request_id}/submission`. The
endpoint matches the active employee and original submitter, verifies the
record revision and repeats creation validation. It locks the request and
employee, retains the request ID, resets the current decision and
recommendation fields, and audits the status transition without copying
private reasons. Prior status transitions remain in the audit trail.
The existing ledger is affected only by the later HR decision.

`test_manager_recommendations_are_scoped_advisory_and_revision_checked`
exercises original-submitter scope, foreign employee payload rejection,
cross-year validation, concurrent resubmission, a fresh recommendation and a
single approval debit and reversal. No new database migration is required.
The same isolated backend command recorded for Slice 1 passed 50 tests with
zero skips. Frontend lint, generated contracts, 50 unit tests and build passed.
Chrome passed `npm run test:browser -- --grep 'a linked employee manages their own leave' --workers=1`.
It exercised rejection feedback, prefilled correction, same-ID persistence
after reload and cancellation.

## Slice 3 · calendar based leave units

P07 / HR-016 and HR-017. The self-service and HR quote endpoints calculate
leave days for the same dates used to submit or resubmit. A single bounded
PostgreSQL query resolves the applicable published calendar for each date,
including assigned shifts, with holidays excluded. The server fails closed
for missing coverage, ranges with no workdays and requests spanning two
years. A valid half day counts as 0.50. A supplied total is an assertion
against the schedule. The browser shows the quote and the CLI binds it to
the dry-run plan.

Rollout requires published work calendars covering the dates employees can
request. No database migration is required. Already submitted requests keep
their recorded units, including historical submissions that permitted a
caller-supplied total. Review unresolved historical requests through the
existing HR decision workflow before posting their ledger effects.

Local verification used disposable PostgreSQL 18.6, Redis and Moto. The
HR, attendance import, permission and OpenAPI suites passed 50 tests with
zero skips. The CLI plan test passed separately with a mock transport.
Frontend lint, generated types, 50 unit tests and build passed. The Chrome
leave regression passed against the isolated API and checked the displayed
quote, correction, resubmission and persisted record after reload.

## Slice 4 · effective dates and independent leave policy review

P07 / HR-016. HR Managers can propose a dated policy and a different HR Manager
can approve it or reject it with a reason. The API serializes approvals by
leave type and rejects overlapping inclusive windows for the same category.
Leave approval resolves the applicable category and date rules for every day
of the request before allowing a negative balance. Approved windows are
immutable in the portal. The browser and CLI use the same workflow.

[Revisions 015](../backend/alembic/versions/202605310015_hr_leave_policy_review.py)
and [016](../backend/alembic/versions/202605310016_validate_hr_leave_policy.py)
preserve older rows as legacy policies with their original approval metadata.
Existing approved legacy policies remain fallback balance rules. Accrual
will require a dated approval. Rehearsal on PostgreSQL 18.6 upgraded a
synthetic legacy approval from 014, validated the constraints, preserved the
15-day entitlement and rejected an undated insert from an old writer.
The application and schema require a coordinated maintenance rollout.

The isolated HR, attendance import, permissions and OpenAPI suites passed
50 tests with zero skips. They exercised self-review denial, concurrent
overlap rejection, adjacent windows, rejection and balance enforcement across
a policy boundary. The CLI proposal and independent review test passed with
a mock transport. Frontend lint, generated types, 50 unit tests and build
passed. Chrome verified draft creation, absence of a creator approval
control, independent review and persisted approval after reload in
`npm run test:browser -- --grep 'a linked employee manages their own leave' --workers=1`.

## Slice 5 · reviewed posting for closed accrual periods

HR can post one closed month or year using a dated, independently approved
policy and complete employment history for the entire period. The browser
and CLI show the server's calculation and require explicit confirmation.
The ledger credit and [receipt](../backend/alembic/versions/202605310017_hr_leave_accrual.py)
are written in one transaction under the employee lock. An exact replay
returns the same receipt, and overlapping periods or years with unreconciled
opening balances or manual accruals are rejected. A manual opening balance
or manual accrual is also rejected after policy-backed posting starts.
Monthly rounding reconciles to the annual amount.

Local PostgreSQL verification covered review authority, partial or future
periods, mixed frequencies, actor mismatch, concurrent retries and
balance reconciliation. The focused HR, attendance, permissions and
contract suite passed 52 tests with zero skips. Frontend lint, generated
types, 50 unit tests and build passed. Chrome previewed and posted annual
accrual and the CLI read back its receipt against the isolated browser API.
The 016-to-017 rehearsal preserved the seven existing ledger rows and their
18.00-day total in a disposable database.

## Slice 6 · year-end rollover and explicit expiry

HR previews and posts the balance for one employee and paid leave type for
a completed year. The dated closing policy sets the carry cap and must
explicitly authorize expiry above it. The transfer debit, matching credit,
expiry debit and receipt commit together. Source-year closure blocks late
requests and ledger changes. An exact retry returns the existing receipt,
and stale amounts, pending leave, destination opening balances and duplicate
manual carry are rejected. The preview only uses posted entries and HR
must reconcile missing accrual before confirming.

[Revision 018](../backend/alembic/versions/202605310018_hr_leave_rollover.py)
preserved the 11 existing ledger rows, 27.68-day total and two accrual
receipts when applied to an isolated 017 database. Existing policies
defaulted to expiry disabled. No production migration was run.

## Slice 7 · monthly accrual catch-up

The leave workspace and `garrisonctl hr leave accrual post` can preview an
inclusive range of closed months for one employee, paid leave type and
calendar year. The preview includes posted receipts and only totals credits
still due. It requires eligible employment and dated approved rules for
each missing period. Apply binds the preview to its actor and range,
commits missing credits together and returns persisted receipts on retry.
No database migration is required for catch-up.

Verification on a freshly migrated disposable PostgreSQL database: 52
targeted backend tests passed, including role denial, stale range, a
rollback after both new credits were staged and concurrent replay. All
50 frontend unit tests passed. The Chrome scenario posted 12 months,
confirmed 12 distinct receipts through CLI preview, and used that balance
in the year-end rollover and subsequent leave workflow. Backend typing,
lint and generated API contract checks passed.

Automatic scheduling, approved partial-period rules and broader HR
acceptance are still open.


## Slice 8 · retained HR letters

A preview binds employee revision, template, exact text and preparing HR
Manager. A retained draft encrypts its content using the HR key. A
different HR Manager reviews that immutable snapshot and issues it to a
linked employee with an active portal account or rejects it with an
encrypted reason. The employee sees only issued letters tied to their
current employee profile. The audit event includes record references
and actor, with no letter contents. The workspace and CLI support
preview, draft, decision and readback.

[Revision 019](../backend/alembic/versions/202605310019_hr_issued_letters.py)
was rehearsed on an empty database and an isolated populated revision
018 clone. The populated upgrade preserved 39 employee records, one
template, and 18 leave-ledger records and created an empty letter
register. A downgrade rehearsal with two retained letters refused to
drop the table and left both letters intact.

All 52 targeted backend tests and 50 frontend unit tests passed. Chrome
verified independent issuance, owner retrieval after reload and CLI
list/show, and reran the employee leave and rollover scenario. The API
tests verified duplicate decisions, stale employee revisions, encrypted
storage, rejection, and metadata-only audit records. The CLI write
commands were checked by lint and typing and use those same endpoints.

Production was untouched. Approved salary source, company
letter acceptance, retention, and former-employee delivery remain open.


## Slice 9 · service request handoff

Eligible processors select an active HR assignee and record an operational
reason. The assignment changes under a row lock with an expected timestamp.
Handoffs preserve status, original submission timestamp and shared response.
The audit records both assignees and the reason. The next overdue sweep routes
generic in-app reminders to the current eligible owner, or to all eligible
processors for an unassigned or unavailable owner. Reminders stay opt-in and
deduplicate per recipient and business date.

All 52 targeted PostgreSQL-backed backend tests and 50 frontend unit tests
passed. The API tests verified concurrent assignment, permission and audit
behavior, and the SLA tests verified transfer, deduplication and fallback
routing. Chrome verified a UI handoff, completion by the new assignee, owner
reopening, then CLI preview, apply and API readback for assignment of the
reopened request. No database migration is needed for this slice.


## Slice 10 · issued letter delivery from a service request

Completion can reference a previously issued letter for the same employee.
The reference and completion are committed together with an audit event
containing the prior and new IDs. Assignments and employee reopening preserve
the reference. My HR opens the exact retained snapshot through the existing
owner-only letter API. Drafts and letters from another employee are rejected,
and the selected attachment requires the current request timestamp.

[Revision 020](../backend/alembic/versions/202605310020_hr_service_request_letter.py)
adds the nullable reference. [Revision 021](../backend/alembic/versions/202605310021_validate_hr_request_letter_fk.py)
validates the foreign key. An isolated populated revision 019 clone preserved
all three existing requests and two retained letters. The migration left
all existing response references unset. On a separate test database a
downgrade refused to drop the reference after an attachment was made.

Chrome verified the assigned HR user's letter preview and attachment,
employee retrieval after reload, and reopening without losing the
response. It also verified CLI dry run, apply and readback when
completing the reopened request with the same issued letter. The
separate employee leave and service-request handoff regression passed.
The focused PostgreSQL suite and frontend unit suite passed.


## Slice 11 · effective-dated employment changes

HR proposes a transfer, promotion or category amendment from the employee
detail. A second HR Manager reviews the immutable proposal. Applying a due
approved change rechecks the employee revision, target and position headcount,
updates the employee and records the dated history and audit together. An
exact application retry returns the retained outcome. A reporting-line move
clears the advisory reviewer grant and preserves portal and project access.
The directory still supports immediate authorized contact updates. See Slice 27
for the subsequent reviewed name-correction workflow.

[Revision 022](../backend/alembic/versions/202605310022_hr_employment_changes.py)
preserved 40 employees, 44 history rows and one service response-letter link
when applied to an isolated populated revision 021 clone. The downgrade guard
preserved five proposal rows in a separate populated 022 trial. No change
was deployed.

All 53 focused backend tests and 50 frontend tests passed. The backend
suite covered denial, future-date enforcement, stale rejection, promotion
capacity, concurrent replay, and the reporting-line grant change. Chrome
verified the transfer through separate proposer and reviewer sessions and
confirmed CLI proposal, approval, application and readback for a category
amendment. The independent letter/response workflow also passed its Chrome
regression.


## Slice 12 · reviewed contract renewals

Contract renewals reuse the dated employment proposal and approval flow.
The selected contract documents must belong to the employee and each
must carry the specified reviewed version and expiry. The renewal starts
one day after the current term ends. Approval and application recheck
the exact versions under document locks. Application retains the term
dates and evidence references in the proposal and employment history.
Later renewals must start from the last applied term. No new migration
or role permission is required. Renewal expiry records a date and does
not drive separation or payroll calculations.

The 54-test PostgreSQL-backed suite covered pending and foreign evidence,
date mismatch, version supersession, latest-term enforcement, and exact
apply replay. Production was untouched.

Chrome verified contract evidence selection, approval by a second HR
Manager, due-date application, and exact version and expiry readback
from employment history. Two Chrome scenarios and 50 frontend unit
tests passed. Backend typing, lint, API contracts and the frontend
production build passed.


## Slice 13 · frozen payroll review

The protected API and CLI support an explicit roster for a closed monthly
period. The calculation selects the approved whole-period term effective
for each worker, uses policy-declared currency and rounding, and freezes
the policy inputs and encrypted lines. A retry uses the stored snapshot.
An independent reviewer can read the protected amounts and approve the
exact digest. Approval rechecks line integrity, blocks overlapping
approvals, and locks the period. No portal roles gained payroll permission.

[Revision 023](../backend/alembic/versions/202605310023_hr_payroll_snapshot.py)
preserved the 46 employee records and eight employment-change records on a
populated disposable clone. Legacy runs receive no inferred snapshot.
Synthetic permission tests verified calculation, independent approval,
rounding, protected read, altered-line rejection and competing runs.
CLI plan and readback were tested against a mocked API transport.

All 56 targeted backend tests and 50 frontend tests passed, along with
lint, typing, API contract checks and the frontend production build.
An isolated downgrade refused to discard two frozen snapshots.


## Slice 14 · employee payslip publication

The actor who approved a locked run can publish its exact snapshot. The
publication receipt preserves the digest, actor and timestamp. An
identical retry returns the same receipt. Linked employees see only
their own published statement through My HR or the CLI. The detail uses
the frozen period dates and decrypts only the caller's line. Publication
does not execute payment, change role grants, or send notifications.

[Revision 024](../backend/alembic/versions/202605310024_hr_payslip_publication.py)
adds the receipt.
[Revision 025](../backend/alembic/versions/202605310025_index_hr_payroll_run_lines.py)
adds the lookup index. The populated upgrade preserved both existing
snapshots and both lines, with no payslips automatically published.

All 56 targeted backend tests and 50 frontend tests passed. Chrome
verified owner retrieval and CLI readback against a real published
fixture, plus denial for a second linked employee. The letter issue
and retrieval regression also passed in Chrome. A populated downgrade
rehearsal refused to remove the receipt or its lookup index.


## Slice 15 · protected Finance handoff export

A locked and approved run previews a currency total, payment rows, zero-net
line count, snapshot digest and CSV SHA-256. The approving actor registers
the exact preview. The protected download reproduces those bytes and
contains opaque line references, currency and positive net amounts.
The payroll snapshot exposes the corresponding employee IDs only to
authorized payroll readers. The CLI verifies the digest before creating
a private file and refuses to overwrite it.

[Revision 026](../backend/alembic/versions/202605310026_hr_payroll_exports.py)
adds an export receipt. The isolated upgrade preserved two payroll snapshots
and one payslip publication and created no export automatically.

All 75 targeted backend tests and 50 frontend tests passed. The API
checks verified accounting totals, zero-net exclusion, repeatable bytes,
access denial and receipt tampering. CLI tests verified digest checking,
mode 0600, and refusal to overwrite an existing file. An isolated
downgrade refused to delete the registered receipt. The frontend build
and backend lint, typing and API contract checks passed.


## Slice 16 · external settlement reconciliation

The protected API and CLI acknowledge external paid, failed and reversed
events using an exact registered CSV digest, payment reference, event UUID
and unique opaque evidence reference. Appended records preserve the approved
payroll and export. A paid event cannot exceed the outstanding balance and a
reversal cannot exceed the remaining amount on its original payment. The
summary reports current outstanding amounts, including after a reversal.
Raw evidence and event amounts are encrypted and excluded from audit values.

[Revision 027](../backend/alembic/versions/202605310027_hr_payroll_settlements.py)
preserved the existing export and payslip publication on a populated
disposable database and created no settlement events automatically.

All 76 targeted backend tests and 50 frontend tests passed. PostgreSQL
verification covered failed attempts, exact replay, conflicting replay,
duplicate evidence, competing completion, partial payment, reversal,
authorization and unchanged export bytes. Mocked CLI transport tests
verified private file mode, stale balance and evidence plan detection,
and metadata-only confirmation. A disposable downgrade preserved all
five recorded events. The frontend build, lint, typing and OpenAPI
contract checks passed.


## Slice 17 · offboarding inventory custody

[Revision 028](../backend/alembic/versions/202605310028_hr_offboarding_custody.py)
adds stock return, flag, waiver and clearance receipts. The inventory owner
writes the receipts with existing inventory authority. HR reads the case history
and closure checks the latest inventory-owner sign-off under the case lock.
Exact replay is actor-bound, each posted movement can appear only once,
and recording evidence leaves stock balances unchanged. A linked account still
requires the separate director deactivation. Open cases with legacy free-text
clearance require inventory sign-off. Closed cases remain historical.

A populated disposable upgrade preserved one existing case, its five clearance
steps and five settlement receipts. It created zero custody receipts.
The downgrade guard preserved all three custody receipts on a disposable
database after verification.

All 77 targeted backend tests and 50 frontend unit tests passed. The
PostgreSQL-backed API regression exercised actual stock returns, rejected a
cross-case link, verified exact and conflicting replays, and checked the unchanged
stock balance. It also verified HR and director permission boundaries, legacy
clearance, flagged custody and terminal closure. The mocked CLI scenario
verified preview without writes, stale plan rejection and exact receipt
readback. Chrome exercised viewing the pending case, receiving an inventory
owner's sign-off, refreshing the HR workspace, closing the case, and confirming
closure after reloading. Build, lint, typing and generated contract checks
passed. IT equipment custody, separation settlement, rehire and production
activation remain open.


## Slice 18 · independently reviewed rehire

[Revision 029](../backend/alembic/versions/202605310029_hr_employment_periods.py)
stores a closed period at separation and an open period on rehire. The workflow
reuses the reviewed employment-change API and binds the proposal to the latest
completed eligible separation and the employee revision. A different HR Manager
must approve it. Due application preserves the employee code, retains the
prior dates, and creates fresh onboarding. If a legacy separated employee has
no prior period record, retain the previously recorded start or leave it unknown.
Any overlap with the verified prior last day is rejected.

The separation, request and employment history remain intact. The rehire
updates current workforce assignments for the new onboarding and leaves
portal users and project memberships untouched. An older reactivation request
cannot reopen access after rehire, and fresh account reactivation still requires
director fulfillment. Payroll cannot source a compensation term from an earlier
period for a rehired employee. An approval or date rule for carrying over prior
leave, benefits or outstanding obligations remains a business decision.

The disposable revision 028 → 029 upgrade preserved 60 employment history
records, one completed offboarding case and three custody records. It created
zero employment periods. On a separate database the downgrade guard preserved
all six recorded employment periods. Tests covered competing apply requests,
revision conflicts, exact replay, activation gating, the probation checklist
and date guard, stale and newly approved reactivation, and selection of a new
payroll term. All 77 targeted backend tests and 50 frontend unit tests passed.
Chrome covered rehire proposal, independent approval, apply, reload and real API
readback through garrisonctl. The existing probation extension and confirmation
Chrome scenario also passed. Production rollout and business verification
remain open.


## Slice 19 · IT equipment handover

[Revision 030](../backend/alembic/versions/202605310030_hr_it_custody.py)
adds a custody area and device references.
[Revision 031](../backend/alembic/versions/202605310031_validate_hr_it_custody.py)
validates the area-specific constraint. The populated revision 029 rehearsal
preserved three store custody receipts and two employment periods. It created
zero IT receipts. A downgrade on the disposable verification database stopped
and preserved all eight IT receipts.

A director can record outstanding or returned devices and resolve each open
exception separately. The portal normalizes device references so differences in
letter case cannot create a second open device. Final sign-off requires zero
outstanding devices and confirmed deactivation for any linked account.
Final HR closure rechecks both requirements. Generic clearance updates can no
longer replace an IT or inventory attestation. Evidence history is visible to HR
in the portal and through the CLI. Closed legacy cases keep their records.
No IT receipts are fabricated for them. The portal records the director's
attestation of physical custody and external credential handling.

The first disposable fresh-upgrade attempt exposed a wrong constraint name
and a retry issue in the unpublished payroll-index revision 025. The corrected
chain upgraded a fresh database and a populated revision 029 snapshot. It also
recovered the original database whose correct index was committed at revision
024. A separate disposable test kept revision 024 and preserved a conflicting
index definition. The populated snapshot without IT receipts successfully
downgraded and re-upgraded while retaining all three store records.

All 78 targeted backend tests and 50 frontend unit tests passed. Chrome
verified a director flagging a device, clearing it with a return, signing off
and HR viewing the evidence before closure. The scenario also verified the
existing rehire path after closure. CLI preview, stale-plan rejection and
readback passed for store and IT custody. Production activation and business
acceptance remain open.


## Slice 20 · separation settlement review

[Revision 032](../backend/alembic/versions/202605310032_hr_separation_settlements.py)
adds retained separation settlement outcomes and their reviews. A director with
Finance access can record external evidence against an open case. A separate
director reviews the exact proposal. The database enforces one open proposal
and a distinct reviewer. A newer outcome clears prior Finance approval and
requires review. A pending, rejected or outstanding outcome blocks HR closure.
The approved settled or nothing-due outcome is tied to the Finance clearance
actor and timestamp. Exact retries preserve the receipt and cannot restore a
superseded clearance. Monetary calculations and execution stay in the Finance
system, and audit events record outcome and ID without the evidence references.

The revision 031 test copy retained one offboarding case, eleven custody receipts
and two employment periods on upgrade. The migration created zero settlement
receipts and preserved closed cases. The downgrade guard retained all six
receipts on a separate disposable database.

All 79 targeted backend tests and 50 frontend unit tests passed. The
PostgreSQL-backed scenario exercised competing proposals, stale and exact
replay, forbidden self-review, rejected and outstanding results, reopening
Finance clearance, a fresh review, offboarding closure and prior rehire
behavior. Chrome exercised the director and independent reviewer panels,
the HR read-only view and completion after review. CLI preview, conflict and
receipt readback used synthetic HTTP responses. Production activation and
business acceptance remain open.


## Slice 21 · verified training and employee visibility

[Revision 033](../backend/alembic/versions/202605310033_hr_training_completions.py)
adds one completion receipt per enrollment. Verification requires the
employee's current approved ordinary training certificate version and valid
completion and issue dates. The receipt retains its version, certificate
record and verifier. Exact replay returns the original completion and a
conflicting replay fails. A renewal uses a new enrollment and independently
approved evidence. Credential reporting counts the modeled certificate once
when its underlying document is also retained.

The existing training grant is now assigned to HR Manager. Linked employees
can see their own course status, verification and certificate expiry in My HR.
Employee readback excludes administrative scores, evidence references and
other employees' records. Prior legacy completion rows remain historical.

The revision 032 test copy preserved 49 employees, one legacy certificate
and five separation settlement receipts. The upgrade created zero completion
receipts. The rollback guard preserved both verified receipts on a separate
disposable database. All 80 targeted backend tests and 50 frontend unit tests
passed. Chrome covered course creation, enrollment, certificate upload,
verification, reload, CLI readback and employee visibility. A separate HR
session approved the certificate through the API. Role/site-specific training
rules, performance reviews and production evidence remain open.


## Slice 22 · mandatory training by position and site

[Revision 034](../backend/alembic/versions/202605310034_hr_training_requirements.py)
adds explicit course requirements by HR position, primary project site, or
both. A combined rule requires both assignments. Overlapping rules render one
requirement per course. Existing verified evidence determines whether the
requirement is met, enrolled, expired or required. Deactivating a rule preserves
enrollment and receipt history. Portal permissions, membership and the legacy
course flag have independent meanings.

All 80 targeted backend tests and 50 frontend tests passed. The API scenario
verified combined-scope mismatch, overlapping rules, concurrent duplicate
requests, expiry, renewal and safe rule deactivation/reactivation. Chrome
verified HR configuring a position rule and the linked employee seeing their
own expired requirement. The revision 033 copy retained one course, two
enrollments and two verified receipts on upgrade. The downgrade guard
retained all three configured rules on the disposable verification database.


## Slice 23 · participant-scoped performance review

[Revision 035](../backend/alembic/versions/202605310035_hr_performance_events.py)
adds retained participant decisions. Review setup resolves goals by cycle code
and locks them when HR opens the draft. Access follows the linked employee,
their explicitly authorized current direct manager, and HR Manager authority.
The manager’s written assessment stays private from the employee until HR
calibration. Once the employee acknowledges the final narrative, HR can append
corrections while the prior assessment and decision events are preserved.

All 81 targeted backend tests and 50 frontend tests passed. The API scenario
covered denied unrelated access, revoked reviewer access, stale actions and
duplicate acknowledgment, progress notes, publication and append-only
correction. Chrome covered HR setup, both acknowledgments, the assessment
handoff, calibration and correction. The upgrade from revision 034 retained
51 employees, three training rules and two training receipts and created zero
review events. The downgrade guard retained all eight events in the
disposable verification database.


## Slice 24 · performance ratings and reviewer handoff

[Revision 036](../backend/alembic/versions/202605310036_hr_performance_scale_handoff.py)
adds optional cycle-specific rating labels and retains both reviewer identities
on each handoff. Narrative-only cycles retain their prior behavior. Rated
cycles validate employee, manager and HR choices against the configured scale.
The final rating comes from HR calibration. The code introduces no default
labels or weighting formula.

Before calibration, HR can hand off to an explicitly authorized current manager.
The former manager loses participant access when their assignment changes.
The replacement acknowledges goals before submitting a new assessment. The
employee’s submission stays in the review and the superseded assessment
stays in HR history. A published or closed review retains its assignment.

All 82 targeted backend tests and 50 frontend tests passed. The API covered
rating validation, authorization and publication after handoff. Chrome exercised
cycle setup, rated assessments, the HR handoff, replacement acknowledgment,
calibration and the employee’s final acknowledgment. The populated migration
retained one narrative cycle, one review and eight events. A downgrade attempt
preserved four rating events and one handoff on a disposable database.

## Slice 25 · workforce roster allocations

[Revision 037](../backend/alembic/versions/202605310037_hr_roster_allocations.py)
adds the roster ledger. HR can schedule a whole published workday or shift
against a project and cancel it with a retained reason. UTC interval checks
detect overnight overlaps under the same employee lock used for shift
assignment. Exact create and cancellation replays preserve one audit event
per action. Project membership, attendance, stock, and payroll keep their
existing writers.

The targeted backend suite passed 83 tests and the frontend suite passed 50.
The Chrome workflow allocated a published workday, rejected a duplicate,
cancelled with a reason, and retrieved the cancellation after reload.
PostgreSQL tests exercised concurrent requests, cross-date overlaps, configured
daily hours, permission denials, and isolation from access, attendance, and
stock. The upgrade from revision 036 retained 56 employees, two review cycles,
and 19 performance events. A downgrade attempt on the test database preserved
its two roster records, including one cancellation. Production activation and
HR business verification remain open.

## Slice 26 · payroll time input handoff

The prepare-only API and `garrisonctl hr payroll time-inputs` preview a named
payroll period and explicit employee roster. A ready preview can be downloaded
by digest. The extract uses locked timesheets as the single source of counted
hours, checks approved overtime against each sheet, and flags outstanding
attendance and corrections, missing attendance schedule links, overlapping
sheets and out-of-period sheets. HR must decide pending overtime before
locking a timesheet. The CSV carries time quantities and opaque source
references. It leaves wage calculation and resulting payouts in the existing
separate workflows.

The PostgreSQL/API test exercised the pending-overtime lock, independent
approval, one-row reconciliation, permission denial, and stale-download
rejection after inconsistent legacy inputs. The CLI contract test verified
the downloaded bytes, file permissions, digest failure and refusal to
overwrite. Chrome exercised employee submission, manager recommendation, HR
approval and the lock error while overtime remained pending. All 85 targeted
backend and 50 frontend tests passed, along with lint, types, the frontend build
and regenerated contracts. This slice requires no new database migration.
Production payroll authorization, approved rate examples and live
reconciliation remain open.

## Slice 27 · reviewed profile name corrections and revision checks

Current employees' first, last, and full names now use the existing
effective-dated employment change workflow. The proposal retains the exact
name fields and reason. A different HR Manager approves the proposal before
it can be applied. Applying a due proposal keeps one history entry with the
previous and corrected names. The API rejects stale proposals and direct name
changes to current employees. Pre-activation editing continues through the
directory.

The employee's current revision also governs private-vault and My HR updates.
Both writers serialize on the employee row, so concurrent first writes to an
empty vault produce one save and one conflict. Unexpected fields are rejected,
sensitive responses use `Cache-Control: no-store`, and audit events retain
field names and the revision without contact or identity values. These write
requests now require `expected_revision`. Older clients must refresh before
editing after rollout.

All 86 targeted backend tests and 50 frontend tests passed with lint, types,
API contract checks and the production build. PostgreSQL tests verified
conflicting writes, role denials, stale proposal handling and one retained
history entry. The issued-letter regression confirmed that a later name
correction preserves an already issued letter and prevents issuing a stale
draft. Chrome verified reviewed employment changes, name correction, stale
contact and private-vault edits, and successful saves after reloading. This
slice requires no new database migration. Production verification remains
open.

## Slice 28 · application withdrawal and retention decision

A withdrawal records the reviewed application stage, reason, and one of two
retention dispositions. HR can retain under a referenced policy until a
recorded review date, or mark the application for policy review when those
values are pending. The date is for review. The workflow retains candidate
records, CVs, and other applications under their existing authorization.
It cancels scheduled interviews and withdraws open offers for the affected
application. Acceptance and withdrawal serialize on the application row.
Historical offers and completed interviews remain available.

The UI and CLI use the protected recruitment API. The CLI binds apply to
the preview, reads back the recorded decision and omits the private reason
from its output. An identical API retry preserves the recorded decision and
emits no duplicate audit event.

All 88 targeted backend and 50 frontend tests passed with lint, typing,
API contract checks and the frontend build. Chrome verified retention form
validation, withdrawal, interview cancellation, persistence after reload,
and the existing offer reissue and conversion workflow. PostgreSQL tests
covered competing acceptance and withdrawal, a separate application for
the same candidate, and authorized and unauthorized CV retrieval.
[Revision 038](../backend/alembic/versions/202605310038_hr_application_withdrawal.py)
upgraded a populated revision 037 test database while retaining four
applications, five candidates and five offers. A downgrade attempt preserved
two recorded withdrawals. Business retention policy and production
verification remain open.

## Slice 29 · independently reviewed candidate rejection correspondence

HR prepares candidate rejection templates with only candidate name and
position title as record-derived placeholders. A rejected application can
have one pending or approved draft. The retained subject and body are
encrypted and tied to the reviewed digest. A second HR Manager can approve
that text or reject it with an encrypted reason. Approval fails if the
rendered source changed. Approved text is available for manual handoff.
The workflow records no delivery and sends no messages.

Application rejection now closes scheduled interviews and outstanding
offers under the same application lock as the withdrawal workflow. A
previously accepted offer requires separate resolution. Employee letters
and candidate correspondence keep separate template choices and records.

All 89 targeted backend and 50 frontend tests passed with lint, typing,
API contract checks, and the frontend build. Chrome exercised template
creation, internal application rejection, draft review by a second HR
Manager, and approved text after reload. The withdrawal regression also
passed. PostgreSQL tests verified encrypted text and review reasons,
recruitment authorization, changed-source and digest conflicts, and
idempotent approval. [Revision 039](../backend/alembic/versions/202605310039_hr_candidate_correspondence.py)
retained seven applications, two withdrawal decisions, two letter
templates and two issued employee letters in a populated upgrade.
The downgrade guard preserved one approved and one rejected candidate
draft. Business wording and production verification remain open.

## Slice 30 · manual shortlist and application stage history

Recruitment now records an explicit shortlist between screening and
interview. The interview API checks eligibility under the application row
lock. Existing applications in interview or evaluation retain their stage.
Evaluation still requires a completed interview. Search and stage filters
page through applications by candidate name or code. The activity view
reads stage, actor and time from the audit trail. The CLI offers a
checksum-bound shortlist command and stage history readback.

All 91 targeted backend and 50 frontend tests passed with lint, types,
API contract checks and the frontend build. PostgreSQL tests covered
unauthorized access, early interview rejection, concurrent shortlist
requests, literal search and stable pagination. Chrome exercised candidate
search, manual shortlisting, stage history and interview scheduling through
withdrawal. Offer reissue/conversion and reviewed correspondence passed
in the same run. [Revision 040](../backend/alembic/versions/202605310040_index_hr_application_activity.py)
preserved the populated application stages and audit data. Rehearsing a
retry after index creation reused the same valid index. PostgreSQL
confirmed the history lookup can use it. Production activation and
remaining business verification remain open.

## Slice 31 · policy editions and exact acknowledgement

The publication stores the exact approved version of a company policy file
and can name the preceding edition. A scheduled replacement takes effect on
its effective date. Prior recipients can reopen editions they acknowledged.
Each required edition has a separate receipt and repeated submissions return
the same receipt. Text-only policies use the same edition check. Old file
links without a verified version remain visible for HR reconciliation and
cannot collect new acknowledgements until reviewed and republished.

All 92 targeted backend and 50 frontend tests passed with lint, types,
API contract checks and the frontend build. The API tests covered future
effective dates, wrong-version attempts, repeat submissions and access by
linked and unlinked users. Chrome published two editions, downloaded both
PDFs from the vault and compared their bytes with the original uploads.
Both acknowledgements persisted after reload. The candidate correspondence
regression also passed.

[Revisions 041](../backend/alembic/versions/202605310041_hr_policy_edition_binding.py)
and [042](../backend/alembic/versions/202605310042_validate_hr_policy_edition.py)
preserved the existing policy and receipt on a populated upgrade. The
downgrade guard preserved two pinned documents and one replacement link.
Acknowledgement API clients now send the displayed policy edition and the
pinned document version when present. Production verification remains open.

## Slice 32 · isolated HR recovery readback

The authenticated format 2 rehearsal restored a populated synthetic database
at Alembic head `202605310042`. The source object service was stopped and the
source database closed to new connections before the backup was fetched from
a separate loopback object service. PostgreSQL and the recovered object store
were isolated on the same machine.

The running restored API verified three distinct accounts, the decrypted
synthetic identifier, both versions of a confidential personnel file, both
policy receipts and their exact PDF bytes, and the digest of decrypted approved
candidate correspondence. The outsider was denied access to the confidential
records and the superseded policy edition. A wrong HR key returned HTTP 503
for the identity readback, and a tampered encrypted artifact failed backup
verification. The restore receipt recorded four restored objects and
approximately 0.41 seconds from restore start to object verification for the
synthetic dataset. Production key custody, off-host recovery and production
recovery targets remain unverified.

All 49 focused recovery and backup tests passed against disposable PostgreSQL,
including seven cases for the readback checker. Ruff and mypy passed on the
checker and its tests.

## Slice 33 · candidate correspondence CLI

`garrisonctl hr correspondence` lists templates and draft status, prepares a
draft under a stable UUID and reads the exact content into a new private file.
Independent decisions require the opened content's digest and a plan bound to
the current actor and target. The CLI checks the persisted final status and
keeps correspondence content and review reasons out of console output.

The focused run passed seven tests, including the existing PostgreSQL API
regression and the CLI approval and rejection cases. The CLI regressions also
verified that template content stays out of listings, preview cannot be applied
by another actor, private output cannot be overwritten, and stale digests and
changed review reasons prevent a write. Ruff and mypy passed for the CLI changes.

## Slice 34 · interview scheduling and outcomes in the CLI

Recruitment staff can list an application's interviews, schedule a round and
record the outcome using a private JSON file and an actor-bound preview. A
client-generated interview UUID makes identical scheduling retries safe.
Interview updates check the revision timestamp after locking the application
and interview. The API fields are additive for existing portal clients.

Eleven focused recruitment and CLI tests passed against disposable PostgreSQL.
The API regression verified that concurrent retries persist one interview,
changed details cannot reuse its UUID, a stale application cannot schedule a
round, unauthorized staff cannot schedule, and competing updates from the
same snapshot yield one saved outcome. The CLI regression verified stale
plans, persistence readback and omission of private feedback and names.

## Slice 35 · versioned offers in the CLI

The terminal lists and filters offers, drafts and reissues terms, records
decisions and inspects terms in a new owner-only file. Mutation previews bind
the actor, offer or application state and private input checksum. Under the
existing database locks the API checks the expected timestamp. Reissue verifies
the old and new version links. The existing approval permission checks still
apply.

Thirteen focused PostgreSQL-backed recruitment and CLI tests passed. The API
regression verified stale decisions and reissue, acceptance versus expiry,
unchanged historical terms and pagination across versions. The CLI regression
verified private output, permission checks, changed inputs and readback of
both version links. OpenAPI, generated types, frontend build, Ruff and mypy
passed.

## Slice 36 · internal interview invitations

Recruitment staff can search active portal accounts by name when scheduling
an interview. Only the assigned account receives a generic in-app invitation
or cancellation. Notices contain no candidate details, appointment date,
feedback or record links. Scheduling retries reuse the interview UUID, and
the notification commits with the interview.

Six focused tests passed against disposable services. The API regression
verified recipient lookup permissions, invalid recipient rejection and one
notice after concurrent scheduling retries. Chrome selected an interviewer,
scheduled the interview, withdrew the application, then verified both
notifications and the absence of the candidate name in the notification feed.

## Slice 37 · exact confidential offer PDFs

Offer drafts can reference an approved confidential PDF for the same candidate.
A different HR Manager reviews the PDF in the vault before it becomes
selectable. Reissue requires a different approved PDF when the original
offer had a file. Download uses the pinned version for that offer, including
after replacement, and requires recruitment and confidential-document access.

Six targeted PostgreSQL-backed tests, one CLI regression and three Chrome
scenarios passed. Chrome uploaded an offer PDF, selected the reviewed version,
reissued with a second PDF and checked the exact downloaded bytes for both
offers. A populated upgrade from 042 through 044 preserved six existing
offers and validated the foreign key. A downgrade with two pinned references
was rejected and left them intact.

## Slice 38 · requisition lifecycle in the CLI

Recruitment staff can retrieve a requisition by ID, filter and page the
register, create a requisition from a private file, and apply a reviewed
workflow decision. The API compares the decision's expected timestamp under
the requisition lock. The terminal verifies the persisted headcount and the
decision without printing private justification, budget notes or rejection
reasons. An exact code lookup supports lost-response recovery.

The focused PostgreSQL-backed run passed six tests. It covered denied reads,
stale decisions, exact code and status filters, preserved rejection reasons
and the CLI's private preview, apply and readback. OpenAPI, generated types,
Ruff, mypy and the frontend build passed.

## Slice 39 · candidates and applications in the CLI

Recruitment staff can register and find candidates, create an application for
an open requisition and record screening, interview, evaluation, offer and
rejection decisions. The CLI supports recovery lookups by exact candidate
code or candidate and requisition IDs. Candidate contact information, scores
and private screening notes stay out of previews and receipts. Authorized
operators can inspect them in a new owner-only file.

The API checks the requisition snapshot on application creation and the
application snapshot on stage decisions, including CLI shortlist and
withdrawal. The focused run passed ten tests, including stale updates,
duplicate application prevention in the CLI, denied candidate reads and
literal filtering. OpenAPI, generated types, Ruff, mypy and the frontend
build passed.

## Slice 40 · candidate vault files in the CLI

The CLI lists candidate documents, uploads initial and replacement versions,
and supports independent approval or rejection of an exact checksum. The API
checks the expected latest version under the vault document lock. Downloads
verify the signed storage origin, exact file size and SHA-256 before writing
a new owner-only file. Requests to storage carry no portal credentials.

Six focused tests and three Chrome recruitment regressions passed. The real
API verified denied access to confidential metadata and a single replacement
after two concurrent requests. The CLI exercised a loopback object server and
rejected redirects, a different origin and changed bytes. The OpenAPI contract,
generated types, frontend build, Ruff and mypy passed.

## Slice 41 · onboarding and probation in the CLI

The terminal can list cases, start direct-hire onboarding, record checklist
evidence and extend or confirm probation. The API protects checklist updates
with the current task timestamp. Probation decisions use the employee's
existing revision check. Terminal receipts omit evidence notes and probation
reasons. Authorized operators can save case details to a new owner-only file.

Three focused tests passed. The PostgreSQL checks covered denied case access,
concurrent checklist updates and competing probation decisions. A Chrome
scenario completed the first task through the actual CLI against the local
API, then extended and confirmed probation in the portal. OpenAPI, generated
types, frontend build, Ruff and mypy passed.

## Slice 42 · opt-in scheduled leave accrual

Celery can post the latest closed month and previous calendar year's
accruals for explicitly selected policy UUIDs. The job checks policy review,
type, period coverage and employment history using the same transaction
as manual posting. Scheduled credits use the existing accrual audit event
with a scheduled source, and the worker skips periods with an existing receipt. No policy
is selected by the default configuration.

Three PostgreSQL tests passed, covering monthly and annual credits,
unapproved policies, an unselected category-specific override, a partial
period, preservation of a manual receipt and concurrent scheduled runs.
Separate Celery initialization checks verified schedule registration with a
configured policy list and omission with an empty list. Ruff and mypy passed.

## Slice 43 · reviewed partial-period accrual

Monthly and annual policies can opt into calendar-day proration through the
existing independent approval workflow. The credit uses the eligible share
of the period, with the credited date range retained in the receipt and audit
event. The default requires the full period. Scheduled runs use the same
calculation as manual and catch-up posting.

Three focused tests passed, including rounding for leap-year periods,
a scheduled partial credit, and receipt readback. Chrome independently
approved a prorating policy and posted 0.50 days for a mid-month hire while
retaining the full-year credits for the original employee. An isolated
upgrade from revision 044 preserved 14 historic receipts and five policies.
The downgrade rehearsal refused to remove a retained prorated receipt.

## Slice 44 · reconciled leave inputs for payroll

The payroll preparer can preview approved leave for an explicit roster and
download the exact reviewed CSV through the API or `garrisonctl`. A leave
approval must reconcile to its ledger debit. A cancellation after approval
must reconcile to its reversal. The CSV records paid and unpaid quantities
without names, reasons, attachments or rates. It covers roster employees with
no approved leave and blocks an export when inputs are pending or inconsistent.
Requests spanning two periods require approved daily allocations before they
can be exported. Quantities are input evidence for payroll.

Four focused tests passed against disposable services, including stale download
after cancellation, a mismatched debit, cross-period requests, digest stability
and private file handling. Ruff, mypy, the OpenAPI contract, generated types
and the frontend build passed locally. The API and terminal change has no
schema migration on its own. Production verification and policy-backed
deductions remain open.

## Slice 45 · approved leave across payroll periods

Revision `202605310047` retains scheduled work dates on leave submissions.
Approval rejects a changed schedule, including a change that preserves the
total number of days. Once approved, later calendar edits cannot change the
payroll split. Payroll verifies the full approval against the ledger, then
exports only the approved dates and units in its period. Legacy approvals
retain their original totals. A legacy approval crossing a payroll boundary
requires verified date evidence before export.

All 46 tests in the HR API and CLI suite passed with disposable PostgreSQL and
Redis at revision `202605310047`. The regression verified exact allocations
across two periods, half-day handling, moved holidays before and after
approval, and rejection of invalid or absent date evidence. Ruff, mypy,
generated TypeScript checks and the frontend build passed. The migration
and app changes remain local.

## Slice 46 · reimbursement evidence and independent decisions

The API restricts claims to the existing payroll permissions. New claims
keep their submitter and approved receipt version. Per-employee locking and
idempotency prevent duplicate submissions, including copies of the same
receipt for an open, approved or paid claim. Changed details under an
existing key return a conflict. Only independent actors can review and
record external settlement. Recording settlement preserves the approval
and appends an audit event. No live permission grant or Finance mutation
was introduced.

All 47 HR API and CLI tests passed against disposable PostgreSQL and Redis at
revision `202605310049`. The new regression covered wrong-employee and
unapproved receipts, nonprivate files, exact decimal amounts, concurrent
submissions and decisions, replay conflicts and immutable approval.
Ruff, mypy, OpenAPI, generated TypeScript and the frontend build passed.
Production rollout, policy configuration and the Finance handoff remain open.

## Slice 47 · independent compensation approval

Authorized actors can propose encrypted terms and independently approve or
reject each proposal. Payroll reads only approved terms and keeps its
calculated snapshot unchanged. HR history marks the approved term effective
on the business date. Backdated terms that would affect locked payroll are
refused. Masked history is the default, and explicit access to private terms
and review reasons is audited.

All 47 HR API and CLI tests passed against disposable PostgreSQL and Redis.
The payroll regression exercised draft exclusion, self-approval denial,
future and duplicate dates, private rejection reasons, and locked payroll.
The upgrade from revision 049 to 051 preserved a legacy term's ciphertext
and history. A downgrade rehearsal refused to discard reviewed evidence.
Ruff, mypy, OpenAPI, generated TypeScript and the frontend build passed.
Production rollout remained open.

## Slice 48 · compensation proposals and review in the portal

The employee directory shows compensation history to actors with restricted
payroll access. Salary, allowances and rejection reasons are loaded only
after revealing a specific term. The panel clears the private view when
closed or when changing employees. A second operator can approve or reject
the revealed proposal through the same API, and reviewed terms persist
through reload. The browser fixture grants the two existing permissions only
inside the disposable test server.

The PostgreSQL regression checked a scoped reveal and rejected a term
belonging to a different employee. The Chrome scenario exercised input
validation, preserved the amount after a rejected submission, blocked the
maker's review controls, and confirmed independent approval and masked
history after reload. All 47 HR API and CLI tests passed. Three Chrome
scenarios passed, including employee profile editing and HR access
revocation. Ruff, mypy, OpenAPI, API types and the frontend build passed.
No migration was needed for this portal change.

## Slice 49 · reimbursement payable and Finance reconciliation

Approved claims produce a deterministic private payable reference with an
opaque employee ID and the exact amount, currency and approval timestamp.
Settlement confirms the external reference, reviewed payable digest and
exact full amount and currency. The original approval stays intact. The
terminal verifies the digest, saves an owner-only copy for unpaid claims,
and supports a private preview, apply and readback for settlement. No
invoice, payment or bank transfer is created. An outcome short of full
settlement leaves the claim approved and outstanding.

All 48 HR API and CLI tests passed on disposable services. The tests covered
denied or premature handoff, stable reference after settlement, stale or
changed confirmation, amount and currency mismatches, restricted terminal
output, and unchanged Finance invoice and payment counts. Ruff, mypy,
OpenAPI, generated TypeScript and the frontend build passed. No schema
migration was needed. External execution mapping and live activation remain
open.

## Slice 50 · approved reimbursement ceilings

Restricted operators can propose a ceiling and currency on a benefit type.
A separate actor approves the policy before an employee can receive capped,
dated coverage. New claims bind to that assignment. Pending approvals
reserve the limit. Paid claims continue to count. Rejection and cancellation
free the reserved amount. Coverage dates are inclusive and overlapping
assignments for one employee and benefit type are refused.

All 48 HR API and CLI tests passed. The PostgreSQL regression exercised
exact boundary acceptance, concurrent claims competing for the remaining
limit, rejection releasing the reservation, and denied assignment or claim
against unapproved, out-of-window or other-employee coverage. The isolated
051 to 053 upgrade preserved legacy claims and benefit types. Downgrade
refused to discard new coverage evidence. Ruff, mypy, OpenAPI, generated
types and the frontend build passed. Policy values and production activation
remain open.

## Slice 51 · advances and external repayment evidence

The restricted API supports advance submission, independent approval,
digest-bound external disbursement, recorded repayments and protected
readback. Approved policies must explicitly allow advances. An open
advance reserves its full principal against the same dated ceiling as
reimbursements until fully repaid. Duplicate repayment evidence is safe to
retry. A repayment above the outstanding balance is refused.

The full HR suite passed all 48 tests. The final focused run covered
independent approval and disbursement, same-key replay, recovery races,
overpayment, closed balances and the resulting reimbursement capacity.
Invoice and payment counts stayed unchanged. The isolated upgrade to 054
preserved the previous policy values with advances disabled. The downgrade
refused to discard advance evidence. Ruff, mypy, OpenAPI, generated
TypeScript and the frontend build passed. Production activation and
deduction policies remain open.

## Slice 52 · advance operations in the CLI

`garrisonctl hr advance` supports discovery, private record export,
submission, decision, disbursement and repayment. Write previews bind the
actor, environment, private input and reviewed state. The terminal prints
record identifiers and status. It writes amounts and external evidence only
to an explicitly requested owner-only file. Each mutation checks API
readback for the expected state or evidence.

All 49 HR API and CLI tests passed. The CLI focused test covered private
input permissions, missing approval permission, changed state or
confirmation fields, replay-safe submission, owner-only output and
ambiguous readback after a write. The command help, Ruff and mypy passed.
The CLI requires no new database revision. Production activation remains
open.

## Slice 53 · employee advances in the portal

Permitted directory users can open an employee's advance records, select
approved benefit coverage, submit and independently review a request.
The panel can export the approved payable and lets a separate operator
record external disbursement and repayments.

All 49 HR API and CLI tests passed. Two Chrome workflows passed with the
isolated API and database. The advance scenario verified that validation
preserves the amount, the submitter cannot approve, the approver cannot
confirm disbursement, the payable download matches the approved record,
and the paid balance and repayment reference persist after reload.
The compensation review scenario passed in the same Chrome run.
Ruff, mypy, OpenAPI, TypeScript and the frontend build also passed.
No schema migration was needed for this panel.

## Slice 54 · capped benefit policy administration in the portal

Authorized directory users can propose a capped benefit policy, specify its
currency and opt in to advances. An independent reviewer can inspect and
approve the proposal. The employee's coverage form lists approved policies
and records dated assignments. The advance picker uses the same approved
policy and coverage records.

All 49 HR API and CLI tests passed. In Chrome, the maker proposed a policy,
the checker approved it, and the maker assigned coverage through the portal.
An overlapping assignment was refused and the entered dates survived.
The scenario used that coverage for an advance, verified its ceiling, and
read back full repayment after reload. The compensation workflow passed
in the same run. Ruff, mypy, OpenAPI, TypeScript and the frontend build
passed. No schema migration was needed for the panel.

## Slice 55 · reimbursement operations in the portal

The directory supports private receipt upload, independent receipt review,
claim submission under approved coverage, exact pinned evidence retrieval,
independent claim decisions, payable export and external settlement.
The uploader cannot download the pending receipt through the new review
path. A separate reviewer with both the document and payroll permissions
can access that exact pending version.

All 49 HR API and CLI tests and two Chrome workflows passed. The new
scenario checked the pending and pinned receipt bytes, the maker/checker
controls, the payable digest, the rejected wrong-amount settlement and
the persisted external reference after reload. The advance workflow passed
in the same Chrome run. OpenAPI, generated types and the frontend build
passed. No new schema migration was needed for the panel.

## Slice 56 · payroll review and payslip publication in the portal

Authorized operators can open a period, create a run under an approved
base-salary policy and calculate it using an explicit roster. A separate
reviewer opens the private snapshot by run ID, confirms its digest to lock
the period, and publishes employee-scoped payslips. Production permissions
remain role gated.

All 49 HR API and CLI tests passed, and the targeted PostgreSQL payroll
regression passed on rerun. Two Chrome workflows passed. The new scenario
checked duplicate roster entry rejection, masked totals before explicit
review, maker/checker separation, digest-bound approval and the employee's
published net amount. The existing payslip and access-boundary scenario
passed after updating its fixture to independently approve compensation.
Ruff, mypy, OpenAPI, TypeScript and the frontend build passed. The portal
change required no migration.

## Slice 57 · payroll Finance handoff and reconciliation in the portal

An authorized payroll reviewer can open the Finance handoff from a reviewed
approved snapshot. The original approver registers the snapshot and CSV
digests. The browser hashes the downloaded bytes before saving the
registered CSV. Authorized reviewers can inspect exported payment balances
and paged event history, then record an external confirmation, failure or
reversal. Retrying the same form submission reuses its event ID while the
form is open. This uses the existing API and requires no schema migration
or new production permission grants.

The isolated HR suite passed 49 tests. Three targeted payroll tests passed
on rerun. Two Chrome scenarios passed on the final portal changes. The
payroll scenario verified the downloaded CSV schema, exact amount and
checksum, recorded a partial payment, rejected an overpayment without
clearing the form, reversed the original payment and read the reconciliation
back after reload. The employee payslip access scenario also passed.
Frontend lint, the generated API type check and the build passed. The
failure-outcome option uses the existing settlement contract and was not
exercised in Chrome.

## Slice 58 · payroll policy proposal and review in the portal

A payroll preparer proposes a monthly base-salary policy with an explicit
currency, rounding method and deduction fraction. A separate approver opens
the saved policy by ID, inspects its exact calculation rules and approves
it. The preparer can then select it for a payroll run. The policy-detail
route requires approval permission and returns `Cache-Control: no-store`.
This uses existing policy records and approval rules. No migration,
production permission grant or statutory rate is included.

All 49 isolated HR tests passed. The focused PostgreSQL rerun additionally
verified exact rule readback, no-store, forbidden access for a preparer
without approval permission, and not-found behavior. Two Chrome scenarios
passed. The payroll scenario proposed the policy, confirmed the proposer
could not approve via UI or direct API, independently approved as the
reviewer, reloaded and calculated from the approved policy. It also
exercised the previous payslip and Finance handoff. Ruff, targeted mypy,
OpenAPI, generated API types, frontend lint and build passed.

## Slice 59 · independently reviewed payroll earnings and deductions

Revision 055 creates an additive adjustment table for policies that
explicitly enable reviewed inputs. A preparer submits an earning or
deduction with an opaque evidence reference and an idempotent UUID.
A different authorized reviewer approves or rejects the exact entry.
The period and run locks serialize proposals and decisions with
calculation. Only approved entries go into the encrypted snapshot.
Pending entries and an omitted employee with an approved entry block
calculation. The policy rate applies to base salary. Approved fixed
earnings increase gross and approved fixed deductions increase total
deductions. There are no new statutory rates or automatic imports.

All 49 HR tests passed. The focused PostgreSQL regression also passed on
rerun and checked exact totals, request replay, changed payload and duplicate
evidence conflicts, unauthorized access, stale review, excluded rejected
inputs and frozen evidence. Two Chrome scenarios passed after disambiguating
the test selectors. Chrome exercised proposing and independently approving
an earning and a deduction, reviewing their frozen breakdown and publishing
the employee payslip. Ruff, targeted mypy, OpenAPI, TypeScript and the
frontend build passed. An isolated PostgreSQL database upgraded through
revision 055. Production migration and activation remain pending.

## Slice 60 · close reconciled payroll

The portal and CLI close an approved run after its exact payslips are
published and every positive payment is reconciled. Zero-net payroll
uses the deterministic checksum of its empty payment file and does not
need export registration. Under the existing run and period locks, the
closure binds the reviewed snapshot, CSV and immutable event set to one
receipt. An identical retry returns the receipt. Existing settlement,
export and payslip reads stay available. New settlement events against a
closed run are rejected until a correction workflow is available.

All 49 isolated HR tests passed, followed by the new targeted CLI test.
PostgreSQL coverage verified pending-balance refusal, independent authority,
a stale digest, concurrent close replay, zero-net closure, late reversal
refusal and continued file access. Chrome passed two scenarios including
final payment, closure, reload and employee payslip readback. The CLI test
confirmed stale-plan rejection and receipt readback without payroll line
details. Ruff, mypy, OpenAPI, generated types, frontend lint and build
passed. Revision 056 ran on the isolated database. Production remains
unverified for this slice.

## Slice 61 · review payroll time and leave inputs in the portal

The preparer can open the time and leave previews for the selected draft
run's period and exact roster. Pending or inconsistent records are shown
with their employee and source IDs. Clean sources show reconciled hours
or days and support an exact CSV download checked against the preview
digest. Changing roster membership discards the prior review. The UI uses
the existing source APIs and requires no migration. The preview does not
apply overtime or unpaid leave rates to wages.

Ten targeted payroll tests and two Chrome scenarios passed. Chrome
observed a missing locked timesheet, cleared the preview by editing the
roster, then refreshed against a locked timesheet with independently
approved overtime. Both source CSVs matched the displayed checksums and
omitted private notes. The same scenario continued through calculation,
payslip publication, settlement and closure. Frontend lint, generated type
check and build passed. HR is the confirmed business owner; its approved
policy reference remains unconfirmed. Production has not been changed.

## Slice 62 · freeze reviewed payroll source evidence

The preparer can include time and leave review in the calculation command
from the portal or CLI. Both inputs must reconcile against the reviewed
digests for the exact roster. Source reads use the existing locks without
committing; stale evidence rejects calculation before the snapshot is
saved. An identical retry reuses the snapshot and a changed source
selection conflicts. The existing encrypted snapshot stores the two
reviewed CSVs and summary totals. A sensitive payroll reviewer can
download the frozen bytes through an audited, no-store endpoint. This
requires no migration and does not introduce new wage formulas.

Ten targeted payroll tests and two Chrome workflows passed. Chrome
checked stale and changed calculation commands, exact retry, protected
source downloads, and byte-for-byte retention after a new live overtime
request. A focused CLI rerun checked both digests are sent together.
Ruff, mypy, OpenAPI, generated API types, frontend lint and build passed.

## Slice 63 · review corrections to closed payroll

Preparers can propose corrected gross and deduction amounts for a line
in a closed run. The encrypted proposal references the exact original
snapshot and the current approved correction when one exists. A separate
reviewer approves or rejects the exact proposal. Approved successors
preserve the prior approved correction as their baseline. The portal
shows both amounts and the net delta. The original payroll snapshot,
employee payslip, Finance CSV and settlement history remain intact.
Payment execution, overpayment recovery and corrected statement issuance
remain open. Slice 64 adds correction CLI operations.

Ten targeted payroll tests passed. The PostgreSQL run exercised revision
057, stale baseline and digest rejection, proposal and decision replay,
self-review denial, a second approved correction and unchanged historical
payslip, export and snapshot. Two Chrome workflows passed, including
proposal, separate approval, persistence after reload and original
employee payslip access. Ruff, mypy, OpenAPI, generated API types,
frontend lint and build passed. Production has not been changed.

## Slice 64 · payroll correction CLI and recovery rehearsal

The CLI lists, reads, proposes and decides closed payroll corrections.
Proposal amounts and the evidence reference are read from an owner-only
file. The write previews bind the actor, original snapshot, reviewed
baseline and proposal or decision digest. Write responses include a
verified receipt and omit the private amounts and evidence reference.
The new exact-record route enforces sensitive permission and confirms
the correction belongs to the requested closed run and line.

The 51-test HR suite passed, including CLI owner-only input, stale
baseline refusal, self-review refusal and receipt readback. The API test
verified authorized exact read, no-store, forbidden access and an unknown
correction. Two Chrome scenarios passed. Whole-backend Ruff and mypy,
OpenAPI, generated API types, frontend lint, 50 frontend tests and build
passed.

The populated synthetic PostgreSQL 18 database was dumped and restored
at revision 057 into a distinct disposable database after the source
stopped accepting connections. Application readback reproduced the
correction, closure, payslip publication, snapshot, frozen time/leave and
Finance CSV digests. The wrong HR key raised the expected 503
decryption error. This rehearsal verified database records and key
behavior on one machine. Off-host recovery, production key custody and
the release-candidate production restore remain open.

## Slice 65 · attendance, timesheet and overtime CLI

HR time administrators can list, read, create and decide attendance
entries, attendance corrections, timesheets and overtime requests from
the CLI. Create and review read an owner-only JSON file, bind previews to
the signed-in actor and request, and read back the saved status. Review
also binds the current record and sends its revision where supported by
the existing decision contract. New record-detail endpoints retain the
existing attendance read permission and return no-store responses.
Write receipts omit private notes. No migration was needed.

The 55-test HR suite passed. PostgreSQL covered exact detail reads,
missing records and denied reads for all four record types. CLI tests
covered private-file requirements, stale-plan rejection and receipt
readback for each command group. Two Chrome scenarios passed. The
payroll scenario created overtime and a timesheet through the real CLI,
approved both as a different actor, locked the timesheet and reconciled
the resulting period in the portal. Backend lint and mypy, generated
OpenAPI and TypeScript, frontend lint, 50 Vitest cases and build passed.

## Slice 66 · reconcile legacy work dates for cross-month leave

HR can propose exact historical work dates for a previously approved
cross-month request with missing dates. A different reviewer approves
or rejects that exact proposal. The service verifies the original debit,
approved units and request revision, and refuses to change source dates
when an approved payroll run already covers that employee and date
range. Approval retains the dates without posting another debit or
recalculating the historic calendar. Revision 058 creates an empty
evidence table and performs no backfill.

All 55 HR tests passed. The focused PostgreSQL rerun checked a payroll
lock that appeared after the proposal, revision and digest checks,
independent authority, exact replay and the restored month split with
one unchanged debit. Two Chrome workflows passed, with the historical
date workflow passing again after the focused rerun. Chrome exercised
invalid units, separate approval and readback after reload. Ruff, mypy,
OpenAPI, generated types, frontend lint and build passed. Production data
and policy have not been changed.

## Slice 67 · integrated HR regression and populated migration rehearsal

A disposable PostgreSQL 18 database at revision 013 was seeded with a
synthetic employee, approved cross-month leave and its debit, encrypted
compensation, an existing benefit and a reimbursement. The complete
upgrade to revision 058 preserved the projected original IDs, status,
amounts, approval fields and encrypted compensation bytes. The upgraded
application decrypted the compensation term, kept missing legacy work
dates explicit, and created no advance, adjustment, closure, correction
or leave evidence records by inference.

The complete local backend suite passed in two isolated CI-equivalent
shards. The JUnit reports covered 306 and 621 unique tests, with no
failures, skips or overlap. An earlier unsharded run exposed an SMTP
test that inherited the local useSend transport setting. The fixture
now selects SMTP explicitly. All 67 Chrome scenarios passed. The final
browser manifest covers 31 and 36 cases without overlap or omissions.
Local timings project a more balanced Chrome split. The next self-hosted
run still needs to measure CI wall time. Compose configuration and
deployment script syntax checks passed.

The database fixture was synthetic. No production database, keys, roles
or deployment were modified. HR's approved policy, authorized operator
assignments, Finance's operational correction process, and the actual
production maintenance and recovery verification remain open.

## Slice 68 · company policy editions and employee acknowledgments in the CLI

Company policy publication now has an actor-bound CLI preview that pins the
edition, predecessor, and checksum of the exact approved attachment. Linked
employees can list and read their visible editions, download the pinned
file into a new owner-only path, and acknowledge the named version. The
employee-owned download response includes the registered size and hash so
the CLI can verify the bytes. Historical acknowledged editions keep their
own attachments and receipts. This change requires no migration.

The 56-test HR suite and two Chrome workflows passed. The policy workflow
published the replacement through the CLI, downloaded the exact original
file using the employee account, and retained separate receipts across
reload. Focused tests refused a changed attachment plan, a mismatched
edition, and altered bytes. Backend lint and mypy, OpenAPI, generated
TypeScript, frontend lint and build passed. Production was unchanged.

## Slice 69 · discover and reconcile missing historical leave dates

HR can find approved, full-day cross-month leave with missing work dates in
the portal and CLI. Requests covered by approved payroll explicitly require
the payroll correction workflow. The CLI supports proposal and independent
review using previews that bind the actor, affected request and expected
state. The original leave debit is preserved. No new migration is required.

All 56 HR tests passed on disposable PostgreSQL. One Chrome workflow passed
through candidate discovery, CLI proposal and independent approval, and
readback after reload. Reconciliation of live records remains open pending
the historical evidence for each affected request.

## Slice 70 · work calendar administration in the CLI

HR can read calendars, create and revise drafts, submit, review, and publish
through the existing work calendar API. Writes bind the signed-in actor,
request and current revision to the preview. The CLI reads back the
resulting revision and status. Approval still requires a different HR
Manager from the creator and submitter. No migration is required.

Two calendar tests passed on disposable PostgreSQL. The Chrome scenario
passed through a portal draft, CLI create and revision, stale-plan and
self-approval rejection, independent CLI approval, and portal publication.
CLI readback and an attendance import confirmed the published calendar was
available to the existing time workflow.

## Slice 71 · roster allocation and cancellation in the CLI

HR can list and inspect allocations, assign a published shift, and cancel
an allocation using an actor-bound preview and saved-record verification.
The create preview binds the request identifiers and date. The server
resolves the shift when it applies the allocation. The exact read uses
the existing attendance permission and disables caching. Write receipts
omit names and cancellation reasons. No migration is required.

The PostgreSQL regression passed exact and denied reads, preserved overnight
overlap enforcement and retained cancellation history. The Chrome workflow
passed portal and CLI allocation and cancellation, idempotent allocation
replay and reload. Backend lint and typing, OpenAPI and generated types,
and frontend lint and build passed.

## Slice 72 · salary confirmation from approved compensation

Salary confirmation drafts use the current independently approved
compensation term for base salary, currency and pay frequency. The draft
retains the term reference and verifies it again at issuance. Only HR
Managers with payroll-sensitive access can prepare or review a salary
confirmation. The linked employee can read their own issued letter. Text
remains encrypted, and the audit records the source reference without
logging the salary or letter text.

All 57 HR tests passed on disposable PostgreSQL. Coverage included blocked
caller-supplied salary values, a future term, a source change with identical
pay, independent review, permission revocation and recipient isolation.
Two Chrome workflows passed for salary and ordinary letters. The populated
058 to 060 upgrade preserved an existing letter and validated the new
source reference. Production templates, data, operators and migration
execution remain open.

## Slice 73 · reverse approved leave against the original debit

HR can reverse approved leave from the portal with a reason. The service
verifies the exact debit before adding a single reversing credit. The
audit identifies the original debit and the approval or reversal checks
for approved payroll under the payroll lock. The employee can see the
result and reason in My HR. No migration is required.

All 60 HR and accrual tests passed on disposable PostgreSQL. The regressions
covered missing reasons, a mismatched debit, denied employee reversal,
concurrent reversals, and blocked changes for approved payroll.
Two Chrome workflows passed after correcting My HR to show the cancellation
reason after reload. The legacy dates review remained available. Lint,
typing, frontend build and the OpenAPI check passed.

## Slice 74 · verify attached payroll evidence at approval

The API reproduced an approval after the run's attached leave evidence
changed through a reversal. Approval now locks the snapshot roster and
reconciles both attached sources against their frozen digests. A conflict
leaves the run calculated and the period open. The earlier snapshot and
its files stay available for authorized review. The recheck runs inside the
approval transaction and uses the existing approval and sensitive grants.
Source previews retain their separate preparation permission.

All 60 HR and accrual tests passed on disposable PostgreSQL. The regression
proved that a leave reversal blocks approval by a reviewer without the
preparation grant and that the original file is unchanged. In Chrome, a
pending overtime request blocked approval. After the request was rejected,
the matching snapshot was approved and the original payroll workflow
completed through payslip publication, Finance reconciliation and closure.
The legacy leave evidence workflow also passed in Chrome.

## Slice 75 · verify compensation at payroll approval

Approval checks roster eligibility and the exact approved compensation term
used for each employee. A superseded term leaves the original snapshot
readable and the period open for a new run. The recheck uses the same
employee locks as calculation and source reconciliation.

The API reproduced approval of a superseded term before the change. The
regression now rejects it even when the replacement has the same amount.
Two replacement snapshots use the updated term, and only one can lock the
period. All 60 HR and accrual tests passed on disposable PostgreSQL. The
salary confirmation and payroll-to-settlement Chrome workflows passed.
Backend lint, typing and the OpenAPI check passed.

## Slice 76 · retain the controlled payroll policy record

The policy form records the restricted system's opaque document identifier,
version, effective date and approved decision reference. The reviewer sees
these before independent approval. Calculation rejects use before the
effective date and keeps the record in the encrypted snapshot. Existing
policies and legacy API clients retain compatibility.

All 60 HR and accrual tests passed on disposable PostgreSQL. The API test
rejects a URL in place of the identifier and an approved policy effective
after the period start. A populated upgrade from 060 to 061 preserved the
preexisting policy and rules. Backend and frontend static, contract and
build checks passed. The Chrome payroll workflow verified entry, independent
review, snapshot readback and completion through Finance reconciliation.

## Slice 77 · validate worked examples before payroll policy approval

The controlled record accepts one to twelve synthetic examples. The same
Decimal calculation computes examples and payroll lines. The service
checks gross, deductions and net and leaves a mismatched policy pending.
The independent reviewer sees the retained examples, and the snapshot
stores them with the controlled source. The existing JSONB field holds
the examples.

All 60 HR and accrual tests passed on disposable PostgreSQL. The API
rejected an incorrect expected net at approval and retained the draft.
The Chrome payroll workflow entered and reviewed an adjustment example and
completed through settlement. Lint, typing, OpenAPI and build checks passed.

## Slice 78 · correct a pending payroll policy draft

The original preparer can revise a pending controlled policy under the
same ID. Revisions and approvals serialize on the policy row. A reviewer
submits the version they opened so an intervening correction returns a
conflict. Existing approved policies retain their content and reference.
The new draft workflow uses the existing timestamp and requires no
schema migration.

All 60 HR and accrual tests passed on disposable PostgreSQL, including
non-owner edits, stale edits and approvals, and edits after approval.
Chrome verified a failed worked example, correction by the preparer,
rejection of the previous review version, and approval after reopening.
The scenario continued through Finance reconciliation. Lint, typing,
OpenAPI, generated types and build checks passed.

## Slice 79 · integrated payroll candidate verification

The local worktree based on `c4a61cd` passed all 929 backend tests
across the two CI-equivalent PostgreSQL shards, all 50 frontend tests,
and all 68 Google Chrome scenarios. JUnit reports showed no failures or
skips. The populated 013-to-061 upgrade preserved the seeded employee,
leave debit, benefit and claim history and decrypted the original
compensation record. Frontend lint, generated contract, build, Compose
configuration and deployment shell syntax checks passed.

Retiming the Chrome cases moved one existing scenario from the slower
selector to the faster one. The 33/35 selectors contain all 68 cases
without overlap. The estimated test-time sums are 171.40 and 170.84
seconds. Measure actual runner wall time when this worktree is published.

The last published `main` had green self-hosted CI on `c4a61cd`.
Its production workflow stopped before deployment because schema
revisions require maintenance. These local results do not establish
production payroll acceptance or authorize a database change.

## Slice 80 · find reviewed employment changes due for application

The HR portal and CLI list approved changes that have reached their
effective date, based on the configured business date. The list is
paginated, omits proposal reasons and values, and identifies employee
revisions that have changed since review. The existing employee detail
and apply workflow still checks that an exact change remains current.
The queue requires existing sensitive employee access and no migration.

All 60 HR and accrual tests passed on disposable PostgreSQL. The API
coverage checked future and applied exclusion, pagination, restricted
access and stale revision status. Chrome found an approved change from
the queue, inspected its employee, applied it and confirmed it left the
queue. The same browser scenario verified the real CLI listing and
existing apply command. Lint, typing, contracts and build passed.

## Slice 81 · rehearse account provisioning and credential delivery

A disposable PostgreSQL and Redis environment exercised the real user
creation, role readback and authentication APIs. The managing director
issued separate CLI previews and applied them for two synthetic accounts
with different roles. A second create for the same email was refused.
The configured application mail service sent an individual synthetic
temporary password to each recipient through a loopback SMTP sink.
Each account authenticated with its own password and the OTP received by
the sink. The API did not expose a development OTP. The HR account had
directory access and the site supervisor received a denial. A rejected
SMTP recipient surfaced as a delivery error.

This rehearsal used synthetic recipients and an SMTP sink. Production
sender delivery and live account creation remain unexecuted. The supplied
roster includes display names, emails and role columns. Creating any
account missing from the production directory also requires its approved
employee code and phone value. Existing accounts can be reconciled with
their existing identifiers. The restricted roster and all generated
credentials stayed outside Git.

## Slice 82 · payroll policy CLI review

Payroll preparers can propose and correct a controlled policy from a
private JSON file. An independent reviewer can save the exact policy to
a new owner-only file. Approval validates the review digest and the
current record revision. Receipts omit rules, restricted references and
worked-example amounts.

All 76 targeted HR, accrual and CLI tests passed on disposable
PostgreSQL. The Chrome payroll workflow passed with actual CLI proposal,
private review download, correction, stale review rejection, independent
approval and readback, followed by the portal settlement workflow. Ruff,
mypy, frontend lint and browser TypeScript checks passed.

The production policy reference, approved examples and operational
assignments remain unconfirmed. This slice used synthetic policy data.

## Slice 83 · recheck the local release candidate and onboarding roster

The local `7df303d` application candidate passed 929 PostgreSQL tests
and 50 frontend tests. Both backend shards had zero failures or skips.
The populated upgrade from revision 013 to 061 preserved existing HR
rows and decrypted the original synthetic compensation. The OpenAPI and
generated TypeScript contracts matched.

The first full Chrome run passed 67 cases. The interview withdrawal case
timed out because more than 20 generated HR accounts shared one display
name and the intended account was outside the first lookup page. Browser
fixtures now give synthetic users unique names. The full rerun passed all
68 cases in 2.9 minutes. The 33/35 Chrome selectors cover each case once
and sum to 172.20 and 161.33 seconds of local case time. The backend
shards ran in 98.45 and 116.11 seconds locally. The next published
self-hosted run is needed to measure CI wall time for this candidate.

The account roster has 12 distinct email entries. Two lack a role and one
uses the retired HR Executive title. The CLI guide now records role
readback and credential delivery separately. No new production migration,
account assignment, or credential delivery was performed in this slice.

## Slice 84 · disambiguate interview invitations

The recruitment picker lists employee codes beside active portal
interviewers' names and accepts the exact employee code. An exact code
match comes first even if a different user's name matches the search.
The response contains the user ID, name and employee code. Recruitment
authorization and active-account checks still apply. No migration is
needed.

Five focused recruitment API tests passed on disposable PostgreSQL,
including two active accounts with identical names, an inactive account,
a misleading name match and a denied non-HR request. The Chrome workflow
selected an interviewer by employee code, then withdrew the application
and confirmed cancellation of the assigned interview. Backend lint and
typing, frontend lint and build, and generated API type checks passed.

## Slice 85 · verify training, performance and employment changes together

The portal records progress, no-show and cancellation on open training
enrollments and rejects an update if its starting status changed. The CLI
lists and creates courses and enrollments, confirms enrollment status changes,
and reads the saved state back. Training completion still requires an approved
certificate version. Participants can submit performance actions through an
actor-bound CLI plan. The receipt confirms the event without displaying notes
or ratings. The portal and CLI use the server's business date for effective-dated
employment changes and identify proposals whose employee revision changed.

The combined local worktree on main `06c0f9d` passed 184 selected backend
tests and all 50 frontend unit tests. The backend selection covered HR,
garrisonctl, OpenAPI, authentication, Super Admin sign-in and role transitions
against disposable PostgreSQL, Redis and object storage. The 31 selected
Chrome cases passed, including training verification after a status change,
employment scheduling and application, and HR access revocation. Repository-wide
backend Ruff and mypy and the OpenAPI and generated TypeScript checks passed.

These results cover the local application and test data. Live HR acceptance,
account onboarding and payroll operating approval remain open.

## Slice 86 · verify the HR-only release candidate on self-hosted CI

The verification branch tested `c06d18196f89d2ab2f4193de8def951532793b4c`
through a manual self-hosted [CI run](https://github.com/nirzaf/garrison-investments/actions/runs/44016668981).
All seven jobs passed, including 942 backend cases across both shards and
68 Chrome cases. This candidate bundles the isolated training, leave,
employment and CLI changes with the service-request categories and queue.
It carries no Alembic, production Compose or deployment workflow changes
relative to the deployed `06c0f9d` release. The manual verification run did
not deploy the candidate.

CI elapsed time was 800 seconds and summed job time was 1,528 seconds.
The Chrome test steps took 428 and 413 seconds. Dependency and storage setup
took 10 and 12 seconds for those jobs. The prior successful main run took
815 seconds. Both runs used the same workflow settings, so this sample does
not establish a pipeline speedup.

## Slice 87 · production rollout of the HR candidate

Main CI for `c06d181` stopped deployment because a Chrome assertion matched
both a search result and the selected historical leave request. Commit
`fa73693` scopes the assertion to the selected request. It passed three
consecutive isolated Chrome repetitions and all seven jobs in the exact
main CI, which took 804 seconds.
[`c06d181` main CI](https://github.com/nirzaf/garrison-investments/actions/runs/44018706490) ·
[`fa73693` main CI](https://github.com/nirzaf/garrison-investments/actions/runs/44020386126)

Production deployment `44021927486` activated `fa73693` at schema
`202605310061`. No migration ran. The standard pre-activation backup completed
and was not omitted. The host receipt and database readback agreed, the public
readiness endpoint reported `ready`, the unauthenticated HR queue returned
401, and no running business role had a payroll grant. HR onboarding and
authenticated HR acceptance remain pending.
[Production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/44021927486)

## Slice 88 · HR service request queue in garrisonctl

The CLI now pages and inspects the existing HR request queue and discovers
eligible assignees. Assignment and resolution use an actor-bound dry run,
the current request timestamp and API readback. Free-text fields stay out
of terminal output. Full request detail can be saved to a new owner-only file.
See the [CLI guide](CLI_ADMINISTRATION.md#workforce-administration).

All 48 CLI tests passed, including a synthetic request paging, private-file,
assignment, permission and resolution scenario against an HTTP mock. Ruff and
mypy passed for the changed Python files.

An isolated HTTP smoke test used the deployed source baseline at revision
202605310061 plus the CLI changes and a fresh PostgreSQL 18 database. It
verified denied access for a Quantity Surveyor, owner-only export, refusal of
plans from a different actor or stale request, assignment between two
synthetic HR Managers, and completion with persisted notes. The CLI changes
have not been activated in production.

## Slice 89 · workbook onboarding field checks

The restricted workbook preview flags missing Employee ID and Mobile Number
for rows requesting a new portal account. It shows the affected entries in
the HR workspace and reuses the existing per-row issues in the CLI report.
The supplied values are omitted from the preview and are not imported.
Changing the workbook or role mappings clears the previous preview.

The PostgreSQL regression passed for the legacy and expanded CSV layouts,
including the original idempotent draft apply. The focused Chrome regression
verified visible per-person issues, omitted source values, and invalidation
after a role-mapping edit. The frontend build and lint, backend Ruff and mypy,
and the OpenAPI comparison passed. Only synthetic workbook data was used.

## Slice 90 · combined HR candidate regression

The isolated archive of `4846fe9d1432e2a2d020e868da328e9c2506c44f` contains
the workbook and service request CLI changes. Both disposable databases were
migrated from empty to revision 202605310061. The backend/CLI run returned 106
passes and the Chrome selection `(HR |payroll)` returned 28 passes in 3.4
minutes. The backend used PostgreSQL 18, Redis, and a local Moto S3 endpoint.
A synthetic XLSX parse also preserved leading zeros and the country prefix
in the new columns. The candidate has no delta in migrations or deployment
configuration from production `fa73693`.

The last exact-main CI, run 44020386126, spent 426 and 408 seconds in its two
Chrome test steps. Their JUnit reports logged 411.1 and 392.3 seconds of
case time. Dependency and storage preparation took 11 and 12 seconds.
The second browser job started 68 seconds after the first and finished
last. The local candidate regression does not establish a self-hosted
speedup. The next comparison is runner scheduling and Chrome case time
on the candidate's self-hosted run.
[Latest production CI](https://github.com/nirzaf/garrison-investments/actions/runs/44020386126)

## Slice 91 · separate HR Executive read role

HR Executive uses `hr_executive_reader` and has exactly `users:read`,
`dashboard:scoped`, `reports:view`, and `documents:view`. The historical
role key stays retired. The [task matrix](HR_WORKFORCE.md#hr-executive-scope-and-proposed-hr-tasks)
records the worksheet's pending review, the four approved grants and the
decisions that gate any future preparation duties. Existing onboarding and
HR vault entry points now check their current permissions in the service
before a record lookup, in addition to the HTTP route.

The local PostgreSQL/S3 suites passed 166 HR, authorization and CLI tests
and 172 auth, import and release-contract tests. Four Chrome scenarios
passed, covering role navigation, catalogue parity and retained HR Manager
offboarding and training. Ruff, mypy, ESLint and the OpenAPI and generated
TypeScript checks passed. No migration, account assignment or production
activation was performed.

## Slice 92 · exact HR candidate on self-hosted CI

Verification of `b8a34ba` found an integration assertion that still expected
the previous user-directory role catalogue. Commit `21750a2` adds the new
role to that independent expectation and verifies its exact grants and
non-assignability to the scoped reader of the catalogue. Thirty focused
tests passed locally. The superseded verification run had one failing
backend shard and its browser jobs were cancelled after the replacement
was queued.
[First verification run](https://github.com/nirzaf/garrison-investments/actions/runs/44026035722)

All seven self-hosted jobs passed on exact commit
`21750a2a425f91b4d5811e8ac77f0e3ddec9deb8`. The two backend shards passed
314 and 637 tests and the two Chrome shards passed 34 and 36 scenarios.
The workflow took 17m 15s including 3m 25s before the first job started.
The later Chrome shard started 2m 09s after the first and finished last.
The workflow ran on the verification branch. Remote main and production
remained on `fa73693`.
[Exact candidate CI](https://github.com/nirzaf/garrison-investments/actions/runs/44026987785)

## Slice 93 · production release of the scoped HR candidate

The exact `21750a2` push to main passed all seven self-hosted CI jobs on
attempt 1, including 951 backend, 50 Vitest and 70 Chrome cases with no
failures or skips. CI took 13m 02s. The Chrome jobs began five seconds apart,
compared with 2m 09s apart for the same candidate's verification run.
Combined Chrome case time was 803.8 seconds. Runner scheduling changed
between the runs. The release did not change CI configuration.
[Main CI](https://github.com/nirzaf/garrison-investments/actions/runs/44029735679)

Hostinger activated the same SHA on deployment attempt 1. The standard
pre-activation backup completed in three seconds. Before and after
activation, the host receipt and PostgreSQL query agreed on
`202605310061`. No migration ran. Public readiness returned `ready` and
`connected`, and the anonymous HR request queue returned HTTP 401.
The running backend exposed the HR request CLI and the four approved HR
Executive grants. PostgreSQL showed zero HR Executive assignments and
zero active HR Managers. The application granted payroll to zero roles.
The receipt records formal acceptance pending.
[Production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/44031348063)

## Slice 94 · isolate restricted employee-relations records

The case API bounds and scopes lists to the opener, withholds narratives
and resolution notes from list responses, and audits detail disclosure.
A linked employee cannot open or act on their own case. Closed records
reject subsequent mutations. New resolution notes use the existing HR
encryption key and storage column. Scoped detail can read legacy notes,
and an omitted note preserves the prior note. General vault routes keep
disciplinary material unavailable pending explicit case-linked authorization.
See [restricted employee-relations cases](HR_WORKFORCE.md#restricted-employee-relations-cases).

An HR-only overlay on `21750a2` passed 82 focused backend and CLI tests
on disposable PostgreSQL at revision `202605310061`. The case scenario
covered cross-account and subject denial, encrypted persistence, legacy
readback, document denial, and concurrent closure with one recorded
decision. Ruff, mypy and generated contract checks passed.

## Slice 95 · compensation review in garrisonctl

The CLI lists compensation metadata, saves an exact private review copy,
and uses actor-bound plans for proposal and independent decision against
the existing HR API. Salary, allowances and decision reasons stay out of
terminal output. Apply rechecks the reviewed term and verifies the saved
outcome. Existing payroll permissions and locked-period rules remain in
force. See [CLI workforce administration](CLI_ADMINISTRATION.md#workforce-administration).

An HR-only overlay on `21750a2` passed 116 backend and CLI tests
on disposable PostgreSQL at revision `202605310061`. The compensation
test used the real HR API and two synthetic operators. The HTTP mock
covered private output, distinct approval, stale and actor-mismatched
plans, replay denial, and masked terminal output. Ruff and mypy passed.

## Slice 96 · benefit policy and coverage in garrisonctl

The CLI now proposes benefit types, exports an owner-only policy review
copy, records independent approval and assigns dated employee coverage
through the existing HR API. It excludes ceilings and private coverage
notes from terminal output. An HR-only candidate passed 117 backend and
CLI tests on disposable PostgreSQL. The real-API scenario verified
self-approval and tampered-copy denial, an actor-bound plan, and refusal
of pending and overlapping coverage. The change was neither pushed nor
deployed.

## Slice 97 · reimbursement submission and independent review in garrisonctl

The CLI lists masked claim metadata and writes a private review copy.
Submission pins an approved receipt and an actor-bound plan. A retry
with the same key returns the same claim. An independent reviewer applies
a plan bound to the exact claim and decision. The CLI verifies persisted
readback after submission and decision. The new claim detail route requires
the existing payroll-sensitive permission, audits each successful read
and disables caching. See [CLI workforce administration](CLI_ADMINISTRATION.md#workforce-administration).

An HR-only overlay on `21750a2` passed 118 tests on disposable PostgreSQL
and S3-compatible storage. The CLI integration exercised real API
submission, same-key replay and changed-body conflict, independent
review, external settlement recording, unauthorized detail denial and
private output. Ruff, mypy, OpenAPI export and generated TypeScript
checks passed. No schema migration, permission grant, push or production
deployment was required for this verification.

## Slice 98 · restricted employee-relations case CLI

The CLI opens, lists, inspects and updates cases under the existing
restricted permission and opener-only scope. Terminal receipts omit the
title, case code, employee ID, narrative and resolution. A reviewed
update compares the exact reviewed state under the case lock and
returns a conflict if another writer changed it before the decision.
Omitting resolution notes preserves the previous text.

The HR-only overlay on `21750a2` passed 119 tests on disposable
PostgreSQL and S3-compatible storage. The real-API CLI test verified
private output, opener isolation, duplicate prevention, a stale
update injected between preview and write, and persisted closure
with the newer note intact. Ruff, mypy, OpenAPI and TypeScript contract
checks passed. The case permission remains unassigned in production.

## Slice 99 · restricted employee-relations browser workspace

The Employee relations navigation and route require the existing
restricted case permission. The page opens cases, lists the opener's
records, and loads the full review only when selected. Review responses
carry a digest. Browser updates send that digest and preserve draft notes
when the API rejects a stale review.

The isolated HR overlay on `21750a2` passed four backend checks and
four Chrome scenarios. Chrome verified case creation, newer-note
conflict and deliberate retry, persisted closure after reload, and access
denial to another HR operator and to a director without the case grant.
The other scenarios covered offboarding and rehire, training, and HR
Executive navigation. The isolated production build, Ruff, mypy, and
OpenAPI and TypeScript contract checks passed. The full dirty worktree
still has two type errors in the in-progress Super Admin panels.
No production permission was granted and no deployment was performed.

## Slice 100 · overnight attendance and incomplete punch validation

The attendance CSV preview shows the validated check-in and check-out
timestamps with their original offsets. The import rejects a single
punch and applies the batch only when all rows pass. The preview and
apply responses disable caching.

An HR-only overlay on `21750a2` passed six backend checks and two
Chrome scenarios. PostgreSQL readback retained the check-in work date
and both instants across midnight. The API rejected a UTC date that
did not match the employee calendar date. Chrome verified that a
missing punch disabled Apply and that the corrected overnight row
was submitted and independently approved. Ruff, mypy, ESLint, the
isolated production build and both API contract checks passed.
No attendance or payroll policy changed. No production deployment ran.

## Slice 101 · attendance CSV import in garrisonctl

The CLI uses the same preview and apply endpoints as the browser. It
binds apply to the signed-in actor, exact CSV bytes and API preview.
Successful receipts identify the committed attendance entries. Clock
times and employee codes are available in an optional owner-only review
file and are omitted from terminal receipts.

The HR-only overlay on `21750a2` passed seven backend checks and two
Chrome scenarios. The real-API CLI test refused an invalid file, wrong
actor, changed file and duplicate attempt. It verified the committed
entry's identity, submitted state and overnight timestamp through a
separate API read. The local production build passed. The work remains
in the main worktree and has not been pushed or deployed.

## Slice 102 · leave entitlement profiles, final supervisor decisions and celebrations

The existing leave ledger, policy review, calendar, accrual, rollover and HR
workspace remain the source of truth. Additive revisions 113–114 add managed
annual/casual rule metadata, route and fallback evidence, reconciliation
baselines, notification event revisions and guarded idempotency indexes.
Approved managed annual policy profiles support zero annual credit in the
first calendar service year, an explicitly reviewed 4–14 day bracket in the
second, 14 days from the third year, no carry-forward, and a reviewed basis for
the seven-day block. Casual profiles support 0.50 days per completed first-year
service month and 7 days from the second year. Credit planning, preview/apply,
catch-up, baseline reconciliation, rollover and the employee balance projection
use the existing Decimal ledger and transaction safeguards. New policy/type
configuration remains inactive until independently approved and supplied with
the required HR inputs.

Leave submissions freeze the current direct supervisor route when eligible.
That supervisor makes the final decision through a relationship-scoped queue;
HR retains visibility and uses the existing approval permission only for an
explicit, reasoned fallback. The final decision, debit or rejection, audit
event and revision-scoped portal/email notifications share the request
transaction. Existing advisory attendance/time reviews, permission grants,
leave status values and generic policy behavior remain unchanged. The dashboard
loads birthdays and anniversaries through separate minimal private responses:
birthdays expose only name and day/month for seven days; anniversaries expose
name, day/month and completed years for thirty days. These cards do not expand
the HR directory or dashboard summary.

### Slice 102 verification (historical record)

At the time of that verification, the source baseline was
`60836daac4b77fe8cf6ba7fff206bfcc6bb343a0` on local `main`; the implementation
overlay was uncommitted. All test data used disposable loopback PostgreSQL
databases. No production database, accounts, mail delivery or deployment was
accessed. The later main revision `7203f00f0bf504d563d63b6090c848b8da51a5e0`
contains the managed leave and employee milestone baseline. The historical
counts below remain tied to the Slice 102 test run and are not tests executed
on that later SHA.

- Fresh schema upgrade to Alembic head `202605310114` passed. A populated
  forward-upgrade rehearsal from `202605310112` to `202605310114` retained the
  synthetic approved request, its one `taken` ledger entry and its pre-existing
  notification unchanged.
- `cd backend && .venv/bin/ruff check . && .venv/bin/mypy .` passed; mypy found
  no issues in 464 source files. `scripts/export_openapi.py --check` passed and
  reported `docs/openapi.json` current. Alembic reported one head,
  `202605310114`.
- `cd backend && .venv/bin/pytest -q -rs` passed **1,458 tests**, with **6
  skipped**: five Docker opt-in forward-stack tests and one explicit Docker
  ingress check. The run emitted 18 deprecation warnings.
- `cd frontend && npm run lint && npm run api:types:check && npm test && npm run build`
  passed. Vitest reported **14 files and 66 tests passed**. Browser TypeScript
  compilation passed. The production build completed with the existing
  large-chunk warning.
- The full Chrome suite ran **90 tests: 89 passed, 1 skipped**. The skip is the
  dedicated single-owner support-custody case, which requires a matching test
  deployment mode. A focused leave workflow also verified employee submission,
  final direct-supervisor decision, HR visibility, and birthday/anniversary
  card privacy. The updated linked-employee leave lifecycle browser regression
  passed.
- Production Compose validation, release shell syntax, `git diff --check` and
  `graphify update .` passed.

### Slice 102 remaining policy and release dependencies

Implementation and local tests do not activate an HR policy. HR still needs to
approve the calendar-year/service-start and rehire conventions; supply all 366
second-year annual bracket values; select the seven-day-block basis; approve
effective dates, policy source references and sick/maternity/unpaid eligibility,
pay, evidence and expiry rules; reconcile actual opening balances and direct
supervisor assignments; and publish the relevant work-calendar coverage. No
employee entitlements or manager assignments were fabricated. The earlier
worktree had no commit SHA or hosted evidence. For revision
`7203f00f0bf504d563d63b6090c848b8da51a5e0`, the supplied hosted evidence is
[push CI run 45749108343](https://github.com/nirzaf/garrison-investments/actions/runs/45749108343)
and [deployment workflow 45749874396](https://github.com/nirzaf/garrison-investments/actions/runs/45749874396).
Both workflows were read back as successful for that SHA during this task;
the CI browser steps were skipped, and workflow success is not independent
live image/schema/readiness verification. No production readback or business
acceptance is claimed. No push or release was requested for the new local
candidate.

## 60-finding implementation closure register · local candidate

### Exact main candidate qualification (2026-12-01)

The December 1 local qualification used a frozen export of
`9a16ed3dcbfa8c18f91f0bc6d66545063421111c`. On disposable PostgreSQL 19,
the backend shards passed 1,114 and 2,019 tests, respectively. The six skipped
cases were five opt-in forward-097 Docker rehearsals and one maintenance
ingress case. Frontend lint, type contracts, build and 164 unit tests passed.
Both Chrome shards and the isolated single-owner run passed 139 distinct
scenarios. The single-owner scenario ran in its dedicated mode and counts
once. Five fresh databases upgraded through `202605310119`. Ruff, Mypy,
OpenAPI, production Compose rendering, release script syntax and source diff
checks passed. [Qualified source](https://github.com/nirzaf/garrison-investments/commit/9a16ed3dcbfa8c18f91f0bc6d66545063421111c)

The same commit passed all five selected GitHub push CI jobs. The Chrome
totals above come from the separate local qualification.
[Exact-main CI](https://github.com/nirzaf/garrison-investments/actions/runs/46676604819)

The dispositions below reflect the qualified local scope for NT-02, LM-10,
LM-11, LM-12, CE-01 and CE-02. The [HR-09 receipt](#garr-81-hr-09-cli-parity-local-verification-2026-11-29)
also verifies existing CLI parity. Company-source decisions, live acceptance,
policy activation and independent recovery retain their own evidence gates.

The original November 26 register started from
`7203f00f0bf504d563d63b6090c848b8da51a5e0` on `main`, with `origin/main`
matching at preflight. The candidate was uncommitted at that review and its
Alembic head was `202605310115`. The implementation fingerprint excluded an
existing user edit to `docker-compose.yml` and two Celery beat sidecar files.
The register includes the subsequent dated findings and receipts.
`COMPLETED` denotes local verification of the scoped implementation.
`BLOCKED_POLICY` and `BLOCKED_AUTHORIZATION` identify the decision or
authorization needed for the recorded scope.

| Finding | Status | Local implementation / verification evidence | Remaining dependency |
| --- | --- | --- | --- |
| LM-01 | PARTIAL | `hr_workforce_service.py` current-route resolver and reasoned temporary-fallback restoration; four focused route/fallback tests passed on a fresh disposable PostgreSQL database; Ruff, Mypy (465 files), OpenAPI, and generated TypeScript checks pass. | Sole-eligible-reviewer edge matrix and production roster readback remain unverified. |
| LM-02 | COMPLETED | Revision-required final mutations in `schemas/hr.py` and `hr_workforce_service.py`; focused HR tests and full backend suite | None for local contract; production remains unverified. |
| LM-03 | PARTIAL | Request-specific independent HR eligibility and batched list projection in `hr_workforce_service.py` / `api/v1/hr.py`; focused tests cover subject/maker exclusion, no eligible HR account, multiple eligible reviewers, mutation denial, notification eligibility, and bounded page queries. | Verify current production operator assignments and full role acceptance. |
| LM-04 | PARTIAL | Managed baseline/accrual reconciliation guards in `hr_leave_accrual.py` and `hr_workforce_service.py`; accrual/HR tests | Approved roster balances and policy inputs are unavailable; complete all concurrent and stale-receipt cases. |
| LM-05 | PARTIAL | Managed carry/credit guard in `hr_leave_rollover.py` and `hr_workforce_service.py`; leave tests | Complete category-window and concurrent credit/debit matrix; approved live inputs remain absent. |
| LM-06 | PARTIAL | Direct/reviewed manager updates reroute pending leave in `hr_service.py`; HR tests | Full writer/concurrency matrix and authorized manager/account roster readback. |
| LM-07 | COMPLETED | Open-ended shift and ambiguous schedule handling; `test_site_attendance.py` / `test_hr.py`; backend suite | No local dependency; real calendar coverage still requires approved data. |
| LM-08 | PARTIAL | Existing `HrLeaveDateEvidence` review is retained. Focused disposable-PostgreSQL regressions verify the existing date-evidence flow and unmet-block denial; `test_annual_block_reassesses_after_reviewed_legacy_date_evidence` confirms an approved historical date repair changes `unverified` to `taken` while preserving the approved request and original debit, after which the existing zero-carry rollover preview is allowed. | No closure exception was added. Zero-carry expiry despite a genuinely unmet block remains disabled until an owner-approved source policy expressly permits it and names an independent decision authority; CFG-04 records that both are absent. |
| LM-09 | BLOCKED_POLICY | Existing inactive, policy-required leave type behavior retained; HR tests pass | Approved sick, maternity and unpaid rules, source references and effective policies are missing. |
| LM-10 | COMPLETED | The [HR dropdown browser tests](../frontend/e2e/hr-dropdowns.e2e.ts) verify requestable types for the selected dates, rejection of inactive IDs and preservation of historical labels. | Verify the approved live leave-type configuration with authorized accounts. |
| LM-11 | COMPLETED | [Accrual UI tests](../frontend/src/pages/hr/HRLeaveAccrual.test.tsx) cover due dates, mixed catch-up outcomes, missing digests and already posted credits. [Backend tests](../backend/tests/test_hr_leave_accrual.py) verify stale-digest denial before writing. | Approved policies and production execution remain tracked under CFG-09. |
| LM-12 | COMPLETED | [Leave action tests](../backend/tests/test_hr_leave_actions.py) verify scoped decision actor/time, stale routing and former-reviewer denials. [Browser tests](../frontend/e2e/hr-dropdowns.e2e.ts) verify the read-only HR projection, employee readback and refresh without replay. | Verify live reviewer assignments and decision readback with authorized records. |
| NT-01 | ALREADY_SATISFIED | Existing submit/resubmit event path and revision-key uniqueness retained; `test_hr.py`, `test_notifications.py`, full backend suite | Production email delivery is not established. |
| NT-02 | COMPLETED | The worker revalidates the leave route, revision and recipient. [Notification tests](../backend/tests/test_notifications.py) cover stale and unauthorized routes, expired claims, repeat sends, generic terminal messages and ambiguous delivery. | Live provider delivery and recipient readback remain unverified. |
| NT-03 | COMPLETED | Additive notification supersession migration 115, unread projection and neutral UI state; notification tests, full backend and browser shards pass | None for local implementation; old signed-in users still need deployed rollout. |
| NT-04 | PARTIAL | Stale routes report `refresh_required`; a current unconfigured fallback keeps the request submitted, records one sanitized setup audit per revision, and authorized refresh creates one queued revision-keyed event when eligible recipients return. Synthetic tests cover replay, transaction rollback, broker retry, and queued/failed/skipped/sent/unknown status. | Approved account or live queue/worker/provider readback remains unverified; uncertain transport outcomes stay `unknown` for reconciliation. |
| CE-01 | ALREADY_SATISFIED | [Dashboard tests](../backend/tests/test_dashboard.py) verify existing minimal birthday and anniversary eligibility, employment and termination boundaries and the current rehire period. | Authorized directory data-quality review remains a separate business activity. |
| CE-02 | COMPLETED | [Dashboard tests](../backend/tests/test_dashboard.py) cover calendar boundaries, windows and pagination. [Browser tests](../frontend/e2e/hr-dropdowns.e2e.ts) cover desktop and mobile results, loading and error recovery, account switching and offline data isolation. | Signed-in production acceptance remains separate from synthetic coverage. |
| CE-03 | PARTIAL | Existing HR-only review and private correction reused; confirmed history/count/DOB-editor gaps closed with synthetic PostgreSQL and desktop/mobile verification. See [local execution](#garr-50-ce-03-local-execution-2026-11-27). | Live access authorization, HR-owned source roster and owner-reviewed dispositions remain explicit gates; no production audit or correction performed. |
| CFG-01 | BLOCKED_POLICY | Existing exact bracket validator retained; stored-rule review validation and visible source/bracket review verified with synthetic regressions. See [GARR-51](#garr-51-cfg-01-local-execution-2026-11-27). | HR-approved complete 366-date 4–14 day table, source revision, effective window and independent policy decision remain absent from authorized repository sources. No actual policy activated or credit posted. |
| CFG-02 | BLOCKED_POLICY | Calendar-join-year behavior preserved; 37 read-only synthetic year-basis cases verify January/December hires, year transitions, anniversary boundaries, month clamping and historical receipt preservation. See [GARR-52](#garr-52-cfg-02-local-execution-2026-11-27). | A versioned HR-approved choice of calendar versus anniversary year, effective window, reviewer and matching annual/casual boundary examples are absent from authorized repository sources. No policy activated or ledger entry posted. |
| CFG-03 | BLOCKED_POLICY | Continuous-period, rehire-reset and original-start month clamping conventions retained; synthetic regressions reproduce and close ambiguous-history and pre-rehire category lookup gaps. See [GARR-53](#garr-53-cfg-03-local-execution-2026-11-27). | Versioned HR approval, effective window, independent reviewer, approved boundary examples and verified employment-period source evidence remain absent. No company policy or scheduler activated. |
| CFG-04 | BLOCKED_POLICY | Both basis branches and rollover previews verified with synthetic PostgreSQL data; confirmed block-selection, stored-basis and debit-evidence gaps corrected locally. See [GARR-54](#garr-54-cfg-04-local-execution-2026-11-28). | Versioned HR approval of the basis, effective window and independent reviewer are absent. An explicit policy permitting closure despite an unmet block and named independent exception authority are separately absent; no basis or waiver activated. |
| CFG-05 | BLOCKED_POLICY | Inactive proposals and policy gates verified with disposable synthetic tests; stored-profile and legacy managed-gate bypasses corrected locally. See [GARR-55](#garr-55-cfg-05-local-execution-2026-11-28). | Approved sick/maternity/unpaid eligibility, entitlement/allowance, pay, evidence, half-day and expiry rules, source revisions, effective windows and independent decisions remain missing. No actual policy activated. |
| CFG-06 | BLOCKED_AUTHORIZATION | Exact UUID/type/year reconciliation, actor-bound replay, complete-policy validation, locked-state refresh, recognized-credit suppression and receipt/balance readback verified with synthetic PostgreSQL tests. See [GARR-56](#garr-56-cfg-06-local-execution-2026-11-28). | HR's approved private roster/revision, as-of balances, recognized credits, identity mapping, reviewer and authority to apply actual adjustments remain missing. No real reconciliation or activation performed. |
| CFG-07 | BLOCKED_AUTHORIZATION | Read-only manager/account mapping and unresolved counts, complete cycle checks, exact CLI mapping receipts and synthetic current-role/route regressions. See [GARR-57](#garr-57-cfg-07-local-execution-2026-11-28). | Approved private roster/identity source remains `BLOCKED_POLICY`; real application remains `BLOCKED_AUTHORIZATION`. Neither was fetched or applied. |
| CFG-08 | BLOCKED_POLICY | Existing independent calendar review, published holiday exclusions and effective assignment/range behavior retained; reproduced invalid stored-timezone gates corrected and synthetic coverage/decision regressions verified. See [GARR-58](#garr-58-cfg-08-local-execution-2026-11-28). | Approved actual workweek, calendar/holiday revisions, employee/project assignment coverage and independent HR decisions remain unavailable. No private roster fetched or actual rules published. |
| CFG-09 | BLOCKED_POLICY | Existing explicit policy selection, independent review, baseline coverage, Jan 1/service-month due dates, concurrent catch-up and retry/rollback behavior verified with synthetic PostgreSQL tests. See [GARR-59](#garr-59-cfg-09-local-execution-2026-11-28). | Actual CFG-01–08 inputs, independent approved policy UUIDs and coverage remain unavailable; actual selection/activation/readback is separately `BLOCKED_AUTHORIZATION`. No actual policy or scheduler activated. |
| CFG-10 | BLOCKED_POLICY | Existing policy/source-version mechanism and Decimal gates retained; 76 synthetic validation cases pass without activating a policy or granting access. See [GARR-60](#garr-60-cfg-10-local-execution-2026-11-28). | Approved jurisdiction/currency/categories, pay calendar, calculation examples and named independent HR/Finance/correction authorities remain absent. Actual activation and access are separately `BLOCKED_AUTHORIZATION`. |
| CFG-11 | BLOCKED_POLICY | Unknown valuation and frozen material stages retained; no thresholds enabled | Approved thresholds and historical request dispositions are absent. |
| CFG-12 | BLOCKED_POLICY | Existing category scoping/decision/fulfillment limits and D07/D08 finance denial verified with 275 disposable synthetic tests; no runtime change or new category. See [GARR-62 receipts and exact policy inputs](BUSINESS-ROLE-DECISIONS.md#cfg-12-local-verification-28-november-2026). | Approved versioned category/owner/submitter/scope/stage/threshold/delegation/independence/transition/fulfillment matrix and evidence remain missing from the authorized sources checked. SO-05 is context only. |
| CFG-13 | BLOCKED_POLICY | `hr_executive_reader` retains exactly directory, scoped-dashboard and document read grants with no reports; 46 isolated synthetic permission/scope/contract tests passed. See [GARR-63 receipts](BUSINESS-ROLE-DECISIONS.md#cfg-13-local-verification-28-november-2026). | Exact D11 owner acceptance and HR-approved UUID mapping remain unavailable (`BLOCKED_POLICY`); actual account/roster verification is `BLOCKED_AUTHORIZATION` and was not attempted. No runtime or role change. |
| CFG-14 | BLOCKED_POLICY | GARR-64: 42 isolated synthetic/contract checks passed; strict director/uploader independence, project scope, retained-version financial/unclassified restrictions and retain-only audit preserved. See [exact CFG-14 receipts](BUSINESS-ROLE-DECISIONS.md#cfg-14-local-verification-28-november-2026). | Approved reviewer responsibilities and exact evidence-retention/hold policy were not supplied or found in checked sources (`BLOCKED_POLICY`); actual records/review/apply and runtime readback remain `BLOCKED_AUTHORIZATION`. No reviewer assignment, reclassification, purge, retention change or policy activation. |
| CFG-15 | BLOCKED_POLICY | GARR-65: 74 isolated synthetic/contract checks passed for existing opener scope, subject exclusion, fail-closed access, encryption and privacy. See [exact policy gaps and receipts](BUSINESS-ROLE-DECISIONS.md#cfg-15-local-verification-28-november-2026). | Qualified management/HR case authority, named participant scope, investigator/decision/appeal independence, evidence/privacy/retention rules and escalation were not supplied or found in checked repository references (`BLOCKED_POLICY`). Actual operator mapping, access and activation remain `BLOCKED_AUTHORIZATION`; no grant, assignment or new HR-06 workflow. |
| CFG-16 | BLOCKED_AUTHORIZATION | GARR-66: 69 synthetic CLI/service checks passed for existing reconciliation, identity conflicts, actor/state-bound plans and technical/business separation; no runtime or account change. See [CFG-16 evidence](BUSINESS-ROLE-DECISIONS.md#cfg-16-local-verification-28-november-2026). | Approved private account/employee/role/project UUID mapping, active-state verification, operator duties and exception dispositions remain unavailable (`BLOCKED_POLICY`); real reads and preview/apply/readback are outside this authorization. HR-01/05/06 assignment and live workflow acceptance gates remain open. |
| SO-01 | COMPLETED | Existing conflict contract verified with 20 focused PostgreSQL/contract tests, 5 UI unit tests and automated Chrome source-review/export checks. See [GARR-67 receipts](#garr-67-so-01-local-execution-2026-11-28). | Local synthetic technical scope only. Actual personnel/assignment review and live operating acceptance were not authorized or exercised. |
| SO-02 | BLOCKED_POLICY | GARR-68: ordinary historical owner/successor and independent MEP/HR checks retained; 15 focused synthetic PostgreSQL API cases passed. See [SO-02 local receipts](#garr-68-so-02-local-execution-2026-11-28). | Approved substitution authority, eligible scoped actors, work-date evidence and revision/receipt/independence decisions remain unavailable. See the [exact missing decisions](BUSINESS-ROLE-DECISIONS.md#so-02-policy-gate-28-november-2026). No reassignment or activation. |
| SO-03 | BLOCKED_POLICY | GARR-69: existing attendance/payroll locks retained; synthetic API and blocked-UI checks preserve originals, with minimal restricted blocker/period diagnostics. See [SO-03 receipts](#garr-69-so-03-local-execution-2026-11-28). | Approved HR-03/04 and CFG-10 evidence-linked correction, locked-period recovery, Finance execution and replacement-statement contracts remain missing. No execution or activation. |
| SO-04 | BLOCKED_POLICY | GARR-70: 145 focused synthetic/contract checks passed; existing classification services retained. Restricted report distinguishes deleted history, retained financial restrictions and document-media project references. See [SO-04 receipts](#garr-70-so-04-local-execution-2026-11-28). | CFG-14 responsibilities and separately authorized actual review/application remain blocked. Version-only operational review and separate retained-version uploader independence are not established; no real review, grant or activation. |
| SO-05 | BLOCKED_POLICY | GARR-71: 404 focused synthetic tests and 21 denied requests through the actual local HTTP entry point passed; additional categories remain disabled and current workflows unchanged. See [SO-05 receipts](#garr-71-so-05-local-execution-2026-11-28). | CFG-12 still lacks a verified approved category matrix; no additional-category lifecycle is authorized or verified. |
| SO-06 | PARTIAL | GARR-72: 157 focused synthetic checks passed; existing material reports now flag missing frozen stages and distinguish historical, resubmission, reservation-release, remainder-replacement and manual-review cases. See [SO-06 receipts](#garr-72-so-06-local-execution-2026-11-28). | CFG-11 threshold policy, OPS-03/04 and live operator authorization remain missing. All counts and dispositions are synthetic; no live access, activation or actual correction was authorized. |
| HR-01 | BLOCKED_POLICY / BLOCKED_AUTHORIZATION | GARR-73: existing restricted gates retained; 316 synthetic authorization/contract checks passed, including 128 new HR-01 cases. No runtime or role grant change. See [HR-01 receipts](#garr-73-hr-01-restricted-permissions-local-execution-2026-11-28). | CFG-10/15/16 approved named-account duty/scope mapping and a compatible scoped-grant design remain `BLOCKED_POLICY`; actual access, activation and readback remain `BLOCKED_AUTHORIZATION`. Separate Finance execution/closure and case decision/appeal independence are not established by the dormant paths. |
| HR-02 | BLOCKED_POLICY | GARR-74: existing reviewed draft and frozen snapshot behavior retained; 122 synthetic local checks passed, including one version-isolation regression. See [HR-02 receipts](#garr-74-hr-02-payroll-policy-local-verification-2026-11-28). | Approved CFG-10 source, formulas, categories, currency, effective dates and worked examples remain unverified. Named independent authority is missing; actual policy/access activation is separately `BLOCKED_AUTHORIZATION`. |
| HR-03 | BLOCKED_POLICY / BLOCKED_AUTHORIZATION | GARR-75: existing correction/closed-original safeguards retained; 76 synthetic local checks passed, including 34 new HR-03 cases. No runtime/grant/receipt change. See [HR-03 receipts](#garr-75-hr-03-retained-safeguards-local-verification-2026-11-28) and [local handoff](local-handoffs/GARR-75-HR-03.md). | CFG-10 correction scenario rules and HR-01 named independent Finance authority remain unapproved. Separate correction execution/recovery receipts and acceptance are absent; implementation, activation and all live actions remain unauthorized. |
| HR-04 | PARTIAL / BLOCKED_POLICY | GARR-76: original owner reads after legitimate publication and closure verified; 159 synthetic PostgreSQL/contract checks passed, including two focused authenticated regressions. The reported closure/read mismatch was not reproduced; no runtime fix. See [HR-04 receipts](#garr-76-hr-04-original-payslip-local-verification-2026-11-28) and [local handoff](local-handoffs/GARR-76-HR-04.md). | HR-03 approved Finance execution and CFG-10 correction/statement policy and independent publication authority remain absent. Replacement issuance, new routes/grants and activation remain unauthorized. |
| HR-05 | BLOCKED_POLICY / BLOCKED_AUTHORIZATION | GARR-77: existing route/service/CLI/UI constraints traced; 276 scoped synthetic checks passed, including 79 new financial safeguard cases. No runtime, grant, payment or salary-letter behavior changed. See [HR-05 receipts](#garr-77-hr-05-financial-safeguards-local-verification-2026-11-29) and [local handoff](local-handoffs/GARR-77-HR-05.md). | Approved CFG-10/16 policy, named independent HR/Finance duties and verified scoped account mapping remain missing; HR-01 activation and live readback remain unauthorized. Synthetic actors/receipts do not supply business assignments or real custody. |
| HR-06 | BLOCKED_POLICY / BLOCKED_AUTHORIZATION | GARR-78: existing restricted opener scope, subject exclusion, encrypted text and closed-case safeguards retained; 83 scoped synthetic checks passed, including 10 new HR-06 cases. No runtime or grant change. See [HR-06 receipts](#garr-78-hr-06-retained-case-safeguards-local-verification-2026-11-29) and [local handoff](local-handoffs/GARR-78-HR-06.md). | Approved CFG-15/16 case policy, named investigator/independent decision/appeal authority and HR-01 scoped activation are missing. Case-linked versioned evidence, decision receipts/history and live acceptance remain blocked; the permission stays ungranted. |
| HR-07 | BLOCKED_POLICY / BLOCKED_AUTHORIZATION | GARR-79: existing manual due query and reviewed apply retained; 17 scoped synthetic PG19/contract checks passed, including 13 new cases and two existing concurrency regressions. No runtime or scheduler/identity change. See [HR-07 receipts](#garr-79-hr-07-manual-due-application-local-verification-2026-11-29) and [local handoff](local-handoffs/GARR-79-HR-07.md). | Approved versioned scheduling policy and authorized execution identity/custody are absent. Automatic activation, new grants, policy-source execution receipts and live readback remain blocked; manual due queue/application remains available. |
| HR-08 | BLOCKED_POLICY | GARR-80: actual requisition/offer fields, services, API/CLI callers and hiring UI inspected; existing ordinary recruitment preserved. 15 scoped synthetic PG19/contract checks passed, including 13 new cases. No runtime, approval-rule, grant or schema change. See [HR-08 receipts](#garr-80-hr-08-existing-recruitment-local-verification-2026-11-29) and [local handoff](local-handoffs/GARR-80-HR-08.md). | Management-approved recruitment independence contract is absent. Supplied stale preconditions are checked; mandatory version-bound maker/submitter review, self/subject exclusion and legacy reconciliation remain unimplemented/unverified. No maker was fabricated or historical offer rewritten; ordinary hiring remains available. |
| HR-09 | PARTIAL — local CLI parity Verified | GARR-81: existing six commands retained; reproduced plan/privacy/receipt gaps corrected through existing APIs. 95 scoped synthetic PG19/mock/contract checks passed, including 40 new HR-09 cases. See [HR-09 receipts](#garr-81-hr-09-cli-parity-local-verification-2026-11-29) and [local handoff](local-handoffs/GARR-81-HR-09.md). | Authorized local ordinary parity is complete. Actual company actors, approved baseline sources/policies and live readback remain unverified and outside this assignment; no permission, policy or production activation occurred. |
| HR-10 | PARTIAL — local inventory Verified | GARR-82: accepted lifecycle CLI/API/permission/test matrix recorded; existing commands retained, no verified missing accepted action justified code changes. See [HR-10 inventory](#garr-82-hr-10-accepted-lifecycle-cli-inventory-2026-11-29) and [local handoff](local-handoffs/GARR-82-HR-10.md). | Partial legacy receipt paths and source-only CLI scenarios remain identified. Payroll/case/correction execution and automatic activation retain preceding policy/authorization gates; no grant, policy or live operation added. |
| OPS-01 | UNVERIFIED_LIVE | GARR-85 records owner-supplied successful push CI `46220601075` (all five jobs) and Deploy production `46221750173` for `ab953a46bcb7fa32831af1b400618ba6fa907b44`; see [evidence boundaries and future readback checklist](local-handoffs/GARR-85-OPS-01.md). | No independent current live SHA, host receipt, schema, image, API/proxy/dependency or worker/beat readback is available. External access is prohibited in this slice. Workflow success does not verify live state or qualify GARR-84's failed cumulative uncommitted candidate. |
| OPS-02 | COMPLETED — exact-candidate local verification | GARR-84: exact tracked archive of `4ce44beb962ec649ccc4024aba6527c686551c07`; backend shards **1,112 + 2,007 passed / 0 failed / 6 skipped**; frontend **136 passed**, frozen Bun build, lint/types and backend/static checks passed; ordinary Chrome **53/0/0 + 75/0/1**, dedicated Single Owner **1/0/0**, **129 unique scenarios passed**. Fresh migrations reached `202605310118`. See [current evidence and boundaries](#garr-84-ops-02-exact-candidate-evidence-refresh-2026-12-01) and [receipt references](local-handoffs/GARR-84-OPS-02.md#current-exact-candidate-evidence-2026-12-01). The older failed payload remains historical below. | Six historical Docker opt-ins remain unexecuted: five forward-stack cases and one ingress case. Exact push CI `46502936517` passed five jobs including selected browsers; full hosted Chrome remains unverified. Populated 117→118 proof belongs to ancestor `f064f35b`, with unchanged revision files. Local verification supplies no live authorization, signed-in production verification or formal acceptance; separately observed release `46506639904` was not initiated by this task. |
| OPS-03 | PARTIAL | GARR-86: unchanged actual CLI verified on fresh loopback PostgreSQL 19 / disposable head `202605310116`, Mac `main` `ab953a46…907b44` and frozen cumulative backend payload `b13f3a3e…e9c68e`; 65 existing report tests passed, zero skips. Six synthetic counts: 513 legacy material, 514 incomplete valuation, 2 stock activity, 2 legacy attendance, 2 attendance eligibility, 6 unclassified evidence. Actual read-only repeatable-read snapshot, 30s timeout, stable bounded fixture aggregates and nonzero partial-result failures verified; see [SHA/tree/time/counts/digests and commands](local-handoffs/GARR-86-OPS-03.md). | Local scope **Verified**; overall **Partially Verified**. Live authorization/execution and restricted production evidence remain unexecuted and prohibited in this slice. Timeout/error prefixes are unverified, not zero findings. Concurrent worktree edits are unqualified. No report repair, account check, live-schema/data proof, production status, Plane write or release action. |
| OPS-04 | BLOCKED_AUTHORIZATION | No live findings were accessed or altered | Assigning owners and applying live disposition requires approved production read access and task-specific authority. |
| OPS-05 | PARTIAL | Isolated mocked notification/mail tests and both browser shards pass | Approved live recipient/provider and worker/beat readback are unavailable. |
| OPS-06 | BLOCKED_POLICY | No managed leave policy or scheduler was activated | CFG-01–09 approvals, balances, calendar coverage and live reviewer roster are missing. |
| OPS-07 | BLOCKED_AUTHORIZATION | No backup or production data was restored | Approved backup destination, key custody, RPO/RTO and restore authorization are unavailable. |
| OPS-08 | BLOCKED_AUTHORIZATION | Synthetic role/browser regression runs completed | Named UAT owner and authorized representative accounts/acceptance are unavailable. |
| OPS-09 | COMPLETED | Slice 102 historical results are explicitly tied to their earlier local run; this register separates baseline CI/workflow evidence from this candidate | No hosted or live claims are made for the uncommitted candidate. |

### Candidate verification snapshot

- Local baseline and remote `main`: `7203f00f0bf504d563d63b6090c848b8da51a5e0`; branch `main`.
- Local candidate: uncommitted working tree based on that SHA; Alembic has one head,
  `202605310115`.
- Fresh disposable PostgreSQL full backend suite: **1,466 passed, 6 skipped**,
  18 warnings. The six skips are five Docker-opt-in forward-stack tests and one
  Docker-ingress test.
- Frontend: `npm ci`, lint, API type check, Vitest (**14 files / 66 tests**) and
  production build passed. Build retains the existing large-chunk advisory.
- Chrome: shard 1 **39 passed**; shard 2 **50 passed, 1 skipped** (the dedicated
  support-custody mode test). A focused leave lifecycle scenario also passed.
- Backend Ruff, Mypy (465 source files), OpenAPI check, Alembic heads, 279 release
  safety tests, production Compose validation, release shell syntax and
  `git diff --check` passed. Graphify updated successfully.
- The six-category read-only report was run only on synthetic disposable data.
  No live database, private employee data, live mail, hosted candidate CI or
  production release/readback was used for this candidate.
- The implementation fingerprint reported at delivery excludes this ledger
  file itself, the pre-existing `docker-compose.yml` user change, and the
  pre-existing Celery beat `-shm`/`-wal` user files. On 2026-11-26, the
  implementation-scope SHA-256 was
  `8895d16a17bb318a151e38953cd1ed8009265da7cf18c7209bc769bb24782474`
  over 34 changed/new feature files.

## 26-finding audit addendum · local candidate based on `37dab2ad`

This addendum records the separate 26-finding assignment whose audit reference
and `origin/main` at preflight were `37dab2ad14d981b71ac048884df3cc47337aab9f`.
The actual local checkout was already at `7175a69133fbed3d8eda1728b979ef2493d5c52d`
(`feat: harden workflow audit remediation`), with the audit implementation
committed locally and additional uncommitted changes preserved. The candidate
remains local and unpushed; its single Alembic head is `202605310116`. These IDs
belong to the 26-finding audit and are not replacements for similarly named IDs
in the 60-finding register above. No production state was read or changed.
`COMPLETED` means local behavior and focused evidence passed; it does not mean
policy activation, production release or UAT.

| Finding | Status | Local implementation and executed evidence | Remaining dependency |
| --- | --- | --- | --- |
| INV-01 | COMPLETED | `InventoryService.consume_daily_report_materials` scopes eligible nondeleted stock to the exact report project and locks active locations and stock in stable order. PostgreSQL regressions in `test_daily_reports.py` cover central/unassigned and foreign-project stock, inactive/deleted locations and deleted stock, reserved stock, and competing reports for one stock row. | None for local behavior; no historical stock repair was performed. |
| INV-02 | COMPLETED | The inventory service resolves exact normalized code before exact normalized name, rejects ambiguous matches, inactive/deleted/nonconsumable items and mismatched units, and validates positive finite Decimal quantities before movement. `test_daily_reports.py::test_report_approval_uses_exact_code_before_a_matching_name`, `test_report_approval_rejects_ambiguous_name_and_unit_mismatch`, and `test_report_approval_rejects_ineligible_item` cover these paths. | None for local behavior. |
| INV-03 | COMPLETED | `ReportService._consume_report_materials` requires exact consumed-line count, including zero. The service validates all lines before posting; PostgreSQL regressions cover all-lines rollback, repeated-line aggregation, single-location/no-reserved sufficiency, empty reports, authorized stock-receipt retry, concurrent reports, and failed-approval state/audit/notification rollback. `ApprovalInboxPage` displays allowlisted line-specific messages via `formatApiError`; its browser path is covered in `daily-report.e2e.ts`. | None for local behavior; browser verification is limited to rendering the actual error contract with a deterministic mocked 409, paired with real API regression coverage. |
| HR-01 | COMPLETED | `decide_leave_request` uses the shared managed legacy-credit reconciliation guard before balance/debit writes under the payroll and employee locks. `test_hr_leave_accrual.py::test_managed_leave_approval_requires_reconciliation_for_legacy_credit` verifies unreconciled-credit denial, reviewed negative adjustment, stale receipt rejection, concurrent accrual/approval, duplicate decision serialization, and exactly one taken ledger debit; existing generic-policy tests preserve unmanaged behavior. | No production entitlement or employee balance was read or changed. |
| SEC-01 | COMPLETED | `dashboard_service.py` intersects project scope with document service visibility and classification before SQL counting; `test_dashboard_pending_document_count_uses_document_scope_and_classification` passed for scoped supervisor and financial director projections. | Production visibility remains unverified. |
| NOT-01 | COMPLETED | `notification_service.py`, `task_outbox.py`, `tasks/outbox.py`, and `tasks/email.py` persist dispatch state with notifications, lease and retry delivery, and retain ambiguous outcomes for review. Transaction rollback, broker retry, provider result, duplicate delivery, expired-claim, and retry-exhaustion status tests in `test_notifications.py` passed. | Live provider receipt and worker/beat health remain unverified; no exactly-once external-mail claim. |
| NOT-02 | COMPLETED | `api/v1/notifications.py`, `notification_repository.py`, `NotificationsPage.tsx`, and `notifications.ts` implement bounded stable pagination and previous/next navigation; `test_notification_pagination_unread_parity_and_bulk_read_are_complete` and frontend notification tests passed. | None for local behavior. |
| NOT-03 | COMPLETED | `NotificationRepository.mark_all_read` performs one user-scoped update across unread nondeleted rows, including muted/superseded rows, preserving existing read timestamps; notification regression passed. | None for local behavior. |
| NOT-04 | COMPLETED | Dashboard unread badge uses `NotificationRepository.unread_count` with the same muted/superseded/deleted predicates; notification parity regression passed. | None for local behavior. |
| NOT-05 | COMPLETED | `frontend/src/pages/notifications/workflowLinks.ts` allowlists the two verified internal destinations and rejects external, protocol-relative and prefix-lookalike links; `NotificationsPage.test.ts` passed. | None for local behavior. |
| HR-07 | COMPLETED | `hr.py` and `hr_workforce_service.py` advertise only eligible revision-bound route actions and exclude subject/submitter; `test_hr.py` authorization cases and the browser restoration path passed. | Live account assignments remain unverified. |
| HR-04 | COMPLETED | `HRWorkspacePage.tsx` renders the advertised reasoned restoration action, retains input on failure and refreshes state after success; the fallback-restoration Chrome workflow passed. | None for local behavior. |
| HR-05 | COMPLETED | Scoped HR projections expose the actual final actor and localized decision time; backend actor-projection test and direct-supervisor Chrome workflow passed. | Live account names and decisions were not accessed. |
| HR-06 | COMPLETED | `hr.py` exposes a paginated HR-only data-quality projection and `HRWorkspacePage.tsx` links to the existing employee editor without revealing source dates or adding bulk mutations; backend authorization test and data-quality Chrome workflow passed. | Live data counts and corrections require authorized HR review. |
| LIFE-04 | BLOCKED_AUTHORIZATION | Existing manual reviewed employment-change apply path and manager reroute are retained; no scheduled identity was fabricated. | Approved system execution identity, scheduling authority and audit source are absent. |
| HR-02 | BLOCKED_POLICY | Existing annual-block verification and zero-carry rollover protections remain in place; no exception receipt or waiver was created. | An approved source policy permitting closure exceptions and named independent decision authority are missing. |
| HR-03 | BLOCKED_POLICY | Additional leave types remain inactive until configured through existing reviewed policy paths. | Approved sick, maternity and unpaid eligibility, entitlement/pay treatment, evidence, limits, half-day and expiry rules are missing. |
| PAY-01 | BLOCKED_POLICY | Existing reviewed payroll policy, Decimal accounting and write restrictions remain unchanged. | Approved jurisdiction, currency, period, pay components, ordering/rounding and worked examples are missing. |
| PAY-02 | BLOCKED_POLICY | Existing frozen time/leave input and export guards remain unchanged. | Approved reconciliation rules for payroll periods, overtime and unpaid leave are missing. |
| PAY-03 | BLOCKED_POLICY | Closed payroll runs and original settlements remain immutable; no finance execution path was added. | Approved positive/negative/zero correction treatment, named independent Finance authority and external evidence rules are missing. |
| PAY-04 | BLOCKED_POLICY | Existing employee payslip publication/read path remains intact; no replacement statement was issued. | Approved correction statement publication and settlement/recovery policy are missing. |
| PAY-05 | BLOCKED_POLICY | Locked attendance and payroll source records remain protected; no direct correction was made. | Approved discrepancy-to-correction authority and calculation policy are missing. |
| LIFE-01 | BLOCKED_POLICY | Historical attendance recorder and assigned-engineer checks remain unchanged. | Approved scoped substitute delegation, work-date evidence and eligible reviewer assignment are missing. |
| LIFE-02 | BLOCKED_POLICY | Existing encrypted opener-scoped HR case access and deny-by-default permission state remain unchanged. | Approved case investigator, independent decision/appeal assignments and evidence scope are missing. |
| LIFE-03 | BLOCKED_POLICY | Existing recruitment transitions remain unchanged; no maker identity or approval was fabricated. | Management decision on requisition and offer maker/checker independence is missing. |
| IMG-01 | PARTIAL | Local `rg` found no image task producers; synchronous photo upload/thumbnail behavior remains. Celery registration and support task-name mappings remain because queued-work migration was not authorized. | Production queued-task drain state is unavailable, so compatibility task stubs were retained. |

The policy-blocked items above do not block independent local fixes. The
local candidate has no hosted CI, deployment or independent production
readback; those states are recorded separately from local verification below.

### 26-finding verification record · prior local checkpoint

- Final pre-commit checkout was `main` at `37dab2ad14d981b71ac048884df3cc47337aab9f`;
  a read-only fetch confirmed `origin/main` still matched. The candidate remains
  local and unpushed. Its implementation-scope SHA-256 is
  `d515a8114fbe599e28ac71c265cb052e8ffc057df4c66c21f85f698ea4edd79f` over 46
  changed/new files, excluding this completion ledger to avoid a self-referential
  hash. No staged changes were present before final review.
- A fresh disposable PostgreSQL database upgraded from empty to Alembic head
  `202605310116`. A populated forward-upgrade rehearsal from `202605310115` to
  `202605310116` preserved a synthetic outbox row and its pre-existing fields;
  the new due index exists. No production database was used.
- Backend `ruff check .`, `mypy .` (466 source files), and
  `scripts/export_openapi.py --check` passed. The full backend suite passed
  **1,479 tests**, with **6 skipped** (five explicit Docker-opt-in stack tests
  and one local Docker-ingress test) and **18 warnings** (Celery queue and
  HTTPX cookie deprecations). The six failures from the first run were traced to
  legacy test fixtures/assertions that omitted required synthetic stock, assumed
  an empty shared test database, or expected pre-outbox synchronous mail. Those
  cases were corrected and all six passed in a focused rerun before the clean
  full-suite rerun.
- Frontend lint and generated API type check passed; Vitest reported **15 files
  and 72 tests passed**; the production build passed with the existing large
  bundle warning. The full Chrome suite on the same application runtime passed
  **89 tests with 1 skipped** before two additional E2E specifications were
  added. The current direct-supervisor final-decision, reasoned fallback
  restoration, and HR data-quality workflows then passed in a focused run (**3
  passed**); the full Chrome suite was not rerun after those test-only additions.
- `git diff --check` and `graphify update .` passed. No hosted CI, push, merge,
  deploy, production readback, live notification delivery, policy activation,
  production data disposition or business UAT is claimed.

### Current local verification · 2026-11-27

- Source verification began on branch `main`, base commit `7175a69133fbed3d8eda1728b979ef2493d5c52d`, against audit/origin reference `37dab2ad14d981b71ac048884df3cc47337aab9f`; a read-only fetch confirmed `origin/main` remained there. The 23 relevant modified tracked files were reviewed and tested, then committed locally as `69abcd2f907044df12204ebfa9a477170f71c2bb`. The audit commit was not pushed. This verification record was committed separately; no application code changed after the tests.
- Fresh disposable PostgreSQL database `garrison_backend_full_resume_20261127` was upgraded to `202605310116`; full `pytest -q -rs` passed: **1,522 passed, 6 skipped, 18 warnings** in 521.76 seconds. Skips: five Docker-opt-in forward-stack tests and one explicit Docker-ingress test. An earlier full run on a reused database had eight failures; its first reported failure was caused by persisted overlapping calendar state. That run is not counted as passing; the clean-database run passed, including the calendar case.
- Focused report approval regressions passed on PostgreSQL, including all-line rollback, retry after authorized stock receipt, empty reports, ineligible/deleted stock and locations, and competing reports. The managed-leave reconciliation/concurrency regression passed separately. The full backend run also includes these tests.
- Frontend checks passed: ESLint, generated API types check, Vitest (**15 files / 75 tests**) and production build. Playwright collected 92 tests and completed **91 passed, 1 skipped**; the skipped support-custody case requires `SUPPORT_CUSTODY_MODE=single_owner`. The daily-report UI line-error/retry flow and HR route-restoration/data-quality browser paths ran. The report test uses a deterministic mocked 409 to exercise safe UI messaging; real stock denial/rollback/retry are covered by PostgreSQL API tests.
- Backend Ruff passed; Mypy passed with no issues in 466 source files; `scripts/export_openapi.py --check`, `git diff --check` and Alembic single-head check passed. Current head remains `202605310116`. No schema change was made in this follow-up; the existing populated `202605310115`→`202605310116` rehearsal is recorded above.
- The earlier full run against a reused test database reported eight failures, including a persisted overlapping-calendar fixture. That run is retained as history and not counted as a passing check; the full fresh-database run above is the controlling result.
- The tested non-ledger patch SHA-256 was `fdde47239970417674ee3f34705b8276b47aaf6515c8450f19e36f7f80b321c2` across 22 modified tracked files, calculated against base `7175a69133fbed3d8eda1728b979ef2493d5c52d` with `git diff --binary <base> -- . ':!docs/HR_COMPLETION_LEDGER.md' | shasum -a 256`. The ledger is excluded to avoid a self-referential digest. The local commit contains that tested source/test patch; changes after full checks were documentation-only.
- No production database or employee data, live mail recipient, hosted CI, deployment, or independent production readback was used. No push, merge, policy activation, role grant, destructive operation, or history rewrite was performed. Production status, approved policy inputs, live dispositions and UAT remain separately blocked or unverified as listed in the 26 findings.

## GARR-50 CE-03 local execution 2026-11-27

Scope is **CE-03 only**. Other finding IDs and their earlier acceptance records
were not re-audited or closed in this pass.

**Starting state:** existing local `main` at
[`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`](https://github.com/nirzaf/garrison-investments/commit/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f).
The GitHub connector's live `main` lookup and local `origin/main` both matched
that SHA. The supplied
[`7203f00f0bf504d563d63b6090c848b8da51a5e0`](https://github.com/nirzaf/garrison-investments/commit/7203f00f0bf504d563d63b6090c848b8da51a5e0)
reference is an ancestor; the actual single Alembic head is `202605310116`,
not the reference snapshot's `202605310114`. No migration was needed or added.

The only starting dirty files were the three CE-02 test edits below. All three
were preserved byte-for-byte, with these starting and final SHA-256 values:

| File | SHA-256 |
| --- | --- |
| `backend/tests/test_dashboard.py` | `b4b3c08891edaf09efa3f3069ad78e6c717b48711aad6c68e28086a8885984b4` |
| `frontend/e2e/hr-dropdowns.e2e.ts` | `e2c818af0c188b6b3cf4f60f5e122c035bc8c85af9dc6157d73a2edf705ed798` |
| `frontend/src/api/client.test.ts` | `bf1c4ebf82596918e0b080fea7d86bb0fe229ce27974282be9b12a2fd9f9f3bd` |

**Reuse and confirmed gaps:** The inspected successor already supplies
[`GET /hr/employee-data-quality`](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/api/v1/hr.py#L1319),
the existing sensitive-HR permission, the Directory & Org issue panel, and the
employee-scoped private-profile and independently reviewed employment-change
paths. These were retained. Synthetic regressions reproduced missed current
start discrepancies, missing historical starts and overlapping periods, a false
finding for a consistent completed separation, missing aggregate issue counts,
and acceptance of a future DOB. The private editor exposed only National ID
before this pass. The final history check also retains findings for a former
employee whose last service start disagrees with the profile.

`hr_service.py` extends the existing read-only projection with set-based history
checks and per-issue counts, rechecks the existing permission in the service,
and rejects a future DOB through the existing private-profile writer. No issue
row or aggregate contains source dates. `HRWorkspacePage.tsx` shows those counts
and adds a source-verified DOB field to the existing private vault form. Saving
uses the existing employee ID and expected revision, refreshes findings, and
retains the entered value on a validation or revision error. Profile name and
employment changes keep their existing review boundaries; there is no bulk
write, inferred date, automatic period repair, policy activation or new grant.
OpenAPI and generated TypeScript contracts are synchronized. See the
[HR guide](HR_WORKFORCE.md#operational-workflow-guidance) for the correction workflow.

**Verification — Verified for this local scope:**

- Fresh, separately named synthetic PostgreSQL 19 databases upgraded to
  `202605310116`; no production records were queried. The new backend module
  contains 20 CE-03 cases. The final focused cohort passed **147 tests, zero
  failures and zero skips** in 33.59 seconds, including the unchanged dashboard
  module, existing private-vault/profile-review/employment-change tests,
  authorization matrix and OpenAPI contract tests. The initial regression run
  reproduced six failures before the fixes; a later focused case exposed the
  former-employee last-start boundary, which was corrected before the final run.
- Backend Ruff, Mypy (468 files), OpenAPI freshness and single-head checks
  passed. Frontend ESLint, generated API-type freshness, **88 unit tests** and
  production build passed using the installed Node `v24.19.0`. The existing
  large-bundle build warning remains. A broken Homebrew Node 24 launcher was
  bypassed by selecting the already installed NVM runtime; dependencies and
  system libraries were not changed.
- Chrome passed **3 focused scenarios**: source DOB correction and real stale
  revision handling at 1280 px and 390 px, plus the existing data-quality
  inspection test. These exercise real PostgreSQL-backed API writes, future-date
  rejection, retained error input, correction persistence, refreshed findings,
  private payload boundaries and responsive width. The final rerun also reported
  no unexpected page errors or failed scoped private requests. The fixture API used normal
  permissions without the optional payroll/case fixture grants.
- The built-in browser host reported unavailable. Native Chrome Computer Use
  then exercised synthetic HR sign-in, restricted findings, employee inspection,
  source DOB save, revision advance, disappearance of the finding, decrement of
  its aggregate count and private-vault reload. Its test tab was closed afterward.
- `graphify query` ran before source tracing, and the AST-only `graphify update .`
  passed after code changes. `git diff --check` passed. Local test receipts are
  `/private/tmp/garr50-ce03-regression-final.xml` and
  `/private/tmp/garr50-ce03-browser.xml`; these are local verification, not hosted
  CI, release qualification or a production receipt.

**Live gates — CE-03 remains Partially Verified overall:**

1. **BLOCKED_AUTHORIZATION:** No authorization was supplied for a live employee
   data audit, restricted owner-record inspection or live profile corrections.
   Live counts and owner dispositions were not obtained.
2. **Pending HR source roster and owner review:** HR must provide its verified
   source roster and private source evidence for DOB and continuous-service,
   separation and rehire history. Named owners must review the findings and
   corrections, with independent decisions wherever the existing workflow
   requires them. Synthetic records are not live evidence or HR acceptance.

Work remains uncommitted on the original local `main`. No commit, push, branch,
worktree, deployment, production mutation, external mail or destructive cleanup
was performed. Test email destinations were restricted to an unused loopback
port, and `LOG_PURGE_ENABLED=false` was retained.

The final CE-03-only rerun passed **20 tests** in 6.33 seconds after bounding
the pagination regression to two representative pages. The task-owned API and
frontend preview processes were stopped after verification. The dedicated local
databases `garrison_ce03_synthetic_20261127_01` and
`garrison_browser_test_ce03_20261127_01` contain only synthetic verification data
and were retained without destructive cleanup. There are no pending test runs.

## GARR-51 CFG-01 local execution (2026-11-27)

**Disposition: `BLOCKED_POLICY`.** No HR-approved, versioned second-year annual
bracket table was found in the authorized repository sources inspected. The
missing inputs are the exact complete 366-date table with 4–14 day values,
its approved source reference/revision and inclusive effective window, and an
independent policy decision. No company figures were inferred from the range,
service-year conventions or synthetic fixtures. Actual annual policy activation
and posting remain disabled for this task; no actual policy was proposed,
approved, activated or posted, and the scheduler configuration was not changed.
No live employee or policy database was inspected, so this is not a production
state attestation.

### Preflight and preserved work

- Scope is **CFG-01 only**. The other 59 finding dispositions in the historical
  register were not re-adjudicated. CE-02/03 and peer changes were preserved.
- Existing local branch `main`, HEAD and local `origin/main` were
  `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Read-only GitHub connector
  retrieval of `main` confirmed that same remote SHA; direct `git ls-remote`
  could not resolve the GitHub hostname in the shell sandbox. The supplied
  `7203f00f0bf504d563d63b6090c848b8da51a5e0` reference is an ancestor, ten
  commits behind this inspected successor. No fetch, branch or commit was made.
- The actual single Alembic source head was `202605310116`, rather than the
  supplied historical `202605310114`. This change needs no schema migration,
  route/schema change or contract regeneration. Existing peer contract changes
  remain intact and passed freshness checks.
- Preflight had these 13 dirty/untracked peer files, captured before editing:
  `backend/app/api/v1/hr.py`, `backend/app/schemas/hr.py`,
  `backend/app/services/hr_service.py`, `backend/tests/test_dashboard.py`,
  `backend/tests/test_hr_employee_data_quality.py`, `docs/HR_COMPLETION_LEDGER.md`,
  `docs/HR_WORKFORCE.md`, `docs/openapi.json`, `frontend/e2e/hr-dropdowns.e2e.ts`,
  `frontend/e2e/hr-data-quality.e2e.ts`, `frontend/src/api/client.test.ts`,
  `frontend/src/api/schema.d.ts`, and `frontend/src/pages/hr/HRWorkspacePage.tsx`.
  The two shared guides receive only the CFG-01 entry/activation guidance below;
  their pre-existing CE-02/03 content is retained.

### Authorized evidence search and input register

Graphify query ran before tracing the executable schema, service, accrual and
review UI. Local tracked source/doc searches, the relevant Git history and
read-only default-branch GitHub searches for `second_year_brackets` and
`second-year` found contracts, conventions, synthetic fixtures and outstanding
policy records. They did not find a versioned HR-approved table or decision.
The restricted staff appendix and real employee records were not opened.

Inspected source references pinned to the verified successor:

- [Existing 366-date validator and source contract](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/schemas/hr.py)
  specify inputs and validation, not approved company entitlements.
- [Accrual lookup](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/services/hr_leave_accrual.py)
  reads the exact selected bracket; it supplies no company table.
- [Existing synthetic profile regressions](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/tests/test_hr_leave_accrual.py)
  explicitly identify their values as fixtures, not company policy.
- [HR activation guidance](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/HR_WORKFORCE.md),
  [D13 business decision](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/BUSINESS-ROLE-DECISIONS.md)
  and the [prior CFG-01 disposition](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/HR_COMPLETION_LEDGER.md)
  record the missing HR inputs; documentation statements are not approval receipts.

| Input | Owner / required source | Current evidence and disposition |
| --- | --- | --- |
| Exact bracket table | HR policy owner; approved coverage of all 366 month/day values with exact decimal days | Absent. `BLOCKED_POLICY`; no interpolation or fixture promotion. |
| Source reference and revision | HR policy owner; controlled approved policy reference including its revision in existing `source_reference` | Absent. No source identity or revision fabricated. |
| Inclusive effective window | HR policy owner; approved `effective_from` and `effective_to` | Absent. No company dates selected. |
| Independent decision | Different eligible HR Manager through `POST /api/v1/hr/leave/policies/{policy_id}/decision` | No actual proposal, named reviewer or decision receipt supplied. No actual decision made. |
| Technical readiness | Existing schema/lookup, independent review, inactive type and accrual controls | Locally verified with synthetic data after the fixes below. Technical validity does not establish HR approval. |
| Affected findings | CFG-01; downstream CFG-09 and OPS-06 activation dependencies | CFG-01 remains `BLOCKED_POLICY`; downstream activation dependencies remain open. CFG-02–08 approvals are not implied. |

The smallest remaining owner action is to make the controlled HR-approved table,
source revision and effective window available in an authorized repository
source, then have a different eligible HR Manager review the exact proposal
through the existing workflow. Separate activation authorization and the other
managed-policy prerequisites still apply. This task grants neither authority.

### Changes and executed verification

**Verified for the local CFG-01 validation/review/display scope; the finding
remains `BLOCKED_POLICY`.** The existing exact bracket validator and lookup were
retained. Five initial synthetic stored-draft regressions reproduced approval of
incomplete/overlapping/duplicate calendars and missing source evidence. Creation
validated rules, but review checked only fixed entitlement settings.
[The workforce service](../backend/app/services/hr_workforce_service.py) now
reuses `_validate_managed_policy` under the existing leave-type decision lock
before activation, retaining the paid-type, independent-maker, effective-window,
overlap and transaction controls. Invalid rules return the existing
`LEAVE_POLICY_CONFIGURATION_INCOMPLETE` (409), leaving the draft/type inactive
with no approval audit or entitlement posting.

Two initial rendering regressions reproduced that proposed rules were omitted
from review. [The policy panel](../frontend/src/pages/hr/HRLeavePolicies.tsx)
now displays the source/revision, exact inclusive bracket endpoints, decimal days
and seven-day-block basis before decision controls. The mobile scenario found
that a long leave-type option widened the grid. The policy form now constrains
its native selectors and grid column, and long source references can wrap.
Generic policies retain their existing review path; no values are prefilled.

- New [backend regressions](../backend/tests/test_hr_leave_policy_brackets.py)
  cover all 366 lookup dates, February 29, inclusive boundaries, wrapped ranges,
  366 singleton brackets, gaps/overlap/duplicate dates, invalid endpoints,
  4–14 limits/precision, missing/blank source references, effective windows,
  immediate/self/repeated decision denial, stored-rule revalidation, rejection
  and inactive preview/apply refusal. All values and actors are synthetic.
- Final focused backend cohort: **155 passed, zero failures/errors/skips** in
  **75.76 seconds**. This includes the new module, existing accrual/action/CLI
  tests, authorization matrix, OpenAPI contract and existing leave-ledger
  self-approval/reversal test. Fresh dedicated PostgreSQL 19 databases upgraded
  to `202605310116`; no shared database was reset or cleaned.
- Backend Ruff, Mypy (**469 source files**), OpenAPI freshness and single-head
  checks passed. Frontend ESLint, API-type freshness, **91 unit tests**, browser
  TypeScript compilation and production build passed using installed Node 24.
  The existing large-bundle build warning remains.
- Chrome automation passed **2 scenarios** at **1280 px and 390 px**, exercising
  normal synthetic sign-in, missing-February-29 rejection with retained input,
  corrected draft submission, maker exclusion, independent source/window/exact
  bracket inspection and reasoned rejection. Rejected types stayed inactive.
  The final run observed no page errors, failed scoped policy requests or
  horizontal overflow. The fixture API used normal role permissions without
  payroll/case fixture grants. Review itself posted no entitlement.
- The built-in browser host was unavailable. Native Chrome Computer Use was
  interrupted by user activity before a test tab could be opened; no manual
  workflow completion is claimed. The completed UI evidence is the attributable
  Chrome automation above.
- Local receipts: `/private/tmp/garr51-cfg01-backend.xml`,
  `/private/tmp/garr51-cfg01-browser.xml`, and synthetic review screenshots
  `/private/tmp/garr51-cfg01-review-1280.png` and
  `/private/tmp/garr51-cfg01-review-390.png`. These establish neither hosted CI
  nor production readback, email delivery, policy acceptance or live activation.

All changes remain local and uncommitted on the original `main`. No real
employee data, external messages, commits, branches, pushes, deployments,
production policy decisions or destructive cleanup were used. Mail destinations
were restricted to an unused loopback port, the test scheduler allowlist stayed
empty and `LOG_PURGE_ENABLED=false` was retained.

Final `graphify update .`, `git diff --check` and all 77 relative documentation
link/anchor checks passed. Preservation checks confirmed all 13 pre-existing
peer files, with only the CFG-01 row/addition in the shared ledger and the
CFG-01 insertion in the HR guide. Both task-owned preview processes were stopped;
there are no pending runs. The initial reproduction database
`garrison_cfg01_synthetic_20261127_01`, clean final database
`garrison_cfg01_synthetic_20261127_02` and browser database
`garrison_browser_test_cfg01_20261127_01` were retained without cleanup. All
contain synthetic verification data only. Final local and remote `main` remained
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`; schema head remained `202605310116`.

## GARR-52 CFG-02 local execution (2026-11-27)

**Disposition: `BLOCKED_POLICY`.** No written HR approval choosing calendar-year
or completed-anniversary-year leave bands was located in the authorized
repository sources inspected. The existing `calendar_join_year` behavior is
preserved. No policy was proposed, approved or activated, no scheduler setting
was changed, and no ledger entry was posted, including in a test database.
The new tests use in-memory objects and a session double with write assertions.

### Preflight and scope

- Existing local `main`, HEAD, local `origin/main` and the read-only GitHub
  connector's current remote `main` lookup matched
  [`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`](https://github.com/nirzaf/garrison-investments/commit/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f).
  The supplied `7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor, ten
  commits behind. Shell `git ls-remote` failed DNS resolution; the authorized
  read-only connector supplied the remote verification. No fetch was performed.
- The actual single Alembic source head is `202605310116`, rather than the
  historical reference's `202605310114`. This evidence-only change adds no
  migration, runtime behavior, API field or generated contract.
- The 60 finding IDs remain present in the existing register. Only CFG-02 is
  reassessed here; the other 59 dispositions, including CFG-01, are retained.
- The 18 starting dirty/untracked peer files were captured before editing:
  `backend/app/api/v1/hr.py`, `backend/app/schemas/hr.py`,
  `backend/app/services/hr_service.py`, `backend/app/services/hr_workforce_service.py`,
  `backend/tests/test_dashboard.py`, `backend/tests/test_hr_employee_data_quality.py`,
  `backend/tests/test_hr_leave_policy_brackets.py`, `docs/HR_COMPLETION_LEDGER.md`,
  `docs/HR_WORKFORCE.md`, `docs/openapi.json`, `frontend/e2e/hr-dropdowns.e2e.ts`,
  `frontend/e2e/hr-data-quality.e2e.ts`, `frontend/e2e/hr-leave-policy.e2e.ts`,
  `frontend/src/api/client.test.ts`, `frontend/src/api/schema.d.ts`,
  `frontend/src/pages/hr/HRLeavePolicies.tsx`,
  `frontend/src/pages/hr/HRLeavePolicies.test.tsx` and
  `frontend/src/pages/hr/HRWorkspacePage.tsx`. Only this ledger's CFG-02 row and
  appended execution record are changed among those files. The task adds
  [`test_hr_leave_year_basis.py`](../backend/tests/test_hr_leave_year_basis.py).

### Authorized source search and required input

Graphify query preceded implementation tracing. Local source/document searches,
the relevant Git history and read-only remote code searches for
`calendar_join_year`, `calendar-year` and `anniversary-year` found conventions,
synthetic fixtures and outstanding input records; none supplied the required
HR-approved year-basis decision. No restricted staff appendix, employee record,
live database, email or external issue discussion was accessed.

Sources pinned to the inspected successor:

- [Managed rules contract](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/schemas/hr.py):
  `_ManagedLeaveRules.calendar_year_basis` accepts only `calendar_join_year`.
- [Accrual and receipt implementation](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/services/hr_leave_accrual.py):
  service band is `leave_year - service_start.year + 1`; annual and later-year
  casual credits are due January 1. An existing receipt is returned before
  current policy selection or recalculation. These are implementation evidence.
- [HR guide](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/HR_WORKFORCE.md)
  and [completion register](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/HR_COMPLETION_LEDGER.md)
  describe behavior and outstanding confirmation, not HR approval receipts.
  [D13](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/BUSINESS-ROLE-DECISIONS.md)
  records supervisor/fallback, notification and celebration requirements; it
  does not approve the leave year basis.

| Required input | Owner / reviewer | Evidence and readiness |
| --- | --- | --- |
| Written year-basis choice for managed annual and casual leave | HR policy owner; named approver not supplied | Missing. Explicitly choose calendar join year or completed anniversary year, and specify service-band transitions and credit due dates. `BLOCKED_POLICY`. |
| Controlled source reference/revision and inclusive effective window | HR policy owner | Missing. Supply the approved document/decision reference, revision, `effective_from` and `effective_to`; no dates or approvals are inferred. |
| Matching approved boundary examples | HR policy owner, independently reviewed | Missing. Include January 31 and December 31 hires across December 31/January 1 and before/on their anniversaries, with first/second/third-year annual entitlement and casual completed-month/later-year due amounts. Actual second-year amounts require the separately blocked CFG-01 table. Confirm leap-day/month-clamping handling without treating these tests as CFG-03 approval. |
| Independent review | A different eligible HR Manager through the existing policy decision workflow | No named reviewer or actual decision receipt supplied. Synthetic validation is not an approval. |
| Technical readiness / affected findings | Local engineering evidence; CFG-02, downstream CFG-09 and OPS-06 | Existing v1 convention and receipt preservation are locally verified. Activation stays pending. A different approved basis requires a new versioned profile and fresh policy/baseline previews; do not relabel v1 or reinterpret posted receipts. No other finding is closed. |

### Observed synthetic boundaries and verification

The amounts below are test fixtures, **not approved company entitlements**.
The synthetic annual table covers January 1–November 30 with 8.50 and December
1–31 with 4.25, solely to distinguish exact bracket selection at the boundaries.

| Synthetic service start | Evaluation date | Service band | Annual preview | Casual preview |
| --- | --- | --- | --- | --- |
| 2025-01-31 | 2025-12-31 | 1 | 0.00, not due | December completed-month credit: 0.50, due December 31 |
| 2025-01-31 | 2026-01-01 | 2 | 8.50, due January 1 | 7.00, due January 1 |
| 2025-12-31 | 2025-12-31 | 1 | 0.00, not due | 0.00; no completed service month in the join year |
| 2025-12-31 | 2026-01-01 | 2 | 4.25, due January 1, one day after joining | 7.00, due January 1 |
| Either 2025 hire above | 2027-01-01 | 3 | 14.00, due January 1 | 7.00, due January 1 |

**Verified for local convention evidence; CFG-02 remains `BLOCKED_POLICY`:**

- The new module passed **37 cases** covering the table, unchanged bands
  immediately before/on anniversaries, January 1 hires, February 29 starts,
  February 28/29 completed-month clamping and restoration of the original day
  in March. Later service years produce no extra monthly casual credit.
  Focused command from `backend/`:
  `.venv/bin/pytest -q -rs tests/test_hr_leave_year_basis.py`.
- Both managed v1 schemas and stored-policy validation reject an omitted or
  anniversary-year basis. Read-only receipt tests preserve the recorded amount,
  policy ID, due date, period, ledger reference and digest without invoking
  current managed-rule recalculation.
- The final focused cohort passed **62 tests, zero failures and zero skips**
  in 1.32 seconds: the 37 new cases, five existing non-database accrual tests
  and 20 existing CFG-01 bracket cases. The configured database endpoint was an
  unused loopback port; no database, worker, browser or mail service was used.
  Receipt: `/private/tmp/garr52_cfg02_82rchoqm/focused-regression.xml`.
- Backend Ruff and Mypy passed (**470 source files**). OpenAPI freshness and
  the single Alembic head were checked without regenerating peer contracts.
  UI/browser and PostgreSQL integration checks were not required for these
  test/documentation-only changes; no interactive verification is claimed.
- AST-only `graphify update .`, `git diff --check` and both added relative
  link/anchor checks passed. SHA-256 checks confirm the other 17 starting peer
  files are byte-for-byte unchanged. Reconstructing the ledger without this
  CFG-02 row/update reproduces its initial contents, including CFG-01. The
  scoped register check confirms all 60 IDs and the unchanged 59 other rows.
  Preflight snapshots and the preservation receipt are retained locally under
  `/private/tmp/garr52_cfg02_82rchoqm/`; there are no pending runs or task-owned
  services.

Work remains uncommitted on the original local `main`. There was no production
access, external message, commit, branch/worktree creation, push, deployment,
policy activation, ledger posting or destructive operation. The existing
`LOG_PURGE_ENABLED=false` setting was retained. To unblock CFG-02, provide the
versioned HR decision, effective window, named independent reviewer and approved
boundary examples listed above; no engineering default substitutes for them.

## GARR-53 CFG-03 local execution (2026-11-27)

**Scope:** CFG-03 only, on the existing local `main`; no other finding is
closed or reclassified. The register contains all 60 finding IDs. The other
59 rows and the CE/CFG peer work are preserved.

### Inspected revision and workspace

- Local `main`, cached `origin/main` and the authenticated read-only GitHub
  `main` lookup resolve to
  [`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`](https://github.com/nirzaf/garrison-investments/commit/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f).
  This succeeds the supplied
  [`7203f00f0bf504d563d63b6090c848b8da51a5e0`](https://github.com/nirzaf/garrison-investments/commit/7203f00f0bf504d563d63b6090c848b8da51a5e0)
  baseline. The actual single repository Alembic head is `202605310116`,
  rather than the reference baseline's `202605310114`. No migration is added.
  Direct Git remote lookup failed DNS resolution; the authorized GitHub
  connector established the matching current remote revision.
- Before editing, 19 paths were already dirty: `backend/app/api/v1/hr.py`,
  `backend/app/schemas/hr.py`, `backend/app/services/hr_service.py`,
  `backend/app/services/hr_workforce_service.py`, `backend/tests/test_dashboard.py`,
  `docs/HR_COMPLETION_LEDGER.md`, `docs/HR_WORKFORCE.md`, `docs/openapi.json`,
  `frontend/e2e/hr-dropdowns.e2e.ts`, `frontend/src/api/client.test.ts`,
  `frontend/src/api/schema.d.ts`, `frontend/src/pages/hr/HRLeavePolicies.tsx`,
  `frontend/src/pages/hr/HRWorkspacePage.tsx`,
  `backend/tests/test_hr_employee_data_quality.py`,
  `backend/tests/test_hr_leave_policy_brackets.py`,
  `backend/tests/test_hr_leave_year_basis.py`,
  `frontend/e2e/hr-data-quality.e2e.ts`, `frontend/e2e/hr-leave-policy.e2e.ts`
  and `frontend/src/pages/hr/HRLeavePolicies.test.tsx`. The final six were
  untracked. Preflight bytes, SHA-256 manifest and the initial diff are kept
  under `/private/tmp/garr53_cfg03_fulmd131/`.
- Repository instructions, the documentation map, both architecture guides,
  beta policy and relevant operations/verification procedures were inspected.
  A scoped Graphify query preceded implementation tracing. Local source,
  decision records and relevant Git history were searched; read-only remote
  code search for `clamp_from_original_start` returned the rules schema and
  synthetic tests, not an HR approval.

### Authority and missing policy input

Implementation evidence pinned to the inspected successor:

- [Managed rules contract](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/schemas/hr.py):
  both v1 profiles require `current_continuous_employment_only`,
  `current_period_only` and `clamp_from_original_start`. Omitting or replacing
  these literals is rejected; the existing profile is not silently relabelled.
- [Period storage](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/models/hr.py)
  and [reviewed rehire workflow](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/services/hr_service.py):
  `HrEmploymentPeriod` retains separate periods; rehire starts after the
  prior last working day, changes the current join date and records category
  history. Prior periods are retained rather than summed into current service.
- [Accrual implementation](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/backend/app/services/hr_leave_accrual.py)
  implements original-start month clamping, current-period service bands and
  dated category lookup. [D13](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/BUSINESS-ROLE-DECISIONS.md)
  does not approve these service conventions. Existing guide prose, code and
  test fixtures establish implementation lineage, not HR acceptance.

| Required input | Owner / reviewer | Evidence and readiness |
| --- | --- | --- |
| Written continuous-service, rehire-reset and completed-month decision | HR policy owner; named owner not supplied | Missing. Confirm current-period-only service and original-start clamping, or supply different rules as a new reviewed version. `BLOCKED_POLICY`. |
| Controlled source reference/revision and inclusive effective window | HR policy owner | No approved document revision, `effective_from` or `effective_to` supplied. No business date or approval is invented. |
| Verified effective employment start and unambiguous period/category evidence | HR records owner | Approved source roster and underlying records were not supplied or accessed. Known dates must agree with the current profile and periods; missing starts, overlaps and conflicting current periods remain unresolved. Actual employee readiness is unverified. |
| Approved examples and independent decision | A different eligible HR Manager through the existing review workflow; named reviewer not supplied | Missing examples for January 31, February 29, mid-year hire, termination and same-day/next-day rehire. Synthetic outcomes below are not sign-off. |
| Technical readiness and dependencies | Local engineering; CFG-03, downstream CFG-09 / OPS-06 | Focused synthetic coverage and fail-closed checks are locally verified. Company policy and scheduled accrual activation stay disabled pending approved inputs. CFG-01/02 and other findings retain their own gates. |

No private employee record, source roster, restricted staff appendix, live
policy database, email or external issue discussion was accessed. HR
confirmation could not be obtained through the authorized repository sources;
this task authorizes no external message or production access.

### Proven gaps and local changes

[`hr_leave_accrual.py`](../backend/app/services/hr_leave_accrual.py) now rejects
missing/mismatched profile starts, unknown historical starts, reversed periods
and inclusive overlaps, in addition to the existing checks for missing or
multiple open periods, future starts, status and termination. Seven new regression
cases failed before this change. A valid first employment can still use its
recorded profile start when no period rows exist; actual source verification
remains HR's responsibility. No date is inferred from a different period.

PostgreSQL then reproduced a second gap: a complete mid-year rehire could read
January's category or terminated status from its previous employment, blocking
the expected zero first-year annual credit or no-credit hiring month. Managed
category lookups now begin at the later of the evaluated date and the verified
current start. The same boundary is applied to baseline, entitlement and annual-
block projections in
[`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py).
The failing projection regression was reproduced before those changes. Existing
recorded category transitions within current service remain date-sensitive.

The existing payroll/employee/policy lock order and queries are retained; no
additional lock, writer, permission, policy version, ledger, rate or API field
is introduced. The approved-policy mechanism and exact bracket table remain
unchanged. Existing receipts are read as recorded; different approved service
rules require a new version and fresh reviewed previews, never historical
ledger reinterpretation. No schema or generated-contract change was needed.

### Synthetic boundaries and verification

All dates and amounts here are synthetic test fixtures, not employee data or
approved company entitlements.

| Boundary | Observed local convention |
| --- | --- |
| January 31 start | First completed month is February 28 in 2025 or February 29 in 2024; the next offset is March 31, with no drift to March 28/29. |
| February 29 start | March 29 is the first completed month. Date arithmetic clamps the 12-month offset to February 28 in a non-leap year and restores March 29 at offset 13; later-year casual credits still follow the existing January 1 rule. |
| July 15 hire | No credit in the hiring month or before August 15; August 15 is due 0.50 casual day. Annual entitlement is 0.00 in this configured service year. |
| July 15 rehire after a January 31 prior start | Uses July 15 as the new start, with the same first-year zero annual / completed-month casual results. Previous service is not combined. Dated category history selects the current period; future category changes are not applied early. |
| Prior period ends July 14 / July 15 / July 16 | July 15 rehire is accepted only after the July 14 end. Same-day and overlapping periods remain unresolved. A valid one-day historical period is retained. |
| Termination August 16 / August 15 / August 14, evaluated August 15 | The future termination remains eligible under the existing implementation; termination on or before the evaluation date is rejected. This preserves the existing convention and is not HR acceptance of it. |
| Missing start, profile mismatch, no/multiple open periods, unknown prior start, overlap or reversed period | Reject with 409 `LEAVE_ACCRUAL_EMPLOYMENT_PERIOD`; dependent entitlement projection is `unverified`, with no accrual or ledger write. Future starts and ineligible employment states are also rejected. |

- **Verified for the local technical scope:** the final focused cohort passed
  **149 tests, zero failures and zero skips** in 91.75 seconds on a fresh,
  dedicated local PostgreSQL database, `garrison_cfg03_final_test_fulmd131`,
  upgraded from empty to the existing head `202605310116`. No schema change
  was made. The one warning is Pytest's existing already-imported `anyio`
  assertion-rewrite warning from the local runner.
- [`test_hr_leave_service_periods.py`](../backend/tests/test_hr_leave_service_periods.py)
  adds **64 cases**, including seven PostgreSQL cases. They cover the table,
  v1 rule omission/replacement denial, dated category changes, zero first-year
  rehire credits, baseline-not-required handling and annual-block applicability.
  PostgreSQL fixtures roll back and assert zero employee-scoped accrual and
  ledger entries. The cohort also ran the existing CFG-02 year-basis tests
  (37), CFG-01 bracket/review tests (29), accrual/reconciliation/rollover tests
  (12), leave CLI tests (5) and OpenAPI contract tests (2).
- The initial seven failing ambiguity cases, the subsequent two PostgreSQL
  rehire-preview failures and the dependent projection failure were captured
  before their respective fixes. An early cohort attempt hit the CFG-01
  fixture's synthetic-database-name guard. Reusing a previously populated
  synthetic database later hit the existing calendar-overlap guard. Neither
  guard was changed or bypassed; the final fresh-database run passed.
- Backend `ruff check .` and `mypy .` passed (**471 source files**). OpenAPI
  freshness and generated frontend contract checks were run without
  regenerating or altering peer contracts. No UI was changed; browser and
  Computer Use verification were not required and are not claimed.
- AST-only `graphify update .` passed. Graphify skipped only the optional HTML
  visualization because its node limit was exceeded; the code graph and report
  were updated. Generated graph artifacts are excluded from the task diff.
- The final JUnit receipt is
  `/private/tmp/garr53_cfg03_fulmd131/focused-regression.xml`; the local runner,
  failed reproductions, migration log and preservation receipt are kept in
  that same checkpoint. Email delivery was mocked, Celery used an in-memory
  broker, and scheduled leave policy selection remained empty. No worker,
  beat or browser service was started. The synthetic databases are retained;
  no database, container, volume or audit data was deleted.
- `git diff --check` and all five added relative links/anchors passed. SHA-256
  checks preserve 16 other starting peer files byte-for-byte. Removing only
  this task's additions from the three shared files reproduces their preflight
  bytes, including CE-03 and CFG-01/02. The 60 distinct finding IDs and the
  other 59 register rows are unchanged; seven older HR rows elsewhere in the
  document also remain intact. A final authenticated remote read still matches
  the original local `main` SHA. There are no pending runs or task-owned services.

**CFG-03 status: `BLOCKED_POLICY`.** Local technical gaps are verified as
corrected; business acceptance and actual employee readiness remain unverified.
The smallest unblock is the HR-owned versioned convention decision, inclusive
effective window, named independent reviewer, approved boundary examples and
verified current/prior employment-period and category records listed above.
Different approved rules must use a new reviewed version without rewriting
posted history. No company policy, scheduler, live balance or employee record
was activated or changed. Work remains uncommitted on the original local
`main`; there was no production access, external message, commit, push,
deployment, branch/worktree creation or destructive operation.
`LOG_PURGE_ENABLED=false` is preserved.

## GARR-54 CFG-04 local execution (2026-11-28)

### Scope and starting state

This execution covers **CFG-04 only** on the existing local `main`, with no
commit, branch/worktree creation, push, deployment, production access, real
employee data, external communication or actual policy activation. The other
59 finding rows retain their previous dispositions; the 60-ID register is not
a claim that this task implements or accepts those other findings.

Local `HEAD`, local `origin/main` and the authenticated remote `main` read all
matched [`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`](https://github.com/nirzaf/garrison-investments/commit/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f).
The supplied `7203f00f0bf504d563d63b6090c848b8da51a5e0` baseline is an ancestor.
The actual single repository Alembic head is `202605310116`, succeeding the
prompt's reference head `202605310114`. No migration or API/schema change was
needed. The pre-edit checkpoint is `/private/tmp/garr54_cfg04_90u5xler`, including
the original tracked diff, status, file copies and SHA-256 manifest.

The starting worktree already contained these 21 changed/untracked peer files:

```text
backend/app/api/v1/hr.py
backend/app/schemas/hr.py
backend/app/services/hr_leave_accrual.py
backend/app/services/hr_service.py
backend/app/services/hr_workforce_service.py
backend/tests/test_dashboard.py
backend/tests/test_hr_employee_data_quality.py
backend/tests/test_hr_leave_policy_brackets.py
backend/tests/test_hr_leave_service_periods.py
backend/tests/test_hr_leave_year_basis.py
docs/HR_COMPLETION_LEDGER.md
docs/HR_WORKFORCE.md
docs/openapi.json
frontend/e2e/hr-data-quality.e2e.ts
frontend/e2e/hr-dropdowns.e2e.ts
frontend/e2e/hr-leave-policy.e2e.ts
frontend/src/api/client.test.ts
frontend/src/api/schema.d.ts
frontend/src/pages/hr/HRLeavePolicies.test.tsx
frontend/src/pages/hr/HRLeavePolicies.tsx
frontend/src/pages/hr/HRWorkspacePage.tsx
```

### Approved-input search and independent gates

Read repository instructions, documentation map, system/backend architecture,
beta policy and the relevant operations/verification guidance. Graphify queries
included `_annual_block_status`; the actual service, rollover, schemas, policy
review and existing tests were inspected directly. The following are evidence
of the **missing decision**, not approval of either available basis:

- [Decision D13 at the inspected successor](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/BUSINESS-ROLE-DECISIONS.md#decision-register)
  requires reviewed HR values for the block basis and supplies no selection or
  closure-exception authority.
- [The HR guide at that successor](https://github.com/nirzaf/garrison-investments/blob/b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f/docs/HR_WORKFORCE.md)
  describes the two supported values and requires approval. The current local
  [finding register](#60-finding-implementation-closure-register--local-candidate) already
  records CFG-04 as blocked and LM-08/HR-02 as lacking exception policy.
- Scoped authenticated GitHub issue searches in `nirzaf/garrison-investments`
  for `CFG-04`, `GARR-54` and `"seven" "leave"` returned no matching issues.
  No external message was sent and no private employee/policy database or mail
  was accessed. No approved source was available in these inspected sources;
  this does not establish the absence of an HR document elsewhere.

| Input / affected findings | Input owner | Approved source / revision, effective date, reviewer | Technical readiness | Missing evidence / status |
| --- | --- | --- | --- | --- |
| `seven_day_block_basis` / CFG-04 | HR policy owner | None located; no approved effective window or named independent reviewer | Both supported values, validation and rollover assessment tested with synthetic fixtures | Versioned choice of `calendar_days` or `chargeable_workdays`, inclusive effective window, independent policy approval and matching approved examples: `BLOCKED_POLICY`. |
| Closure despite a genuinely unmet block / CFG-04; existing LM-08 and HR-02 dependencies unchanged | Policy owner and independently authorized exception reviewer named by an approved source | None located; no approved exception text, effective date or independent authority | Existing denial retained; no waiver workflow, authority grant or exception receipt added | Explicit permission to close with an unmet block, limits, effective window and named independent decision authority/reviewer: separately `BLOCKED_POLICY`. |

Synthetic source references and simulated approved-state fixtures below are
test inputs only. Neither is evidence of HR acceptance or permission to activate
a company policy. No role is assigned exception authority by inference.

### Confirmed gaps and local corrections

Only [`_annual_block_status`](../backend/app/services/hr_workforce_service.py)
changed in production code. Failing PostgreSQL reproductions were captured
before each correction:

1. A missing/unknown stored basis returned `outstanding`, implying a configured
   obligation. It now returns `unverified`, without selecting a default.
2. Selecting the first merged block let an earlier missing debit hide a later
   completed block, including adjacent requests. Merging a later future request
   also changed an already completed block back to `scheduled`. Assessment now
   first checks completed requests with matching debits, then evaluates the
   remaining scheduled/unverified evidence. Existing calendar/workday grouping
   rules are shared by both passes; repeated gap lookups are cached locally.
3. A `taken` row with the request reference but a different employee, leave type,
   year or debit amount incorrectly established a taken block. The existing
   ledger is now matched on all four dimensions and exact Decimal request units.

The initial four failures, expanded eight block/basis failures and eight debit
scope failures are retained in the checkpoint. There is no ledger repair,
historical request rewrite, new ledger, permission, policy value, exception,
writer or lock-order change. Existing payroll/employee/type locks and transaction
boundaries remain in place. Rollover reuses this assessment and still rejects
`outstanding`/`scheduled` with `LEAVE_ANNUAL_BLOCK_REQUIRED` and `unverified`
with `LEAVE_ANNUAL_BLOCK_UNVERIFIED`; a waiver is never marked as leave taken.

### Synthetic examples and executed verification

The example calendar is Monday–Friday with a synthetic holiday on **2025-01-08**.
All dates, identities, rules and amounts are synthetic, not company policy.

| Inclusive approved full-day request dates | Calendar-day assessment | Chargeable-workday assessment |
| --- | --- | --- |
| January 6–12 | Seven calendar days: qualifies | Four charged days: outstanding |
| January 6–14 | Nine calendar days: qualifies | Six charged days: outstanding |
| January 6–15 | Ten calendar days: qualifies | Seven charged days: qualifies |
| January 6–8 plus January 9–12 | Adjacent requests form seven calendar days | Four charged days: outstanding |
| January 9–10 plus January 13–17 | Weekend gap separates calendar intervals | Published nonworking weekend joins seven workdays |
| January 2–7 plus January 9–13 | Holiday gap separates calendar intervals | Published holiday joins seven workdays |
| January 2–7 plus January 10–15 | Neither interval reaches seven days | January 9 is an uncovered workday: no consecutive block |

The tests also verify morning/afternoon half-days are 0.50 units and do not
establish a full-day block; a half-day interrupts the full-workday sequence.
A one-day annual request remains valid. Completion requires the inclusive end
date to be before `business_today()`; future and ending-today blocks remain
scheduled. Missing frozen work dates, gap-calendar evidence or matching debit
stay unverified. Other employees, non-approved states and requests crossing the
year boundary do not satisfy this employee's block.

- **Verified local technical scope:** **196 passed, zero failures, zero skips**
  in 15.03 seconds. This includes all **47 new CFG-04 cases** in
  [`test_hr_annual_block_basis.py`](../backend/tests/test_hr_annual_block_basis.py),
  existing service-period/year-basis/bracket tests, accrual/reconciliation/legacy
  date-evidence/rollover tests, leave CLI tests and OpenAPI contract tests. The
  standalone CFG-04 run passed all 47; 31 unchanged-boundary cases also passed
  before the service fix. The only warning is the local runner's existing
  `anyio` assertion-rewrite warning.
- The dedicated database `garrison_cfg04_test_90u5xler` was created on local
  PostgreSQL 19 and upgraded from empty to `202605310116` using existing
  migrations. New database fixtures roll back and verify employee removal;
  assessment checks preserve ledger rows and assert no accrual/rollover receipt
  or session mutation. Rollover tests use previews only. Synthetic databases and
  existing services are retained; no data, volume or container was deleted.
- Backend `ruff check .`, `mypy .` (**472 source files**), OpenAPI freshness and
  frontend `npm run api:types:check` passed. Contracts were checked without
  regenerating or changing the peer's generated files. No UI change required
  browser or Computer Use verification; neither is claimed.
- Email was mocked, Celery used an in-memory broker/backend, the scheduled policy
  allowlist stayed empty, and `LOG_PURGE_ENABLED=false` was asserted. No worker,
  scheduler, application server or browser service was started for this task.
- AST-only `graphify update .` passed; optional HTML visualization was skipped
  because the existing graph exceeded its node limit. Generated graph artifacts
  are excluded from the task diff.
- `git diff --check` and all five added relative links/anchors passed. SHA-256
  comparison preserves 18 other starting peer files byte-for-byte; removing
  only this task's additions from the three shared files reproduces their
  checkpoint bytes exactly. All 60 register IDs remain present and the other
  59 rows are unchanged. The final authenticated remote read still matches
  local `main` at `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`.

JUnit receipts, before-fix failures, migration/Graphify logs and the local runner
are in `/private/tmp/garr54_cfg04_90u5xler`; the final cohort receipt is
`focused-regression.xml`. `preservation-receipt.json` records the preservation
checks, and `cfg04-only.diff` separates this task's changes from the peer work.
There are no pending runs or task-owned services.

**CFG-04 remains `BLOCKED_POLICY`; delivery status is `Partially Verified`.**
Local technical corrections and synthetic boundaries are verified. The smallest
unblock is the HR-owned versioned basis decision, effective window, independent
review and approved boundary examples. Closure-waiver activation additionally
requires its own explicit source policy and named independent authority. Those
inputs were not supplied or invented, and no actual policy or exception was
enabled. Work remains uncommitted on the original local `main`.

## GARR-55 CFG-05 local execution 2026-11-28

Scope is **CFG-05 only**. The other 59 finding-register rows and earlier
execution records remain context; this pass does not close those findings.

### Starting state and permitted sources

Work stayed on existing local `main` at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`, also the cached `origin/main` SHA.
The supplied `7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor, ten
commits behind this local tip. The actual single repository Alembic head is
`202605310116`; no migration was required or added.

The live remote SHA is **unverified in this pass**. The initial `git ls-remote`
failed on DNS; automatic approval review then rejected the network lookup as
outside the explicit no-contact/no-live-record boundary. No alternate connector,
browser, remote record or communication was used to bypass that rejection.

Before editing, the 22 existing dirty paths were checkpointed with SHA-256:

- Tracked: `backend/app/api/v1/hr.py`, `backend/app/schemas/hr.py`,
  `backend/app/services/hr_leave_accrual.py`, `backend/app/services/hr_service.py`,
  `backend/app/services/hr_workforce_service.py`, `backend/tests/test_dashboard.py`,
  `docs/HR_COMPLETION_LEDGER.md`, `docs/HR_WORKFORCE.md`, `docs/openapi.json`,
  `frontend/e2e/hr-dropdowns.e2e.ts`, `frontend/src/api/client.test.ts`,
  `frontend/src/api/schema.d.ts`, `frontend/src/pages/hr/HRLeavePolicies.tsx`,
  `frontend/src/pages/hr/HRWorkspacePage.tsx`.
- Untracked: `backend/tests/test_hr_annual_block_basis.py`,
  `backend/tests/test_hr_employee_data_quality.py`,
  `backend/tests/test_hr_leave_policy_brackets.py`,
  `backend/tests/test_hr_leave_service_periods.py`,
  `backend/tests/test_hr_leave_year_basis.py`, `frontend/e2e/hr-data-quality.e2e.ts`,
  `frontend/e2e/hr-leave-policy.e2e.ts`,
  `frontend/src/pages/hr/HRLeavePolicies.test.tsx`.

The prescribed Graphify query ran, but returned unrelated heuristic nodes;
the implementation was inspected directly. Searches covered tracked repository
sources and the exact `HEAD` versions, distinguishing pending-input records,
implementation conventions and synthetic fixtures from approved policy:

- [Business decision D13](BUSINESS-ROLE-DECISIONS.md) records the supervisor,
  fallback, notification and celebration requirements; it leaves additional
  leave rules pending.
- [Accepted scope](ACCEPTED_SCOPE.md) and the
  [HR guide](HR_WORKFORCE.md) say sick/maternity inputs remain to be supplied.
  Payroll references to unpaid quantities do not authorize eligibility,
  entitlements or deductions for an unpaid request category.
- The checked-in completion register records missing sick, maternity and unpaid
  inputs. Its LM-09/HR-03 references were context only. Test names, generic
  policy defaults and simulated approval metadata are not owner approval.

No approved source was located within these permitted sources. This does not
assert that an HR document cannot exist elsewhere; no employee roster, live
balance, email, issue discussion or statutory/legal source was consulted.

### Exact blocked policy decisions

| Category | Input owner | Approved source / revision | Effective dates | Independent reviewer / decision | Readiness and status |
| --- | --- | --- | --- | --- | --- |
| Sick | HR policy owner; named individual not supplied | None located | Neither start nor end supplied | No named reviewer or approval receipt supplied | Existing inactive proposal/review mechanism retained; all inputs below missing. `BLOCKED_POLICY`. |
| Maternity | HR policy owner; named individual not supplied | None located | Neither start nor end supplied | No named reviewer or approval receipt supplied | Existing inactive proposal/review mechanism retained; all inputs below missing. `BLOCKED_POLICY`. |
| Unpaid | HR policy owner; named individual not supplied | None located | Neither start nor end supplied | No named reviewer or approval receipt supplied | Existing inactive proposal/review mechanism retained; all inputs below missing. `BLOCKED_POLICY`. |

For **each category separately**, the missing decisions are:

1. Eligible employment categories/statuses, qualifying service or events,
   waiting periods, exclusions and the date on which eligibility is assessed.
2. Exact entitlement/allowance, its period or event basis, limits, accrual/reset
   and any approved proration or interaction with other allowances.
3. Paid, partially paid or unpaid treatment and any authorized payroll mapping.
   No rate, wage-deduction formula, recovery or rounding value is inferred from
   a category name or generic policy default.
4. Required evidence, document conditions/thresholds and submission timing,
   handled through existing authorized HR evidence access.
5. Whether half-days are permitted and any applicable limits or restrictions.
6. Expiry, reset/carry treatment and the applicable date boundaries.
7. A controlled owner/source reference and revision, inclusive effective window,
   named independent eligible reviewer and actual review receipt.

No actual proposals were entered, reviewed or activated without these inputs.
Future approved rules must first be checked against the existing generic-policy
fields; arbitrary additional eligibility, pay or expiry semantics are not claimed
to be implemented. The managed annual/casual profiles are not substitutes for
the missing category decisions. Affected finding: CFG-05; LM-09 and scheduler
activation dependencies remain context and were not closed here.

### Demonstrated technical gaps and smallest corrections

The corrected-fixture pre-fix cohort recorded **11 failures and 13 passes**:
six availability failures, four quote/submission failures and one legacy credit
gate failure. Earlier test-calendar and route-reason setup errors were corrected
before counting these as product reproductions; their logs are retained.

Only the policy lookup/selection paths in
[`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py)
changed in application code:

- Availability and request validation now share the dated approved-policy
  selection and existing managed-profile validator. A selected empty, unknown
  or incomplete managed profile is hidden from requestable types and rejected
  before quoting/submitting, using the existing 409
  `LEAVE_POLICY_CONFIGURATION_INCOMPLETE`. A lower-priority generic policy
  cannot conceal that failure. Paid managed profiles cannot configure an unpaid
  type. Date gaps retain `LEAVE_ACCRUAL_POLICY_PERIOD`.
- An applicable managed policy is recognized even on a legacy type whose
  `policy_required` flag is false, so final decisions still reach the existing
  `LEAVE_ENTITLEMENT_BASELINE_REQUIRED` reconciliation gate. Generic negative
  balance permission cannot skip it. Genuine generic types and policies for
  other employment categories retain existing behavior and precedence.

The lookup is batched across active types, without per-type database queries.
Existing payroll/employee locks, request revisions, transactions, ledger,
approved policy review and independent decision boundaries remain in place.
There is no new policy profile, default entitlement, permission, ledger,
deduction, scheduler, UI, schema or API field. Four existing mock policy rows in
[`test_hr.py`](../backend/tests/test_hr.py) now explicitly identify themselves
as generic with `entitlement_rules=None`. Prior shared-file work is retained.

### Executed evidence and delivery boundary

**Verified local technical scope:** **40 passed, zero failures, zero skips**
in 8.97 seconds. The only warning was the existing Celery `queue` deprecation.
The cohort contains **31 new synthetic tests** in
[`test_hr_additional_leave_gates.py`](../backend/tests/test_hr_additional_leave_gates.py),
two existing policy-window tests, five existing accrual/receipt tests and two
OpenAPI tests. The new module exercises:

- Sick, maternity and unpaid proposals staying inactive, unsupported profiles
  returning 422, worker policy writes returning 403, and unavailable types
  returning 404 for quotes/submissions while remaining visible to HR.
- Absent, draft, rejected, inactive, unreviewed, future, expired, foreign-category
  and gapped policy coverage; invalid managed profiles at current and selected
  dates; and no generic fallback for unknown employee eligibility.
- Both values of the legacy policy flag at the managed credit gate, exact
  unchanged request revision/status on denial, valid generic/category precedence,
  full-day/0.50 half-day quotes, and paid-profile/unpaid-type rejection.

API scenarios used authenticated synthetic actors through an in-process ASGI
client. No interactive browser or Computer Use verification is claimed; there
was no UI change. No successful approval/activation endpoint was called.
Stored approved-state fixtures simulate review metadata only and roll back.
Each test checks that denied/read-only operations add no request, ledger,
accrual, baseline, rollover, notification, outbox or approval-audit effects.

A new task-owned PostgreSQL **19.0** cluster was used, with a fresh final database
`garrison_cfg05_test_final` upgraded from empty to `202605310116`. Explicit outer
transaction rollback covers service commits that release test savepoints.
Final readback confirmed **zero** employees, leave types/policies/requests,
ledger entries, accrual/baseline/rollover receipts, notifications, outbox rows
and policy/request approval events. Only synthetic actors and request-audit
history persist in that disposable database. The scheduler allowlist was empty,
email dispatch was guarded, external service endpoints were disabled/unused,
and `LOG_PURGE_ENABLED=false` was asserted. The task-owned PostgreSQL process
was stopped; its databases and evidence are retained without deletion.

Backend `ruff check .`, `mypy .` (**473 source files**), OpenAPI freshness and
frontend `npm run api:types:check` passed. No contract regeneration was needed;
peer contract edits are unchanged. AST-only `graphify update .` passed;
generated graph artifacts are excluded from the task diff. Documentation links,
`git diff --check`, the 60-ID register and prior-work preservation were checked.

Receipts and the exact local runner are retained under
`/var/folders/wm/b2hv3nvj4_d9_bsm8m0098rh0000gn/T/garr55-cfg05-lzhruhdf`:
`focused-regression.xml`, `confirmed-reproduction.xml`,
`synthetic-state-receipt.json`, migration/static/Graphify logs,
`preservation-receipt.json` and `cfg05-only.diff`.

**CFG-05 remains `BLOCKED_POLICY`; delivery status is `Partially Verified`.**

## GARR-56 CFG-06 local execution 2026-11-28

Scope is **CFG-06 only**. The register retains its 60 unique finding IDs; other
findings and earlier execution records remain context and are not closed here.

### Starting state and authority

Work remained on the existing Mac `main` at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. A read-only `git ls-remote origin
refs/heads/main` verified that the live remote tip matched. The supplied
`7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor ten commits behind.
The actual single repository Alembic head is `202605310116`. No migration,
branch, commit, push, merge, release, deployment or actual policy activation
was performed.

Before edits, the 24 existing changed paths were checkpointed with hashes and
the tracked diff in `/tmp/garr56-cfg06-20261128/initial-state.json` and
`initial-tracked.diff`:

- Tracked: `backend/app/api/v1/hr.py`, `backend/app/schemas/hr.py`,
  `backend/app/services/hr_leave_accrual.py`, `backend/app/services/hr_service.py`,
  `backend/app/services/hr_workforce_service.py`, `backend/tests/test_dashboard.py`,
  `backend/tests/test_hr.py`, `docs/HR_COMPLETION_LEDGER.md`, `docs/HR_WORKFORCE.md`,
  `docs/openapi.json`, `frontend/e2e/hr-dropdowns.e2e.ts`,
  `frontend/src/api/client.test.ts`, `frontend/src/api/schema.d.ts`,
  `frontend/src/pages/hr/HRLeavePolicies.tsx`,
  `frontend/src/pages/hr/HRWorkspacePage.tsx`.
- Untracked: `backend/tests/test_hr_additional_leave_gates.py`,
  `backend/tests/test_hr_annual_block_basis.py`,
  `backend/tests/test_hr_employee_data_quality.py`,
  `backend/tests/test_hr_leave_policy_brackets.py`,
  `backend/tests/test_hr_leave_service_periods.py`,
  `backend/tests/test_hr_leave_year_basis.py`, `frontend/e2e/hr-data-quality.e2e.ts`,
  `frontend/e2e/hr-leave-policy.e2e.ts`,
  `frontend/src/pages/hr/HRLeavePolicies.test.tsx`.

Read the repository instructions, documentation map, architecture guides, beta
policy and applicable operations guidance. The prescribed Graphify query ran;
its heuristic results were insufficient, so the API, schemas, services, CLI,
models, revisions 113/114 and existing tests were traced directly. D13 in
[business-role decisions](BUSINESS-ROLE-DECISIONS.md) and the current HR register
leave opening balances pending HR data/review. Neither implementation defaults,
test fixtures nor prior execution claims supply an approved roster.

### Required inputs and application gates

| Dependency | Owner | Source/revision and effective date | Reviewer/authorization | Readiness and missing evidence |
| --- | --- | --- | --- | --- |
| Authoritative balance roster | HR balance owner; named individual not supplied | No approved restricted source/revision or as-of date supplied | No source review receipt supplied | `BLOCKED_POLICY`: verified employee UUID mapping, type/year, exact balances and recognized due dates are missing. Missing/duplicate/conflicting real-row counts are **not measured**, not zero. |
| Review and application | Authorized HR reconciliation operator; named individual not supplied | Must bind the same reviewed source and current business-date snapshot | No named reviewer or authority to stage/apply actual adjustments supplied | `BLOCKED_AUTHORIZATION`: preview/apply technical readiness does not authorize a real adjustment. |

Only repository authority and synthetic fixtures were inspected. No real
roster, live employee balance, external conversation or production resource was
read or changed. Keep eventual source rows, exceptions and review details in
restricted HR storage; publish only sanitized counts and opaque reconciliation
references. Reconcile existing approvals and ledger entries per employee/type/
year and approved policy version. Never infer an opening balance from an
entitlement, zero a population or replay recognized credits.

### Reproduced gaps and local corrections

The corrected initial pre-fix cohort produced **16 failures and 16 passes**:
service authorization, foreign-actor receipt replay and CLI readback failures.
Additional targeted checks reproduced **three failures and two passes** for
incomplete stored policy rules and cached employee/policy revisions. Initial
harness JSON/URL configuration and test-fixture history/status assumptions were
corrected before those reproductions were counted as product defects.

Only the baseline methods in
[`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py)
and the baseline command in
[`garrisonctl_hr.py`](../backend/scripts/garrisonctl_hr.py) changed:

- Baseline planning enforces the existing `hr:leave:approve` grant and rejects
  disabled/deleted actors at the service boundary. Existing API authentication
  and role grants remain authoritative.
- Apply refreshes employee, type and policy rows under the existing lock order
  before validating the complete managed policy and comparing the digest.
  Incomplete rules use the existing 409
  `LEAVE_POLICY_CONFIGURATION_INCOMPLETE`; changed plans retain
  `LEAVE_BASELINE_PREVIEW_CHANGED`.
- A saved-receipt retry requires both its original actor and digest. Concurrent
  same-actor retries return one receipt with one adjustment and one reconciliation
  audit event; conflicting rows retain `LEAVE_ENTITLEMENT_BASELINE_EXISTS`.
- CLI success requires a committed receipt and one matching balance readback
  for the exact UUID, type and year. Missing, duplicate, foreign, mismatched or
  unavailable readback cannot be reported as verified success.

The existing ledger, unique constraints, due-credit suppression, approved leave
history, atomic receipt/audit transaction and non-positive baseline adjustment
rule are retained. There is no importer, new permission, policy value, ledger,
scheduler change, API/schema change or generated-contract change.

### Executed verification and boundary

**Verified local technical scope: 63 passed, zero failures, zero skips** in
18.93 seconds across
[`test_hr_leave_baseline.py`](../backend/tests/test_hr_leave_baseline.py),
[`test_hr_leave_accrual.py`](../backend/tests/test_hr_leave_accrual.py),
[`test_garrisonctl_hr_leave.py`](../backend/tests/test_garrisonctl_hr_leave.py)
and [`test_openapi_contract.py`](../backend/tests/test_openapi_contract.py).
The only warning was the existing Celery `queue` deprecation.

Authenticated in-process ASGI requests and actual PostgreSQL transactions
exercised namesake UUID isolation, malformed/unknown identities, duplicate and
invalid due dates, source conflicts, stale ledger/employee/policy state,
same-session cached state, denied roles, inactive actors, policy gates,
current-date limits, concurrent retries, existing approved debits and exact
receipt/balance persistence. Annual recognized credits remain unposted.
First-year casual fixtures recognize February 28 and March 31 for a January 31
start while leaving an unrecognized April 30 credit actionable once. These are
synthetic convention checks, not approved company balance values or policies.
CLI mock transports cover successful readback and six failure variants.

Used a new task-owned loopback PostgreSQL **19.0** cluster and empty test database
upgraded to `202605310116`, plus task-owned Redis for existing test prerequisites.
Existing application services/databases were preserved. Fixtures are synthetic
and retained in the disposable database. The scheduler allowlist was empty,
`LOG_PURGE_ENABLED=false`, no worker/scheduler ran and no mail was delivered.
Final readback confirmed PostgreSQL 19.0, head `202605310116` and an empty
scheduler allowlist. Both task-owned test processes were stopped after saving
their synthetic data; no existing application process was stopped.
No interactive browser or Computer Use verification is claimed; no UI changed.

Backend Ruff, mypy (**474 source files**), OpenAPI freshness and frontend
`npm run api:types:check` passed. No contract regeneration was required.
AST-only Graphify update passed. All **120** relative documentation links and
anchors passed. Hash checks confirmed that 21 unrelated initial paths were
unchanged; the three shared files retain the earlier work with only the scoped
baseline/CFG-06 additions. The other 59 finding rows are unchanged.
Evidence is retained in `/tmp/garr56-cfg06-20261128/`: `verification.xml`,
`verification.log`, `confirmed-reproduction.xml`,
`policy-cache-reproduction.xml`, migration/static/Graphify logs,
`synthetic-state-receipt.json`, `test-service-stop-receipt.json`,
`preservation-receipt.json`, `cfg06-only.diff` and the initial workspace
checkpoint.

**CFG-06 remains `BLOCKED_AUTHORIZATION`; delivery status is `Partially Verified`.**
Actual roster reconciliation and HR acceptance remain unverified. The smallest
remaining external dependency is a versioned HR-approved restricted roster,
verified identity mapping and explicit authority for the named operator to
review/stage/apply its adjustments. This task supplies none of those approvals.
Local technical gates are verified; business policy acceptance and activation
are not. The smallest unblock is the separate approved input package for each
category described above. No values, approval, activation or statutory claim
was invented. Existing local `main` and prior work are preserved; there was no
branch/worktree creation, Git commit, push, deployment, production access,
external communication or data deletion. There are no pending runs or
task-owned services.

## GARR-57 CFG-07 local execution 2026-11-28

**Scope:** CFG-07 only, in the existing Mac `main`; the other 59 findings are
context. This is local implementation and synthetic verification, not approval
of an actual roster, account assignment or live mapping.

### Starting state and located workflows

- Local `main`, `HEAD` and cached `origin/main` were
  `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. A read-only GitHub branch metadata
  call independently confirmed the same current remote `main`. The reference
  `7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor; no Git fetch,
  checkout, branch, worktree or history operation was performed.
- The source Alembic head was the single `202605310116`, rather than reference
  head `202605310114`. No migration or database schema change was needed. Only a new,
  empty local synthetic test database was upgraded to the existing head.
- All 28 initial changed/untracked files were checkpointed before editing in
  `/private/tmp/garr57-cfg07-fn_85stz/manifest.json`, `initial.patch` and
  `original/`. That manifest records the actual paths and initial hashes.
  Shared-file changes were made on top of the preserved content.
- Read `AGENTS.md`, the documentation map, architecture guides, beta policy
  and applicable operations/verification guidance. The installed Graphify query
  for CFG-07 manager/account reconciliation ran before source tracing; its
  broad result was supplemented by the actual sources.
- Located the existing directory update and reviewed effective-dated employment
  changes in `hr_service.py`, account-link and three-party access handoff,
  the ten business roles and separate technical Super Admin catalogue,
  `users show`/`roles` readback, `hr workbook-reconcile`, HR leave request
  readback and the scoped supervisor leave queue. Workbook reconciliation
  prepares employee/access-request drafts; it does not supply an approved
  direct-manager roster. Existing final leave routing and LM-06 rerouting
  were retained, including their transaction/lock ordering.

### Reproduced gaps and narrow changes

The initial four synthetic regressions failed as expected: a proposed cycle
after more than 200 reporting links was accepted; there was no bounded
manager/account mapping review; a CLI manager update could succeed after an
unrelated revision increase; and an account-link response with no matching
linked user could be reported as successful.

- `hr_service.py` now follows reporting ancestry in one recursive SQL query,
  stopping on repeated nodes rather than accepting after a depth cutoff. This
  detects proposed cycles and already-cyclic ancestry, including new employee
  assignment. Existing reporting-line locks and `MANAGER_CYCLE_DETECTED` remain.
- The new read-only `GET /api/v1/hr/manager-account-review` and
  `hr employees manager-account-review` reuse sensitive employee permission.
  They return minimal existing mappings, current account roles, employee
  revisions, unresolved employee count and per-issue counts. A single SQL
  statement supplies counts and the stable page from the same snapshot.
  Pages are capped at 100; an optional employee UUID narrows readback.
  No email, name, employment date, medical/leave detail or compensation is
  returned. HR `no-store` and ordinary API read audits remain effective.
- Issues identify missing/ineligible managers, reporting cycles, missing,
  inactive or deleted accounts, unsupported roles, work-email identity
  mismatches and subject/pending-request-maker conflicts. A manager-free
  top-level position still needs HR explanation; the report never invents a
  manager or treats absence of findings as source approval. Temporarily absent
  supervisors and request-specific route currency remain the existing leave
  readback's responsibility.
- CLI manager updates verify the requested employee/manager after the write.
  Account linking validates the returned employee/user receipt and fails on
  malformed or foreign receipts. The director retains its existing permissions;
  persisted HR mapping inspection is a separate HR-authorized read. No new
  account/role mutation, import pipeline, permission or project grant was added.
- OpenAPI and generated TypeScript contracts were synchronized. Compared with
  the initial contract, only the new read endpoint and its two response schemas
  were added; all existing paths and schemas are unchanged. Owning HR and CLI
  guides describe the review and gates. No UI or policy activation was added.

### Executed evidence

**Verified local technical scope: 125 passed, zero failures, zero skips** in
34.94 seconds. This includes 63 new synthetic manager/account and CLI cases,
existing leave action/route/privacy cases, manager-change serialization and
reviewed application, independent account handoff, HR fallback eligibility,
CLI role catalogue/readback, and OpenAPI regression tests. The only test warning
was the existing Celery `queue` deprecation.

The tests use actual PostgreSQL 19.0 transactions and authenticated in-process
ASGI requests, plus mocked CLI transport. They cover all ten business manager
roles, separate technical/retired role denial, disabled/deleted HR actors,
missing/unlinked/inactive/deleted identities, manager/subject/maker conflicts,
self/cyclic/deep ancestry, pagination and empty counts, one-query report
execution, privacy and no HR domain writes, matching/mismatched/malformed
receipts, and unchanged project/advisory relationships. Existing LM-01/03/06
checks exercise representative direct-report routing and stale/current
reviewers. No interactive browser or Computer Use verification is claimed;
this change adds no UI.

Backend Ruff, mypy (476 files), OpenAPI freshness, frontend API type freshness
and production build passed. The existing frontend chunk-size warning remains.
All 124 relative documentation links and anchors passed.
AST-only Graphify update passed into the ignored local graph outputs. No
generated graph or build artifact is included in the candidate changes.

The isolated database is `garrison_cfg07_test_20261128_5891` on the existing
loopback synthetic PostgreSQL service, with a separate Redis test DB. No
existing database, service, network or volume was removed or stopped.
Outbound email was replaced with a test-only stub; no worker or scheduler
was launched. The advisory flags stayed false and `LOG_PURGE_ENABLED=false`.
Evidence is retained in `/private/tmp/garr57-cfg07-fn_85stz/`, including
`reproduction.xml`, `verification.xml`, `cfg07-only.diff`, the initial
checkpoint and `preservation-receipt.json`. The initial 19 unrelated paths
are unchanged; the nine shared files retain prior work with the scoped
CFG-07 additions. The other 59 finding rows are unchanged.

### Real-input and application gates

| Dependency | Status | Required external evidence |
| --- | --- | --- |
| Real manager/account roster collection and reconciliation | `BLOCKED_POLICY` | Versioned HR-approved restricted source, verified employee/manager/account identity mapping, effective scope/date, named HR reviewer and dispositions for top-level or unresolved relationships. None was supplied; no real roster was fetched or used. |
| Real mapping application | `BLOCKED_AUTHORIZATION` | Explicit authority for the named operator to apply the exact reviewed mappings through the existing employee/reviewed-change and account-handoff workflows. This task expressly excludes application and grants. |
| Real representative route acceptance | Unverified | Authorized readback of actual direct reports after approved mappings, using current roles and eligible independent reviewers. Synthetic routes do not establish actual HR acceptance. |

Actual mapping and unresolved counts remain **unknown**, not zero. No actual
manager/account mapping, access or role grant, project membership, advisory
activation, external communication, production access or release action was
performed. No private roster or authority was sought through another source.
No commit, push, merge, deployment, branch/worktree creation or destructive
cleanup occurred. There are no pending runs or task-owned services.

**CFG-07 remains `BLOCKED_AUTHORIZATION`; delivery status is `Partially Verified`.**
Local technical checks are verified. The smallest external unblock is the
separate approved private source and explicit operator authority above; this
execution does not provide or imply either.

## GARR-58 CFG-08 local execution (2026-11-28)

**Scope:** CFG-08 only, in the existing Mac `main`. The other 59 finding
dispositions remain context and were not reopened. Before editing, local HEAD,
cached `origin/main` and a read-only remote `main` lookup all matched
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. The supplied reference
`7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor. The actual single
Alembic head is `202605310116`; this change adds no migration. All 30 existing
dirty paths were checkpointed before editing and their prior changes retained.

### Existing behavior and reproduced correction

- Calendar creation/update already validates IANA timezone input, workdays,
  daily ranges and effective dates. A different HR Manager must approve;
  publication rejects overlapping periods within the same company/project
  scope. Published rules and their holidays cannot be edited. Holidays must
  belong to an editable draft and fall within its effective dates.
- Effective shifts require a published calendar, stay within its inclusive
  dates and serialize overlap checks on the employee. An omitted end is
  bounded by the calendar end. Existing open-ended historical assignments
  remain readable; adjacent replacements resolve by date and overlaps fail
  with `LEAVE_SCHEDULE_AMBIGUOUS`. The published assigned calendar takes
  precedence over employee, project and explicit company-default calendars.
- Synthetic reproductions exposed one stored-data validation gap: invalid
  timezone names bypassed calendar transitions and were accepted by leave
  quotes, final approval and schedule lookup. **12 regression cases failed
  before the fix.** `hr_workforce_service.py` now validates the stored timezone
  during submit/approve/publish and when resolving a published schedule. An
  invalid selected calendar blocks with `LEAVE_SCHEDULE_MISSING` (409) and
  identifies the date; it does not silently select another calendar. Returning
  an invalid submitted/approved calendar to draft for correction still works.
- The leave-date query remains one bounded PostgreSQL query for at most one
  calendar year, with the timezone added to its existing projection. Inclusive
  workday and holiday exclusions, exact Decimal half days, payroll/employee/
  request locking and the existing final-decision recheck remain intact.
  Negative decisions retain request status/revision and produce no domain
  ledger, notification, outbox or approval-audit effects in the regression
  fixtures. No permissions, policy rates, ledger model or wire fields changed.

### Executed verification

The new `backend/tests/test_hr_work_calendar_coverage.py` passed **27 cases**
against PostgreSQL 19.0. Its stored publication/approval fixtures and service
commits are enclosed in outer transactions that always roll back. Arbitrary
Saturday/Sunday/Tuesday workdays, an explicitly synthetic holiday and
`Pacific/Kiritimati` are test values, not a real workweek or approved schedule.
Coverage includes invalid stored/input timezone names, the local date across
a UTC boundary, unpublished calendars, an uncovered interior date even when
both endpoints have coverage, invalid assigned-calendar fallback denial,
overlapping assignments, calendar-bounded shifts, ordered/single-year ranges,
holiday/half-day exclusions and stale schedule denial at approval.

Seven existing calendar/leave/OpenAPI checks passed in the **33-case focused
cohort** (which included 26 of the new cases before the correction-path test
was added). Two further existing attendance/overnight-roster checks passed.
There were **36 distinct passing cases across these runs, zero final failures
and zero skips**. The existing Celery `queue` deprecation warning remains.
An intermediate reused-database run encountered persisted synthetic company
defaults; the existing publication tests were rerun once on a fresh dedicated
database rather than deleting those fixtures or weakening checks.

Backend Ruff, Mypy (**477 source files**), OpenAPI freshness, generated
TypeScript freshness, `git diff --check` and the frontend build using installed
Node 24.19.0 passed. The existing large-bundle build warning remains. API routes
and schemas did not change, and both generated contracts remain identical to
their initial checkpoint. Graphify query and AST-only update ran successfully;
its output is ignored and excluded from the scoped diff.

The built-in browser/Chrome integration host was unavailable. Chrome's native
OS controls exercised normal local synthetic sign-in, Attendance, calendar
lookup, employee selection and an uncovered date. The visible result was
**No published schedule covers 2098-06-02.** The API regression independently
checks that calendar, shift, holiday and workday are `null` for uncovered dates;
the UI does not present that result as a non-working day. No console/network
inspection was available through this fallback. The temporary browser tab was
closed after verification.

**Null elapsed-day presentation remains unverified:** the current local and
published leave schemas/UI contain no elapsed-leave-day field. No such value
or presentation was invented. A screen/field reference is needed to reproduce
that specific LM-07 reference; unknown schedule presentation was verified
separately above.

### Remaining approved-input gate

**CFG-08 remains `BLOCKED_POLICY`; delivery status is `Partially Verified`.**
Local technical behavior above is verified. Actual workweek/calendar and
holiday source revisions, effective project/employee assignments, coverage
for requested dates and independent HR decisions were not supplied or
collected. Actual uncovered-date counts are unknown, not zero. The authorized
next business step is to supply those approved inputs through the existing
draft/review/publication and assignment workflows under separate authority.
This execution does not authorize collecting private rosters or publishing
actual rules.

Evidence and the preservation receipt are in
`/private/tmp/garr58-cfg08-20261128T005452Z/`. The task changes only
`backend/app/services/hr_workforce_service.py`, the new focused test module,
the owning [HR guide](HR_WORKFORCE.md#operational-workflow-guidance) and this
CFG-08 record. Other existing dirty files and the other 59 register rows are
unchanged. No actual calendar/policy publication, role or access grant,
production access, commit, branch/worktree creation, push, merge, deployment,
database deletion or destructive cleanup was performed.
The task-started fixture API and frontend preview have been stopped; there
are no pending test runs. Both dedicated synthetic test databases are retained,
and the pre-existing Docker services and databases were left running unchanged.

## GARR-59 CFG-09 local execution (2026-11-28)

**Scope:** CFG-09 only, on the existing Mac `main`. Local HEAD, cached
`origin/main` and a read-only GitHub lookup of the current remote `main`
matched `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. The supplied reference
`7203f00f0bf504d563d63b6090c848b8da51a5e0` is an ancestor, ten commits behind
this tip. The repository has one Alembic head, `202605310116`, rather than
the reference's `202605310114`. All 31 pre-existing dirty paths were recorded
and hashed before editing. The other 59 finding dispositions remain context
and were not reopened or reclassified.

### Existing implementation and local changes

No scheduler or accrual runtime defect was reproduced. Retained the existing
settings, approval workflow, payroll advisory → employee → leave-type locking,
policy resolution, ledger, audit and receipt constraints. Added
[`test_hr_scheduled_leave_accrual.py`](../backend/tests/test_hr_scheduled_leave_accrual.py)
with 22 synthetic cases and clarified the existing managed scheduling behavior
in the owning [HR guide](HR_WORKFORCE.md#operational-workflow-guidance).
There are no runtime, migration, API/schema, generated-contract, default or
flag changes in this task.

Observed behavior:

- An empty selection returns before opening a database session. Beat omits
  the accrual task with an empty selection; a separate synthetic initialization
  with selected UUIDs registers it at 05:15 UTC. No worker or Beat process was
  started.
- Draft policies remain inactive. Maker self-review and a business actor
  without policy permission are rejected with 403; a technical Super Admin
  business token is rejected with 401. A different HR Manager records the
  policy approval. Unknown or unselected UUIDs do not credit the employee;
  duplicate selected UUIDs do not duplicate receipts. A category override
  requires its own explicitly selected approved UUID.
- A selected UUID cannot bypass rejection, inactive policy/type, unpaid type,
  missing approval timestamp, category mismatch or incomplete effective-period
  coverage. The fixtures create and review policies through the existing API;
  stored inactive/corrupt states are synthetic negative fixtures.
- Future-year previews are rejected before January 1. On January 1, the
  current conventions yield zero first-year annual credit, the exact synthetic
  second-year table value, 14 days in the third year, and 7 later-year casual
  days. Subsequent runs retain the same receipt IDs.
- First-year casual credit is zero before the completed service-month date
  and exactly 0.50 on that date. Both leap/non-leap January 31 clamping and
  February 29/April 30 service starts are covered. No monthly due credit is
  posted early.
- A reviewed catch-up preview distinguishes an existing manual receipt,
  actionable credit and future/not-due periods. Concurrent scheduled runs
  catch up missing current-year due dates, preserve the manual actor/ledger
  reference, and produce one receipt and one audit per posted credit. A
  manual apply using a preview superseded by scheduled posting returns 409;
  retries preserve the same receipt IDs and Decimal totals.
- Legacy positive balances block scheduling without a reviewed baseline for
  that employee/type/year. Annual recognized credit is suppressed; a casual
  baseline suppresses only its recognized month and allows later due months.
  Another employee's missing baseline remains blocked. Changing the covered
  employee revision invalidates the baseline; opening credits remain intact.
- A synthetic failure after ledger/audit flush and before commit rolls back
  credit, receipt and audit together. Retrying posts exactly one credit.

The all-year 8.50 second-year bracket, dates in 2094–2097, opening balances and
review identities are test values, not company policies, approved CFG inputs
or employee records. No real HR data, private roster or production system was
accessed. No external email or broker dispatch was performed.

### Executed verification and evidence

Created only the dedicated local PostgreSQL role/database
`garr59_cfg09_test_20261128` on the pre-existing loopback synthetic service at
`127.0.0.1:32768`. Fresh application migrations reached `202605310116`.
Other databases, existing fixture data and Docker volumes were not reset,
deleted or pruned. The new synthetic database is retained.

- **85 passed, zero failures and zero skips** in the focused PostgreSQL
  cohort: the 22 new scheduling cases plus the existing leave accrual,
  baseline, leave CLI and OpenAPI contract modules. The first new-module
  run had 21 passes and one incorrect test assertion expecting 403 for a
  technical token; the existing business authentication boundary correctly
  returned 401. The assertion was corrected without changing authentication,
  and the complete focused cohort passed.
- Backend Ruff and Mypy passed (478 source files). The existing Celery
  task-queue deprecation warning remains. UI behavior is unchanged, so no
  browser verification is claimed or required for this test/documentation
  slice.
- OpenAPI freshness, generated TypeScript freshness, all 115 relative
  Markdown links/anchors in the two edited guides, and `git diff --check`
  passed. Graphify query and AST-only update completed; ignored graph output
  is excluded from this slice.
- The final preservation check confirmed 29 existing dirty paths remained
  byte-identical; the other two are the extended HR guides. Only CFG-09
  changed in the 60-row register. Settings/Celery schedule/example environment
  sources retain their initial hashes, and local/remote `main` still match
  `b2e3a300`. There are no pending test or verification processes.

Test reports and the initial workspace checkpoint are local:
`/private/tmp/garr59-cfg09-focused.xml`,
`/private/tmp/garr59-cfg09-focused.log`,
`/private/tmp/garr59-cfg09-migrations.log`, and
`/private/tmp/garr59-cfg09-initial-state.json`. The final preservation receipt
is `/private/tmp/garr59-cfg09-preservation.json`; the per-guide `.diff` files
with the same prefix show only this task's additions to the initial workspace.

### Actual policy and activation gates

**Delivery status: `Partially Verified`; CFG-09 remains `BLOCKED_POLICY`.**
Local synthetic technical behavior is verified. Actual CFG-01–08 policy
inputs, exact policy UUID/type/category/effective-date selections, independent
HR decisions, opening-baseline coverage, work-calendar coverage and reviewer
eligibility remain unavailable. Counts for actual employee coverage are
unknown. These prerequisites cannot be inferred from passing synthetic tests.

Actual configuration, scheduler activation and environment readback are
separately **`BLOCKED_AUTHORIZATION`**. The next business action is to provide
the approved inputs and separately authorize selection of the reviewed UUIDs
in the intended environment; this task does not authorize that action.
`HR_SCHEDULED_LEAVE_POLICY_IDS`, `HR_LINE_MANAGER_REVIEW_ENABLED`,
`HR_SELF_TIME_SUBMISSION_ENABLED` and `LOG_PURGE_ENABLED` were not changed.
No commit, branch/worktree creation, push, merge, deployment, production
access, account permission grant or destructive cleanup occurred.

## GARR-60 CFG-10 local execution (2026-11-28)

**Scope:** CFG-10 only in the existing Mac `main` checkout. The other 59
finding dispositions are context and remain unchanged. Local HEAD and the
cached `origin/main` reference are both
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. The supplied
`7203f00f0bf504d563d63b6090c848b8da51a5e0` baseline is an ancestor, ten
commits behind. The single source Alembic head is `202605310116`, compared
with the reference's `202605310114`. No provider access or remote fetch was
performed, so the current remote tip beyond the cached reference is unverified.

All 32 existing dirty paths were recorded and hashed before editing in
`/private/tmp/garr60-cfg10-jdyvifaz/manifest.before.json`; the same directory
contains the initial Git status, working/index diffs and copies of the two
extended HR guides. Existing changes, including HR implementation and generated
contracts, were preserved. No migration, API/schema, runtime, default-setting
or permission change was made for CFG-10.

### Repository source search and authority

Read the repository instructions, documentation map, system/backend
architecture, beta policy and operations guidance. The Graphify query located
`HrPayrollPolicy`, `validate_payroll_policy`, `validate_payroll_rules` and their
callers; implementation and existing payroll regression coverage were inspected.
The approved-input search covered the HR guide/completion register, business-role
decisions, roles/permissions, CLI guide, schema guide, accepted scope and
repository policy/source filenames. The release-closure files are unsigned
templates, not a payroll approval record. No private staff specification,
workbook, real employee data or external source was opened for this task.

No owner-approved payroll source, controlled source version, jurisdiction,
currency, categories, period/pay calendar, overtime/no-pay/proration rules,
statutory/employer contribution treatment, deduction rules or approved worked
examples were located. The guide's designation of HR as payroll business owner
does not name an authorized individual. Named independent compensation and
payroll operators, Finance executor/reconciler, beneficiary-mapping authority
and correction/recovery/statement authority and their scopes are also absent.
These omissions remain individual policy/authority gates; no identity or rate
was inferred from a role title, test fixture or portal default.

The owning [payroll evidence register](HR_WORKFORCE.md#cfg-10-approved-source-and-operator-evidence)
records the required restricted evidence and supported calculation boundaries.
The existing controlled record binds an opaque document reference, version,
effective date, decision reference and examples to the policy and frozen
snapshot; an independent business reviewer must verify the source itself.
Legacy unbound-policy compatibility was retained and is not evidence of CFG-10
acceptance. The current role catalogue gives no payroll prepare, approve or
sensitive permission to any business role or technical Super Admin.

### Exact synthetic verification and retained behavior

No local payroll calculation defect was reproduced. Added only
[`test_hr_payroll_policy_validation.py`](../backend/tests/test_hr_payroll_policy_validation.py)
with 76 cases using string inputs, Decimal amounts, synthetic `XXX` currency,
fictional references and in-memory objects. No database, policy approval API,
account grant, broker, email provider or application server was used.

- Exact gross, deductions and net match fixed expected amounts for zero,
  decimal tenths, half-cent ties under both existing rounding modes, amounts
  either side of a tie, an eight-place fraction, fixed reviewed adjustments,
  zero net and the NUMERIC amount ceiling. The shared calculation returns
  Decimal values; validation preserves the source/version and draft state.
- A one-cent mismatch in gross, deductions or net is rejected in either the
  first or second example. Base-only examples cannot include adjustments.
  Gross overflow and deductions greater than gross are rejected.
- Float/null/nonfinite/out-of-range/overprecision rates and malformed example
  amounts are refused. Missing rule fields, missing controlled-record fields
  and URL references cannot silently supply approved inputs.
- Existing monthly/base calculation limits remain enforced. Synthetic extra
  overtime, no-pay, proration, employer-contribution and deduction-cap rule
  keys are refused; no business formula was introduced. Whether the eventual
  approved policy needs any unsupported capability remains unknown until the
  source is supplied, before HR-02 implementation.
- Missing or nonindependent review evidence blocks calculation with
  `POLICY_NOT_APPROVED`; all current roles still lack payroll grants.
  Validation alone does not approve even a legacy policy without metadata.

**Executed checks:** 78 passed, zero failures and zero skips in the new
76-case module plus the two existing OpenAPI contract tests. Ruff passed for
the new tests and payroll snapshot module; Mypy passed for the new test module.
OpenAPI freshness and generated TypeScript freshness passed without changing
either contract. The initial new-test lint check found four overlong lines;
those were corrected and the affected checks rerun. No runtime failure was
observed or patched. UI behavior was unchanged; browser, full-suite and live
payroll acceptance were not exercised or claimed.

Local test evidence is in
`/private/tmp/garr60-cfg10-jdyvifaz/focused.xml` and `focused.log` (78 passes,
2.34 seconds). The same directory retains the Graphify update log, initial
workspace checkpoint, per-guide task diffs and final preservation/link-check
receipts. Graphify's AST-only update is local ignored output, excluded from the
delivery. Relative Markdown links/anchors and `git diff --check` passed.
The preservation check confirms 30 initial dirty paths remain byte-identical;
the two guides retain their earlier contents with only CFG-10 additions and
its register-row update. The only new working-tree path is the validation test.

### Remaining acceptance and authorization

**Delivery status: `Partially Verified`; CFG-10 remains `BLOCKED_POLICY`.**
The local calculator/validator slice is verified with synthetic inputs only.
Approved source and exact worked examples, named independent operators and
HR/Finance/correction scopes remain missing. The smallest business handoff is
to provide that approved restricted record and its opaque identifier/version;
the technical checks cannot create the approval or choose the people.

Actual policy activation, access grants and environment readback are separately
**`BLOCKED_AUTHORIZATION`** and outside this assignment. No actual policy was
created, approved or activated, and no existing policy or closed payroll record
was changed. No real staff data, production or provider access, commit, new
branch/worktree, push, merge, deployment or destructive cleanup occurred.
`LOG_PURGE_ENABLED` and all existing activation/access settings remain unchanged.

## GARR-67 SO-01 local execution (2026-11-28)

**Status: `Verified` for the requested local SO-01 contract.** The baseline is
existing `main` at `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`, with cumulative
uncommitted work retained. No production defect was reproduced: the existing
`hr_payroll_time.py`, site-assignment predicates, `PayrollTimeIssueCode`,
`PayrollTimeInputIssue.candidate_count` and `HRPayrollInputs.tsx` already satisfy
the requested contract. No resolver, runtime change, schema field, migration,
permission grant or competing service was added. The payroll and site-attendance
candidate predicates agree for every case in the new matrix; existing shared
`historical_site_employment` remains in use. Equivalent code was not rewritten.

### Changes and targeted evidence

- [`test_site_attendance.py`](../backend/tests/test_site_attendance.py) adds a
  12-case matrix through the actual time-preview and CSV endpoints: conflicting
  roster/shifts, same-project duplicates, combined duplicates/projects, roster
  override, cancelled rows and fallback, inclusive and open-ended shifts,
  expired/future/nonproject shifts, no assignment, and separately unresolved
  historical employment evidence. It checks deterministic employee/date/project
  projections, candidate counts before deduplication, no redundant missing
  attendance, and absent totals/digest on failure.
- A source-binding regression uses matching approved attendance at the exact
  submission revision. An earlier approval cannot satisfy a newer revision.
  A later duplicate assignment invalidates a previously valid CSV and blocks
  calculation without creating lines or a snapshot. A synthetic assignment
  correction permits calculation; a conflict introduced afterward rejects
  approval with `PAYROLL_SOURCES_CHANGED` and retains the calculated snapshot.
  Revising the synthetic locked-sheet fixture also rejects the old CSV digest.
- [`HRPayrollInputs.test.tsx`](../frontend/src/pages/hr/HRPayrollInputs.test.tsx)
  adds two conflict-label cases covering same-project duplicates and multiple
  projects, exact employee/date/project references, candidate counts, and hidden
  time totals/checksum/download controls.

The final PostgreSQL run used a newly created empty `garr67_so01_final` database
in a separate PostgreSQL 19 cluster under `/private/tmp/garr67-so01-runtime`,
bound to loopback port `56467`, plus isolated nonpersistent Redis on `56468`.
Only generated synthetic fixtures were used; no actual personnel, approved
export, assignment, entitlement or live policy was accessed. Migrations to the
existing `202605310116` head succeeded on the empty test databases. Test-only
payroll permission injection remained confined to Pytest and the existing
loopback browser fixture server.

Executed checks:

- Backend: `pytest -q -rs tests/test_site_attendance.py
  tests/test_hr.py::test_payroll_time_inputs_reconcile_locked_hours_and_deny_stale_download
  tests/test_openapi_contract.py` — **20 passed, zero failures/skips, 8.59 seconds**.
  The five original payroll/site-attendance cases also passed before additions.
- Ruff and Mypy for `tests/test_site_attendance.py` passed. Frontend
  `npm test -- src/pages/hr/HRPayrollInputs.test.tsx` — **5 passed**;
  targeted ESLint passed. `VITE_API_BASE_URL=/api/v1 npm run build` passed
  TypeScript and the production build (existing bundle-size advisory only).
- OpenAPI `scripts/export_openapi.py --check` and
  `npm run api:types:check` passed. No schema or generated-contract edits were
  needed; their starting cumulative changes remain intact.

### User entry point and verification limits

Installed Google Chrome driven by the existing Playwright dependency exercised
**HR & Workforce → Payroll → Time and leave source review** with a separate
`garrison_browser_test_so01` database. It verified two deterministic project
issues from three roster rows; hidden ambiguous time download/checksum/evidence
attachment; stable refresh; desktop and 390px layouts; matching approved
attendance after cancelling only extra synthetic fixture rows; stale-download
409; evidence reset on refresh; and a successful CSV whose exact SHA-256 matches
the refreshed preview, with one timesheet row and no double count.
No page exceptions, failed requests or unexpected HTTP errors occurred. The
pre-login refresh 401 and stale-CSV 409 were expected and recorded separately.

The built-in browser integration was attempted but its access host was
unavailable; this is **automated Chrome evidence**, not a built-in browser
session. No full application suite, actual private roster review, live policy
activation, actual assignment resolution or production acceptance is claimed.
No new finding was opened. Local evidence and screenshots are in
`/private/tmp/garr67-so01-runtime/`: `verification-receipt.json`, `so01-final-tests.log`,
`browser-receipt.json`, `browser-check-final.log`, `frontend-build.log`,
`so01-conflict-desktop.png`, `so01-conflict-mobile.png`,
`so01-stale-download.png` and `so01-resolved-export.png`.

### Scope receipt

Only this receipt/register row, the owning payroll guide paragraph and the two
test modules were changed for SO-01. All starting personnel/schema/service/API,
CLI, generated-contract and unrelated test edits were retained. `.env` was
preserved byte-for-byte; `LOG_PURGE_ENABLED=false` was explicit for every
isolated test process. No new branch/worktree, commit, push, merge, deployment,
production access or destructive cleanup was performed. Graphify's AST-only
refresh is local ignored output. Preservation and Markdown-link receipts are
retained alongside the local test evidence.
`scope-receipt.json` confirms 38 starting dirty paths remain byte-identical;
the two existing guides retain all prior content with only the scoped SO-01
additions/register update. All four new relative Markdown links/anchors and
`git diff --check` passed. The task's local API, frontend, PostgreSQL and Redis
processes were stopped after verification; fixture data and receipts were kept.

## GARR-68 SO-02 local execution, 2026-11-28

**Existing ordinary historical workflow: Verified on synthetic fixtures.**
**Historical reassignment: BLOCKED_POLICY.** Local `main` remains
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f` with the cumulative dirty candidate
preserved. This slice adds tests and documentation only. No application,
permission, endpoint, schema, migration, assignment or policy change was needed
or made. The [checked policy gaps](BUSINESS-ROLE-DECISIONS.md#so-02-policy-gate-28-november-2026)
remain unresolved; the proposed reassignment design is not implemented or
accepted by these tests.

### Focused automated evidence

The existing historical API test passed before editing. After adding 14 SO-02
cases in [the existing attendance module](../backend/tests/test_site_attendance.py),
the exact focused selection passed **15 tests, zero failures/errors/skips** on
isolated PostgreSQL 19.0 databases migrated freshly to `202605310116`:

```bash
cd backend
.venv/bin/pytest -q -rs tests/test_site_attendance.py \
  -k 'so02 or historical_site_attendance_uses_evidence_and_preserves_period_locks'
```

The run used explicit test-only database/Redis URLs and
`LOG_PURGE_ENABLED=false`. It covered the existing past-date reason, former
employment and completed-project evidence, period lock, ordinary owner
correction, fresh MEP/HR successor reviews, stale entry revisions, inactive and
unassigned original actors, scoped peer denial, foreign-project concealment,
subject/maker/prior-reviewer independence, and current work-date employment and
assignment checks. Cancelled and soft-deleted projects remained unavailable.
The current database has no `archived` project status; no unimplemented archive
lifecycle is claimed verified.

Denied actions retained the exact submission history, entry owner/state/revision,
domain audit IDs and notification IDs. A failed owner correction with no eligible
MEP returned `409 APPROVER_NOT_CONFIGURED` and rolled back the attempted
successor. Earlier approved decisions and frozen requirements remained unchanged;
stale and premature actions did not approve a successor. No audit purge ran.
Focused Ruff lint/format checks and the frontend TypeScript/production build
passed; the build retains its existing large-chunk advisory.

### Actual user entry point

Installed Google Chrome driven by the existing Playwright dependency exercised
**Site attendance** at `/hr/site-attendance` against the separate
`garrison_browser_test_so02` database with normal password/development-OTP
sign-ins and no network mocks. It verified reason-required historical submission,
MEP then independent HR review, reason-required owner correction, fresh pending
revision 2 alongside retained approved revision 1, and both fresh reviews.

Deactivating only the synthetic frozen reviewer ended that session. A different
currently scoped MEP had no review action for the frozen submission, and HR
retained `pending_engineer`. With no eligible MEP, the owner's ordinary
correction showed the existing actionable reviewer-configuration explanation,
retained its form values, and created no revision 3. Reload retained both prior
approved submissions and the separate pending entry. Desktop and 390px history
checks passed without horizontal overflow. There were no page exceptions,
failed requests or HTTP 5xx responses; session 401 and correction 409 were
expected. The built-in browser access host was unavailable, so this is automated
Chrome evidence, not a built-in browser session.

Receipts, the executable local harness and synthetic screenshots are retained in
`/private/tmp/garr68-so02-qmzpis4s/`: `before.log`, `final-api.log`,
`final-api.xml`, `browser-receipt.json`, `browser-check.mjs`,
`successor-pending.png`, `reviewer-unavailable.png`, and
`retained-history-mobile.png`. No actual personnel records, live assignments,
private approval sources, email delivery, concurrent assignment changes or
authorized reassignment lifecycle were exercised. Full application acceptance
and production verification are not claimed.

### Preservation and remaining gate

The exact missing owner/policy/actor/evidence/revision/receipt/independence
decisions are recorded in the [decision register](BUSINESS-ROLE-DECISIONS.md#so-02-policy-gate-28-november-2026).
Keep unavailable actions blocked and current pending/returned states until
approved authority and separately authorized eligible-person verification exist.
`.env` and all unrelated starting dirty files are retained; audit purge stays
disabled. No branch/worktree, commit, GitHub write, workflow activation or
deployment was performed. Graphify's required AST-only refresh completed locally;
its generated outputs are ignored.
The final API/Chrome rerun also passed after confirming the disposable Redis
fixture responds to `PING`. `preservation-and-links.json` confirms all 39 unrelated starting files,
including `.env`, are byte-identical, all prior test/guide content is retained
apart from SO-02's register row, and all 11 added relative links/anchors resolve.
The task's local API, preview, PostgreSQL and Redis processes were stopped;
fixture files and receipts remain available in the evidence directory.

## GARR-69 SO-03 local execution (2026-11-28)

**Scope:** SO-03 only, existing Mac `main` at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`, including its cumulative dirty
overlay. No branch/worktree, commit, remote write, deployment, live personnel or
payroll access, account/grant change, actual policy activation or financial
execution was performed. `.env` was preserved and audit purge remained disabled.

### Located behavior and minimal change

- The existing `_ensure_attendance_period_open` checks a locked employee
  timesheet, a non-open covering payroll period and any approved covering run.
  Site submission, correction and staged review retain this guard and the
  shared `lock_payroll_periods` ordering. These guards were already effective;
  no attendance/payroll service, state transition or writer lock was changed.
- Current closure creates an immutable `HrPayrollClosure` receipt and retains
  the locked payroll period. The existing correction proposal and independent
  decision remain separate from attendance edits, settlement/recovery and
  replacement payslip publication. No supported recovery/unlock operation for
  a locked but unclosed period was located in the inspected services/API/CLI.
- The existing restricted
  [legacy-workflow report](../backend/scripts/report_legacy_site_workflows.py)
  lacked a diagnostic linking these lock blockers to the attendance revision
  and period. Added `locked_site_attendance` to that same report and a repeatable
  `--category` selector so SO-03 inspection emits no unrelated categories.
  Its projection contains only attendance/project UUIDs, work date, revision,
  blocker type/UUID and actual period UUID/bounds. A timesheet-only blocker does
  not invent a payroll-period UUID. Closed-run receipts are distinguished from
  approved unclosed runs. Multiple blockers remain separate references.
- The report retains its existing repeatable-read, read-only transaction,
  streaming, 30-second statement timeout and production acknowledgement. No
  endpoint, schema, table, permission or portal diagnostic access was added.
  It emits no hours, money, identity profile or policy evidence contents.
- The existing site-attendance UI already displays the lock error and retains
  correction inputs/history. Its behavior was exercised without a UI rewrite.
  Missing HR-03/04 and CFG-10 source/authority decisions remain in the
  [decision register](BUSINESS-ROLE-DECISIONS.md#so-03-policy-gate-28-november-2026).

### Executed verification

The disposable PostgreSQL 19 databases were migrated to existing head
`202605310116`. PostgreSQL and nonpersistent Redis were task-owned and bound to
loopback. The application/test configuration retained `LOG_PURGE_ENABLED=false`,
disabled exception email and restricted test mail transport to an unused
loopback endpoint. No worker/beat or actual scheduled policy was activated.

- Before the report change, **12 lock/stage guard scenarios passed** and the
  expected diagnostic-selection regression failed. The first broader run had
  **65 passes and one existing fixture failure** caused by the runner's missing
  synthetic HR encryption key. Supplying a task-only key resolved that local
  prerequisite; no application security control or existing test was weakened.
- Final existing entry point:
  `.venv/bin/pytest -q -rs tests/test_so03_attendance_locks.py tests/test_site_attendance.py tests/test_inventory_reservation_report.py tests/test_openapi_contract.py`
  — **69 passed, zero failures/skips, 31.24 seconds** on fresh
  `garr69_so03_acceptance`. This includes **27 new SO-03 cases** covering locked
  timesheet, locked period, legacy closed period, independently guarded approved
  run, actual locked-period closure receipt, pending MEP/HR review, alternate
  correction submission, actor/project denial, stale snapshot/proposal/decision
  baseline and unrelated employee/date exclusions.
- New stale-payroll cases use encrypted zero-value negative fixtures without a
  policy, compensation calculation, proposed financial delta, settlement or
  payment event. Synthetic operator permissions exist only inside the existing
  Pytest monkeypatch convention and are restored; no persisted grant is made.
  The unchanged dependent source-binding regression uses its existing synthetic
  calculation fixture; it is not company payroll-policy evidence.
- Each new failed mutation/diagnostic compares original attendance/submission,
  timesheet/period, encrypted run/line, closure and domain receipt state. No
  original snapshot bytes or ledger entries changed; absent financial execution
  records remain absent. No correction was approved or financially executed by
  the new cases.
- The actual CLI command
  `python scripts/report_legacy_site_workflows.py --category locked_site_attendance`
  ran against the isolated synthetic database; its output fields and category
  isolation were checked. Ruff lint/format, targeted Mypy, OpenAPI export check,
  generated frontend type check and TypeScript/production build passed. The
  build retained its existing large-chunk advisory. No API contract change was
  needed. The AST-only Graphify refresh completed locally.
- The built-in browser host was unavailable. Installed Google Chrome driven by
  the existing Playwright dependency exercised `/hr/site-attendance` using
  ordinary password/development-OTP sign-ins on the separate
  `garrison_browser_test_so03` database, without network mocks or payroll grants.
  **Five scenarios passed:** owner corrections under locked timesheet, locked
  period and legacy closed period; MEP review under an approved run; HR review
  under a closed period. All five returned the expected 409. Corrections
  retained their original hours/reasons, earlier approved submission 1 remained
  visible with no successor, and pending reviews stayed pending after reload.
  The 390px correction view had no horizontal overflow. There were **zero page
  exceptions, failed requests or HTTP 5xx responses**. A separate readback
  confirmed identical hashes for all five original synthetic domain states.

### Receipts, preservation and limits

Local evidence is retained under `/private/tmp/garr69-so03-wejojtj0/`:
`verified.log`, `verified.xml`, `browser-receipt.json`, `browser-originals.json`,
`locked-diagnostic.jsonl`, the executable local harness and screenshots
`locked-correction-desktop.png`, `locked-correction-mobile.png` and
`blocked-hr-review.png`. These are local synthetic receipts, not hosted CI or
production readback. Baseline hashes confirm all **40 unrelated starting files**,
including `.env`, are byte-identical. Existing guide content is retained with
SO-03 additions and its single register-row update.

All eight added relative links/anchors resolve. An initial local teardown
stopped PostgreSQL before the API finished its shutdown audit write; the harness
was corrected to wait for the API process to exit first. A repeated startup,
readiness check and ordered shutdown passed on the same synthetic fixtures,
with all five original-state hashes still identical; see
`clean-shutdown-receipt.json`. Task-owned API, preview, PostgreSQL and Redis
processes are stopped. Synthetic databases and evidence files are retained.

No real roster, private policy, operator identity mapping, source evidence,
closed payroll, publication file or external settlement was read or changed.
Successful closed-run payment/recovery/replacement publication and production
behavior were not exercised. Concurrent writer/deadlock stress was not run;
the report adds no business writer lock and no lock order was changed. Actual
HR-03/04 and CFG-10 evidence-linked execution remains unavailable and requires
the exact approved contract plus separately authorized operator verification.
Retain all current locks and originals; do not replace that contract with an
inferred calculation or direct status change.

**Delivery status: `Partially Verified`; SO-03 remains `BLOCKED_POLICY`.** The
local guard/diagnostic/blocked-UI slice is verified within the limits above.

## GARR-70 SO-04 local execution (2026-11-28)

**Scope and ownership:** SO-04 defensive verification and the existing restricted
report only, in the existing Mac checkout on `main`, HEAD
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Read `AGENTS.md`; checkpointed all
45 initial cumulative dirty paths. This iteration owns the report's
`UNCLASSIFIED_EVIDENCE` query, its new focused test module and the four affected
guides listed below. It does not own or operate the separate native release
queue. No branch/worktree, commit, push, merge, deployment, provider/Plane call,
real data query, actual reviewer/grant or policy activation was performed.
`LOG_PURGE_ENABLED=false` and the existing `.env` are preserved.

### Located behavior and minimal report change

- Rechecked all 22 supplied file-map paths; all exist. The existing report
  already included version-only unclassified documents. The shared
  `effective_document_classification` and read predicates already include every
  retained version, including soft-deleted/superseded versions, without changing
  the stored parent label. Financial/unclassified reads remain fail-closed.
- A failing synthetic reproduction established three report gaps: deleted
  evidence was labelled for active review, version-only financial restrictions
  were omitted, and document-attached photos had no project reference. Only
  [the existing report](../backend/scripts/report_legacy_site_workflows.py) was
  extended. Its eight output fields, category selector, streaming, read-only
  repeatable-read snapshot, 30-second timeout and production acknowledgement
  remain intact. All SO-03 categories and runner bytes are unchanged.
- Deleted items/document parents now retain `historical_only` findings. Known
  financial parents, canonical contract/invoice types and all retained financial
  versions produce `financial_restriction_review` where an unresolved finding
  exists; version/parent label mismatches are surfaced. Document media reuses
  the parent's existing project UUID. No filename, content, storage path,
  thumbnail, signed URL, caption, reviewer or uploader identifier is added.
  These are diagnostic labels, not persisted classification decisions.
- Existing document/photo review routes and payloads were located and exercised
  only for rejection. Current actor state, scope, director role, parent/photo
  uploader independence, expected classification/timestamp and meaningful reason
  remain enforced. The existing services, permissions, APIs, schemas, models and
  frontend are unchanged. No new endpoint, table, migration or reviewer exists.
- The supported parent route returns
  `409 EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED` if an operational parent with a
  retained unclassified version is submitted as operational again. That version
  remains restricted and unresolved. The service checks the parent uploader;
  separate independence for each version uploader and completed manual content
  review are not established by this slice. Keep the
  [SO-04/CFG-14 gates](BUSINESS-ROLE-DECISIONS.md#so-04-review-gate-28-november-2026)
  open. An operational redacted copy requires a separate upload and independent
  content review, preserving the original; no redaction or replacement ran.

### Executed verification and local entry points

Task-owned PostgreSQL 19.0 and nonpersistent Redis were bound to loopback.
The acceptance database `garr70_so04_acceptance` was newly created, migrated
using the existing Alembic command and verified empty before tests. Its single
database/source head is `202605310116`. Every migration file is byte-identical
to the starting checkout. There is no new schema or API contract; populated
upgrade/downgrade and release compatibility were not required or exercised.
The task harness disables environment-file loading, clears inherited service
credentials, uses an unused loopback SMTP endpoint and starts no worker/Beat.
The application, retention configuration and business policies were not changed.

From `backend/`, in that isolated environment, the supported test entry point was:

```bash
.venv/bin/python -m pytest -q -rs --durations=5 \
  --junitxml=/private/tmp/garr70-so04-idbdr10d/acceptance.xml \
  tests/test_so04_evidence_report.py tests/test_cfg14_evidence_boundaries.py \
  tests/test_so03_attendance_locks.py tests/test_site_attendance.py \
  tests/test_inventory_reservation_report.py tests/test_openapi_contract.py
```

**Final acceptance: 145 passed, zero failures/errors/skips, 141.62 seconds.**
Breakdown: 36 new SO-04 cases, 40 unchanged CFG-14 cases, all 27 unchanged SO-03
cases, 31 site-attendance cases, nine existing inventory/report cases and two
OpenAPI cases. Checks cover historical/version-only findings, all retained
classification floors, no financial downgrade, scoped denied metadata/history/
download/thumbnail requests, malformed/stale reviews and account eligibility
changes after ordinary local sign-in. Fixture teardown checks preserve evidence,
version paths/classifications and retained audit records; no successful
classification review is performed. Existing synthetic account helpers are
reused only in disposable test databases; no real reviewer or grant is created.

The actual CLI also ran separately after tests:

```bash
.venv/bin/python scripts/report_legacy_site_workflows.py --category unclassified_evidence
```

It exited zero and emitted **287 synthetic findings**: 105 manual-review,
66 financial-restriction and 116 historical rows. These counts describe only
the disposable fixtures, not real evidence. The unchanged CLI rows are also
partitioned into an owner-only **171-row active review list** and **116-row
retained history list**; no historical row enters the active list. Its exact projection/category,
stable order and sanitized output were checked. Before/after hashes match for
all 274 synthetic documents, 390 retained versions and 274 photos. There are
**zero classification-review audit events**, purge remains false, and no policy
is configured. A separate real-transaction test observes read-only mode,
repeatable-read isolation and the 30-second timeout before streaming.

Ruff lint/format, targeted Mypy, OpenAPI export `--check`, generated frontend
API-type parity and `git diff --check` passed. AST-only `graphify update .`
completed without a provider call; HTML was skipped by its existing size limit.
No UI changed, so no browser/Computer Use or frontend build was run. Actual
file-byte access, successful classification/content approval, signed-link expiry,
browser/offline-cache behavior, concurrent review stress and production behavior
remain unverified. The unchanged worker source excludes authenticated/API and
protected-file GETs from cache interception; this is source inspection only.

Earlier attempts are retained, not counted as final acceptance: before the query
fix, 14 passed and nine expected report regressions failed; the first combined
run passed 133. Supplemental assertions initially had eight passes and three
failures because they assumed a generic concealment key and success-only cache
headers on denied responses. Inspected the existing contract and corrected only
the new assertions. A repeated combined run on the first database passed 127
with 18 setup errors from retained SO-03 payroll locks. Preserved that database
and used the new empty acceptance database above; no fixture deletion, guard
change or existing-test change was made. Mypy initially ran outside its backend
configuration; the proper backend invocation passed. A task-only readback
cleanup warning was resolved by closing its engine on the same event loop;
the clean empty-state check and final readback passed.

### Exact sources, receipts and preservation

Only these task paths changed: `backend/scripts/report_legacy_site_workflows.py`,
`backend/tests/test_so04_evidence_report.py`, `docs/CLI_ADMINISTRATION.md`,
`docs/ROLES_AND_PERMISSIONS.md`, `docs/BUSINESS-ROLE-DECISIONS.md` and this ledger.
The operational instructions are in the
[CLI guide](CLI_ADMINISTRATION.md#restricted-legacy-evidence-diagnostics) and
[confidentiality guide](ROLES_AND_PERMISSIONS.md#evidence-classification-and-confidentiality).

| Source | SHA-256 |
| --- | --- |
| `backend/scripts/report_legacy_site_workflows.py` | `3c39f51b72dc939fbc95ae0de4782c3cc154dc4edefce8a758f4be001eed493d` |
| `backend/tests/test_so04_evidence_report.py` | `1cefb0c1611f42c2e5ea2cda57992894309773de5525eeb549a0cc0e944962ea` |
| Unchanged `backend/app/services/evidence_classification.py` | `fa925b20ed69a46a2d9d7487d4dc3e9d116d29e68c8d6020567bbf4cba954582` |
| Unchanged `backend/app/services/document_service.py` | `cc91ef68169898c22d5a5bc214b58f530957393a21a1ee38697a16b70f3fbeb4` |
| Unchanged `backend/app/services/photo_service.py` | `cafa0ba74984654732fbc6efe8fed190a0235994a6b443073aec4a09ba16588a` |
| Unchanged `backend/tests/test_so03_attendance_locks.py` | `693fab1c5ba828e4ba4608c0bf444a924f678da794669211f98fa8657893c3f6` |

Receipts and the owner-only synthetic review list are retained at
`/private/tmp/garr70-so04-idbdr10d/`: `acceptance.log`, `acceptance.xml`,
`acceptance-initial.json`, `unclassified-evidence.jsonl`, `synthetic-readback.json`,
`active-review.synthetic.jsonl`, `retained-history.synthetic.jsonl`, `review-list-receipt.json`,
`source-fingerprints.json`, `test-receipts.json`, `static-checks.json`,
`file-map-recheck.json`, `preservation-and-links.json`, task diffs and the local
`run.py`/`verify.py` harness. The acceptance JUnit SHA-256 is
`b9d10c384ae428ff48b7fa3b5149739e023570006e8a4062f9329debaf5d3f18`;
the synthetic JSONL SHA-256 is
`164bf022d3af8ac33bf55a4783b7a5457265d26d2bda61a4da7c4bdbd189325c`.
Full API/schema/migration and dependent-source fingerprints are in the source
receipt. All 41 unrelated initial dirty paths and `.env` remain byte-identical;
cumulative guide content and every other finding row are preserved. Task-owned
services are stopped after readback (`stopped.json`); both synthetic databases and receipts are
retained. No separate release-thread state was read or changed.

**Delivery status: `Partially Verified`; SO-04 and CFG-14 remain `BLOCKED_POLICY`,
and actual review/application remains `BLOCKED_AUTHORIZATION`.** The local
defensive/reporting slice passed; the missing policy, independent real content
review and authorized application are not replaced by these synthetic receipts.


## GARR-71 SO-05 local execution (2026-11-28)

**Scope and ownership:** SO-05 only, existing Mac `main`, HEAD
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Added only
[test_so05_approval_entrypoint.py](../backend/tests/test_so05_approval_entrypoint.py)
and task-specific evidence in this ledger and the
[decision register](BUSINESS-ROLE-DECISIONS.md#so-05-category-gate-28-november-2026).
All 20 supplied file-map paths were located. Existing cumulative source, tests,
SO-04 and other finding rows were retained. No business implementation was
necessary: additional categories remain unavailable while CFG-12 lacks its
verified approved matrix; D07/D08 remain unchanged.

### Executed verification

| Check | Observed result |
| --- | --- |
| New real-application ASGI API checks | **130 passed**, zero failures/errors/skips, **18.81 s**. Covers ten business roles, technical-identity exclusion, generic creation/replay including attempted `internal` input, seeded unapproved/invoice decision/delegation/override denial, report/document owning-workflow conflict, current inactive/deleted/role/revision/session rejection, mandatory reasons and database category/stage constraint. |
| Existing focused regressions | **274 passed**, zero failures/errors/skips, **46.60 s**: CFG-12 200; approvals 22; delegation 16; inventory 25; finance 2; document versioning 1; official reports 3; document scope 3; OpenAPI 2. Existing test files were executed without edits. |
| Actual configured entry point | `uvicorn` served **`app.main:app` over real loopback HTTP**, including startup/shutdown and real login/OTP validation. **21/21 business requests denied as expected**: 14 category/replay requests and seven historical-assignment decisions/delegation/override requests. **42 expected audit rows retained**; business effects unchanged per denial. No authentication dependency was replaced. |
| Static and documentation checks | Focused Ruff lint/format and Mypy passed for the added module; OpenAPI parity passed in the two existing contract tests. Task Markdown links/anchors and `git diff --check` passed. |
| Schema/environment | Fresh task-owned PostgreSQL **19.0 (Homebrew)** and Redis; both synthetic databases read back at the single local Alembic head **`202605310116`**. Task-owned S3 used the already-present pinned Moto image with pulls disabled. All bindings were loopback; no existing service or data was used. `LOG_PURGE_ENABLED=false`; no worker/beat started. |
| Graph | Required `graphify update .` completed using AST extraction without a provider call: 10,943 nodes, 141,340 edges, 451 communities. HTML was skipped by the existing 5,000-node limit. Generated graph output is ignored by Git. |

The new denial helper compares stored approval, material submission/line, stock,
movement, invoice/payment, notification, outbox and domain-audit rows. It also
checks that each API denial retains the existing `http.request` and
`http.app_exception` audit pair. Six database cases reject material revision
metadata on non-material categories and roll back without domain changes.
The unchanged material regressions exercise frozen valuation and optional
stages, ordered independent decisions, corrections/replay, fulfill/reserve/issue
and stock concurrency. Synthetic thresholds are fixtures, not approved policy.

Earlier attempts are separate from the passing totals: each of two initial
`-x` runs had **one failed test** from new fixture/assertion assumptions (reserved
email domain, then failure to allow the existing exception-audit row). Corrected
only the new tests. Focused static typing/format findings were corrected there.
A read-only receipt helper initially assumed an unprefixed constraint name;
it was corrected to locate the existing database naming convention. No runtime
or schema defect was established and no guard was changed.

### Fingerprints, preservation and gates

| Source/receipt | SHA-256 |
| --- | --- |
| New SO-05 test | `58eecb5e744a087c7b490d03a0d7836c2752f1c3f5e61295c804e91c53917495` |
| Unchanged approval service | `d5641938df45516d404dcb9b7450c169d3ebc5981e65f4f34e5db16873bf2ac4` |
| Unchanged inventory service | `52eba5bc649f3e372b1ea3744f168a2f1ddb8d487ac200465124f3d4050b47d4` |
| SO-05 JUnit, 130 passed | `e492e43b9b60876eafb80a8324239bf3836f7bac69ae649daf8f2fa8d17b76eb` |
| Existing-regression JUnit, 274 passed | `71cbf627ee8f622b396edb17ffd80fdd838e6a9d46b86e67ba6c007b738b82ab` |
| Real HTTP receipt | `6d3341cd82987eae12535552dd891762cc95d94c5729e74c16b7754ae27ce511` |
| Unchanged Git index manifest | `00ed3ca764cec8f88591cef239c46f1b39c4dddca8adbddce4bf92d4ca00ca22` |

Receipts are local at
`/var/folders/wm/b2hv3nvj4_d9_bsm8m0098rh0000gn/T/garr71-so05-oc0fa5nt/`:
`baseline.json`, `test-receipts.json`, both passing JUnit/log pairs,
`source-fingerprints.json`, `http-entrypoint.json`, `database-receipt.json`,
`file-map-recheck.json`, `verification-commands.json`, `preservation-and-links.json`
and the task-only runners. All 47 initially dirty paths are preserved: 45 remain
byte-identical; the two cumulative guides retain every prior byte except this
finding's status-row replacement, with evidence appended. HEAD, branch and
index are unchanged; all 140 existing migration-directory files and runtime,
API/schema, permission, frontend and SO-04 source fingerprints are unchanged.
Task-owned services were stopped after readback; synthetic data/receipts remain.

**Local defensive slice: `Verified`; overall SO-05: `Partially Verified` and
`BLOCKED_POLICY`.** CFG-12's approved matrix is the outstanding business gate.
No approved additional category's allowed lifecycle, real identity/evidence,
production behavior, browser/UI, actual email/task delivery or broad application
acceptance was verified. No new category/transition/override/grant/dependency,
policy activation, provider/Plane call, live-state/data access, branch/worktree,
Git commit/push, merge or deploy occurred. The separate release queue was not
read or changed.

## GARR-72 SO-06 local execution (2026-11-28)

**Scope and ownership:** SO-06 only, existing Mac `main`, HEAD
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Read `AGENTS.md`, ran the required
graph query, located all 18 supplied paths and checkpointed the 48 initially
dirty paths. This iteration owns only the material diagnostic queries, their
focused tests and the affected guide additions/status row below. Existing
SO-04/SO-05 work and every unrelated cumulative change are retained. The
separate release queue was not read or operated.

### Verified implementation and minimum diagnostic change

The existing inventory service already freezes `valuation_complete` and
`valuation_status`, retains the known subtotal internally, and passes unknown
valuation as `None` to `required_material_stages`. That function already includes
every enabled optional director stage. Existing boundary and HTTP API tests
confirm that submitted stages/decisions remain immutable when synthetic settings
change, while a supported new revision gets its own stages. These services,
stock locks, defaults, permission checks and API contracts needed no change.

Failing synthetic cases established that the existing diagnostic missed current
revisions with known line costs but absent/invalid frozen stages or a missing
current submission. It also did not distinguish fully issued history,
resubmission candidates and partially issued requests requiring remainder
replacement. Only `MATERIAL_REQUESTS` and `INCOMPLETE_MATERIAL_VALUATION` in
[the existing report](../backend/scripts/report_legacy_site_workflows.py) changed.
The stock-activity query, all attendance/evidence queries and the shared runner
are unchanged. Existing JSONL fields/categories, stable order, streaming,
read-only repeatable-read transaction, 30-second timeout and production
acknowledgement are preserved. No cost or financial projection was added.

The report distinguishes retained cancelled/consistently fully issued history,
unfulfilled candidates in supported correction states, reservations requiring
authorized disposition, partial issues requiring existing unissued-remainder
replacement, and unresolved states/inconsistent issued quantities. Per-line
over-issue cannot be concealed by aggregate quantities. These are review labels,
not action permissions. Existing cancellation does not repair an already
cancelled request's residual reservation; that remains manual review.
See the [disposition guide](CLI_ADMINISTRATION.md#restricted-material-reconciliation-so-06).
No stage insertion, approval-history edit, inferred zero, backfill or automatic
release was implemented. Two existing report expectations changed to match
these diagnostic labels. One existing threshold-test SQL query gained
`ORDER BY step_order`: its unchanged assertion must not depend on PostgreSQL's
unspecified row order. All other existing test bytes are retained. Canonical
JSON comparison also flags decimal-valued stage numbers, matching the existing
frozen-stage requirement for integer stages without changing that requirement.

### Executed local verification

Task-owned PostgreSQL **19.0 (Homebrew)** and nonpersistent Redis were bound to
loopback. The new synthetic and acceptance databases were migrated through the
existing Alembic entry point and read back at the single source/database head
**`202605310116`**. All 140 migration-version files are unchanged; there is no
schema change. The one S3-dependent workflow uses the already-cached CI-pinned
Moto image with `--pull=never`, a task-labelled container and loopback binding.
The task harness disables environment-file loading, clears inherited service
credentials, uses an unused local SMTP endpoint, retains
`LOG_PURGE_ENABLED=false`, and starts no worker/Beat. Optional material thresholds
read back as disabled in this isolated fixture. The existing `.env` is untouched.

From `backend/`, using `.venv/bin/python -m pytest -q -rs --durations=5` with the
task environment and `--junitxml=/private/tmp/garr72-so06-vywaedii/acceptance-ordered.xml`:

| Targeted scope | Passed | Failed/errors/skipped |
| --- | ---: | ---: |
| New SO-06 diagnostic/actual CLI cases | 45 | 0/0/0 |
| Existing reservation/legacy report cases | 9 | 0/0/0 |
| Existing exact threshold/default/combination cases | 19 | 0/0/0 |
| Existing material stages, stock API, scope and reservation concurrency | 25 | 0/0/0 |
| Existing stock accounting, cancellation/replacement and concurrency | 21 | 0/0/0 |
| Unchanged SO-04 regressions for the shared report | 36 | 0/0/0 |
| Existing OpenAPI contract checks | 2 | 0/0/0 |
| **Final total (32.06 seconds)** | **157** | **0/0/0** |

The existing API cases exercise real application ASGI routes and synthetic
login/OTP, staged decisions/corrections and stock workflows; this is automated
API evidence, not interactive browser verification. No UI changed or browser
session was used. One existing Celery task-queue deprecation warning remains.
Focused Ruff lint and Mypy passed for all four affected Python files. Format
checks passed for the report and its two test modules. `ruff format --diff`
on the existing inventory module returns one for the same two pre-existing
formatting hunks as its starting snapshot; those unrelated bytes were retained,
and the new ordering hunk is formatted. OpenAPI export `--check`, frontend
generated-type parity and `git diff --check` passed. AST-only
`graphify update .` completed without a provider call; its earlier rebuild
skipped HTML by the existing 5,000-node limit, and the final update found no
further topology changes.

The actual CLI was also executed separately with the three category selectors
shown in the [CLI guide](CLI_ADMINISTRATION.md#restricted-material-reconciliation-so-06).
It exited zero: **88 legacy material**, **248 incomplete valuation/frozen-stage**
and **52 stock-activity** rows. These overlap across **280 distinct synthetic
requests**: 116 resubmission candidates, 32 reservation-release reviews,
28 remainder-replacement reviews, 68 historical-only, 32 manual reviews and
four stock-only current-fulfillment records. The counts include retained
repeat-run fixtures. This is an unsigned synthetic review list, not a live
disposition receipt. All 11 before/after domain hashes match, including 371
requests, 454 lines, 318 snapshots, 276 stock rows, 62 movements, 520 approvals
and 6,624 audit rows. The 12,650 notification rows, 12,650 outbox rows and
item/location rows also remain unchanged. No financial fields occur in the
report projection.

Earlier attempts are retained separately from the passing total: the first
19-case reproduction had three passes and 16 failures (15 diagnostic mismatches
and one new readback helper's incorrect table name). The helper now uses located
ORM tables. An intermediate run had 27 passes and one fixture assertion failure
because a legacy request correctly has no frozen stages. The first combined
run passed 155 and failed one existing photo-upload workflow because local S3
was not running. Starting the existing cached fixture resolved it, with an
intermediate 156-test pass. A final type-boundary reproduction then passed five
and failed one because JSON numeric equality accepted decimal stage numbers;
the diagnostic comparison was corrected. Its combined run passed 154 and failed
three existing stage cases solely on unordered SQL readback, while the API's
ordered history and all 45 SO-06 cases passed. Adding explicit ordering to that
test query produced the final 157-test pass. No application guard, expected
stage sequence or workflow assertion was weakened. Sandbox permission for loopback
fixtures was obtained through automatic tool review; no business approval or
live authority was inferred.

### Fingerprints, preservation and outstanding gates

| Source/receipt | SHA-256 |
| --- | --- |
| Existing diagnostic after the SO-06 change | `1e4e10bf9bf46ac2a8065018be7c430d1da272da101dbfcd0d17ef60ea976f7e` |
| New SO-06 tests | `34626b9b0b2378877784839e85ced2e2495231e0002d6807def1aa6ad0571fdb` |
| Existing inventory tests with the ordered readback | `a143d2085775a36bbdde6de6b1b744b32a5e90f27ea4ab37f4e5ac790596ce10` |
| Unchanged inventory service | `52eba5bc649f3e372b1ea3744f168a2f1ddb8d487ac200465124f3d4050b47d4` |
| Unchanged approval service | `d5641938df45516d404dcb9b7450c169d3ebc5981e65f4f34e5db16873bf2ac4` |
| Unchanged cumulative OpenAPI | `f6f63ad3460e0fc25d854a1bdd3f408c0a887af01499b33eb775d9a062f27a7b` |
| Unchanged cumulative frontend API types | `d582d7c76fc0bfedba5ea9890cc3cb78f6d92958bda0015f46c1ca355257e83c` |
| Final 157-test JUnit | `36921be368a7e169273ad53cb9e86fa95e48b1c4282f1a176ba7b9df97cf6e4c` |
| Actual synthetic CLI JSONL | `79ac3494b138916ea1cd823a8ab193bf0f50f10ef4d289c470bdefaa76ce1e53` |

Local receipts are in `/private/tmp/garr72-so06-vywaedii/`: baseline hashes/patch,
`file-map-recheck.json`, all seven JUnit/log pairs, `test-receipts.json`,
`source-fingerprints.json`, `database-receipt.json`, `cli-readback.json`,
`material-findings.synthetic.jsonl`, `dispositions.synthetic.jsonl`, task runners
and incremental diffs. Prior readback/source receipts are retained separately.
Preservation/link and stopped-service receipts accompany them. Only the report,
the new test module, two report expectations, the existing test's ordered query
and this ledger/decision/CLI/operations documentation changed. HEAD, branch and index,
SO-04/SO-05 source and all unrelated initial files remain unchanged; prior guide
content is retained except the SO-06 status row and affected operations row.
All 42 unrelated initially dirty paths are byte-identical; the six cumulative
paths touched here retain every unrelated query, test assertion, guide section
and finding row.
Task-owned services are stopped after readback, with their synthetic data and
receipts retained.

**Local diagnostic slice: `Verified`; overall SO-06: `Partially Verified`.**
[CFG-11, OPS-03/04 and live operator authorization](BUSINESS-ROLE-DECISIONS.md#so-06-activation-and-disposition-gate-28-november-2026)
remain missing. Threshold activation is `BLOCKED_POLICY`; real data review,
owner assignment and application are `BLOCKED_AUTHORIZATION`. These checks do
not establish live valuation, real policy acceptance or production disposition.
No live access/data, stock edit, backfill, policy activation, provider/Plane call,
alternate branch/worktree, commit/push, merge, deployment or separate release
queue operation occurred.

## GARR-73 HR-01 restricted permissions local execution (2026-11-28)

**Scope and identity.** This is only HR-01 in the existing 60-finding contract:
Plane GARR-73, work item `2f9104bc-a0a8-4362-bdc7-df0b5587f0cf`,
`[HR-01] Keep restricted HR permissions explicitly scoped`. Its existing
description was read without modifying Plane. The separate 26-finding release
queue with reused IDs and HR-02 were not advanced. Work stayed in the existing
Mac `main` checkout at `b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`.
There was no branch/worktree, commit, push, merge, deployment, production access,
real account/token/record use, operator assignment or permission activation.

The starting checkpoint contains 27 tracked dirty paths and 23 untracked paths.
Its `baseline.status` SHA-256 is
`5bb7b5971ba5f7204765ecf860a4256d04161ee520755825970b7e05f75489c0`;
the 924-file `baseline.json` SHA-256 is
`97fd62d05864816cea7421e0a76e341adab0a263c413656ca67d259a5e322908`.
The task harness gates execution on this branch/SHA and preserved unrelated
file hashes, and records each invocation's status, source and test fingerprints
in `execution-gates.jsonl`. All 49 unrelated initial dirty paths remain
byte-identical. This ledger retains its cumulative content except this exact
60-finding register row and this appended receipt. The index is unchanged.

### Located boundaries; runtime retained

No disabled-gate defect was reproduced. The smallest defensive change is the
new [128-case regression module](../backend/tests/test_hr_restricted_permissions.py)
and this ledger. No runtime, permission matrix, existing test, schema, migration,
API field, generated contract, frontend, dependency or application service was
changed by this slice. The pre-existing cumulative runtime edits are preserved.

| Boundary | Exact existing path and symbol; observed scope |
| --- | --- |
| Restricted permission keys and role policy | [`permissions.py`](../backend/app/utils/permissions.py): `PERMISSION_HR_PAYROLL_PREPARE`, `PERMISSION_HR_PAYROLL_APPROVE`, `PERMISSION_HR_PAYROLL_SENSITIVE`, `PERMISSION_HR_CASES_RESTRICTED`, `ROLE_PERMISSIONS`, `has_permission`, `ensure_permission`, `permissions_for_role`, `roles_with_permission`. All four keys have zero current role grants, including technical `super_admin`; unsupported roles are denied. No permission implies another. |
| Auth projection and current identity | [`auth.py::_auth_user_response`](../backend/app/api/v1/auth.py), [`AuthService.get_user_from_access_token`](../backend/app/services/auth_service.py), [`UserRepository.get_by_id`](../backend/app/repositories/user_repository.py), [`dependencies.py::get_current_user/require_permission`](../backend/app/api/dependencies.py). The API reloads the current nondeleted business account, active state, access revision and session; the permission projection uses its current database role. The token's earlier role does not supply authority. |
| Reviewed business account handoff | [`HrService.create_access_request/decide_access_request/_execute_admin_access_action`](../backend/app/services/hr_service.py) and [`User`](../backend/app/models/user.py). The existing handoff requests a validated business role and delegates account changes to the user service; it is not a per-operator HR permission/scope assignment facility. |
| Reviewed technical capability facility | [`SupportOperatorGrant`](../backend/app/models/support_cases.py), [`ALL_GRANTABLE_CAPABILITIES`](../backend/app/models/support_oversight.py), [`SupportCustody`](../backend/app/services/support_custody.py), [`SupportOperator`](../backend/app/models/support_identity.py). This is a separate support identity/custody system. Its technical grants neither add these HR keys nor supply business HR authority. No facility was reused or extended. |
| Monetary service gates and minimal vault projection | [`HrWorkforceService.list_compensation_terms/decide_compensation_term/read_advance/list_advances/get_reimbursement_for_review`](../backend/app/services/hr_workforce_service.py); [`HrService.get_employee_private`](../backend/app/services/hr_service.py). Restricted service entry points reject before record/audit lookup. Existing broader HR private-profile access returns null bank/account/tax/EPF/ETF fields without the separate payroll-sensitive key, including explicit reveal requests on synthetic own/other employee records. |
| Payroll service and resource independence | [`hr_payroll_snapshot.py::calculate_payroll_snapshot/approve_payroll_snapshot/read_payroll_snapshot/read_payroll_adjustments/read_frozen_payroll_source`](../backend/app/services/hr_payroll_snapshot.py), [`hr_payroll_export.py::_ensure_export_access`](../backend/app/services/hr_payroll_export.py), [`hr_payroll_settlement.py::close_payroll_period/record_payroll_settlement`](../backend/app/services/hr_payroll_settlement.py). Existing prepare/approve/sensitive gates and preparer-versus-approver/closer checks remain effective. These are narrower than distinct checker, Finance executor and closure authority; see the limitations below. |
| Restricted case scope | [`HrWorkforceService._check_hr_case_permission/_hr_case_scope/_find_hr_case/list_hr_cases/get_hr_case/close_hr_case`](../backend/app/services/hr_workforce_service.py). Active/nondeleted eligibility, current opener scope and current subject exclusion remain checked. Foreign, self-subject and orphaned scope is concealed with 404; authenticated disabled duties return 403. List content stays null; detail is restricted and notes remain encrypted. |
| Direct API gates | [`hr.py::CanPreparePayroll/CanApprovePayroll/CanReadPayrollSensitive/CanManageCases/get_payroll_policy`](../backend/app/api/v1/hr.py) and the actual compensation, payroll and case routes. All ten business roles were signed in normally with synthetic credentials and denied on 16 representative direct endpoints. The same 16 requests without authentication return 401. This is actual in-process ASGI/API verification, not browser or external HTTP deployment evidence. |
| CLI permission/projection/plan boundaries | [`garrisonctl_access.py::has_cli_permission/require_preview_permission`](../backend/scripts/garrisonctl_access.py), [`Context.identity/_check`](../backend/scripts/garrisonctl_common.py), [`garrisonctl_hr.py::_list_payroll_policies/_approve_payroll/_list_compensation/_compensation_summary/_list_cases/_case_metadata`](../backend/scripts/garrisonctl_hr.py). Four supported command families deny all 11 catalogue roles using the identity permission projection. Case lists exclude title/code/subject/content; compensation output excludes amounts/private detail. Existing actor/state-bound preview and readback tests passed. `Context.identity` caches within one CLI invocation; protected API calls still recheck current identity. Registry permission metadata alone is not enforcement: the settlement-summary handler forwards to the API, whose 403 maps to CLI `AUTH`. |

The unchanged
[`test_production_roles_keep_policy_gated_payroll_and_hr_cases_disabled`](../backend/tests/test_permissions.py)
and the existing role-matrix expectations remain intact. New tests assert that
`ROLE_PERMISSIONS` is restored and all four reverse grant sets remain empty.
The existing CFG-15 `case_probe`/`synthetic_cases` fixtures supply only an
in-memory exact-UUID case predicate for legitimate synthetic allow/deny checks.
Removing that fixture membership with the same ordinarily issued test token
denies service/API/CLI access again. It creates no account grant or assignment
facility. Adjacent, unchanged payroll/compensation tests use their existing
temporary synthetic capability fixtures; none are business approvals.

### Executed checks and receipts

Only existing tools and the existing `backend/.venv` were used. PostgreSQL
19.0 was freshly initialized under
`/private/tmp/garr73-hr01-wut01tpb/pgdata`, listening on `127.0.0.1:50073`;
task-owned nonpersistent Redis and empty HTTP mock storage used loopback ports
50074 and 50075. Test-only storage keys and ephemeral disposable signing/HR
keys were used. The task-only `run.py` clears inherited service credentials,
disables repository `.env` loading, retains `LOG_PURGE_ENABLED=false`, leaves
the scheduler allowlist empty and starts no worker/Beat. The empty mock storage
does not implement object writes; object-storage byte workflows were not
exercised or claimed verified.

The final combined run used newly created database `garr73_hr01_final`, upgraded
from empty to the single existing Alembic head `202605310116`. From the repository
root, the exact command was:

```bash
backend/.venv/bin/python /private/tmp/garr73-hr01-wut01tpb/run.py \
  --db garr73_hr01_final pytest -q -rs --durations=8 \
  --junitxml=/private/tmp/garr73-hr01-wut01tpb/acceptance.xml \
  tests/test_hr_restricted_permissions.py tests/test_permissions.py \
  tests/test_cfg15_case_boundaries.py tests/test_cfg16_account_reconciliation.py \
  tests/test_hr_case_scope.py tests/test_garrisonctl_hr_compensation.py \
  tests/test_session_revocation.py tests/test_auth.py tests/test_openapi_contract.py \
  tests/test_hr.py::test_hr_j_payroll_policy_gate_cases_and_cli \
  tests/test_hr.py::test_hr_payroll_snapshot_freezes_inputs_and_locks_one_approval \
  tests/test_hr.py::test_payroll_time_inputs_reconcile_locked_hours_and_deny_stale_download \
  tests/test_hr.py::test_payroll_leave_inputs_reconcile_ledger_and_deny_stale_download \
  tests/test_hr.py::test_hr_payroll_cli_confirms_snapshot_digest_and_reads_back \
  tests/test_hr.py::test_hr_payroll_export_cli_checks_exact_private_download \
  tests/test_hr.py::test_hr_payroll_settlement_cli_binds_private_evidence_and_balance \
  tests/test_hr.py::test_hr_payroll_correction_cli_binds_private_proposal_and_independent_review \
  tests/test_hr.py::test_hr_payroll_close_cli_verifies_reviewed_settlement
```

**Result: 316 passed, zero failures/errors/skips, 71.75 seconds.** There were
13 existing httpx cookie-deprecation warnings from `test_auth.py`.
Breakdown: 128 new HR-01 cases, 40 existing permission cases, 72 unchanged
CFG-15 cases, 27 unchanged CFG-16 cases, two case-scope cases, two compensation
CLI cases, six session-revocation cases, 28 auth cases, two OpenAPI cases and
nine selected HR/payroll/CLI cases. These verify the disabled gates, minimal
projections, legitimate fixture allow/deny results, subject/foreign-case
concealment, current identity, deactivation/deletion/revision revocation,
logout/password/session revocation and existing preparer/reviewer independence.
The new module also independently passed 128 cases before the combined run.

Additional executed commands:

- In `backend/`: `.venv/bin/ruff check tests/test_hr_restricted_permissions.py`,
  `.venv/bin/ruff format --check tests/test_hr_restricted_permissions.py` and
  `.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_restricted_permissions.py`
  passed. The scoped Mypy command checks the new function bodies and suppresses
  diagnostics in unchanged imported test modules; it is not full-repository typing.
- `backend/.venv/bin/python /private/tmp/garr73-hr01-wut01tpb/run.py --db garr73_hr01_final openapi --check`
  and `cd frontend && npm run api:types:check` passed without rewriting contracts.
- The task harness ran existing `alembic upgrade head` on the fresh final DB.
  The separate `garr73_hr01_rehearsal` DB ran `alembic upgrade 202605310115`,
  `schema_rehearsal.py seed`, `alembic upgrade head` and
  `schema_rehearsal.py verify`. One fictional user, employee, unapproved payroll
  policy, encrypted case and pending outbox record retained exact canonical
  hashes across the populated upgrade. The new outbox columns defaulted to null;
  no policy became approved. All three revision-114 unique indexes remained
  present/unique, and final readback checked they remained valid.
- `graphify update .` completed AST-only with no provider call, updating the
  existing ignored graph cache; HTML was skipped by its existing size limit.
  Task Markdown links/anchors, preservation fingerprints and `git diff --check`
  passed. No UI changed; no browser, Computer Use, frontend build or full-suite
  claim is made.

Earlier attempts are retained separately. The first new-test run passed 102
and failed 24 because its own assertions omitted required service pagination
and named a nonexistent CLI command. After those corrections, 115 passed and
11 failed because the new mock incorrectly assumed settlement-summary performs
an identity preflight; its actual handler delegates authorization to the API.
The final assertion uses the located approval-preview handler. These were test
assumption failures, not reproduced runtime defects. Initial Ruff formatting
findings and four new-test optional-actor typing errors were corrected.
An exploratory unscoped `mypy --check-untyped-defs` also reported 15 diagnostics
in unchanged imported test modules; those modules were preserved, and that
broader exploratory typing command is not claimed passing. The initial sandbox
loopback-bind denial was resolved through the authorized local-tool escalation.
The count-only task readback initially used the wrong plural table spelling;
it was corrected to the located `ActivityLog.__tablename__` (`activity_log`)
and the readback passed without an application or record change.

The local receipt directory is `/private/tmp/garr73-hr01-wut01tpb/`. It retains
the executable harness, baseline/index patches and hashes, execution gates,
JUnit/logs for each attempt, schema retention hashes, final database readback,
static/contract checks, task-only patch and final preservation receipt. Final
JUnit SHA-256:
`61a630fd7c4d8ee16962f40a4aa96436147d70da143f52c7ee82ffb3764ded4a`.
New regression module SHA-256:
`a18f1195623a15ab77eead57371e0d81422fdf0eab63cf326db981245659e623`.
Task-owned services are stopped after verification; synthetic database files
and receipts are retained locally for independent review.

### Policy, design and activation limitations

**Disabled-gate regression scope: `Verified`. Overall HR-01: `Partially Verified`.**

- **`BLOCKED_POLICY`:** [CFG-10](HR_WORKFORCE.md#cfg-10-approved-source-and-operator-evidence),
  [CFG-15](BUSINESS-ROLE-DECISIONS.md#cfg-15-local-verification-28-november-2026)
  and [CFG-16](BUSINESS-ROLE-DECISIONS.md#cfg-16-local-verification-28-november-2026)
  still lack an approved private mapping of each duty to explicit operator
  account/employee UUIDs, resource/employee/project scope, eligibility/effective
  windows, approver, review/revocation conditions and independent substitutes.
  Test UUIDs, role titles and reviewed technical-support grants cannot supply it.
- **Design dependency, no implementation:** business authorization currently
  reads role-wide grants. It cannot isolate an approved subset of otherwise
  identical role holders by employee/project/duty. Before any grant, the owner
  must approve the smallest explicit named-account scoped model consistent
  with the current identity/service architecture, including current eligibility,
  revocation and subject/self exclusions. No alternate RBAC catalogue or
  proposed symbol is presented as existing functionality.
- **Independence remains gated:** existing payroll primitives enforce
  preparer/checker and preparer/closer separation, but do not establish distinct
  checker, Finance executor/reconciler and closure actors. A reviewer can be the
  settlement recorder/closer in the existing synthetic regression. Case opener
  scope and subject exclusion are not independent investigator/decision/appeal
  authority; opener update/closure remains the current narrower workflow.
  Legacy payroll policy/period/run CRUD helpers also rely on their API permission
  boundary and are not claimed to have actor-aware per-record service grants.
  Scoped compensation/sensitive access by future approved operators, and a
  universal employee-link requirement for such operators, remain unverified.
  Keep all four permissions ungranted until these dependencies are approved.
- **`BLOCKED_AUTHORIZATION`:** real account/employee/project inspection,
  actual operator assignments, policy/grant activation, legitimate production
  allow/deny scenarios and post-activation readback require separate explicit
  owner authorization and approved scope. None was requested or attempted here.
  No exploit, real vulnerability reproduction, external probing or bypass was
  created. No live acceptance, load/concurrency qualification, new Finance
  execution workflow, case workflow or HR-02 implementation is claimed.

## GARR-74 HR-02 payroll policy local verification (2026-11-28)

**Local generic-facility verification: `Verified`. Overall HR-02:
`Partially Verified`; business policy remains `BLOCKED_POLICY`.** This entry
belongs only to HR-02 in the existing 60-finding contract. The separate
26-finding release thread and its reused HR-02 identifier remain unchanged.

### Scope, authority and smallest change

Started on existing Mac `main` at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. All 51 initial dirty files were
fingerprinted before work in
`/private/tmp/garr74-hr02-20261128-x078851z/baseline.json`. All 50 initial
files outside this ledger remain byte-identical; this ledger retains its
prior content except the 60-finding HR-02 row and this appended entry.

The repository review covered the owning HR guide/ledger, business-role and
permission records, CLI/schema/scope guides, actual policy and snapshot
services, schemas, routes and existing tests. No approved source or worked
examples were independently verified. The existing
[CFG-10 evidence register](HR_WORKFORCE.md#cfg-10-approved-source-and-operator-evidence)
continues to describe missing inputs. Proposed specifications, synthetic
fixtures, portal defaults and technical validation do not supply authority.

No runtime defect was reproduced. The existing `create_payroll_policy`,
`update_payroll_policy_draft`, `approve_payroll_policy`,
`validate_payroll_rules`, `validate_payroll_policy`,
`calculate_payroll_snapshot` and `approve_payroll_snapshot` were retained.
No formula, policy, currency support, permission, migration, dependency or
application service was added or changed.

Added only
[`test_hr_payroll_policy_versions.py`](../backend/tests/test_hr_payroll_policy_versions.py).
Existing tests did not directly compare a frozen snapshot before and after
reviewing a separate controlled policy version. The new regression closes
that coverage gap using synthetic `XXX` amounts and fictional references.
Service commits use savepoints inside an outer transaction that always rolls
back; exact-actor capability and time/leave mocks are local test fixtures,
not role grants, approved source records or operator assignments.

The regression exercises mismatched-example rejection without final approval
metadata, maker-only draft correction, stale review and self-review rejection,
independent review and separate policy-version review. It verifies exact
Decimal totals, the original compensation term, frozen roster, source CSVs,
encrypted snapshot bytes and digest through retry and independent snapshot
approval. An approved draft cannot be edited; a different roster, maker
approval and incorrect digest are rejected. It performs no direct record
tampering, financial execution or correction/recovery workflow.

### Executed commands and evidence

The task-only `run.py` clears inherited credentials and disables `.env`
loading. It permits socket connections only to its new loopback PG19 database;
email and rate-limit dependencies use in-process mocks. No Redis, storage,
mail provider, application server, worker or scheduler was started.
`LOG_PURGE_ENABLED=false` and the scheduler allowlist stayed empty.

From the repository root:

```bash
backend/.venv/bin/python /private/tmp/garr74-hr02-20261128-x078851z/run.py setup
backend/.venv/bin/python /private/tmp/garr74-hr02-20261128-x078851z/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr74-hr02-20261128-x078851z/run.py pytest \
  -q -rs --durations=6 \
  --junitxml=/private/tmp/garr74-hr02-20261128-x078851z/acceptance.xml \
  tests/test_hr_payroll_policy_versions.py \
  tests/test_hr_payroll_policy_validation.py tests/test_permissions.py \
  tests/test_openapi_contract.py \
  tests/test_hr.py::test_hr_j_payroll_policy_gate_cases_and_cli \
  tests/test_hr.py::test_payroll_time_inputs_reconcile_locked_hours_and_deny_stale_download \
  tests/test_hr.py::test_payroll_leave_inputs_reconcile_ledger_and_deny_stale_download
```

**Result: 122 passed, zero failures/errors/skips, 3.53 seconds.** Breakdown:
one new version-isolation case, 76 unchanged CFG-10 validation cases, 40
permission cases, two OpenAPI cases and three existing HR cases. These cover
missing/unsupported rules, invalid Decimal inputs, exact synthetic rounding
boundaries and examples, disabled current-role gates and real disposable-DB
time/leave reconciliation with stale-download rejection. The new snapshot
test mocks reconciliation results; the two existing source tests exercise
the actual reconcilers separately. Neither proves approved business policy.

Additional passing commands:

- In `backend/`: `.venv/bin/ruff check tests/test_hr_payroll_policy_versions.py app/services/hr_payroll_snapshot.py`,
  `.venv/bin/ruff format --check tests/test_hr_payroll_policy_versions.py` and
  `.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_payroll_policy_versions.py`.
  This is scoped typing of the new module, not repository-wide typing.
- `backend/.venv/bin/python /private/tmp/garr74-hr02-20261128-x078851z/run.py openapi --check`
  and `cd frontend && npm run api:types:check`; neither contract was rewritten.
- `backend/.venv/bin/python /private/tmp/garr74-hr02-20261128-x078851z/run.py script /private/tmp/garr74-hr02-20261128-x078851z/readback.py`:
  PostgreSQL `19.0`, database `garr74_hr02`, existing head `202605310116`;
  zero retained payroll policies/runs/lines/compensation/export/closure/correction/
  settlement rows, zero payroll role grants, and all three revision-114 unique
  indexes still valid and unique. The new test's policy approvals rolled back.
- `graphify update .` completed AST-only; ignored local graph output was
  refreshed, with HTML skipped by its existing size limit. Task Markdown
  links/anchors, preservation fingerprints and `git diff --check` passed.

The first new regression run also passed (one case). Four new-test Mypy
diagnostics were corrected before final verification. Initial sandbox
loopback bind/connect denials were resolved through the authorized local-tool
escalation; they were environment failures, not test passes. No approval
review was denied. No browser or Computer Use scenario was exercised: no UI
changed. No full-suite, live-payroll or load/concurrency qualification is claimed.

Local receipts, executable harness, source fingerprints, JUnit/logs and
readback are retained under `/private/tmp/garr74-hr02-20261128-x078851z/`.
Final JUnit SHA-256:
`cab51d84744522bf443e96b74bd1b658700b610b6e1a86fb6e33bbeb9f44a6fe`.
New regression SHA-256:
`9650f8f0368e63f1afb6edf12ee09975ab64f2c4f8922ab691d0d98613c88a54`.
The task-owned PostgreSQL process was stopped after checks; synthetic data
files and receipts were retained without deletion.

### Separate remaining blockers

- **`BLOCKED_POLICY`:** CFG-10 still lacks a verified approved source/version,
  jurisdiction/entity, applicable categories, currency, pay-period calendar,
  effective dates, calculation components/rates/bases/rounding and approved
  worked examples. Exact positive/zero/negative correction scenarios and
  source-specific boundaries cannot be verified without those examples.
  The generic monthly calculator checks formatting, period/compensation
  eligibility and supplied examples; it does not establish jurisdiction or
  source-approved category rules. Unsupported inputs remain rejected through
  existing validation. No new error key or calculation substitution was needed.
- **Authority dependency:** named independent policy/compensation/payroll
  reviewers and HR/Finance/correction duties, scopes, effective windows and
  account mappings remain missing. Roles, mock UUIDs and an opaque approval
  reference do not establish those assignments. The next business input is the
  restricted approved source, exact examples and independently reviewed duty
  record, referenced here only by opaque identifier/version.
- **`BLOCKED_AUTHORIZATION`:** real policy/access activation, live account or
  payroll-data inspection, payroll execution and environment readback are
  outside this assignment. No live data, payroll, external provider or Plane
  was accessed; no commit, push, merge, deployment or other finding was started.
  Business policy completion remains open.

## GARR-75 HR-03 retained safeguards local verification (2026-11-28)

**Retained local safeguards: `Verified`. Overall HR-03: `Partially Verified`;
`BLOCKED_POLICY` and `BLOCKED_AUTHORIZATION` remain.** This is HR-03 only in the
60-finding queue. The separate 26-finding release-thread HR-03 and every other
finding disposition remain unchanged. The durable
[local handoff](local-handoffs/GARR-75-HR-03.md) records exact sources, diagnostics,
commands, counts, cleanup and remaining acceptance boundaries.

### Scope and existing facilities

Work stayed in the existing Mac `main` checkout at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`. Before work, all 52 initially dirty
files and 926 source files were fingerprinted in
`/private/tmp/garr75-hr03-20261128-yw6_afao/baseline.json`. All 51 initially dirty
files outside this ledger remain byte-identical. This ledger retains its
prior content except the single 60-finding HR-03 row and this appended entry.

Inspected the actual
[`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py),
[`hr_payroll_correction.py`](../backend/app/services/hr_payroll_correction.py),
[`hr_payroll_settlement.py`](../backend/app/services/hr_payroll_settlement.py),
snapshot/export services, HR models, migration 057, schemas, routes, CLI and
`HRPayrollCorrections.tsx`/`HRPayrollFinance.tsx`. No in-scope runtime defect was
observed in the bounded checks; no application change was warranted.
`_locked_run`, `_closed_line`, `_latest_approved`, encrypted correction details,
predecessor/snapshot binding, signed Decimal delta and independent review were
retained. No correction-linked execution/reviewer receipt equivalent was found.
The original settlement events remain bound to the original export/run and
refuse new events after closure; identical original replay remains readback.

The actual correction parent is
`/api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections`. Supported GET-only
CLI diagnostics are `hr payroll correction list/show` (sensitive permission)
and `hr payroll settlement summary/events` (approve plus sensitive permission).
Local `capabilities --json` discovery and four mock-transport checks verified
these exact commands, paths and bounded list arguments. These service reads
append audit-view records; they are domain reads, not strictly write-free SQL.
Current payroll role grants remain empty, including for technical Super Admin.
No command was pointed at live data and no authority was added.

### Executed verification and disposal

Added only
[`test_hr_payroll_correction_boundaries.py`](../backend/tests/test_hr_payroll_correction_boundaries.py)
as executable regression coverage. The task harness cleared inherited
credentials, disabled `.env` loading and allowed socket connections only to its
fresh disposable loopback PostgreSQL 19. Email/rate-limit dependencies used
in-process mocks; no Redis, provider, application server, worker or scheduler
was started. `LOG_PURGE_ENABLED=false` and the empty scheduler allowlist stayed
in force. Existing migrations upgraded the fixture to single head
`202605310116`; no new schema, model, policy, route or grant was added.

Executed from the repository root:

```bash
backend/.venv/bin/python /private/tmp/garr75-hr03-20261128-yw6_afao/run.py pytest \
  -q -rs --durations=6 \
  --junitxml=/private/tmp/garr75-hr03-20261128-yw6_afao/acceptance.xml \
  tests/test_hr_payroll_correction_boundaries.py \
  tests/test_permissions.py tests/test_openapi_contract.py
```

**76 passed, zero failures/errors/skips, 2.66 seconds:** 34 new HR-03 cases,
40 unchanged permission cases and two unchanged OpenAPI checks. The new cases
comprise 17 database cases, 13 current/unsupported-role denial cases and four
GET-only CLI cases. Positive, negative and zero-net changed-components reviews,
ordinary stale/duplicate/invalid-total boundaries, maker denial, proposal and
decision replay, rejected and successor history, and closed-original event
rejection passed. No negative delta became a recovery or future deduction.
Every database case compared stored columns in nine original-evidence tables;
the three signed-delta cases also preserved original export bytes/digest,
snapshot, settlement and payslip responses. Service commits used savepoints
inside an outer transaction that rolled back every fixture and audit entry.
The seeded fictional `XXX` history and exact-actor capability mocks establish
neither company policy nor business execution authority.

Scoped Ruff lint/format and Mypy checks for the new module passed; lint also
covered the unchanged correction/settlement services. Existing contract tests
passed without regeneration. AST-only `graphify update .`, task Markdown
links/anchors, preservation fingerprints and `git diff --check` passed. Initial
new-test CLI expectations, formatting and three Mypy diagnostics were corrected
in tests only. An initial sandbox loopback-bind denial was resolved by the
authorized local-tool escalation; no approval review was rejected.

Read-only fixture readback confirmed PostgreSQL `19.0`, database `garr75_hr03`,
port `59352`, head `202605310116`, zero retained rows in all 12 inspected
payroll/employee/user/audit tables and three valid unique revision-114 indexes.
The task-owned PG19 process was stopped (`pg_ctl status` exit 3); its `pgdata`
and `pgsocket` directories were removed as requested. Mocks were released;
no Redis/mock service, task process or pending run remains. Prior tasks'
fixtures and real audit history were untouched. Receipts and harnesses remain
in `/private/tmp/garr75-hr03-20261128-yw6_afao/`, including
`acceptance.log`/`acceptance.xml`, `database-readback.json`, `diagnostics.json`,
network/source manifests, `disposal.json` and the final preservation receipt.
JUnit SHA-256:
`26b0e0701406c02b91f10d1c5ca48329538ef4363600a1d76e3a060a1fad703c`.

### Remaining business and acceptance gates

- **`BLOCKED_POLICY`:** CFG-10 has no owner-approved source/version/effective
  scope or exact scenarios for additional payment, negative approved recovery,
  zero net with changed gross/deductions, partial execution, overpayment and
  reversal. HR-01 has no approved named recorder/confirmer/reconciler duty
  mapping, scope/effective window or required independence from correction
  preparer/approver. Neither a negative delta nor an opaque evidence reference
  supplies recovery authority.
- **Unimplemented downstream acceptance:** separate append-only correction
  execution/recovery receipts, independent confirmation, direction/balance,
  partial/overpayment, failure/reversal, evidence uniqueness, operation replay,
  latest-chain/prior-execution accounting and concurrent execution remain open.
  Existing original-event closure tests do not verify those future behaviors.
  No nothing-due receipt, replacement statement or placeholder was introduced.
- **`BLOCKED_AUTHORIZATION`:** corrections settlement, receipts, reconciliation,
  transfer/recovery, new routes/grants, policy activation and every live action
  remain outside this task. No vulnerability/bypass reproduction, live/API
  workflow, browser/Computer Use, full-suite or concurrency/load qualification
  was performed. No commit, push, merge, deployment, Plane update, new branch,
  worktree or other task was started. The next input is the restricted approved
  scenario matrix and independently reviewed named-actor duty record, followed
  by a separate explicit assignment before implementation or activation.

## GARR-76 HR-04 original payslip local verification (2026-11-28)

**Original owner-read scope: `Verified`. Overall HR-04: `Partially Verified`;
replacement issuance remains `BLOCKED_POLICY` and `BLOCKED_AUTHORIZATION`.**
This entry concerns only HR-04 in the 60-finding queue. The separate 26-finding
release-thread row remains unchanged. See the
[local handoff](local-handoffs/GARR-76-HR-04.md) for exact commands, receipts,
policy gaps and limitations.

### Located behavior and reproduction outcome

Used the existing Mac `main` checkout at
`b2e3a300f84dfd4211684ea14b66b4f0e6d51b1f`, retaining cumulative work.
Inspected the owning
[workforce service](../backend/app/services/hr_workforce_service.py),
[snapshot/publication/read service](../backend/app/services/hr_payroll_snapshot.py),
[export service](../backend/app/services/hr_payroll_export.py),
[settlement/closure service](../backend/app/services/hr_payroll_settlement.py),
[models](../backend/app/models/hr.py),
[employee routes](../backend/app/api/v1/hr.py),
[HR middleware](../backend/app/main.py) and
[existing payslip UI](../frontend/src/pages/hr/HRPayslips.tsx).

**The documented mismatch was not reproduced through legitimate closure.**
`close_payroll_period` writes an immutable `HrPayrollClosure` containing the
reviewed snapshot, CSV and settlement digests; the period remains `locked` and
the run remains `approved`. Therefore the existing `locked` list/detail
filters still admit the original publication after actual service closure.
The [owning guide](HR_WORKFORCE.md#payroll-verification)
already describes the retained locked period. No historical row/status was
rewritten to manufacture a failing reproduction. No compatibility relaxation
or replacement implementation was warranted or made.

Added only
[`test_hr_payslip_closed_original.py`](../backend/tests/test_hr_payslip_closed_original.py)
and task documentation. Two positive regressions start with fictional eligible
employment/approved compensation and policy fixtures, then call the actual
calculation, independent run approval, original publication, export/payment
reconciliation and closure services. The positive-export case uses exact
Decimal `100.05 / 10.01 / 90.04` in synthetic `XXX`; the zero-net case closes
without inventing a payment or export receipt. Original publication and closure
receipts are obtained from the services, never seeded or patched.

Both cases verify linked-owner service reads and ordinary password/OTP login
followed by the existing `/api/v1/hr/me/payslips` list/detail endpoints, bounded
pagination and `no-store` responses. No authentication dependency is replaced.
Only fictional maker/reviewer capability checks and the local database session
factory are mocked; the current role catalogue remains unchanged. The tests
assert unpublished-list invisibility, publication/closure replay, exact receipt
digests and independent actor/timestamp evidence, unchanged owner amounts,
original CSV equality and direct-SQL preservation of every stored column in
the run, line, publication, export, settlement and closure tables. Three owner
view audits per case contain no amount payload. This establishes local owner
read behavior, not company policy approval or real payment evidence.

### Executed verification and preservation

Evidence: `/private/tmp/garr76-hr04-20261128-6gmea6q1/`. The sanitized harness
disables `.env` loading and allows connections only to its own loopback PG19
fixture. `LOG_PURGE_ENABLED=false`; no scheduler, Redis, object store or
external provider was started. SMTP and rate limiting use in-process mocks.

Final result: **159 passed, zero failures/errors/skips in 4.61 seconds**:

- Two new positive PG19 owner-read cases.
- 34 retained HR-03 correction/original/CLI boundaries.
- 76 existing payroll-policy validation cases, 40 permission cases and two
  canonical OpenAPI cases.
- Five existing publication, export, settlement, correction and closure CLI
  contract cases using mock transports.

Scoped Ruff, formatting and Mypy passed; frontend `npm run api:types:check`
passed without regeneration. The API/schema, generated contracts, UI, models,
migrations, grants and runtime services were unchanged. `graphify update .`
refreshed the ignored local graph AST-only. Task Markdown links/anchors and
`git diff --check` passed.

Read-only fixture readback confirmed PostgreSQL `19.0 (Homebrew)`, database
`garr76_hr04`, port `63892`, head `202605310116`, zero rows in the 12 inspected
payroll/employee/user/audit tables after rollback, no payroll role grants and
all three revision-114 unique indexes valid and unique. Task-only PostgreSQL
was stopped and its synthetic data/socket directories removed; receipts remain.
No real audit history was purged.

The initial 55 dirty-file fingerprints were retained. Unrelated concurrent
edits to `test_hr_annual_block_basis.py` and `test_site_attendance.py` were
separately fingerprinted and preserved. All other initially dirty files outside
this ledger remain byte-identical; this ledger changes only its single
60-finding HR-04 row and this appended entry. HEAD remains unchanged. Concurrent
staging changed the index; that staging was preserved without alteration by
this task, whose new tests/handoff and ledger delta remain unstaged. No branch/worktree,
commit, remote write, push, merge, deployment or Plane change occurred.

JUnit SHA-256:
`13a90f3ddc4a09c9a4b999b7c4bc928c8365d6e7a45a3bce843b90793f06a6c6`.
New regression SHA-256:
`b1a357679f1e7be926203a68849502d7d532a260e3714ce46679169cfd250288`.
Two initial new-fixture failures (compensation proposer field and a reserved
email domain) were corrected in the new test. A preservation guard also
stopped one run before collection for the concurrent edit. None established
an application defect; all final checks above passed.

### Missing policy and remaining acceptance

- **`BLOCKED_POLICY`:** CFG-10 still lacks the approved controlled correction
  and statement source/version/effective scope, exact positive/negative/zero-net
  examples and explicit settlement/recovery disposition. HR-03 has no approved
  correction-linked Finance execution/recovery/independent confirmation
  contract. Named independent preparer, approver, Finance executor/reconciler
  and original/replacement publisher duties, scope and effective windows are
  absent. No role title, opaque reference or test actor supplies this authority.
- **`BLOCKED_AUTHORIZATION`:** replacement statements, new publication receipts,
  routes/grants, publication-authority changes, policy activation and every live
  action remain outside this task. No original snapshot, publication, export or
  closed payroll was overwritten, reopened or deleted. No exploit or access
  bypass was attempted or produced.
- Replacement revision/predecessor/supersession, immutable corrected amounts,
  latest-version refusal, private historical reads, concurrency and correction
  status versus cash settlement are unimplemented and unverified. Approval
  alone does not establish payment. No browser/Computer Use, full-suite,
  concurrency/load or production acceptance is claimed. The tests cover actual
  service closure, not an invented historical `period.status="closed"` row.
  The next dependency is restricted approved policy and independent duty
  evidence, followed by separate authorization for downstream implementation.

## GARR-77 HR-05 financial safeguards local verification (2026-11-29)

**Scoped synthetic safeguards: `Verified`. Overall HR-05: `Partially Verified`;
approved duty reconciliation remains `BLOCKED_POLICY`, and actual assignment,
HR-01 activation and live verification remain `BLOCKED_AUTHORIZATION`.**
This entry is only HR-05 in the 60-finding queue. The separate 26-finding
release thread and all other rows, including cumulative HR-04 work, remain
unchanged. See the [local handoff](local-handoffs/GARR-77-HR-05.md) for the
located permission matrix, exact commands, source links and missing inputs.

Used existing Mac `main` at
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. Traced
[`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py),
the actual [HR router](../backend/app/api/v1/hr.py),
[permission definitions](../backend/app/utils/permissions.py),
[CLI](../backend/scripts/garrisonctl_hr.py), existing
[workspace](../frontend/src/pages/hr/HRWorkspacePage.tsx),
[salary-letter panel](../frontend/src/pages/hr/HRLettersPanel.tsx), and payroll
[snapshot](../backend/app/services/hr_payroll_snapshot.py),
[export](../backend/app/services/hr_payroll_export.py) and
[external settlement](../backend/app/services/hr_payroll_settlement.py) paths.
No application mismatch requiring a runtime fix was established; only
[tests](../backend/tests/test_hr_financial_boundaries.py) and task docs changed.

Retained constraints include effective-dated independently approved
compensation; payroll-period-before-employee locking and locked-history
refusal; approved inclusive capped benefit coverage; independent advance/
claim decision and external receipt confirmation; exact Decimal, digest,
amount/currency and receipt-version binding; salary previews from current
approved terms; encrypted retained evidence, sanitized domain audits and
revocation denial. Restricted permissions still have zero role grants.
Existing list-helper route boundaries and broad permission keys do not supply
an approved per-actor financial duty/scope mechanism. No parallel screen,
route, grant, policy or behavior change was made.

Final scoped run: **276 passed, zero failures/errors/skips in 12.79 seconds**
on task-only PostgreSQL **19.0**, database `garr77_hr05`, loopback port `52639`,
freshly migrated to actual head **`202605310116`**:

- **79 new cases:** 10 ordinary authenticated business-role API matrices
  (28 restricted monetary route/method combinations and salary-render denial
  each); 66 identity-gated CLI cases across 11 valid roles; three positive
  supported synthetic service/API workflows.
- Positive cases cover compensation dates and independent decisions, salary
  preview/revoked preview/draft denial, benefit coverage/ceilings, advance
  external confirmation and repayment replay, claim payable/independent
  receipt confirmation and replay, and revoked reads. A calculated/approved
  payroll run rejects retroactive compensation, records/reverses a synthetic
  external receipt through the existing API, retains export bytes and remains
  approved/locked. No bank payment was executed.
- 72 existing HR-01 permission/service/current-identity cases, 76 policy
  validators, 40 permission cases, two OpenAPI contracts, five mocked CLI
  contracts and two unchanged HR-04 regressions passed.

Evidence: `/private/tmp/garr77-hr05-20261129-3fjtf0c0/`. The sanitized harness
disables `.env` loading and permits connections only to its own PG19 fixture.
`LOG_PURGE_ENABLED=false`; no scheduler or external service was started.
Positive capabilities are exact fictional actor doubles; no role catalogue
was modified. Normal authentication/current-user resolution executes. Claim
receipt metadata was seeded as retained synthetic history: original file
bytes, upload/authenticity and real evidence custody are unverified. Supported
advance repayment and payroll receipt reversal are not paid-claim or
advance-funding reversal implementations.

Scoped Ruff, formatting and Mypy passed; AST-only graph update, task Markdown
links/anchors and `git diff --check` passed. No schema, API contract, model,
migration, UI or runtime file changed. Final JUnit SHA-256:
`5fa5a8ecfe0fe053624dd784fa5857ede5833afe5d79fdad36cc12ea2a3efe52`.
Read-only fixture readback found zero rows in 18 inspected financial tables,
no restricted grants and the three revision-114 unique indexes valid/unique.
Task-only PostgreSQL was stopped and generated data/socket directories were
removed; evidence receipts remain. Real audit history was untouched.

Missing inputs remain the restricted approved CFG-10 source/version/effective
policy and examples; CFG-10/16 named independent compensation, benefit,
advance, claim, Finance execution/reconciliation/reversal and letter duties;
verified scoped employee/business-account mapping; evidence custody and
external confirmation rules; and separate HR-01 implementation/activation
authority. Only opaque approved references belong here. No actual account,
policy, payment or payroll-sensitive import was inferred or activated.
Fully positive CLI-to-API financial E2E, persisted policy/grant revocation,
complete named-duty/stale/evidence/concurrency/failure-rollback matrices,
interactive UI and production acceptance remain unverified.

Preservation compares all 930 incoming files, the Git index and HEAD. Every
incoming file outside this ledger remains unchanged; this ledger permits only
the 60-finding HR-05 row and this appended receipt. No staging, commit, push,
merge, deployment, Plane change, real record access, bypass development or
other remote write occurred.

## GARR-78 HR-06 retained case safeguards local verification (2026-11-29)

**Scope:** GARR-78 / HR-06 in the existing **60-finding queue only**, on Mac
`main` at `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding
HR-06 assignment and all other finding entries remain unchanged. Incoming
HR-04/05 test/handoff files and cumulative ledger edits are preserved.

**Existing restricted opener safeguards: `Verified` within the executed
synthetic scope. Overall HR-06: `Partially Verified`; approved workflow
completion remains `BLOCKED_POLICY / BLOCKED_AUTHORIZATION`, with the case
permission ungranted.** No authorized application correction was established;
runtime behavior, UI/CLI, routes, roles/permissions, statuses, models, schemas,
migrations and generated contracts are unchanged. Changes are the
[10-case regression module](../backend/tests/test_hr_case_retained_boundaries.py),
this row/receipt and the [local handoff](local-handoffs/GARR-78-HR-06.md).

### Located retained behavior

The actual case code is
[`hr_workforce_service.py:9424–9569`](../backend/app/services/hr_workforce_service.py),
not the historical supplied line range. `_check_hr_case_permission`,
`_hr_case_scope`, `_find_hr_case`, `create_hr_case`, `list_hr_cases`,
`get_hr_case` and `close_hr_case` retain restricted permission, active/nondeleted
actor checks, opener-only scope, current linked-subject exclusion, row/subject
locks, encrypted details/new notes, metadata-only lists and reviewed-state
digest checks. Closed rows reject later updates. Historical plaintext note
read compatibility is retained without rewriting stored content. No universal
employee-link or independent reviewer/appeal authority is inferred.

The actual existing API is GET/POST `/api/v1/hr/cases`, GET
`/api/v1/hr/cases/{case_id}`, POST `/api/v1/hr/cases/{case_id}/close` in the
[HR router](../backend/app/api/v1/hr.py). Responses retain `no-store`, detail
supplies `X-HR-Case-Review`, and pagination is bounded/stable. Existing
[`hr cases` CLI handlers](../backend/scripts/garrisonctl_hr.py) and
[`HRCasePage.tsx`](../frontend/src/pages/hr/HRCasePage.tsx) were located and
source-traced without extension. Existing `investigating`, `action_taken` and
`closed` request values are unchanged; those labels do not supply approved
investigation or independent decision paths. No investigation, reviewer,
reassignment, appeal or new evidence action was exercised.

### Executed evidence and boundaries

Fresh disposable **PostgreSQL 19.0 (Homebrew)** at loopback `55463`, database
`garr78_hr06`, existing migrations to actual single head **`202605310116`**.
`LOG_PURGE_ENABLED=false`; no scheduled policy IDs. The isolated runner clears
inherited provider settings, disables `.env` loading and blocks every socket
outside this fixture. SMTP/rate-limit doubles stay in process. ASGI and CLI
mock transports use ordinary synthetic authentication, not real identities.
Exact fixture-UUID capability doubles leave the role catalogue unchanged and
do not supply assignments or policy authority.

- **Final combined run: 83 passed in 7.04s; 0 failures/errors/skips.** This is
  10 new HR-06 checks, 71 selected existing CFG-15 checks, one existing HR-01
  case-capability-removal check and one existing disabled-role-grant contract.
  The [handoff](local-handoffs/GARR-78-HR-06.md#executed-checks) records every
  selected test and the exact command. No full-suite or browser claim is made.
- New checks verify normal encrypted create/read/direct closure, retained
  legacy closed content, private lists/audits/logs, duplicate closure/creation,
  missing/malformed/stale review refusal without case/domain-audit changes,
  and unavailable vault-key refusal without creating a case/domain audit.
  Existing checks cover ordinary permission/authentication denials, opener and
  subject scope, pagination, locked subject recheck, decryption failure,
  disciplinary-vault isolation and private CLI reads.
- Scoped Ruff, new-test Ruff format and Mypy, OpenAPI `--check`, AST-only
  `graphify update .`, task Markdown links/anchors and `git diff --check`
  passed. Initial sandbox-bind and local runner/readback diagnostics were
  corrected; final receipts passed without application changes.
- Readback confirms PG19/head, no residual HR-06 case/employee/user rows after
  rollback, zero case-role grants, retain-only audit configuration and all three
  revision-114 unique indexes valid/ready. The task-only PostgreSQL process is
  stopped; its data and logs are retained without deletion or purge.

Receipts are under `/private/tmp/garr78-hr06-20261129-r8vwmfl8/`:
`final.log`/`final.xml`, invocation/source manifests, static/OpenAPI/network
receipts, database readback and preservation/disposal records. The new-test
SHA-256 is `80cedee32c1585aa4cb243951e8dfdb3a9289c158ca2ca4c4ba39d21d5258474`;
final JUnit SHA-256 is
`c43e7e44204d1461de6f18e8b41fea066d23103224a7fc51305d8f50098ceade`.
All 931 initial files outside this ledger are byte-identical; this ledger's
only changes are its 60-finding HR-06 row and this appended receipt. HEAD and
the staged diff remain unchanged.

### Policy and authorization gaps

- **CFG-15 `BLOCKED_POLICY`:** approved versioned management/HR case authority,
  terminology/status mapping, case scope, investigator/decision/appeal
  independence, conflicts/recusal, escalation/reassignment and evidence,
  retention/hold responsibilities remain missing. See the
  [checked CFG-15 policy gaps](BUSINESS-ROLE-DECISIONS.md#cfg-15-local-verification-28-november-2026).
- **CFG-16 / HR-01 `BLOCKED_POLICY / BLOCKED_AUTHORIZATION`:** approved private
  account/employee mapping, current case-specific named duties, scoped-grant
  design, eligibility/windows, independent substitutes/revocation and actual
  activation/readback are absent. A job title, opener or technical Super Admin
  cannot supply that authority. See [CFG-16](BUSINESS-ROLE-DECISIONS.md#cfg-16-local-verification-28-november-2026)
  and [HR-01](#garr-73-hr-01-restricted-permissions-local-execution-2026-11-28).
- **Future approved workflow only:** open case → investigation → submitted
  findings → independent decision/closure, followed by a separately assigned
  appeal reviewer after decision. Preserve old statuses; require current
  actor-bound assignment, subject/opener-as-checker/investigator-as-reviewer
  exclusions, reviewed-state digest/revision, exact case-linked private-vault
  evidence versions and retained decisions/reasons/addenda/reassignment/appeal
  history. Locate equivalent receipts before proposing any HR-model addition.
  These are gated design requirements, not implemented symbols or test results.
- **Unverified acceptance:** named/unassigned participant scope, investigator
  self-review, reviewer reassignment, independent appeal, cross-case evidence,
  stale independent-decision digests and immutable previous decisions have no
  approved workflow to exercise. Existing opener digest, encrypted text and
  closed-row retention are narrower safeguards; they do not complete HR-06.

No real case records/evidence, employee/account roster or private policy store
was read. No production activity, role/policy activation, data migration of
real records, commit, push, merge, deployment or Plane access/update occurred.
The [handoff](local-handoffs/GARR-78-HR-06.md) records exact sources, results,
limits, missing inputs and local receipt paths.

## GARR-79 HR-07 manual due application local verification (2026-11-29)

Scope: **HR-07 in the Garrisons 60-finding queue only** on existing Mac `main`
at `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding release
assignment, other finding entries and cumulative HR-04/05/06 work are retained.
No meaningful local runtime mismatch was established; no runtime correction,
scheduler, system identity, auto-approval, auto-apply, permission or policy was
implemented/enabled. Changes are bounded to the
[13 new regressions](../backend/tests/test_hr_employment_manual_due.py), this
row/receipt and [local handoff](local-handoffs/GARR-79-HR-07.md).

**Manual due query/application: `Verified` for the synthetic scope below.
Overall HR-07: `Partially Verified`; automatic activation remains
`BLOCKED_POLICY / BLOCKED_AUTHORIZATION`.**

### Located behavior

The actual [`HrService`](../backend/app/services/hr_service.py) entry points are
`list_due_employment_changes` (line 1385), `decide_employment_change` (1464) and
`apply_employment_change` (1509); the specification's earlier line references
are stale. Existing [HR routes](../backend/app/api/v1/hr.py) enforce sensitive
employee permission and ordinary authenticated actors. Due queries select only
approved, effective-on/before-`business_today()` changes for nondeleted
employees, flag revision mismatch and use stable effective-date/UUID ordering,
limit 1–50 and nonnegative offset. Responses retain `no-store`.

Manual apply rechecks exact ID, approved status, due date and employee revision,
retains independent review and records the real acting user's ID/time. The
existing manager boundary locks payroll periods, reporting lines, pending
leave requests ordered by UUID, employee and change, with employment history,
manager update, [LM-06 reroute](../backend/app/services/hr_workforce_service.py),
audit and notification/email-outbox rows in the same commit. Replay retains
one history/event. Rehire retains prior separation/history and starts one new
period/onboarding case without activating a portal account.

[`HRDueEmploymentChanges.tsx`](../frontend/src/pages/hr/HRDueEmploymentChanges.tsx),
[`HREmploymentChanges.tsx`](../frontend/src/pages/hr/HREmploymentChanges.tsx) and
[CLI handlers](../backend/scripts/garrisonctl_hr.py) were source inspected;
their existing manual review/apply paths are unchanged. The existing
[Celery maintenance schedule](../backend/app/tasks/celery_app.py) was located,
with no employment auto-apply task or approved actor/schedule configuration.
Unrelated scheduled leave accrual supplies no authority. Employment-change
response states remain `proposed`, `approved`, `rejected`, `applied`; no
withdrawal workflow/state was invented or tested.

### Actual evidence and limits

Fresh disposable **PostgreSQL 19.0 (Homebrew)**, database `garr79_hr07`, loopback
port `57997`, existing migrations to actual single head **`202605310116`**.
`LOG_PURGE_ENABLED=false`; no scheduled leave policy IDs. The local runner
clears inherited provider settings, disables `.env` loading and permits only
its own PG19 socket. HTTP uses ASGI with ordinary synthetic password/OTP login
and unchanged grants; SMTP/rate limiting use in-process doubles. New fixtures
roll back through outer transactions/savepoints. Historical rehire inputs are
explicitly fictional source rows, not live records or automatic receipts.

- **17 passed in 5.76s, 0 failures/errors/skips:** 13 new manual due/apply cases,
  the existing dated/concurrent-apply and LM-06 manager/leave serialization
  regressions, and two OpenAPI contract checks. One existing Celery `queue`
  deprecation warning. The [handoff](local-handoffs/GARR-79-HR-07.md#executed-checks)
  records the exact command and scenario/results matrix.
- New cases cover due/future/proposed/rejected filtering, stable minimal and
  bounded pages, date gates, exact replay, stale revision refusal and later
  manual success for another ID, atomic manager reroute/notification/outbox,
  staged-failure rollback/retry, retained rehire history and no duplicate
  history/period/onboarding. No exploit or bypass was reproduced.
- Scoped Ruff, new-test format/Mypy, AST-only `graphify update .`, task Markdown
  links/anchors and `git diff --check` passed. An initial new-test async-generator
  assertion error was corrected in the test only; the runtime was preserved.
- Readback confirms PG19/head, no residual HR-07 fixture employees/users/leave
  types, unchanged role catalogue and three valid/ready/unique revision-114
  indexes. The existing concurrency tests commit their own synthetic records
  in this disposable fixture. Its task-only PostgreSQL process is stopped;
  data/logs remain retained without deletion/purge.

Receipts: `/private/tmp/garr79-hr07-20261129-m3u25w0k/`, including
`final.log`/`final.xml`, source/network/static receipts, database readback,
preservation and disposal. New-test SHA-256:
`a1d16c4cd38157719fdf02c1297bd3673931aaebb9e82f1bf9f49218d9d14fd1`.
Final JUnit SHA-256:
`f6662bacbc867e1bc6f5d482a55d0695f7c5f211e7431c908b7ab29fe15599cf`.
All 933 initial files outside this ledger are byte-identical; this ledger's
changes are only its 60-finding HR-07 row and appended receipt. HEAD,
branch and staged diff are unchanged.

### Missing approvals and open acceptance

- **`BLOCKED_POLICY`:** approved versioned cadence/timezone, effective window,
  due selection/batch limit, policy source, conflict reporting/retry and
  operational custody expectations were not supplied. No schedule was enabled.
- **`BLOCKED_AUTHORIZATION`:** approved execution identity and current scoped
  authorization, key/actor custody, owner and revocation/independence terms are
  absent. No synthetic user, job title, technical Super Admin or other scheduler
  supplies them. New identity/grants and automatic implementation/activation
  remain unauthorized.
- A later separately authorized implementation must reuse the existing Celery
  maintenance path and application service/locks with exact approved change
  IDs/revisions/due dates and atomic current-state/eligibility/reroute checks.
  Bounded scheduled processing, individual stale-item continuation, system and
  policy-source receipts, automatic replay/concurrency and live readback remain
  unimplemented/unverified. No future/rejected/withdrawn item may auto-apply;
  locate an approved withdrawal contract before adding one.
- No browser/Computer Use, full-suite, exactly-once transport or production
  acceptance claim. No real records, live account/policy reads or changes,
  external providers, worker/beat, commit, push, merge, deployment or Plane
  access/update. Section 5.1's automatic acceptance remains open; the existing
  authorized manual due query and reviewed apply remain available.

## GARR-80 HR-08 existing recruitment local verification (2026-11-29)

Scope: **HR-08 in the Garrisons 60-finding queue only**, on the existing Mac
`main` at `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding
release assignment, cumulative HR-04–07 and unrelated edits are preserved.
No competing checkout or task was created.

**Existing ordinary recruitment: `Verified` for this bounded synthetic scope.
Overall HR-08: `Partially Verified`; independence acceptance remains
`BLOCKED_POLICY`.** Management has not approved new recruitment maker/checker
policy. No authorized runtime mismatch requiring a fix was established.
Changes are [13 ordinary-flow tests](../backend/tests/test_hr_recruitment_existing_behavior.py),
this finding's row/receipt and the [local handoff](local-handoffs/GARR-80-HR-08.md).
Application services, approval rules, roles/grants, schema/migrations, CLI, UI
and generated contracts are unchanged; ordinary hiring remains available.

### Located identity and decision boundaries

- Actual methods in [`hr_workforce_service.py`](../backend/app/services/hr_workforce_service.py)
  are `decide_requisition` at 635–684 and `decide_offer` at 1504–1609; the supplied
  line references are stale. `HrService` inherits both methods. All located
  API/CLI/browser callers, create/reissue paths, schemas, migrations and actual
  migrated columns were inspected before testing; the handoff lists them.
- [`HrRequisition`](../backend/app/models/hr.py) has nullable `requested_by_id`,
  set to the creating actor, approval actor/time and inherited timestamps. No
  requisition submitter column or proposal-version maker receipt exists.
  [`HrOffer`](../backend/app/models/hr.py) has `version_number`, timestamps,
  approval actor/time, validity, supersession links and document binding; no
  offer maker or submitter column was found. Creation/reissue/submission audit
  events record actual actors, but do not establish the missing independence
  contract or immutable maker/submitter evidence per reviewed revision.
- Both decision routes require `CanManageRecruitment`; non-submission
  requisition decisions and offer approval additionally use existing
  `hr:employees:sensitive`. Source inspection found no original-maker/submitter
  comparison for these recruitment approvals. No self-approval demonstration
  or vulnerable workflow reproduction was executed.
- Timestamp preconditions and the offer expected version are optional in the
  schemas. Supplied mismatches are refused under row locks. CLI supplies the
  current requisition timestamp and current offer timestamp/version; the
  hiring UI omits the requisition timestamp and supplies only the offer
  version. No caller or business rule was changed. These tests cannot establish
  mandatory stale refusal for every caller.

### Executed checks and receipts

Evidence: `/private/tmp/garr80-hr08-20261129-_4wgfw0q/`. Fresh **PostgreSQL
19.0 (Homebrew)**, database `garr80_hr08`, loopback port `58517`, existing
migrations to single head **`202605310116`**. The runner disables `.env`, clears
inherited provider configuration, rejects socket connections except to this
fixture and keeps `LOG_PURGE_ENABLED=false`. SMTP/rate limiting use local
doubles; API uses ASGI and ordinary synthetic password/OTP authentication.
Fixed distinct creator/submitter/reviewer HR Managers and an unrelated
Quantity Surveyor are linked to fictional fixture employees, using unchanged
catalogue grants. No actor/permission/current-user override or new grant.

- **13 new cases passed:** actual requisition creator/submission/review audits,
  ordinary approval/open/read/filter and reasoned rejection; supplied stale
  requisition timestamp and offer timestamp/version refusals with unchanged
  domain columns/events; deadline-inclusive acceptance and later expiry;
  issued terms retained; one vacancy, normal conversion and exact replay with
  one onboarding/history record and no portal account; draft/reissue salary
  denial; past-validity/open-offer conflict; unrelated/anonymous access denial;
  existing frozen correspondence and digest review; read-only CLI status and
  current distinct-reviewer preview. No self/subject decision test.
- **Two existing OpenAPI contract checks passed.** Final combined run:
  **15 passed in 6.66s; 0 failures, 0 errors, 0 skipped, 0 warnings.**
  [Exact commands and scenario limits](local-handoffs/GARR-80-HR-08.md#executed-verification)
  are in the handoff. Ruff lint, new-test format/type checks, AST-only graph
  update, task Markdown links/anchors and `git diff --check` passed.
- The first run also passed 15/15 in 6.63s, with 19 deprecation warnings from
  the new helper's `Result.tuples()` call; ordinary tuple conversion removed
  them. No application fix. Initial readback's assumption that all audit rows
  should be empty failed: synthetic domain counts were zero and 38 expected
  error request audit rows remained. The corrected readback preserves/reports
  those events and confirms domain rollback; both receipts remain local.
- Final JUnit SHA-256:
  `fed0866dced0750ec3fadef712552d283f03ff7e26583f60e8e1694fc1e1f509`.
  Readback confirms PG19/head, zero fixture business records, unchanged grants
  and purge disabled. The task-only PG process is stopped; data/logs remain.
  No app server, worker, scheduler, real records or external provider was used.

### Unapproved policy and remaining acceptance

Management-approved maker/submitter evidence per proposal/version, reviewer
eligibility, mandatory current revision binding and restricted reconciliation
for unknown legacy makers remain absent. Self/subject/maker exclusions and
self-approval denial were not implemented or demonstrated. No historical maker
was invented, audit-derived backfill performed or past offer rewritten.
The positive distinct-reviewer and supplied-precondition tests do not close
the conditional section 5.1 independence acceptance. Future policy work needs
the actual management decision and separate implementation authorization;
existing sensitive permissions, validity, headcount, issued terms, compensation
and correspondence gates must be preserved. Current recruitment is unchanged.

No browser/Computer Use, CLI apply, full-suite, concurrency, production or live
policy-acceptance claim. Existing broader tests containing self-approval steps
were not run. Of the 936 initial files, every file outside this ledger is
byte-identical, including cumulative HR-04–07; ledger changes from task start are only the
60-finding HR-08 row and this appended receipt. HEAD/branch/staged diff are
unchanged. No staging, commit, push, merge, deploy, Plane access/update, actor
change, permission grant, historical update, purge or remote write occurred.

## GARR-81 HR-09 CLI parity local verification (2026-11-29)

Scope: **HR-09 in the Garrisons 60-finding queue only**, on existing Mac `main`
at `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding release
assignment, HR-10 and cumulative HR-04–08 work remain unchanged. All six
requested commands already existed. The original 11 CLI mock checks passed;
expanded regression coverage reproduced 24 failures/16 passes before fixes.

**Ordinary local CLI parity: `Verified`. Overall HR-09 remains `PARTIAL` for
actual company actor/source and live acceptance.** No live work is authorized
by this receipt. The [handoff](local-handoffs/GARR-81-HR-09.md) records actual
command/API grammar, gates, exact commands, receipts and verification limits.

### Changes tied to reproduced mismatches

[`garrisonctl_hr.py`](../backend/scripts/garrisonctl_hr.py) retains existing
registrations and API paths, binds plans to actor/origin, exact revision and
selection, full target-response hash and payload/source digest, and checks
the actual advertised actions. `_leave_requests_decide` now summarizes final
route/status/actions instead of treating legacy manager recommendation as
authority. Notes and supporting/fallback/restoration references are omitted
or hashed in terminal output; Decimal values retain exact precision.

Baseline apply verifies employee/type/year, policy, source hash, dates, recognized
credits, receipt ID/digest, saved reviewer and exact selected balance. A fresh
same-actor preview can inspect/replay the existing receipt without another
credit/adjustment. Supervisor decisions verify the API's post-commit refreshed
scheduling response and follow up through the existing self queue. There is
no supervisor final-detail GET; queue absence alone is insufficient. Fallback
and refresh compare committed revisions/routes/actions and fallback fields;
fallback verifies the saved recording actor. The CLI now forwards the existing
optional `--restoration-reason` field through route-refresh and its actual
restoration gate. Current-route refresh may preserve the revision.

Four additive nullable fields in [HR schemas](../backend/app/schemas/hr.py)
expose already persisted baseline receipt digest/reviewer, supervisor decision
actor and HR fallback recording actor. The
[service](../backend/app/services/hr_workforce_service.py) supplies those
existing values. No endpoint, grant, policy, ledger rule, model, migration,
lock order, scheduler or transaction boundary changed. OpenAPI and frontend
types were regenerated; the [CLI guide](CLI_ADMINISTRATION.md#workforce-administration)
documents only located commands and their tested behavior.

### Executed evidence and remaining boundary

Fresh disposable **PostgreSQL 19.0 Homebrew**, database `garr81_hr09_test`,
loopback port `59601`, existing migrations to head **`202605310116`**.
`LOG_PURGE_ENABLED=false`; no scheduled policy IDs. The runner disables `.env`
loading, clears provider configuration and restricts sockets to its own PG19.
New fixtures use ordinary password/OTP authentication with distinct linked
synthetic actors and unchanged grants; SMTP/rate limiting use local doubles.
Fictional stored source rows are test inputs, not company approval. New API
fixtures exercise real service commits and stored readback inside outer test
transactions/savepoints, then roll back; existing synthetic history is retained.

- **95 passed in 30.28s; 0 failures/errors/skips**, including 40 new HR-09 cases:
  40 CLI mocks, 11 real CLI/API cases, 38 existing baseline cases, three existing
  actor/privacy/compatibility cases, one command-discovery and two OpenAPI checks.
  One existing Celery `queue` deprecation warning.
- Actor/target/payload changes, stale/replayed revisions, incomplete/wrong
  receipt/actor/digest/actions, readback failure, dry-run/explicit assent,
  baseline replay, final supervisor and independent HR routes, temporary
  restoration, stale-assignment refresh and current-route no-op are covered.
  Standard authorization denials only; no exploitation or bypass reproduction.
- Scoped Ruff/Mypy, new-fixture format, OpenAPI export/check, generated-type
  regeneration/check, frontend TypeScript, AST-only graph update, task Markdown
  links/anchors and `git diff --check` passed.
- Earlier fixture timestamp/insert-order and aggregate-count assertion failures
  were corrected in test setup; their receipts are retained. No business guard
  was weakened and no audit/history was purged to make tests pass.
- Readback confirmed PG19/head, zero residual HR-09 fixture users/employees,
  18 retained synthetic baseline receipts and 562 audit rows across runs, and
  all three revision-114 indexes unique/valid/ready. The task-only PG process
  is stopped, with its data/logs retained.

Evidence: `/private/tmp/garr81-hr09-20261129-bii8olb7/`, especially
`final-v3.log`, `final-v3.xml`, network/source manifests, database readback and
preservation/disposal receipts. Final JUnit SHA-256:
`653a89de6117e7bc13e918e5e9f0eb2b20fb9df4f22b2ff0b41c7ce78d53df5c`.

Actual company actor assignments, approved baseline source/custody and policy
configuration, live readback and future publication remain outside this local
assignment. Updated CLI receipt verification needs the matching additive server
fields and fails closed without them. No browser/Computer Use, full-suite,
release CI, production-data or deployment acceptance claim. No real data,
direct SQL business mutation, permission/policy activation, staging, commit,
push, merge, deployment, Plane change or remote write occurred. Preservation
receipts compare all 938 initial files and the ledger's task-start snapshot;
the ledger delta is only its 60-finding HR-09 row and this appended receipt.

## GARR-82 HR-10 accepted lifecycle CLI inventory (2026-11-29)

Scope: **HR-10 in the Garrisons 60-finding queue only**, on existing Mac
`main` at `a3698331e041fdc39b1227b0e1c2d1656aee83fe`. Incoming HR-04–09 and
unrelated work are retained. The separate 26-finding release assignment is
unchanged. See the [local handoff](local-handoffs/GARR-82-HR-10.md) for exact
commands, source identity, receipts and verification limits.

**Inventory: `Verified` locally. Overall lifecycle CLI acceptance: `Partially
Verified`.** No missing **accepted** command was established that justified a
runtime change. Existing partial paths and policy/authorization blocks below
remain open; command registration alone does not close them. No application,
API/schema, permission, policy, migration, UI or test file changed in HR-10.

### Inventory method and evidence boundaries

The inventory compares actual [HR routes](../backend/app/api/v1/hr.py),
[CLI registrations and handlers](../backend/scripts/garrisonctl_hr.py),
[service decisions](../backend/app/services/hr_workforce_service.py),
[permission grants](../backend/app/utils/permissions.py),
[current permission matrix](ROLES_AND_PERMISSIONS.md#hr-permissions),
[CLI contract](CLI_ADMINISTRATION.md#workforce-administration) and owning
requirement packets P01–P15 above. The current registry has **202 HR commands,
104 mutating**; the router has **286 decorated routes**. These are discovery
counts, not 202 executed workflows or a requirement for 286 commands.
The source-only portal comparison included `HRWorkspacePage`, `HRTimePanel`,
`HREmploymentChanges`, `HRPayrollCorrections`, `HRCasePage` and their actual
`frontend/src/api/hr.ts` callers. No browser interaction is claimed.

All API paths below are relative to `/api/v1/hr`. Braced IDs denote the
route's exact UUID selector. Commands omit only the `garrisonctl` prefix.
Where multiple actions share a row, their respective verbs/paths are stated.

- **IMPLEMENTED** means the accepted command exists and the named focused
  checks exercise its indicated contract. Mock transport is distinguished
  from real authenticated API/database execution; this is local coverage.
- **PARTIAL** means commands exist but the identified receipt or verification
  limitation remains. These rows are not full end-to-end acceptance.
- **BLOCKED** means an absent business policy/authority prevents operational
  acceptance, even where dormant commands and synthetic tests exist.
- **MISSING** is reserved for a verified absent accepted CLI action. **None
  established in this inventory.** An internal endpoint or a proposed policy
  does not itself create a CLI requirement.

`DISC` below means the executed command-discovery/global-argument test in
[`test_garrisonctl.py`](../backend/tests/test_garrisonctl.py) and canonical
[`test_openapi_contract.py`](../backend/tests/test_openapi_contract.py).
`BASE` means `test_garrisonctl_hr_cli_preview_and_apply` in
[`test_hr.py`](../backend/tests/test_hr.py), using mock HTTP.
`CAT` means the executed independent-matrix/default-denial checks in
[`test_permissions.py`](../backend/tests/test_permissions.py), especially
`test_production_roles_keep_policy_gated_payroll_and_hr_cases_disabled`.
These evidence labels do not replace the specific behavioral tests in each row.

### Accepted administrative coverage matrix

| Lifecycle action / status | Existing command(s) | Actual API and current gate | Concrete execution evidence / remaining limit |
| --- | --- | --- | --- |
| Employee create, read, revision-bound update/status — **PARTIAL** | `hr employees list/get/create/update/transition` | GET/POST `/employees`; GET/PATCH `/employees/{employee_id}`; POST `.../status`. Employee read/manage/sensitive permissions respectively; service transition rules retained. | BASE exercises create and GET readback. Manager update paths are checked by [`test_garrisonctl_hr_manager_accounts.py`](../backend/tests/test_garrisonctl_hr_manager_accounts.py). Other update/status CLI branches are DISC/source-only in this run; no blanket employee-lifecycle pass. |
| Manager/account reconciliation — **IMPLEMENTED** | `hr employees manager-account-review/link-account`; manager field through `employees update` | GET `/manager-account-review`; POST `/employees/{employee_id}/link-account`; PATCH employee. Sensitive read, director `users:manage` linking, existing manager validation; no project or permission grant from linking. | [`test_garrisonctl_hr_manager_accounts.py`](../backend/tests/test_garrisonctl_hr_manager_accounts.py): minimal bounded reads, denied reads, exact target, stale/foreign receipts, successful mapping and preserved role/project boundaries. |
| Organization and access-request lifecycle — **PARTIAL** | `hr departments list/create`, `hr positions list/create`, `hr access-requests list/create/decide` | GET/POST `/departments`, `/positions`, `/access-requests`; POST `/access-requests/{request_id}/decision`. Employee read/manage, sensitive HR review versus director fulfillment; no technical Super Admin business shortcut. | DISC and actual handlers/services. Legacy organization/access-create handlers return POST receipts without independent GET verification. No additional account fulfillment was exercised for this inventory. |
| Workbook draft reconciliation — **PARTIAL** | `hr workbook-reconcile` | POST `/imports/workbook-preview`, `/imports/workbook-apply`; employee management and existing role/identity validation. | BASE verifies reviewed hash and apply counters through mock HTTP. No actual roster was supplied; apply counters alone are not independent company readback. |
| Reviewed employment changes, profile name correction, renewal and rehire — **PARTIAL** | `hr employees periods/periods-missing-start`, `hr employees changes list/due/propose/decide/apply` | GET employment periods and `/employment-changes/due`; GET/POST `/employees/{employee_id}/employment-changes`; GET exact change; POST `.../{change_id}/decision` and `/apply`. Employee read or sensitive access; independent review, employee revision and `business_today()` due date. | Actual API/service checks `test_employee_profile_edits_conflict_and_names_require_review`, `test_hr_employment_change_independent_dated_and_applied_once` in [`test_hr.py`](../backend/tests/test_hr.py), plus [`test_hr_employment_manual_due.py`](../backend/tests/test_hr_employment_manual_due.py). CLI propose/decide/apply have actor-bound plans and GET readback in source; only DISC exercised those CLI branches here. Automatic scheduling remains HR-07 blocked. |
| Requisitions — **IMPLEMENTED** for ordinary existing behavior | `hr requisitions list/status/create/decide` | GET/POST `/requisitions`; GET exact requisition; POST `.../{requisition_id}/decision`; recruitment management, sensitive employee permission for non-submit decisions, plus existing state/version rules. | `test_requisition_cli_protects_private_input_and_binds_decision` in [`test_garrisonctl_hr_requisitions.py`](../backend/tests/test_garrisonctl_hr_requisitions.py) (mock). [`test_hr_recruitment_existing_behavior.py`](../backend/tests/test_hr_recruitment_existing_behavior.py) verifies current API/service behavior. HR-08's proposed independence contract remains blocked, not implemented by this inventory. |
| Candidates and applications — **IMPLEMENTED** | `hr candidates list/status/create`; `hr applications list/status/create/stage/activity/shortlist/withdraw` | GET/POST `/candidates`, `/applications`; GET exact records/activity; PATCH `/applications/{application_id}/stage` for stage, shortlist and withdrawal. Recruitment management and existing capacity/withdrawal rules. | [`test_garrisonctl_hr_applications.py`](../backend/tests/test_garrisonctl_hr_applications.py), and `test_garrisonctl_shortlist_rechecks_application_and_verifies_stage` / `test_garrisonctl_withdrawal_requires_matching_preview_without_printing_reason` in [`test_hr.py`](../backend/tests/test_hr.py): mock stale plans, private input and saved state. |
| Interviews — **IMPLEMENTED** | `hr interviews list/schedule/update` | GET/POST `/interviews` (application filter/selector); PATCH `/interviews/{interview_id}`; recruitment management and current application/interview state. | `test_interview_cli_checks_private_inputs_and_reads_saved_state` in [`test_garrisonctl_hr_interviews.py`](../backend/tests/test_garrisonctl_hr_interviews.py), mock HTTP. |
| Offers/version reissue/conversion — **IMPLEMENTED** for ordinary existing behavior | `hr offers list/status/draft/decide/reissue/convert` | GET/POST `/offers`; GET exact offer; POST `.../{offer_id}/decision`, `/reissue`, `/convert`; recruitment management, sensitive employee permission for approval, existing state, supplied version/timestamp, accepted offer and requisition capacity. | [`test_garrisonctl_hr_offers.py`](../backend/tests/test_garrisonctl_hr_offers.py) plus BASE (mock), and existing recruitment API/service module above. These do not establish HR-08's absent mandatory independence policy. |
| Reviewed candidate correspondence — **IMPLEMENTED** | `hr correspondence templates/list/status/draft/decide` | GET `/candidate-correspondence/templates`; GET/POST `/applications/{application_id}/correspondence`; GET exact draft and POST exact draft `/decision`; recruitment management and frozen-content/independent-review gates. | `test_correspondence_cli_workflow` in [`test_garrisonctl_hr_correspondence.py`](../backend/tests/test_garrisonctl_hr_correspondence.py): mock issued/rejected states and content/version binding. |
| Onboarding and probation — **IMPLEMENTED** | `hr onboarding list/status/create/task/probation` | GET/POST `/onboarding`; GET exact case; PATCH `/onboarding/tasks/{task_id}`; POST `/onboarding/{case_id}/probation-review`; onboarding management, task/revision and linked employee rules. | `test_onboarding_cli_checks_task_snapshot_and_probation_revision` in [`test_garrisonctl_hr_onboarding.py`](../backend/tests/test_garrisonctl_hr_onboarding.py), mock HTTP. |
| HR vault version upload/review/download — **IMPLEMENTED**, mocked storage only | `hr documents list/status/upload/upload-version/decide/download` | GET/POST `/documents`; GET exact document; POST exact `/versions`, `/versions/{version_number}/decision`; GET `/download`. Document permission plus existing category/subject/version and independent-review rules. | `test_cv_cli_reviews_exact_version_and_checks_download_origin` in [`test_garrisonctl_hr_documents.py`](../backend/tests/test_garrisonctl_hr_documents.py): mock portal + test-created loopback file server, pinned origin, checksum, no credential forwarding, immutable version and private output. No real MinIO/provider integration claimed. |
| Published calendar administration — **PARTIAL** | `hr calendars list/show/create/update/decide` | GET/POST `/calendars`; PATCH `/calendars/{calendar_id}`; POST exact `/decision`. Attendance recording; policy management for review/publication; current revision and independent reviewer. | `test_work_calendar_requires_independent_review_and_preserves_published_rules` in [`test_hr.py`](../backend/tests/test_hr.py) exercises API states. CLI is DISC/source-only here; `_calendar_change` has current-revision plan and readback. |
| Whole-shift roster allocation/cancellation — **PARTIAL** | `hr roster list/show/allocate/cancel` | GET/POST `/roster`; GET exact allocation; POST `/roster/{allocation_id}/cancel`; attendance recording, published schedule, project/employee checks and existing overlap/period locks. | `test_hr_roster_serializes_overnight_overlaps_and_preserves_attendance` in [`test_hr.py`](../backend/tests/test_hr.py), service/PostgreSQL. CLI is DISC/source-only here; `_roster_allocate/_roster_cancel` retain exact allocation ID, hashes and GET readback. |
| Manual attendance, correction requests, timesheets and overtime — **IMPLEMENTED** through canonical commands | `hr attendance create/show/list/decide`; `hr attendance corrections create/show/list/decide`; `hr timesheets list/show/create/decide`; `hr overtime list/show/create/decide` | GET/POST each collection; GET exact record; POST exact `/decision`. Recording for create/read; attendance approval for review. CLI also requires recording on review. | Four parameterized `test_hr_time_cli_previews_private_input_and_binds_revision` cases in [`test_hr.py`](../backend/tests/test_hr.py) (mock), and real authenticated `test_hr_g_calendars_attendance_timesheets_and_overtime`. Owner-only JSON, actor-bound plan, full-record hash, server revision where supported, sanitized POST/GET receipt. Correction decisions have no request `expected_revision` field: the CLI hashes the current correction; the service rechecks the pinned entry revision, independent approver, site workflow and payroll/timesheet locks. No schema invented. |
| Legacy attendance correction shorthand — **PARTIAL** | `hr attendance correction` | POST `/attendance/corrections`; recording permission and same service guards. | DISC/source only. `_attendance_correction` returns the create response without GET readback and includes the reason in its plan/response. Prefer existing `hr attendance corrections create/decide` with private JSON for the reviewed administrative workflow; shorthand remains backward compatible. |
| Attendance CSV import — **IMPLEMENTED** | `hr attendance import` | POST `/attendance/imports/preview` and `/apply`; attendance recording, validated bounded CSV, exact server digest and open periods. | [`test_hr_attendance_import.py`](../backend/tests/test_hr_attendance_import.py): real CLI→authenticated API→PG19, private file, stale preview, committed row receipts, overnight clocks, malformed clock pairs and period locks. Storage is not involved. |
| Administrative leave request submit — **PARTIAL** | `hr leave requests submit` | GET `/leave/employees/{employee_id}/units`; POST `/leave/requests`; leave management, published schedule, applicable policy and current request validation. | BASE proves quote change rejects the old plan and matching quoted submission succeeds (mock). `_submit_leave` returns POST data without independent final GET/readback; it does not constitute the reviewed final decision. No submission rewrite or new self-service path. |
| Current direct-supervisor final leave decision — **IMPLEMENTED** | `hr leave reviews list/decide` | GET `/me/leave-reviews`; POST `/me/leave-reviews/{request_id}/decision`. Current linked business actor, direct-report scope, independence, exact revision and advertised action; no HR approval grant. | [`test_garrisonctl_hr_leave.py`](../backend/tests/test_garrisonctl_hr_leave.py) (mock), [`test_garrisonctl_hr_leave_api.py`](../backend/tests/test_garrisonctl_hr_leave_api.py) (ordinary password/OTP API + PG19) and [`test_hr_leave_actions.py`](../backend/tests/test_hr_leave_actions.py). Scheduling-only fields; committed actor/status/revision plus queue reread. There is no supervisor final-detail GET; absence from the queue alone is insufficient. |
| HR fallback/reroute/restoration — **IMPLEMENTED** | `hr leave requests fallback/refresh-route` including existing `--restoration-reason` | GET `/leave/requests/{leave_request_id}/decision`; POST exact `/fallback` or `/route-refresh`; HR leave approval, current advertised action/revision, eligible independent actor and recorded reason. | Same leave CLI/API/action modules: current-route no-op, stale route, restore supervisor, exact fallback actor and readback; full notes/reasons remain omitted or hashed. No newer revision is selected automatically. |
| HR final decision and approved-leave reversal — **IMPLEMENTED** | `hr leave requests decide` | GET exact decision state; POST exact `/decision`; HR approval plus current fallback/action gate, independent actor, revision, original debit and open-year/payroll constraints. | `test_leave_cli_uses_single_request_and_verifies_persisted_reversal` in the leave mock module; real HR fallback and `test_hr_h_leave_ledger_self_approval_block_and_reversal` plus action module. Server-posted ledger, locks and uniqueness remain authoritative. |
| Managed balance baseline — **IMPLEMENTED locally; actual use blocked by source/policy** | `hr leave baseline preview/apply`; `hr leave balances` | POST `/leave/entitlement-baseline/preview` and `/apply`; GET `/leave/balances/{employee_id}`. Approval for baseline; management for balances; approved source, policy and exact employee/type/year. | Leave CLI/API modules and [`test_hr_leave_baseline.py`](../backend/tests/test_hr_leave_baseline.py): actor/source/digest/current-permission checks, exact Decimal receipt and balance readback, immutable original-actor replay and concurrent/stale refusals. Fictional fixture history is not company source approval. |
| Leave policy propose/review — **IMPLEMENTED locally; actual policy activation blocked** | `hr leave policy show/propose/decide` | GET/POST `/leave/policies`; GET exact policy; POST exact `/decision`. Management read; HR policy management for writes; independent draft reviewer/effective policy rules. | BASE (mock) and [`test_hr_leave_accrual.py`](../backend/tests/test_hr_leave_accrual.py) (synthetic API/service policies). CFG-01–09 actual inputs/approval remain absent. |
| Accrual/catch-up/rollover — **PARTIAL** | `hr leave accrual post` (including `--through-month`), `hr leave rollover post` | POST `/leave/accrual/preview`, `/apply`, `/catch-up/preview`, `/catch-up/apply`; POST `/leave/rollover/preview`, `/apply`; leave approval, server digest, policy/baseline and ledger constraints. | [`test_hr_leave_accrual.py`](../backend/tests/test_hr_leave_accrual.py) exercises synthetic API/service accounting, stale digests and idempotency. CLI DISC/source shows actor-bound preview/apply and receipt reread; those CLI branches were not executed here. No scheduler activation or restored managed carry-forward. |
| Reviewed historical leave date evidence — **PARTIAL** | `hr leave date-evidence candidates/list/show/propose/decide` | GET `/leave/date-evidence/candidates`; GET/POST `/leave/requests/{request_id}/date-evidence`; GET exact proposal and POST exact proposal `/decision`. Management proposes; leave approval decides independently; exact digest and payroll gate. | `test_annual_block_reassesses_after_reviewed_legacy_date_evidence` in [`test_hr_leave_accrual.py`](../backend/tests/test_hr_leave_accrual.py), API/service. CLI DISC/source-only; `_propose_leave_date_evidence/_decide_leave_date_evidence` retain hashes and GET readback. Approved payroll remains a correction-workflow boundary. |
| Service request queue/assignment/resolution — **IMPLEMENTED** for plural queue commands | `hr requests list/show/assignees/assign/resolve`; existing singular `hr request list/status/assignees/start/assign/complete` retained | GET `/requests`, exact request and `/requests/assignees`; POST exact `/assign`, `/resolve`. Processing permission, current assignee/state/timestamp; sensitive permission for approve/reject. | `test_service_request_cli_protects_private_text_and_checks_current_state` in [`test_garrisonctl_hr_requests.py`](../backend/tests/test_garrisonctl_hr_requests.py), mock. Singular compatibility commands are DISC/source-only in this run; no new request impersonation or self-service reopen command. |
| Independent HR letter draft/issuance — **PARTIAL** | `hr letter list/show/draft/decide` | POST `/letters/render`, `/letters/drafts`; GET employee letters/exact letter; POST exact `/decision`; request processing, current `can_decide`, digest and independent reviewer. Omitting employee selector on list/show uses `/me/letters` and linked-owner scope. | DISC/source-only CLI here. Existing handlers bind preview/current draft and read back the letter; rendered/private bodies can be returned. This inventory does not certify sanitized terminal output or salary-letter acceptance. Salary evidence remains HR-05/CFG-10 gated. |
| Company policy editions/own acknowledgements — **IMPLEMENTED** | `hr company-policy list/publish`; `hr my-policy list/show/download/acknowledge` | GET/POST `/policies`; GET own policy/download and POST own acknowledgement routes. Employee read/policy management for publication; linked-owner visibility and exact edition/version for self-service. | `test_company_policy_cli_binds_attachment_and_refuses_unverified_download` in [`test_hr.py`](../backend/tests/test_hr.py), mock portal/test-created file server. No new employee selectors or access expansion. |
| Training enrollment/completion — **IMPLEMENTED** | `hr training courses list/create`, `enrollments list/create/update`, `requirements list/employee`, `completion show/verify` | GET/POST courses/enrollments; PATCH exact enrollment; GET requirements/employee requirements; GET/POST exact enrollment completion. Training management; eligible current status and approved pinned document version. | [`test_garrisonctl_hr_training.py`](../backend/tests/test_garrisonctl_hr_training.py): mock actor/current-state checks, completion event and stored readback. Rule configuration endpoints are a non-goal below. |
| Participant-scoped performance actions — **IMPLEMENTED** | `hr performance list/show/act` | GET `/performance/reviews`, exact review; POST exact `/actions`; current employee/authorized manager/HR participant eligibility and existing event revision/independence. | `test_performance_action_confirms_current_actor_intent_and_event` in [`test_garrisonctl_hr_performance.py`](../backend/tests/test_garrisonctl_hr_performance.py), mock. No global participant access or new cycle/rating policy. |
| Offboarding initiation/completion — **PARTIAL** | `hr offboarding list/initiate/complete` | GET/POST `/offboarding`; POST exact `/complete`; offboarding permission and existing access cutoff, handover, custody and reviewed settlement preconditions. | DISC/source-only CLI here. Direct clearance-step editing is not added. Custody/settlement terminal contracts have separate evidence below. |
| Offboarding custody and reviewed settlement — **IMPLEMENTED locally; actual financial authority unverified** | `hr offboarding custody list/record`; `hr offboarding settlement list/propose/review` | GET/POST `/offboarding/{case_id}/custody`; GET/POST exact `/settlement`; POST exact `/settlement/{event_id}/review`. Existing inventory/director/offboarding/employee-sensitive duties and independent settlement review. | `test_hr_offboarding_custody_cli_previews_and_verifies_exact_event` and `test_hr_separation_settlement_cli_previews_and_reads_back` in [`test_hr.py`](../backend/tests/test_hr.py), mock. Exact event/plan/readback retained; no actual financial settlement. |
| Compensation — **BLOCKED operationally; commands implemented** | `hr compensation list/show/propose/decide` | GET `/compensation/{employee_id}`; POST `/compensation`; POST `/compensation/{term_id}/decision`; payroll-sensitive reads/proposals and payroll-approval decisions, independent term approval. | [`test_garrisonctl_hr_compensation.py`](../backend/tests/test_garrisonctl_hr_compensation.py): mock + synthetic API/PG19 with process-local capability fixture. CAT confirms no current role has those grants. CFG-10/16 and HR-01/05 remain blocked. |
| Benefit policy/coverage — **BLOCKED operationally; commands implemented** | `hr benefits types list/show/propose/approve`; `hr benefits assignments list/create` | GET/POST `/benefits/types`, POST exact `/approve`; GET/POST `/benefits/assignments`; sensitive read/propose/assign, independent payroll approver. | [`test_garrisonctl_hr_benefits.py`](../backend/tests/test_garrisonctl_hr_benefits.py): synthetic CLI→API→PG19 with process-local capability fixture, exact private review/overlap checks; CAT. No real policy or grant. |
| Advances and external repayment receipts — **BLOCKED operationally; commands implemented** | `hr advance list/show/submit/decide/confirm-disbursement/record-repayment` | GET/POST `/advances`; GET exact; POST exact `/decision`, `/disburse`, `/repayments`; existing sensitive/approval gates and independent actor/evidence rules. | `test_garrisonctl_advance_operations_bind_private_input_and_verify_readback` in [`test_hr.py`](../backend/tests/test_hr.py), mock; CAT. No automatic deduction/funding reversal or new recovery policy. |
| Reimbursement review/external payable reconciliation — **BLOCKED operationally; commands implemented** | `hr reimbursement list/show/submit/decide/payable/confirm-paid` | GET/POST `/reimbursements`; GET exact/`payable`; POST exact `/decision`; `confirm-paid` posts decision `paid` through the same exact `/decision` endpoint with the reviewed payable digest and external settlement fields. | [`test_garrisonctl_hr_reimbursement.py`](../backend/tests/test_garrisonctl_hr_reimbursement.py): synthetic CLI→API→PG19, in-memory upload transport, approved pinned receipt, stale plan and settlement; `test_garrisonctl_reimbursement_exports_and_binds_the_reviewed_payable` mock plus CAT. No external payment was sent. |
| Payroll policy and frozen time/leave inputs — **BLOCKED operationally; commands implemented** | `hr payroll policies list/show/propose/update/approve`; `hr payroll time-inputs/leave-inputs` | GET/POST policies, GET exact, PUT exact `/draft`, POST `/approve`; POST `/payroll/periods/{period_id}/time-inputs/preview` or `/leave-inputs/preview` and respective CSV routes. Existing prepare/approve/sensitive gates and controlled policy/source digests. | DISC/source for policy commands; `test_garrisonctl_payroll_inputs_writes_only_verified_private_bytes` in [`test_hr.py`](../backend/tests/test_hr.py), mock; CAT. Approved company source, Finance duties and actual activation remain absent. |
| Frozen payroll calculation/approval/publication — **BLOCKED operationally; commands implemented** | `hr payroll calculate/approve/snapshot/publish-payslips` | POST `/payroll/runs/{run_id}/calculate`, `/approve`, `/publish-payslips`; GET exact `/snapshot`; prepare/approval/sensitive permissions and frozen snapshot digest. | `test_hr_payroll_cli_confirms_snapshot_digest_and_reads_back` in [`test_hr.py`](../backend/tests/test_hr.py), mock; CAT. A prepared run/period must already exist. Owner `hr payslip list/show` remains `/me/payslips`, not an administrative cross-employee reader. |
| Payroll export/settlement/closure — **BLOCKED operationally; commands implemented** | `hr payroll payment-export register/download`; `settlement summary/events/record`; `close` | Exact run `/payment-export/preview`, `/payment-export`, `/settlements`, `/settlements/events`, exact event and `/close`; existing payroll approval and service-sensitive/independence/evidence gates. | `test_hr_payroll_export_cli_checks_exact_private_download`, `test_hr_payroll_settlement_cli_binds_private_evidence_and_balance`, `test_hr_payroll_close_cli_verifies_reviewed_settlement` in [`test_hr.py`](../backend/tests/test_hr.py), mock; CAT. Exports/receipts do not execute Finance payments. |
| Closed payroll correction proposal/review — **BLOCKED operationally; commands implemented** | `hr payroll correction list/show/propose/decide` | GET/POST `/payroll/runs/{run_id}/lines/{line_id}/corrections`; GET exact correction; POST exact `/decision`. Sensitive reads, preparer proposal, independent approver; closed snapshot/current predecessor and exact digest. | `test_hr_payroll_correction_cli_binds_private_proposal_and_independent_review` (mock), [`test_hr_payroll_correction_boundaries.py`](../backend/tests/test_hr_payroll_correction_boundaries.py) (synthetic PG19 and default-role denial), CAT. Review records a delta for follow-up; no execution/recovery or replacement payslip contract is supplied (HR-03/04, CFG-10). |
| Restricted case opening/metadata/update/closure — **BLOCKED operationally; commands implemented** | `hr cases list/show/open/update` | GET/POST `/cases`; GET `/cases/{case_id}`; POST exact `/close`; ungranted `hr:cases:restricted`, opener scope, subject exclusion, exact reviewed-state hash and encrypted notes. | [`test_hr_case_scope.py`](../backend/tests/test_hr_case_scope.py): synthetic API/PG19 plus real CLI→API reviewed-state conflict/readback with process-local capability fixture; CAT. Terminal metadata omits title/code/subject/content; detail file is owner-only. Independent case investigation/decision/appeal and case-evidence workflows remain HR-06/CFG-15/16 blocked. |
| HR aggregates/compliance diagnostics — **PARTIAL** | `hr summary`, `hr reports summary/sites`, `hr compliance expiring` | GET `/reports/summary`, `/reports/sites`, `/compliance/expiring`; report/compliance permissions and existing filters. | DISC/source-only CLI here. No row-level private export, unbounded new report or real company read. |

### Non-goals, blocked extensions and missing-action disposition

No command is added solely because the following endpoint exists. None of the
checked CLI contracts supplies an accepted new terminal requirement for these
operations. They remain portal/supporting workflows unless an applicable
business policy and explicit CLI requirement are supplied.

| Action without a new command | Actual route / reason for disposition |
| --- | --- |
| Own profile/time/leave edits, resubmission/cancellation, request reopening, personal documents/training and manager advisory time review | `/me/*`, including `/me/manager-reviews`, and corresponding current-user routes stay actor scoped. Existing own policy/letter/payslip reads and final supervisor leave review are retained. No administrative alias for another employee's self-service or private medical/compensation detail. |
| Employee private-vault editing, history/data-quality reads, manager opt-in flags and project-assignment requests | Exact employee `/private`, `/history`, `/manager-review`, `/project-assignment-requests` and `/employee-data-quality` are existing distinct portal flows. Reuse existing employee/period/review commands where they already apply; no new grant, bulk repair or automatic project membership. |
| Leave-type setup and manual ledger adjustment | `/leave/types`, `/leave/ledger` are policy/supporting endpoints, not a mandate for blanket adjustment commands. Existing managed baseline, accrual and reviewed date evidence remain the accepted CLI paths; no inferred balance, carry-forward restoration or exception-as-leave. |
| Holidays, shifts and schedule lookups | `/holidays`, `/shifts`, `/schedule` support published calendars/roster. Accepted calendar and roster commands already resolve them; no per-endpoint CLI expansion. |
| Training requirements/certification configuration; performance goal/cycle setup | POST/DELETE `/training/requirements`, POST `/certifications`, `/goals`, `/review-cycles`, `/reviews` remain portal configuration. Current CLI enrollment/completion/participant actions and rule reads do not imply rule-write parity acceptance. |
| Raw offboarding clearance-step mutation | PATCH `/offboarding/steps/{step_id}` is not an accepted CLI shortcut for director cutoff, custody, IT handover or independent settlement. Retain the domain commands and completion preconditions. |
| Payroll period/run creation and source adjustment review — **BLOCKED candidate coverage**, not implemented | GET/POST `/payroll/periods`, `/payroll/runs`; GET/POST exact run `/adjustments` and POST exact adjustment `/decision` lack corresponding registered CLI commands. They are supporting portal preparation with no accepted standalone CLI contract in the checked guide; any proposed parity is additionally gated by HR-01/02/03 and CFG-10/16. Do not invent a run or enable access to close this inventory. |
| Finance correction execution/recovery, replacement statements, independently reviewed case decisions/appeals or automatic employment activation — **BLOCKED** | Preceding HR-03/04/06/07 and CFG-10/15/16 policies/authority are absent. These are not existing accepted operations that can be implemented as CLI wrappers. No payment, publication, decision receipt or scheduler is fabricated. |
| Additional binary HR reports, legacy letter/template mutation and internal configuration endpoints | No accepted new CLI requirement established. Existing aggregate reads and reviewed letter commands are retained, with the matrix's terminal/privacy verification limits. |

**Missing accepted administrative commands closed: zero.** Existing commands
were located instead of rewritten. The coverage inventory/documentation gap is
closed locally. Partial rows are specifically receipt/verification limitations,
not permission to broaden this task into legacy CLI refactoring. Policy blocks
remain in their owning findings and do not block this independent inventory.

### Local verification and retained boundaries

The handoff records the fresh disposable PostgreSQL **19.0** fixture, single
existing Alembic head **`202605310116`**, exact test selections and JUnit hashes.
The final CLI selection passed **133 checks** and the final API/service/permission
selection passed **176 checks**: **309 passed, zero failures/errors/skips** across
the two focused selections. Final preservation checks are recorded in the handoff. Only synthetic/mock
data were used; inherited provider configuration and `.env` loading were
excluded, SMTP/rate limiting/file transport stayed in process or in an exact
test-created loopback server, and `LOG_PURGE_ENABLED=false` throughout.

Current role grants remain unchanged: all eleven roles, including technical
Super Admin, have zero payroll/restricted-case grants. Existing dormant positive
financial/case tests use explicitly process-local capability fixtures; they are
not proof of an available company account or approved policy. Actual account,
policy/source custody, external execution, live readback, UI interaction and
whole-application/release acceptance remain unverified. No exploit or access
bypass was developed or reproduced. No commit, push, merge, deployment, Plane
change, real data access, policy activation or audit purge occurred.


## GARR-84 OPS-02 exact-candidate local verification (2026-11-29)

**Historical failed candidate.** The results and next actions in this section
belong only to the older payload below. They remain preserved; the
[2026-12-01 exact-candidate record](#garr-84-ops-02-exact-candidate-evidence-refresh-2026-12-01)
owns the current OPS-02 local verification status.

Scope: **OPS-02 in the 60-finding queue only**. GARR-83 / OPS-09 is already
Done; its row and historical evidence are unchanged. Incoming cumulative
HR-04–10 work remains intact. Only this task's OPS-02 row, this appended receipt
and the [local handoff](local-handoffs/GARR-84-OPS-02.md) change in this assignment.

**Full local status: `Failed`. OPS-02 remains `PARTIAL`.** All requested local
suites completed; source/test repairs are documented for their independent
owners. No passing focused rerun replaces a failed aggregate.

Actual base: Mac `main`, **`a3698331e041fdc39b1227b0e1c2d1656aee83fe`**,
with cumulative uncommitted changes. Tested payload SHA-256:
**`3a23de240bf57f1ffa347a78fecffdb922d5c5baab91b9901a42eec84a2f76d6`**.
The private 932-file snapshot includes all six intended untracked HR regression
modules and the incoming runtime/schema/CLI/generated-contract changes. The
manifest includes byte hashes/executable modes; evidence-only ledger/handoff
files are excluded to avoid self-reference. This is an exact uncommitted tree,
not a claim that HEAD alone contains these edits. The handoff defines the hash
algorithm and exact exclusions.

| Executed check on that tree | Actual result |
| --- | --- |
| Complete backend `pytest -q -rs --durations=15` | **2,968 passed / 10 failed / 6 skipped / 0 errors**, 18 warnings; 1,028.58 seconds test time, 1,030.593 seconds command wall time; all 2,984 cases accounted for. |
| Ruff / Mypy / OpenAPI | Passed; Mypy checked 496 source files. |
| Frontend lint / API types / Vitest / TypeScript-production build | Passed; **17 files / 93 tests**, no unit failures/skips; existing large-chunk build advisory retained. |
| Current-source Chrome shard 1 | **39 passed**, no failures/skips, 205.669 seconds. |
| Current-source Chrome shard 2 | **61 passed / 1 failed / 1 skipped**, 284.850 seconds. Combined: **100 passed / 1 failed / 1 skipped**. Collection verifies disjoint selections covering all 102 current cases. |
| Fresh migrations / populated predecessor upgrade | Passed to actual single head **`202605310116`**. Separate 115-to-116 rehearsal retained all seeded user/notification/outbox values, nullable new fields and predecessor outbox column-shape writes; no full previous binary claim. |
| Release-safety modules within the complete backend run | **279 passed**: rollback 136, release contract 123, launch evidence 9, observability 11. This subset is not aggregate acceptance. |
| Production Compose syntax / release shell syntax | Passed using example configuration; no production-shaped stack or real object storage started. |
| Local readiness / disposable service readback | API 200 `ready` / database connected; Moto 200, Redis PONG/version 7.4.12. All six final databases report head 116 and revision-114 unique indexes valid/ready. |

**Ten backend failures:** eight in `test_hr_employment_manual_due.py` (six
global due-queue assumptions, two global outbox-count assertions) and two in
`test_hr_financial_boundaries.py` (unscoped recovery/settlement counts). Examples
are seven versus three due changes, 2,496 versus one email outbox row, three
versus one recovery and eight versus two settlement events. These counts
include retained earlier synthetic rows; they do not establish duplicated
fixture-specific business effects. The unchanged HR-07 module passes 13/13 and
the two HR-05 cases pass 2/2 on separate fresh databases; three representative
cases fail again on retained full-suite state. Test isolation/assertion repairs
require source-owner work and were not made here. No deletion, source edit,
reordering override or authorization relaxation was used to make the full run
pass.

**One browser failure:** CE-03's 390 px data-quality scenario reaches its final
no-horizontal-overflow assertion with a wider document. Read-only ordinary
login/navigation reproduces **485 px document width / 390 px viewport**, with
469 px directory grid children and computed `min-width: auto`. The source test,
original trace and sanitized element-dimension diagnostics remain private.
No UI repair was made. The single browser skip explicitly requires a dedicated
`single_owner` custody database; the normal paired fixture remains unchanged.
The six backend skips are five Docker-opt-in forward-stack cases and one
explicit Docker-ingress case, matching the normal source CI flags; none is
counted as passing. HTTPX/Celery deprecation warnings are retained.

Execution used the documented **Python 3.14.7 / Node 24.19.0 / installed Chrome
158.0.8127.89**, exact cached CI PostgreSQL 19.0 and Moto 5.2.2 images, and
isolated Redis 7.4.12. Private HOME/dependency copies, explicit environment,
fixture-only credentials, owned loopback ports, a Python network guard and a
rejecting non-loopback browser proxy contain the run. Source `.env` and real
credentials/data/integrations are excluded. Both JWT paths are empty under the
existing test-only ephemeral RSA behavior; production signing is unchanged.
`LOG_PURGE_ENABLED=false`, scheduled policy IDs empty, no mail/worker/provider
execution. Existing synthetic browser-fixture capabilities confer no company
policy or grant.

Candidate timing review uses actual local command/JUnit evidence: backend is
the critical path; SO-05 totals **355.605 seconds**, capture recovery **67.873**,
and HR **41.619**. Its whole-table snapshots and absent measured shard weight
are candidates for owner-reviewed fixture/balance improvements after repairs;
no checks were removed and no CI speedup is claimed from one Mac run. The
handoff preserves exact commands, all core JUnit hashes and the source workflow
review. Hosted/manual exact-commit qualification was not dispatched or fetched;
earlier push CI that skipped browsers is not a substitute. The CI MinIO-admin
initializer remains unexecuted under the mock-only scope. Mandatory technical
gates remain open; optional formal-acceptance work is separate.

Private evidence: **`/private/tmp/garr84-ops02-20261129-5tb5_k4i/`**. It retains
failed/aborted preliminary setup attempts separately, complete/focused JUnit,
source/selection manifests, timings, migration/readiness/index receipts and
six private synthetic database archives. Only the task's three labeled
containers/network were removed; all five fixture/API/frontend ports are
closed. Existing unrelated services remain running. No production access,
Plane action, staging, commit, hosted dispatch, push, merge, deploy, policy
activation or audit purge was performed by this task. Final source/workspace preservation and
Markdown/diff receipts are recorded there; the handoff gives exact next steps.

Final revision checkpoint: another local task committed the pre-existing HR-04
test/ledger/handoff as **`ab953a46bcb7fa32831af1b400618ba6fa907b44`** during this
run (parent `a369833`, 03:29:38 UTC). Its committed file bytes match capture;
all incoming files and the tested 932-file payload remain identical. That
independent HEAD/index advance is preserved; branch remains `main` and final
staged diff is empty. The snapshot's base remains `a369833` and its exact
payload digest above remains authoritative. This task made no commit, and
neither SHA alone contains the complete cumulative candidate.

## GARR-84 OPS-02 exact-candidate evidence refresh (2026-12-01)

**Status: `Verified` for the executed local exact-candidate scope.** OPS-02 is
`COMPLETED` for local verification under this register's definition. The six
opt-in historical infrastructure cases remain skipped, not passed. This
evidence-only refresh changes only the OPS-02 row and its records in this
ledger and the [owning handoff](local-handoffs/GARR-84-OPS-02.md#current-exact-candidate-evidence-2026-12-01).
All other finding rows and the older failed evidence remain intact.

Candidate: local `main` at **`4ce44beb962ec649ccc4024aba6527c686551c07`**,
Git tree `370626d3a30b9e837f9a8c7895c2874b66708b26`. Before editing, the checkout
was clean, no other target-file writer was found, and all **1,034 tracked
archive paths matched the candidate's bytes and executable modes**. The
existing verification used that exact tracked archive with isolated fresh
UTF-8 PostgreSQL 19, Redis and digest-pinned Moto. Only sanitized result
summaries were inspected; no credentials, raw payloads or real data were used.
These subsequent documentation edits are outside the tested commit.

Private receipt root:
**`~/.qts-garrisons-verification/ops02-4ce4-matrix.6Hhq3b/`**.
The handoff records exact receipt paths and JUnit hashes.

| Independently executed check | Retained result / receipt |
| --- | --- |
| Backend shard 1 | **1,112 passed / 0 failed / 1 skipped / 0 errors**, 278.90s; `backend-shard-1/backend.xml`. |
| Backend shard 2 | **2,007 passed / 0 failed / 5 skipped / 0 errors**, 409.07s; `backend-shard-2/backend.xml`. Combined **3,119 passed / 6 skipped**, all 3,125 cases accounted for. |
| Frontend units | **136 passed**, 20 files, no failures/skips; `frontend.xml`, `frontend-unit.log`. |
| Frozen Bun install/build, frontend lint and API types | Passed; `install.log`, `build.log`, `frontend-lint.log`, `frontend-api-types.log`, `static-exit` (0). |
| Ruff, Mypy, OpenAPI, Compose config and release shell syntax | Passed; Mypy checked **510** files. `ruff.log`, `mypy.log`, `openapi.log`, `static-exit` (0); Compose/shell outcomes are retained in the supplied independent static-check summary. |
| Ordinary Chrome shard 1 | **53 passed / 0 failed / 0 skipped**, 4.3m; `shard-1/browser.xml`, `shard-1/exit` (0). |
| Ordinary Chrome shard 2 | **75 passed / 0 failed / 1 skipped**, 5.0m; `shard-2/browser.xml`, `shard-2/exit` (0). |
| Dedicated Single Owner Chrome | **1 passed / 0 failed / 0 skipped**, 6.2s; `single-owner/browser.xml`, `single-owner/exit` (0). This independently executes the ordinary-mode skipped scenario. |
| Fresh migrations | Applied through **`202605310118`**; `migration.log` in both backend shards, both ordinary Chrome shards and `single-owner/`. |

The six backend skips are explicit opt-ins in historical maintenance tests:
[`test_forward097_stack.py`](../backend/tests/test_forward097_stack.py) retains
five `Disposable Docker opt-in` variants (`controls`, `dispatch`,
`migration_failure`, `activation_failure`, `reopen_kill`), and
[`test_maintenance_ingress.py`](../backend/tests/test_maintenance_ingress.py)
retains one `Explicit local Docker ingress verification` case. Those flags
were not enabled. The ordinary Chrome Single Owner skip remains recorded in
its original shard; the exact dedicated-mode pass adds the missing scenario
without relabeling that skip. JUnit identities reconcile to **129 unique
successfully executed scenarios**, with no overlap between successful runs.
These are existing automated Chrome receipts, not interactive browser work by
this documentation task.

**Ancestor-only populated migration evidence:** the earlier exact
`f064f35b7fd81c674cf4c70583a499c28f1085b9` PostgreSQL 19 rehearsal upgraded
`202605310117`→`202605310118`, retained three synthetic records and read
sequences **913/914**. That independently supplied result belongs to the
ancestor, not a new populated rehearsal on `4ce44be`. Read-only Git comparison
confirmed the ancestor relationship and no changes to any Alembic revision
files through the current SHA. Fresh current-candidate migrations and unchanged
revision files do not establish previous-binary or production compatibility.

**Hosted evidence remains separate:** exact push
[CI `46502936517`](https://github.com/nirzaf/garrison-investments/actions/runs/46502936517)
has **five green jobs**, **20m22s** elapsed; frontend is the slowest job at
**20m20s**, including a passed selected-browser step. This is selected hosted
browser coverage, not full hosted Chrome qualification. The next timing review
can inspect that job's browser/setup/cache steps; no step-level cause or
measured speedup is established here. No workflow or test coverage changed.
[Release `46506639904`](https://github.com/nirzaf/garrison-investments/actions/runs/46506639904)
was separately observed, not initiated by this task. Neither reference supplies
live account authorization, signed-in production verification or formal
acceptance. Optional acceptance remains separate under the
[beta policy](BETA_RELEASE_POLICY.md#status-and-scope).

This task started no new local matrix or manual hosted CI and performed no
production retest or opt-in historical infrastructure execution. It made no
code, branch/worktree, index, commit, remote, deployment or Plane change. Only
the two authorized documents were edited; documentation verification is
`git diff --check` and scoped relative Markdown path/anchor validation.
