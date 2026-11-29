# GARR-80 HR-08 local handoff

Date: 2026-11-29 (Asia/Qatar). Scope: **HR-08 in the Garrisons 60-finding
queue only**, on the existing Mac `main` at
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding release
assignment is outside this task. Cumulative HR-04–07 and unrelated work are
preserved. No competing checkout or agent task was created.

**Existing ordinary recruitment: `Verified` for the bounded synthetic scope
below. Overall HR-08: `Partially Verified`; independence acceptance remains
`BLOCKED_POLICY`.** Management has not approved a new recruitment maker/checker
contract. No authorized runtime mismatch requiring a fix was established.
Existing recruitment approval rules and hiring availability are unchanged.
Changes are the [13 new tests](../../backend/tests/test_hr_recruitment_existing_behavior.py),
this handoff and the [owning ledger row/receipt](../HR_COMPLETION_LEDGER.md#garr-80-hr-08-existing-recruitment-local-verification-2026-11-29).

## Located fields and callers

The supplied service line references are stale. The actual decision methods are
`decide_requisition` at lines **635–684** and `decide_offer` at **1504–1609** in
[`hr_workforce_service.py`](../../backend/app/services/hr_workforce_service.py).
[`HrService`](../../backend/app/services/hr_service.py) inherits these methods.
Source inspection and the migrated fixture's actual columns agree:

| Boundary | Existing contract located; no new symbol assumed |
| --- | --- |
| [`HrRequisition`](../../backend/app/models/hr.py), lines 424–464 | Nullable `requested_by_id` is assigned from the creating authenticated actor in `create_requisition` (560–596); `approved_by_id`/`approved_at` record approval. These user FKs use `SET NULL`. `TimestampMixin` adds `created_at`/`updated_at`. No requisition submitter column, proposal-version counter or per-revision maker receipt exists in this model. Submission actor is recorded by `hr.requisition.submitted` in the audit table; it is not a separate immutable proposal/version identity field. |
| [`HrOffer`](../../backend/app/models/hr.py), lines 591–648 | Stores `version_number`, `updated_at`, approval actor/time, issue/response times, validity, supersession links and optional `document_version_id`. No offer maker or submitter column was found. `create_offer` (1198–1294) audits the actual actor and version; `reissue_offer` (1296–1422) audits the new version/old-offer link. `pending_approval` audits the acting user. These events do not establish the missing management contract or an immutable maker/submitter field per reviewed revision. |
| Existing decisions | Requisition transitions are draft → submitted → approved/rejected, approved → open, plus the existing hold/closure/cancellation paths. Non-submission decisions require `hr:employees:sensitive`. Offers use draft → `pending_approval` → approved → issued → accepted/declined/expired, with existing withdrawal paths; approval requires that same sensitive permission. Source contains no recruitment-specific comparison with original maker/submitter for these approvals. No self-approval or bypass was executed to demonstrate this observation. |
| Existing revision boundary | [`RequisitionDecisionRequest` / `OfferDecisionRequest`](../../backend/app/schemas/hr.py) make `expected_updated_at` optional; offer `expected_version_number` is also optional. When supplied, services compare them under row locks and refuse mismatches with 409. Requisition decision locks the requisition; offer decision locks application then offer. The tests exercise supplied mismatches, not mandatory version checks for every caller or concurrent transactions. |
| All located decision API callers | [`hr.py`](../../backend/app/api/v1/hr.py), lines 1530–1539 and 1809–1817: POST `/api/v1/hr/requisitions/{requisition_id}/decision` and `/api/v1/hr/offers/{offer_id}/decision`. Both use `CanManageRecruitment`, the authenticated actor and inherited service methods. Repository-wide Python caller search found no additional decision-service caller. Create, reissue, convert, list/detail and offer-document routes were also inspected. |
| All located CLI callers | [`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py): `_create_requisition`, `_decide_requisition`, `_save_offer_draft`, `_decide_offer`, `_convert_offer`, list/status helpers and registrations at 6577–6647. Commands are `hr requisitions create/decide/list/status` and `hr offers draft/reissue/decide/convert/list/status`. CLI uses the existing API, authenticated actor-bound preview/assent/readback, sensitive permission for decisions as applicable, current requisition timestamp, and current offer timestamp plus version. It has no alternate direct service/DB decision path. Only read/status and offer decision preview were executed here. |
| Located browser callers | [`HRHiringPanel.tsx`](../../frontend/src/pages/hr/HRHiringPanel.tsx) and [`hr.ts`](../../frontend/src/api/hr.ts) call those API routes. Requisition decisions omit `expected_updated_at`; offer decisions supply `expected_version_number` and omit the timestamp. This was source inspection only; no UI or caller contract was changed. |
| Retained compensation and correspondence gates | Recruitment offer drafting/reissue reject salary submission. Separate compensation services retain payroll permissions and their existing independent review checks. Candidate correspondence retains encrypted frozen content, distinct preparer/reviewer, exact digest and current-source checks. No payroll grant, compensation activation or correspondence-rule change was made. |

The existing requisition rejection reason, validity/expiry, vacancy capacity,
offer terms/version links, reviewed file binding, compensation and
correspondence behavior was retained. Positive reissue, file download and
separate compensation approval were inspected but not exercised here.

## Executed verification

Evidence directory: `/private/tmp/garr80-hr08-20261129-_4wgfw0q/`.
Fresh **PostgreSQL 19.0 (Homebrew)**, database `garr80_hr08`, loopback port
`58517`, upgraded with existing migrations to the actual single Alembic head
**`202605310116`**. No model, schema, migration or generated contract changed.

The local runner clears inherited application/provider configuration, disables
`.env` loading and rejects socket connections except to this fixture.
`LOG_PURGE_ENABLED=false`; scheduled leave policy IDs are empty. SMTP and rate
limiting use in-process doubles. HTTP uses ASGI transport and ordinary
synthetic password/OTP authentication. Each fictional business user is active
and linked to its own fixture employee. Creator, submitter and reviewer are
distinct fixed `hr_manager` users; the unrelated user is a fixed
`quantity_surveyor`. Existing role grants are unchanged and compared before/
after every fixture; no actor, permission predicate or current-user dependency
is overridden. These users do not establish real assignments or policy assent.
Outer transactions/savepoints roll back synthetic domain records.

| Executed checks | Observed result |
| --- | --- |
| Three requisition cases | Draft creation records actual requester; distinct submission/review records actual audit actors; current approval/open/read/filter work; rejection requires a reason; mismatching supplied timestamp gives 409 with unchanged stored columns/domain events, then current review succeeds. |
| One ordinary hire/capacity case | Explicit synthetic join date; current valid-on-deadline offers reach issued/accepted with original terms retained; early filled decision refused; exactly one of two sequential hires fits the one vacancy; final requisition is filled; identical conversion replay returns the same onboarding case with one employment history and no portal account. No concurrency claim. |
| Two offer precondition cases | Supplied mismatching timestamp and mismatching expected version give 409 (`APP_ERROR` / `OFFER_VERSION_CONFLICT`), retain every stored offer column/domain event, then current distinct review succeeds. Actual creation/submission/approval audit actors are checked. |
| One expiry case | Expiry on the deadline is refused (`OFFER_NOT_EXPIRED`); acceptance after the deadline is refused (`OFFER_EXPIRED`); normal expiry succeeds without changing issued terms/version/approval/issue evidence. Only the test clock advances. |
| Two compensation-gate cases | Salary submission to draft and reissue gives 403 `PERMISSION_DENIED`; no new offer or changed prior offer. No payroll permission is added. |
| One draft validation/conflict case | Past validity gives 422; an existing open offer blocks another draft with 409; original offer is unchanged. |
| One ordinary authorization case | Unrelated business actor gets 403 for requisition/offer detail and decision; anonymous detail gets 401; stored records/domain events remain unchanged. No self/subject decision scenario. |
| One correspondence case | Normal application rejection/draft, mismatching digest refusal with unchanged draft/events, and distinct review with exact digest succeed; frozen text/digest and encrypted storage/preparer/reviewer remain consistent. No correspondence is sent. |
| One CLI case | Existing status reads and an eligible distinct reviewer's offer decision preview use the real ASGI auth/API through mock transport. All CLI calls are GET; preview binds current timestamp/version and leaves the offer pending. CLI apply is unverified. |
| Existing OpenAPI contract cases | Both committed-contract checks passed. |
| Final combined run | **15 passed in 6.66s; 0 failures, 0 errors, 0 skipped, 0 warnings.** |

Executed from repository root:

```bash
backend/.venv/bin/python /private/tmp/garr80-hr08-20261129-_4wgfw0q/run.py setup
backend/.venv/bin/python /private/tmp/garr80-hr08-20261129-_4wgfw0q/run.py alembic upgrade head
backend/.venv/bin/python /private/tmp/garr80-hr08-20261129-_4wgfw0q/run.py pytest -q -rs --tb=short --durations=5 \
  tests/test_hr_recruitment_existing_behavior.py tests/test_openapi_contract.py \
  --junitxml=/private/tmp/garr80-hr08-20261129-_4wgfw0q/final.xml
backend/.venv/bin/python /private/tmp/garr80-hr08-20261129-_4wgfw0q/run.py script \
  /private/tmp/garr80-hr08-20261129-_4wgfw0q/readback.py
```

Also passed from `backend/`:

```bash
.venv/bin/ruff check tests/test_hr_recruitment_existing_behavior.py \
  app/services/hr_workforce_service.py app/models/hr.py app/schemas/hr.py \
  app/api/v1/hr.py scripts/garrisonctl_hr.py
.venv/bin/ruff format --check tests/test_hr_recruitment_existing_behavior.py
.venv/bin/mypy --follow-imports=silent --check-untyped-defs tests/test_hr_recruitment_existing_behavior.py
```

AST-only `graphify update .` passed (no LLM/API); its size-limited optional HTML
visualization was skipped. Task Markdown relative links/anchors and
`git diff --check` passed. The first test run also passed 15/15 in 6.63s; its
19 SQLAlchemy deprecation warnings came from the new test helper's `tuples()`
call. Replacing it with tuple conversion removed all warnings; no runtime
source changed. Initial readback incorrectly required an empty audit table:
all domain counts were zero, while 38 expected-error `http.app_exception`
request events were retained across the two test runs. The corrected readback
checks domain rollback and records those audit counts; no audit rows were
deleted or altered. This was a verification-script assertion failure, not an
application/test failure, and both readback receipts are retained.

Local receipts include `final.log`, `final.xml`, execution/source manifests,
network receipts, `database-readback.json`, preservation and disposal records.
Final JUnit SHA-256:
`fed0866dced0750ec3fadef712552d283f03ff7e26583f60e8e1694fc1e1f509`.
New-test SHA-256:
`02e9568e3ac96ccc648bb2f919d824268d9eacc28d318e509029a3c36f075e9c`.

## Preservation and policy gate

Readback confirmed PG19/head, zero fixture users/employees/requisitions/
candidates/applications/offers/correspondence/onboarding/history rows and the
unchanged recruitment/sensitive-role catalogue. The task-only PostgreSQL
process is stopped; its synthetic database and logs remain on disk. No audit
purge, app server, worker, scheduler, Redis/object service or external provider
was used. No real record, historical identity or past offer was modified.

The baseline manifest contains 936 initial source files. Every initial file
outside the owning ledger is byte-identical, including HR-04–07 tests/handoffs.
The ledger delta from task start is confined to its 60-finding HR-08 row and
appended receipt; the separate 26-finding addendum is unchanged. Branch, HEAD
and staged diff are unchanged. No staging, commit, push, merge, deploy, Plane
access/update, new grants, actor changes or remote writes occurred.

- **`BLOCKED_POLICY`:** management has not approved recruitment independence,
  original maker/submitter evidence per proposal/version, reviewer eligibility,
  mandatory current revision binding or the restricted legacy-reconciliation
  contract. A distinct synthetic reviewer does not supply that approval.
- **Conditional section 5.1 remains open:** no self-approval denial,
  self/subject/maker exclusion or actor-change scenario was executed; no new
  independence enforcement was implemented. Supplied stale-precondition tests
  do not establish universal stale refusal. Missing historical maker identity
  remains unknown; no audit-derived backfill or historical rewrite was made.
- Any future policy change requires the actual management decision and
  separate authorization before changing `decide_requisition`/`decide_offer`,
  identity/version persistence, legacy approval handling or callers. The
  conditional specification's independent reviewer must use the existing
  sensitive permission and preserve validity, headcount, issued terms,
  compensation and correspondence gates. It is not activated by this receipt.
- No browser/Computer Use, full-suite, concurrency, production or live-policy
  acceptance claim. Existing broader tests containing self-approval steps were
  not executed under this task's boundary. The authorized task is complete;
  current ordinary recruitment remains available with its existing rules.
