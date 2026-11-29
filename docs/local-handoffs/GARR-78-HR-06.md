# GARR-78 HR-06 local handoff

Date: 2026-11-29 (Asia/Qatar). Scope: **HR-06 in the Garrisons 60-finding
queue only**, on the existing Mac `main` at
`a3698331e041fdc39b1227b0e1c2d1656aee83fe`. The separate 26-finding HR-06
assignment and all other finding entries are unchanged. Incoming HR-04/05
tests, handoffs and cumulative ledger content are preserved.

**Existing restricted opener safeguards: `Verified` for the synthetic scope
below. Overall HR-06: `Partially Verified`; the approved workflow remains
`BLOCKED_POLICY / BLOCKED_AUTHORIZATION` and its permission remains ungranted.**

No application mismatch requiring an authorized runtime correction was
established. Changes are limited to the
[10 new regressions](../../backend/tests/test_hr_case_retained_boundaries.py),
this handoff and the
[owning ledger row/receipt](../HR_COMPLETION_LEDGER.md#garr-78-hr-06-retained-case-safeguards-local-verification-2026-11-29).
Application services, routes, UI, CLI handlers, role catalogue, statuses,
schemas, models, migrations and generated contracts are unchanged.

## Located existing behavior

The supplied service line range has shifted. The actual case implementation
starts at `hr_workforce_service.py:9424`; it was located before testing.

| Boundary | Actual source and retained behavior |
| --- | --- |
| Model | [`HrCase`](../../backend/app/models/hr.py) stores opener/subject, encrypted details, status, closure actor/time and a single resolution field. The located HR case model has no case-specific assignment, independent decision, appeal or case-linked evidence/version receipt. Other HR receipt models do not establish this case authority. No new model was added. |
| Restricted permission | [`PERMISSION_HR_CASES_RESTRICTED`](../../backend/app/utils/permissions.py) is `hr:cases:restricted`, with zero grants to every catalogue role, including HR roles and technical `super_admin`. Role title and general HR/document access do not imply it. |
| Service object scope | [`_check_hr_case_permission`, `_hr_case_scope`, `_find_hr_case`, `create_hr_case`, `list_hr_cases`, `get_hr_case`, `close_hr_case`](../../backend/app/services/hr_workforce_service.py) enforce permission and active/nondeleted actor state; reads/updates require the opener and exclude the currently linked subject. Detail/update lock the case, then recheck its linked subject under the employee lock. Creation rejects the actor's own employee record. Inaccessible records retain 404 concealment; disabled permissions retain 403. These checks do not establish a universal employee-link requirement or named investigator/reviewer authority. |
| Encryption and current update contract | [`hr_crypto.py`](../../backend/app/services/hr_crypto.py) encrypts details with the HR vault key. New notes use the existing `hr-case-fernet-v1:` envelope; scoped reads also support historical plaintext notes. Lists return null narrative/notes. Closure binds the full reviewed response digest and refuses stale or already-closed updates. The single mutable preclosure resolution field is not immutable decision history. |
| API | [`hr.py`](../../backend/app/api/v1/hr.py) extends the existing `/api/v1/hr` router with GET/POST `/cases`, GET `/cases/{case_id}` and POST `/cases/{case_id}/close`. GET detail supplies `X-HR-Case-Review`; all case responses retain `Cache-Control: no-store`. Pagination remains limit 1–100, nonnegative offset, ordered by creation time then ID descending. No parallel detail/decision API was invented. |
| CLI | [`garrisonctl_hr.py`](../../backend/scripts/garrisonctl_hr.py) owns `_case_metadata`, `_case_record`, `_list_cases`, `_show_case`, `_open_case`, `_update_case` and `hr cases list/show/open/update`. It validates identity/opener scope, projects private fields out of normal output and writes detail only to new private files. Existing writes bind actor and reviewed state through preview/assent/readback. Executed CLI cases below are read-only. |
| Browser source | [`HRCasePage.tsx`](../../frontend/src/pages/hr/HRCasePage.tsx), the [`App.tsx`](../../frontend/src/App.tsx) permission gate and [`hr.ts`](../../frontend/src/api/hr.ts) use the existing case API. The existing update schema/UI values `investigating`, `action_taken`, `closed` are preserved; those labels are not evidence of an approved independent workflow. This was source inspection only. |

## Executed checks

Evidence directory: `/private/tmp/garr78-hr06-20261129-r8vwmfl8/`.
Fresh **PostgreSQL 19.0 (Homebrew)**, database `garr78_hr06`, loopback port
`55463`, upgraded using the existing migrations to the actual single head
**`202605310116`**. No application schema change was made.

`run.py` clears inherited application/provider configuration, disables `.env`
loading and allows socket connections only to this fixture. Configuration
retains `LOG_PURGE_ENABLED=false` and an empty scheduled-leave-policy selection.
Rate limiting and SMTP use local in-process doubles. HTTP uses ASGI transport;
CLI requests bridge through mock transport to that same ASGI application.
No server, worker, scheduler, Redis/object service or external provider was
started or contacted.

New positive tests use normal synthetic password/OTP authentication, an
active opener linked to its own fixture employee, a distinct optional subject,
and outer transactions/savepoints that roll back. The existing CFG-15
`case_probe` supplies an in-memory capability predicate for exact fictional
UUIDs only. It never changes `ROLE_PERMISSIONS`, persists a grant, creates an
assignment or supplies business authority. Existing negative fixtures exercise
ordinary scope/subject denials; no exploit or access bypass was attempted.

| Executed scope | Result |
| --- | --- |
| New HR-06 cases | **10 passed**: normal encrypted create/read/direct close with and without a subject; private list and audit/log projections; duplicate closure preserves every stored column; historical closed plaintext/encrypted/absent notes remain readable without rewriting stored columns; missing/malformed/stale digest leaves case and domain audit unchanged; duplicate creation retains original ciphertext and one open audit; missing vault key creates no case/domain audit. |
| Existing CFG-15 selected cases | **71 passed**: disabled catalogue across create/list/get/close; unusable actors; ordinary authentication and anonymous denial; opener-only bounded lists and subject/foreign/orphan concealment; locked subject recheck; unavailable decryption; disciplinary-vault isolation without invoking the signer; private CLI output and mode-0600 detail files. |
| Existing HR-01 case capability removal | **1 passed**: removal of the exact fixture predicate denies service/API/CLI reads again with the same normally issued synthetic token. This is not a persisted assignment/revocation facility. |
| Existing production-role catalogue contract | **1 passed**: policy-gated payroll/case permissions remain ungranted. |
| Final combined run | **83 passed in 7.04s; 0 failed, 0 errors, 0 skipped** (`final.xml` reports 7.039s). |

Recorded final invocation, from the repository root:

```bash
backend/.venv/bin/python /private/tmp/garr78-hr06-20261129-r8vwmfl8/run.py pytest -q -rs \
  tests/test_hr_case_retained_boundaries.py \
  tests/test_cfg15_case_boundaries.py::test_cfg15_catalogue_denies_before_case_lookup \
  tests/test_cfg15_case_boundaries.py::test_cfg15_unusable_actor_denied_even_with_fixture_capability \
  tests/test_cfg15_case_boundaries.py::test_cfg15_authenticated_business_roles_have_no_case_access \
  tests/test_cfg15_case_boundaries.py::test_cfg15_no_authentication_fails_closed \
  tests/test_cfg15_case_boundaries.py::test_cfg15_opener_scope_subject_exclusion_and_bounded_lists \
  tests/test_cfg15_case_boundaries.py::test_cfg15_subject_is_rechecked_under_employee_lock \
  tests/test_cfg15_case_boundaries.py::test_cfg15_unavailable_decryption_never_leaks_content \
  tests/test_cfg15_case_boundaries.py::test_cfg15_case_capability_does_not_open_disciplinary_vault \
  tests/test_cfg15_case_boundaries.py::test_cfg15_cli_denial_and_private_read_projection \
  tests/test_hr_restricted_permissions.py::test_hr01_exact_case_fixture_revocation_rechecks_service_api_and_cli \
  tests/test_permissions.py::test_production_roles_keep_policy_gated_payroll_and_hr_cases_disabled \
  --junitxml=/private/tmp/garr78-hr06-20261129-r8vwmfl8/final.xml
```

Scoped Ruff passed for the new test and unchanged case service/router/schema/
model/permissions/CLI files. Ruff format and Mypy
`--follow-imports=silent --check-untyped-defs` passed for the new module.
`scripts/export_openapi.py --check` confirmed the existing contract is current.
AST-only `graphify update .` completed; its ignored local graph was refreshed
and the oversized optional HTML visualization was not generated. Task Markdown
relative links/anchors and `git diff --check` passed. Full backend/frontend
suites, browser/Computer Use, concurrency/fault-injection qualification and
live acceptance were not performed. No UI feature was changed.

Initial tooling diagnostics were resolved locally: the sandbox prevented the
first loopback bind, so the fixture used the approved tool escalation. The
first OpenAPI runner receipt misclassified its successful `SystemExit(0)`;
the local harness was corrected and the final command/receipt passed. The
initial metadata readback expected an inet address without its CIDR suffix;
the read-only projection was corrected to `host(inet_server_addr())` and passed.
These were harness/environment issues; no application failure remained.

Readback confirmed PG19 identity/head, zero residual HR-06 case/employee/user
rows after rollback, zero case-role grants, retain-only audit configuration
and all three revision-114 indexes valid/ready/unique. The task-only database
process was stopped (`pg_ctl stop` exit 0; status exit 3, no server running);
its data directory and receipts were retained. No purge or deletion ran.

## Missing authority and acceptance

| Gate | Required approved input or future verification |
| --- | --- |
| `BLOCKED_POLICY` — CFG-15 | Versioned management/HR case authority with approving party/reference/date, applicability/effective window, source digest, terminology/status mapping, conflicts/recusal, escalation, reassignment and retention/hold rules. Neither this task nor historical test receipts supplies approval. See [checked policy gaps](../BUSINESS-ROLE-DECISIONS.md#cfg-15-local-verification-28-november-2026). |
| `BLOCKED_POLICY / BLOCKED_AUTHORIZATION` — CFG-16 and HR-01 | Approved private account/employee UUID mapping, current eligibility and case-specific named investigator, independent decision maker and separate appeal reviewer, plus scope, effective windows, replacements and revocation. Approve the scoped-grant design before any activation; current role titles, opener status and technical Super Admin do not supply it. Actual account mapping, grants and readback were outside authorization. See [CFG-16](../BUSINESS-ROLE-DECISIONS.md#cfg-16-local-verification-28-november-2026) and [HR-01](../HR_COMPLETION_LEDGER.md#garr-73-hr-01-restricted-permissions-local-execution-2026-11-28). |
| Gated workflow contract | After those prerequisites only: existing open case → investigation → submitted findings → independent decision/closure; appeal after decision through a separately assigned reviewer. The owner must approve terminology and mapping without changing old statuses. Mutations must recheck current case assignment, subject/maker/investigator independence and reviewed digest/revision. Opener-as-checker and investigator-as-reviewer must be excluded; appeals must retain the prior decision and reason. These transitions were not implemented or exercised. |
| Gated HR receipts/evidence | Approved case-linked private-vault evidence and exact authorized document versions, current per-actor reads/downloads, immutable decision/addendum/reassignment/appeal receipts and retained previous content. Recheck equivalents before proposing new HR-model receipts. No generic document sharing, cross-case evidence listing or signing was enabled. Existing encrypted text, a stale opener digest and refusal to change closed rows are narrower controls. |
| Still unverified | Named/unassigned participant access, investigator self-review, reviewer reassignment, independent appeal, foreign-case evidence, stale independent-decision digest and immutable prior decisions cannot be accepted without the approved workflow. They were not replaced with skipped or fabricated tests. Interactive UI/cache behavior, exact-version evidence custody and real-case acceptance remain unverified. |

The checked repository records and current user instruction supply no approved
CFG-15/16 or HR-01 case authority. No real case records/evidence, accounts,
private roster or policy artifact store were opened. Permission and workflow
activation remain disabled; no production activity, commit, push, merge,
deployment or Plane read/update occurred.

## Source and preservation receipts

`baseline.json` snapshots 932 incoming tracked/untracked files. The final
preservation check verifies all 931 initial files outside the owning ledger
byte-for-byte, including both HR-04/05 tests and handoffs. The ledger differs
only in the 60-finding HR-06 row and this task's appended receipt; the entire
26-finding addendum and other finding entries are retained. `main`/HEAD and
the staged diff remain unchanged.

| Artifact | SHA-256 |
| --- | --- |
| New HR-06 test | `80cedee32c1585aa4cb243951e8dfdb3a9289c158ca2ca4c4ba39d21d5258474` |
| Unchanged workforce service | `55d2805b6b0f41ab9820832663eabfa144097a9eb7bc80d61c4cf9d021a63b9a` |
| Initial file manifest | `085fc92c4280ff1e51ebe151db691bcd1f63fc6c9bc4a6548bc3235e8afa7115` |
| Final JUnit XML | `c43e7e44204d1461de6f18e8b41fea066d23103224a7fc51305d8f50098ceade` |

The evidence directory contains the exact invocation/source manifests,
`final.log`/`final.xml`, `static-checks.json`, `openapi-final.log`,
`network-receipts.jsonl`, `database-readback.json`, `disposal.json`,
`preservation.json` and `docs-check.json`. These are local receipts for this
synthetic scope, not release or business acceptance.
