# Garrisons role parity and guided workflows

## Provenance

The 30 November 2026 audit used `9b2f8bce8a3ccb80b6141c8d53ad729f404f5c36`. Source comparison included `4942aec344cce0090278fc390add27d3bc307086`. Local implementation began on `4b7d0ef62abed4f122e96c9fc4f1d7baf2c6b349`. The separately authorized release advanced remote main to `c923207d3b34fa529e3a5f9ac540d7372a90bfcf` with a browser-test-only change for the earlier release. The working tree includes the same test correction, verified by an empty path diff against remote main. The implementation and runtime evidence below were collected locally before this release. Initial dirty files comprised the project skill setup and lock. The recovery checkpoint records those paths before the audit. The source still defines ten business role keys, one reserved role, 41 permissions and 30 known technical capabilities. The independent historical fixture is unchanged. There is no migration.

## Implementation decisions for this audit

These nine IDs refer to the implementation assignment. The [business decision register](BUSINESS-ROLE-DECISIONS.md) retains its own decision IDs and provenance.

| ID | Applied boundary |
| --- | --- |
| D01 | GPM begins unpriced projects in Planning, Active, or On Hold. MEP begins in Planning. A never-assigned creator has a limited summary and requires a director assignment for detail. |
| D02 | Direct project team grants and revocations require MD or OD. An independent already-assigned project manager may decide an exact pending HR assignment request within its scope and revision. |
| D03 | Analytics route and navigation match the existing service predicate for any of the company dashboard, scoped dashboard, or financial read grants. |
| D04 | The existing company analytics projections include named project aggregates. The project register and underlying records have separate authorization. HRM lacks material analytics. |
| D05 | Supervisor update evidence requires current project scope. Soft-deleted projects are excluded. Stored evidence and audit history are retained. |
| D06 | The recent gallery requires report viewing access. Existing record attachment workflows retain their own authorization. |
| D07 | Interactive director creation accepts the three nonterminal choices. Terminal statuses and independent imported records retain their existing persistence rules. |
| D08 | Existing invoice and payment write, payroll administration, restricted case, and HR Executive report denials are retained. |
| D09 | Support uses its own ingress, operator session, capabilities, and reviewed case scope. |

The owner separately confirmed Quantity Surveyor material-request submission during this work. It uses the existing inventory view grant, active project assignment, and independent engineering and GPM stages. The change covers submitting and correcting an owned request. The PostgreSQL regression is [`test_quantity_surveyor_submits_material_request_for_independent_review`](../backend/tests/test_inventory.py#L822). The Chrome workflow is [Quantity Surveyor submission](../frontend/e2e/business-roles.e2e.ts#L607). Supervisor draft and evidence-upload rules, stock fulfillment, prices, and approval keys keep their existing scope.

## Remediation evidence

Full endpoint/action parity remains open where the matrix has source evidence only. This table records local implementation and selected executable scenarios.

| Finding | Disposition | Implementation and boundary | Executed or pending evidence |
| --- | --- | --- | --- |
| F01 | Existing fix retained and verified | [Project editor](../frontend/src/pages/projects/ProjectDetailPanel.tsx), [project service](../backend/app/services/project_service.py). An explicit operational payload includes the current revision. A financial writer can send a normalized budget or clear it. | Chrome verifies priced and unpriced GPM and priced MEP PATCH bodies omit budget. Reload shows the saved status. `test_projects.py` covers project revisions and finalized writes. |
| F02 | Primary behavior verified | [Team panel](../frontend/src/pages/projects/ProjectDetailPanel.tsx), [typed DELETE](../frontend/src/api/projects.ts). Named target, accessible confirmation, current revision, current team refetch and explicit fresh review. | Director cancel, stale revision, explicit fresh confirmation, single successful DELETE, denied former member and retained account in `project-setup.e2e.ts`. PostgreSQL concurrent revision and audit in `test_projects.py`. |
| F03 | Existing fix retained and verified | [Interactive create](../backend/app/services/project_service.py), [initial status control](../frontend/src/pages/projects/ProjectCreateForm.tsx). Unpriced GPM creation and the legacy MEP restriction are preserved. Directors cannot start terminal projects through the same endpoint. | Chrome statuses, MEP accessible description, PostgreSQL terminal creation and historical state reads. Import service uses a separate execution path. |
| F04 | Primary behavior verified | [Project register](../frontend/src/pages/projects/ProjectListPage.tsx), [dashboard](../frontend/src/pages/dashboard/DashboardPage.tsx), [list scope](../backend/app/repositories/project_repository.py). Visible assignment guidance without interactive access. Legacy query remains Planning-only. | Reload and owner summaries in Chrome. Promotion, foreign denial, legacy filter and revocation in `test_projects.py`. |
| F05 | Partial coverage | [Entity access](../backend/app/services/authorization.py), [update list](../backend/app/repositories/supervisor_update_repository.py), [supervisor evidence](../frontend/src/pages/reports/SupervisorUpdatePage.tsx). Entity membership and parent existence are checked before protected media reads or replay. Known loss of project access clears the affected local draft state. | Baseline synthetic SS and SSS explicit file lists returned 200 after revocation. Regression covers current and fresh sessions, thumbnails, direct metadata, new download URLs, old replay keys, delete, and an unaffected reviewer. The deleted-project list leak was reproduced separately. |
| F06 | Partial coverage | [Route](../frontend/src/App.tsx), [browser policy](../frontend/src/components/layout/portalNavigation.json), [backend policy](../backend/app/portal_navigation.json), [analytics queries](../frontend/src/pages/analytics/AnalyticsPage.tsx). Identity and generation scope, denial masks cached data, unmount aborts exports. | All-business-role backend analytics matrix, navigation mirror and selected browser tests. Exhaustive access-change permutations remain unverified. |
| F07 | Partial coverage | [Analytics controls](../frontend/src/pages/analytics/AnalyticsPage.tsx). Project filter needs project read. Material panel and XLSX need inventory view. Financial display needs financial view. | Route tests and backend export gates. A full real-browser export matrix remains unverified. |
| F08 | Primary behavior verified | [Project detail](../frontend/src/pages/projects/ProjectDetailPanel.tsx). Finalized projects show correction guidance with the existing read-only behavior. | PostgreSQL completed and cancelled write denials for directors and assigned GPM. Chrome finalized project check. |
| F09 | Primary behavior verified | [Manual membership guard](../backend/app/services/project_service.py), [HR decision](../backend/app/services/hr_project_assignment.py), [advisory detail projection](../backend/app/api/v1/projects.py). Locked current actor, project, state and revision precede the shared private mutation. | PostgreSQL assigned GPM and MEP direct denial, director concurrency and audit, and assigned MEP HR-mediated decision. |
| F10 | Partial coverage | [Attendance selection](../frontend/src/pages/hr/SiteAttendancePage.tsx), [option service](../backend/app/services/hr_site_attendance_service.py). Submit and review selectors remain distinct. Historical mode is available before selecting a project. | Selected Chrome attendance workflow plus PostgreSQL historical attendance tests. Additional unsaved-switch and completed-project browser permutations remain unverified. |
| F11 | Primary behavior verified | [Analytics scope and exports](../backend/app/services/analytics_service.py), [response projections](../backend/app/schemas/analytics.py). Existing calculations and company summary fields were retained. | Existing PostgreSQL aggregate, financial masking, scoped XLSX/PDF and foreign denial cases. |
| F12 | Primary behavior verified | [Gallery route](../frontend/src/App.tsx), [photo service](../backend/app/services/photo_service.py). Submit-only roles receive an authorized workflow link. | Route test for QS, existing authorized scoped media tests. The direct feed retains its compatible empty projection without report viewing. |
| F13 | Partial coverage | [Error normalization](../frontend/src/api/errors.ts), [states](../frontend/src/components/shared/DataState.tsx), [project editor](../frontend/src/pages/projects/ProjectDetailPanel.tsx). Known guidance and structured field paths, concealed records, revision review, and no blind retries. | Vitest coverage for both validation shapes and indexed material errors. Full field-level adoption across every HR and support screen remains open. |
| F14 | Primary behavior verified | [Return path policy](../frontend/src/components/layout/navigation.ts). Project UUID only, duplicate and invalid values drop to register, existing nonce retained. | Vitest sanitizer and Chrome director login return. Former member detail remains 404. |
| F15 | Partial coverage | [Support shell](../frontend/src/pages/support/SupportShell.tsx), [feedback role guard](../backend/app/api/v1/support.py). Guidance directs to the approved operator-management process. | Existing support scope and capability suites. Every support capability and state permutation remains unverified. |
| F16 | Partial coverage | [Auth provider](../frontend/src/context/AuthContext.tsx), [browser session](../frontend/src/api/browserSession.ts), [login return](../frontend/src/pages/auth/LoginPage.tsx). Distinguishes explicit logout from other session loss. Protected query and offline owner fences remain in place. | Selected Chrome owner recovery and existing offline isolation. Revocation while disconnected cannot be detected until contact with the portal. |

### Storage and offline limits

Before this integrity update, the signer used a 300-second expiry and sets a no-store response directive. The local PostgreSQL and object-storage test confirmed that a previously issued URL still read the synthetic file after membership revocation, while portal metadata and new URL requests returned 404. The maximum remaining validity at revocation is five minutes. The application cannot recall bytes already downloaded. A disconnected browser needs a live access check before it restores a project-linked supervisor draft.

### Changed action and scope matrix

The following cases identify distinct action and state boundaries for the patch. The HTTP inventory below identifies the broader coverage still requiring role-specific assertions. `None` from [`accessible_project_ids`](../backend/app/services/authorization.py) represents company scope. An empty list represents a scoped actor with no projects. The disposable schema at `202605310117` has no PostgreSQL row-level policies, so the API and service predicates are the authorization boundary for business rows.

| Actor | Resource and action | State, revision and scope | Expected result and regression evidence |
| --- | --- | --- | --- |
| MD / OD | `POST /projects`, open editor | Interactive nonterminal initial status | Planning, Active and On Hold available. Terminal choices return 422 `INVALID_PROJECT_STATUS`. `test_projects.py`, `project-setup.e2e.ts`. |
| GPM / MEP | `POST /projects`, list and open | Own never-assigned summary, no history of membership | GPM supports the three choices, MEP Planning. Summary only, excluded from assigned metrics, detail concealed. `test_projects.py`, `test_dashboard.py`, `project-setup.e2e.ts`. |
| GPM / MEP | `PATCH /projects/{id}` | Active assignment and current revision, including masked or populated budget | Operational fields persist. Request omits budget. Finalized, foreign, and stale records preserve their write denials. `project-setup.e2e.ts`, `test_projects.py`. |
| MD / OD | `POST` and `DELETE` project membership | Editable project, current revision, permitted target | Team action shown, explicit remove confirmation, success advances revision and records audit. Stale, duplicate or cancelled action leaves team unchanged. `test_projects.py`, `project-setup.e2e.ts`. |
| GPM / MEP | Direct team write, HR-mediated decision | Assigned reviewer, exact pending request, independent actor | Direct write forbidden. A current independent HR decision may perform the locked request and its precise action. `test_projects.py`, `test_hr.py`. |
| SSS / SS, assigned reviewer | Supervisor-update attachments | Own or assigned reviewer with current scope and classification checks | Allowed evidence access. Revoked or deleted project and unrelated records concealed across new URLs, metadata and replay. `test_photos.py`, `test_supervisor_updates.py`, `supervisor-draft.e2e.ts`. |
| QS | `POST /inventory/requests` via Materials | Active project membership, eligible request data | Own submission enters mandatory independent review, pricing masked. Foreign project concealed and applicant cannot approve. `test_inventory.py`, `business-roles.e2e.ts`. |
| All ten business roles | Analytics screen, summary and reports exports | Eligible dashboard or finance permission, scoped member intersection where required | Page/menu/API parity. Project picker requires project read. Material export additionally requires inventory view. Existing company aggregates remain intact, financial amounts masked as required. `test_analytics.py`, `role-navigation.e2e.ts`, `materials-analytics.e2e.ts`. |
| QS / SSS / SS | Recent photos and entity attachment | Submit-only role, independently authorized attachment owner or reviewer | Gallery unavailable with workflow link. Entity-specific approach remains gated by the owning record. `App.test.tsx`, `test_photos.py`. |
| SSS / SS, engineer, HR | Attendance submit and review | Normal mode active membership, historical mode past date with evidence, current independent review assignment | Mode available before project selection. Ineligible projects excluded. Historical approval checks remain. `test_site_attendance.py`, `business-roles.e2e.ts`. |
| Anonymous, former member, signed-out actor | Login return and project read | Well-formed single project UUID and fresh session | Valid link retained, invalid input resolves to register, scope still checked. Explicit logout clears prior return and actor-dependent work. `navigation.test.ts`, `project-setup.e2e.ts`, `offline-isolation.e2e.ts`. |
| Technical operator | Feedback and reviewed navigation | Dedicated ingress, valid session, current capability and applicable reviewed scope | Missing authority gives recovery guidance. No business authority follows from the technical session. `test_support_permission_views.py`, `support-company-control.e2e.ts`, `support-identity.e2e.ts`. |

### Intentional exceptions and non-HTTP entry points

| Entry point | Boundary | Evidence |
| --- | --- | --- |
| Anonymous sign-in, OTP and recovery | Public ingress and authentication-specific validation. Business role grants apply only after a valid session. | [Auth router](../backend/app/api/v1/auth.py), `test_auth.py`. |
| Inactive, retired or unsupported roles | Current identity checks and role-catalogue enforcement. | [AuthService](../backend/app/services/auth_service.py), `test_permissions.py`, `test_authorization_matrix.py`. |
| Technical access and reviewed previews | Support ingress and support tokens, capability and case scope; reserved role has no business wildcard. | [Support routes](../backend/app/api/v1/support.py), [capability model](../backend/app/models/support_oversight.py), support identity and permission-view tests. |
| Admin CLI | Existing authenticated API or authorized host-only operation. Command availability does not rewrite membership or role checks. | [CLI guide](CLI_ADMINISTRATION.md), `test_garrisonctl.py`. |
| Workers | Maintenance, outbox and asynchronous effects remain internal, with workflow-specific actor checks for requested work. | [Celery configuration](../backend/app/tasks/celery_app.py), [export task](../backend/app/tasks/report.py). |
| Offline replay | Durable account and generation fences, revalidated API scope, existing idempotency keys. | [Offline queue](../frontend/src/api/offlineQueue.ts), `offline-isolation.e2e.ts`. |
| Policy-disabled actions | Production payment and invoice mutation, payroll administration and restricted employee cases remain withheld. | [Role policy](ROLES_AND_PERMISSIONS.md), `test_permissions.py` and finance/workforce guards. |

### Technical portal inventory

The support portal is delivered at its own ingress. Its workspace uses local fragments for Overview, People & Access, Projects & Operations, Support & Audit, Feedback, Recovery, Settings and Owner Security. The support login/account flow, case approval and read-only preview have separate state checks. The `/super-admin` compatibility endpoints are inventoried separately from `/support` below. The business UI does not provide an alternate route into the support workspace. [Support shell](../frontend/src/pages/support/SupportShell.tsx) · [Support router](../backend/app/api/v1/support.py) · [Capability catalogue](../backend/app/models/support_oversight.py#L9)

| Technical capabilities | Intended surface and boundary | Evidence |
| --- | --- | --- |
| `operator.manage` | Operator management and feedback. Current technical session and capability required. | Feedback and reviewed account browser suites, support identity tests. |
| `cases.manage`, `directory.read`, `account.request`, `simulation.start` | Case access, scoped account lookup and reviewed actions, approved read-only support preview. | Case scope and preview tests, support identity browser suite. |
| `logs.runtime`, `logs.stream`, `logs.export`, `logs.audit`, `health.read` | Operational log, export and health views. Existing filtering, redaction and case authorization apply. | Support identity, support scope and audit tests. |
| `overview.company.read`, `overview.projects.read`, `overview.workforce.read`, `overview.inventory.read`, `overview.suppliers.read`, `overview.documents.read`, `overview.finance.read`, `overview.approvals.read` | Purpose-specific company oversight views. No authority to act as a business user. | Enterprise oversight browser and support tests. |
| `jobs.read`, `backups.read`, `config.read`, `incidents.read` | Status and approved evidence views. Individual mutation paths require separately authorized actions. | Support jobs, configuration and recovery tests. |
| `company.directory.read`, `company.accounts.manage`, `company.access.assign`, `company.sessions.read`, `company.sessions.revoke`, `company.settings.manage`, `company.jobs.retry`, `company.data.inspect` | Company control surfaces, explicit grants, existing custody and review rules. No automatic capability expansion. | Support company control and permission-view tests. Remaining per-capability negative permutations are unverified. |

### Local rollback

Revert only the audit patch after checking the preflight checkpoint and concurrent changes. Keep the independent skills changes and the earlier status/leave release history. There is no schema downgrade or production data rewrite. Reversing a source change does not restore a revoked membership or delete its audit event.

## Earlier leave regression and release

The failing hosted browser trace at `4942aec` resolved the Resubmit button but found it disabled. While the fixture advanced the start date, the temporary reversed range returned HTTP 200 with zero leave types. The corrected range returned one requestable type. The UI had already cleared the original selection during correction, so resubmit stayed disabled. `4b7d0ef` skips availability requests for reversed ranges, preserves the leave type, and keeps submit disabled until the corrected dates produce a valid quote. The timeout remains 45 seconds. [Failed job and trace artifact](https://github.com/nirzaf/garrison-investments/actions/runs/46362379697/job/141660210904) · [Released fix](https://github.com/nirzaf/garrison-investments/commit/4b7d0ef62abed4f122e96c9fc4f1d7baf2c6b349)

The repaired browser case passed in the hosted job for `4b7d0ef` and in the local release-candidate run. A separate empty-availability fixture correction produced `c923207`, which passed push CI and deployed. Its push job selected 13 browser scenarios. The independently checked public readiness response reported the database connected and `/login` served the expected release bundle. The exact local role-parity candidate also passed the full leave journey in 20.6 seconds. [Push CI](https://github.com/nirzaf/garrison-investments/actions/runs/46366128405) · [Deployment](https://github.com/nirzaf/garrison-investments/actions/runs/46368302241)

Repeating the scenario on a shared disposable database revealed a separate test locator collision during HR approval. Several fixture requests had the same date. The test now targets the request ID from its own submission response. Three repeat runs passed in 19.4 to 20.6 seconds each with duplicate-date fixtures present. Each trace showed zero availability requests for reversed dates, a successful corrected-date quote, and one successful resubmission.

## Local verification receipts

The test services used disposable PostgreSQL databases, separate Redis database numbers, local object storage, synthetic accounts and disabled outbound mail. Fresh databases upgraded to `202605310117`. The backend, frontend and OpenAPI diff from remote main has SHA-256 `30d8d0334577d580647476f1b1408f5e24de9ac4e7a6127c5d9fe94145a55e86`. The independent audit document and skills setup are outside that digest. The leave test locator was the only change after the full Chrome build.

| Location | Command | Observed result |
| --- | --- | --- |
| Backend | `.venv/bin/ruff check .` and `.venv/bin/mypy .` | Exit 0. No Ruff or mypy findings. mypy checked 506 source files. |
| Backend | `.venv/bin/python scripts/export_openapi.py` and `.venv/bin/python scripts/export_openapi.py --check` | Exit 0. Regenerated and verified the additive project action schema. |
| Backend | `.venv/bin/pytest -q -rs tests/test_permissions.py tests/test_projects.py tests/test_analytics.py tests/test_dashboard.py tests/test_role_scope_guards.py tests/test_business_role_transitions.py tests/test_photos.py tests/test_inventory.py tests/test_site_attendance.py tests/test_support_permission_views.py` | Exit 0. 228 passed in 94.93 seconds. |
| Backend | `.venv/bin/pytest -q -rs` | Exit 0. 3,069 passed, 6 skipped, 18 warnings in 19 minutes and 2.43 seconds. The skips were five opt-in disposable forward-097 stack cases and one opt-in Nginx maintenance-ingress case. |
| Backend | `.venv/bin/pytest -q -rs /tmp/test_garrison_parity_project_budget.py` | Exit 0. An isolated probe verified an authorized budget set and clear, malformed input denial, retained revision, no-op repeat, and exactly two audit changes. |
| Frontend | `npm run api:types`, `npm run api:types:check`, `npm run lint`, `npm test`, `npm run build`, `./node_modules/.bin/tsc -p tsconfig.browser.json` | Exit 0. 119 unit tests passed. Production build and browser-test TypeScript compilation passed. |
| Frontend | `npm run test:browser -- --workers=2` | Exit 0. Chrome ran 124 cases in 5.4 minutes, with 123 passed and the separate single-owner custody opt-in skipped. Active browser tests used the production build and disposable services. |
| Frontend | `SUPPORT_CUSTODY_MODE=single_owner npm run test:browser -- e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action' --workers=1` | Exit 0. The skipped case passed against the dedicated custody database. |
| Frontend | `npm run test:browser -- e2e/business-roles.e2e.ts -g 'a linked employee manages their own leave' --repeat-each=3 --workers=2 --trace on` | Exit 0. Three passes in 44.5 seconds with the final locator. Inspected the network sequence in each trace. |
| Root | `docker compose --env-file .env.example -f docker-compose.prod.yml config --no-env-resolution --quiet` and `bash -n deploy/hostinger-release.sh` | Exit 0. Configuration and syntax validation. |
| Root | `graphify query "role permissions workflow state UI action parity"`, `graphify update .` and `git diff --check` | Exit 0. Rebuilt the local source graph. The graph's node count exceeds the HTML visualization limit. The mirrored portal policies match byte-for-byte. |

The first Chrome sweep exposed both outdated navigation expectations and overly general fallback messages on affected workflows. Focused fixes restored safe recognizable messages, kept unknown details concealed and were included in the passing Chrome rerun. The initial backend sweep had one stale support navigation assertion and all other runnable tests passed. The refreshed exact-case support suite passed independently.

## Patch inventory

59 scoped files relative to remote main, including this report and the generated contracts. The pre-existing `.gitignore`, `AGENTS.md`, `skills-lock.json` and `.agents/` changes remain separate.

- **Backend API and services** · [analytics.py](../backend/app/api/v1/analytics.py), [projects.py](../backend/app/api/v1/projects.py), [portal_navigation.json](../backend/app/portal_navigation.json), [supervisor_update_repository.py](../backend/app/repositories/supervisor_update_repository.py), [projects.py](../backend/app/schemas/projects.py), [authorization.py](../backend/app/services/authorization.py), [hr_project_assignment.py](../backend/app/services/hr_project_assignment.py), [inventory_service.py](../backend/app/services/inventory_service.py), [project_service.py](../backend/app/services/project_service.py)
- **Backend tests** · [test_analytics.py](../backend/tests/test_analytics.py), [test_hr.py](../backend/tests/test_hr.py), [test_inventory.py](../backend/tests/test_inventory.py), [test_photos.py](../backend/tests/test_photos.py), [test_projects.py](../backend/tests/test_projects.py), [test_support_permission_views.py](../backend/tests/test_support_permission_views.py)
- **Documentation and API contract** · [BUSINESS-ROLE-DECISIONS.md](BUSINESS-ROLE-DECISIONS.md), [ROLES_AND_PERMISSIONS.md](ROLES_AND_PERMISSIONS.md), [UI_UX_REFINEMENT.md](UI_UX_REFINEMENT.md), [openapi.json](openapi.json), [role-parity-audit.md](role-parity-audit.md)
- **Browser regressions** · [business-roles.e2e.ts](../frontend/e2e/business-roles.e2e.ts), [daily-report.e2e.ts](../frontend/e2e/daily-report.e2e.ts), [materials-analytics.e2e.ts](../frontend/e2e/materials-analytics.e2e.ts), [media-documents.e2e.ts](../frontend/e2e/media-documents.e2e.ts), [offline-isolation.e2e.ts](../frontend/e2e/offline-isolation.e2e.ts), [project-setup.e2e.ts](../frontend/e2e/project-setup.e2e.ts), [role-navigation.e2e.ts](../frontend/e2e/role-navigation.e2e.ts), [support-company-control.e2e.ts](../frontend/e2e/support-company-control.e2e.ts)
- **Frontend application and unit tests** · [App.test.tsx](../frontend/src/App.test.tsx), [App.tsx](../frontend/src/App.tsx), [analytics.ts](../frontend/src/api/analytics.ts), [browserSession.ts](../frontend/src/api/browserSession.ts), [errors.test.ts](../frontend/src/api/errors.test.ts), [errors.ts](../frontend/src/api/errors.ts), [photos.ts](../frontend/src/api/photos.ts), [projectSetup.ts](../frontend/src/api/projectSetup.ts), [projects.ts](../frontend/src/api/projects.ts), [schema.d.ts](../frontend/src/api/schema.d.ts), [supervisorUpdates.ts](../frontend/src/api/supervisorUpdates.ts), [AppLayout.tsx](../frontend/src/components/layout/AppLayout.tsx), [navigation.test.ts](../frontend/src/components/layout/navigation.test.ts), [navigation.ts](../frontend/src/components/layout/navigation.ts), [portalNavigation.json](../frontend/src/components/layout/portalNavigation.json), [DataState.tsx](../frontend/src/components/shared/DataState.tsx), [RouteUnavailable.tsx](../frontend/src/components/shared/RouteUnavailable.tsx), [AuthContext.tsx](../frontend/src/context/AuthContext.tsx), [auth-context.ts](../frontend/src/context/auth-context.ts), [AnalyticsPage.tsx](../frontend/src/pages/analytics/AnalyticsPage.tsx), [LoginPage.tsx](../frontend/src/pages/auth/LoginPage.tsx), [DashboardPage.tsx](../frontend/src/pages/dashboard/DashboardPage.tsx), [SiteAttendancePage.tsx](../frontend/src/pages/hr/SiteAttendancePage.tsx), [InventoryPage.tsx](../frontend/src/pages/inventory/InventoryPage.tsx), [PhotosPage.tsx](../frontend/src/pages/photos/PhotosPage.tsx), [ProjectCreateForm.tsx](../frontend/src/pages/projects/ProjectCreateForm.tsx), [ProjectDetailPanel.tsx](../frontend/src/pages/projects/ProjectDetailPanel.tsx), [ProjectFields.tsx](../frontend/src/pages/projects/ProjectFields.tsx), [ProjectListPage.tsx](../frontend/src/pages/projects/ProjectListPage.tsx), [SupervisorUpdatePage.tsx](../frontend/src/pages/reports/SupervisorUpdatePage.tsx), [SupportShell.tsx](../frontend/src/pages/support/SupportShell.tsx)

## Transaction, permission, file, and offline integrity update

The local checkout started clean on `main` at `0a4213cb6bca7d995ffe4667a9009e01e9e1974e`, matching the inspected remote-tracking main. Prior remediation evidence above describes its original candidate. This update retains decisions D01–D09, the independently approved Quantity Surveyor workflow, the historical role fixture and the existing role and technical capability catalogues.

| Finding | Status | Current operation, guard, and evidence |
| --- | --- | --- |
| RBAC-01 | Partial | Refreshed the current FastAPI registry, including framework routes outside OpenAPI. The separate browser inventory and technical/CLI/worker boundaries remain below. Baseline PostgreSQL authorization suites passed 159 cases. Remaining rows need independent expected-policy, scope/state and executable parity evidence. |
| TX-01 | Implemented and locally checked | [Allocator](../backend/app/repositories/project_repository.py), [candidate insertion](../backend/app/services/project_service.py), [explicit imports](../backend/app/services/import_service.py), [Alembic 118](../backend/alembic/versions/202605310118_project_code_sequence.py). With a barrier across independent director sessions, same-prefix interactive creates previously returned 201 and 409. Both now return 201 and have distinct codes. A previous-head upgrade preserved an unusual imported code and a deleted row with a high numeric suffix. A fresh database upgraded to `202605310118`. A concurrent explicit import won its candidate and the interactive create retried with one audit. A rolled-back sequence value did not repeat. An exhaustion fixture stayed at `202605310117` and retained its only historical row. |
| TX-02 | Partial | `projects.create` reserves actor-scoped request identity, rechecks actor/session and scope, and binds the new record and fingerprint in the transaction. Same-key replay returns the current allowed projection, a different approved payload conflicts, and a former member receives a concealed response. Direct team POST requires a current positive revision. Existing HR-mediated decisions remain separate. Newly keyed report creates also reject changed payloads. Legacy report bindings preserve their prior replay behavior and cannot prove the original payload. The broader write-by-write concurrency matrix remains open. |
| RBAC-02 | Partial | `ProjectDetailResponse.allowed_actions` scopes the editor, commercial controls, BOQ, tasks and HR request review. `allowed_member_actions` remains separate. The [project service](../backend/app/services/project_service.py) still enforces actor, project, state and revision on write. Existing approval, finance-withheld and HR action contracts remain. Newly projected actions outside project detail are outside the verified coverage of this patch. |
| FILE-01 | Implemented | Authenticated locators point to exact portal content routes. Photos and linked evidence retain existing owner/member, variant and classification checks. Documents pin the selected version. Finance, suppliers, quotations, HR vault, employee files, pinned employee policies and offer evidence reuse their owning service scope. The portal and authorized CLI use scoped API requests, and the [stream helper](../backend/app/services/storage_service.py) rechecks access during transfer. Tests cover selected revocation, ranges, quota bounds, classified/versioned reads, missing/corrupt storage and content audit. Complete per-family denial/transfer timing permutations remain open. A PostgreSQL test reproduced director access to an operational document after its parent project was deleted. The fixed content, locator and register deny it. |
| PWA-01 | Partial | [Browser queue](../frontend/src/api/offlineQueue.ts), [shared draft logic](../frontend/public/report-draft-sync.js), and [worker](../frontend/public/sw.js) require current authorized owner and editable report checks before replay. The daily report form holds server-linked drafts sealed until live validation. A same-generation local-only draft remains available offline. The exact project-options denial can purge confirmed lost access for one owner/project. Unresolved authorization or a transient failure keeps persisted work sealed. Both drains require successful readiness and preserve a server `Retry-After` deadline through manual retries; full multi-window, browser-generation and service-worker transition coverage remains incomplete. |

### Changed operation classes

| Operation | Actor, record scope and state | Authorized response, denial and UI entry |
| --- | --- | --- |
| `POST /api/v1/projects` with optional key | MD/OD or permitted PM with valid initial state. Replay uses current identity, access revision, membership and historical creator scope. | A matching request returns 201 and the authorized project or creator summary. Current access loss conceals replay. A different fingerprint returns 409 `PROJECT_CREATE_KEY_CONFLICT` when the actor remains authorized. The creation form holds the same payload and key when the result is unknown. |
| `POST` and `DELETE /api/v1/projects/{project_id}/members` | Current MD/OD and editable project. Positive current record revision. Exact HR-mediated PM decision is a separate operation. | Assignment and revocation are atomic. Missing POST revision is 422 and a stale revision is 409. The team controls use server actions. |
| `GET /api/v1/projects/{project_id}` | Company resource authority or currently assigned reader. Editable, finalized or read-only role. | Scoped typed actions, current financial masking and existing detail concealment. No project detail for never-assigned PM summaries. |
| `POST /api/v1/reports`, `GET /api/v1/reports/project-options/{project_id}` | Eligible report author and current project scope. Existing draft owner and editable record for upload replay. | Exact option read returns only authorized project option fields with no-store. Changed newly bound create intent returns 409 `REPORT_CREATE_KEY_CONFLICT`; legacy matching behavior is retained. Option reads are internal to recovery and submit UI. |
| Photo original or thumbnail and document version locators and content | Current record scope and operational evidence, or financial authorization where appropriate. Current eligible file version and variant. | JSON contains a credential-free locator, then successful authenticated content or the owning service's scope denial. Direct anonymous fetch returns 401. Download and preview controls use temporary object URLs only after an authenticated response. |
| Invoice attachment, supplier TDS, quotation PDF locators and content | Existing financial read and invoice scope, supplier management, or current quotation ownership/director read. | Authenticated content with current object checks. Existing writes and eligibility remain unchanged. Quotation preview is inline. |
| Managed HR, employee-visible, pinned policy, and offer file locators and content | Current HR category and reviewer prerequisites, linked employee ordinary file, eligible current or acknowledged edition, or authorized recruiter with required document/sensitive permissions. | Exact managed or pinned version and minimal existing metadata. Pending-version decisions remain independent. CLI and recovery consumers verify length/checksum on the same authenticated API; support authentication remains separate. |

### Transaction ordering checked in source

| Operation | Lock and transaction boundary | Focused runtime evidence |
| --- | --- | --- |
| Interactive project create and replay | Optional key reservation, current actor lock, candidate insert savepoint, children and audit, resource binding, commit. Explicit import has its own transaction and uses the active partial unique index. | Same-prefix independent creates, interrupted reply, matching and changed replay, explicit import collision, repeat import and single audit in `test_projects.py` and `project-setup.e2e.ts`. |
| Project membership | Project lock, current actor and target locks ordered through the user repository, state and revision validation, membership and audit, commit. The HR path first locks its own pending request and checks the exact target and requested action. | Director and manager tests, former member replay denial, stale and concurrent membership writes, and independent HR request approval in `test_projects.py` and the baseline HR suite. |
| Report approvals and stock | The owning report/request is locked before approval and stock rows. Material requests freeze the ordered reviewer stages. Existing scope and state checks precede stock and decision effects inside the service transaction. | Existing concurrent stock consumption and report evidence tests in `test_daily_reports.py`, role-scoped approvals in `test_cfg12_approval_boundaries.py`, and stage/evidence journeys in Chrome. |
| Leave decisions | Payroll-period serialization, leave request lock, employee lock, revision and current routing checks, ledger/state and audit in the decision transaction. | Existing leave action and workforce suites. Exhaustive midflight role/session changes across all individual leave writers remain open. |
| Document and supplier replacement | Existing upload preflight and current-actor validation, resource/revision and request-receipt checks, object write, metadata and audit commit. Failure compensation checks whether the object was committed before removal. | `test_document_replay_conc_conflict_and_legacy`, `test_supplier_tds_concurrency_replay_and_cleanup`, and lost-acknowledgement tests. No change to the upload authorization policy. |
| Protected file reads | Resolve target, release the read transaction, check storage metadata, then open short, separate authorization sessions during transfer. Each read requests at most 1 MiB. File and current access are checked again before any chunk is yielded. | Focused PostgreSQL/object storage tests for anonymous and revoked access, active transfer revocation, ranges, wrong or missing bytes and single audit. |

### Current verification receipts

All local tests used synthetic accounts, disposable PostgreSQL and Redis, local object storage and disabled outbound mail. The current local schema head is `202605310118`. The prior-head migration and a fresh upgrade both succeeded. The representable-limit fixture failed atomically with its historical row retained. Two fresh application processes obtained successive values after the first rolled back. Normal allocation uses one sequence read and an exact code lookup. PostgreSQL chose an index-only lookup with 10,000 additional synthetic project rows, which were rolled back after the plan check.

| Location | Command or selection | Observed result |
| --- | --- | --- |
| Backend | `.venv/bin/pytest -q -rs tests/test_permissions.py tests/test_authorization_matrix.py tests/test_scope_authorization.py tests/test_role_scope_guards.py` | Baseline exit 0, 159 passed in 44.56 s. |
| Backend | `.venv/bin/pytest -q -rs` with the project, idempotency, report and imported-project suites | Transaction-slice exit 0, 117 passed in 24.63 s. |
| Backend | `.venv/bin/pytest -q -rs tests/test_projects.py tests/test_idempotency.py tests/test_photos.py tests/test_documents.py tests/test_storage_service.py tests/test_quotations.py tests/test_finance.py tests/test_suppliers.py tests/test_upload_reliability.py tests/test_garrisonctl_hr_documents.py tests/test_verify_hr_recovery.py tests/test_release_rollback.py tests/test_release_contract.py tests/test_launch_evidence.py tests/test_observability_config.py` | Focused exit 0, 375 passed in 73.87 s. |
| Backend | `.venv/bin/pytest -q -rs tests/test_documents.py tests/test_dashboard.py tests/test_scope_authorization.py tests/test_cfg15_case_boundaries.py` | Exit 0, 124 passed in 43.41 s, including the deleted-project document and disciplinary evidence transport denials. |
| Backend | `.venv/bin/pytest -q -rs tests/test_projects.py` | Exit 0, 27 passed in 13.32 s, including scoped project action projections and finalized states. |
| Backend | `.venv/bin/pytest -q -rs tests/test_hr.py -k 'document_vault or candidate or policy_editions or reimbursement_receipt_retry'` | Exit 0, 4 passed and 67 deselected in 5.93 s. |
| Backend | `.venv/bin/ruff check .`, `.venv/bin/mypy .`, and `.venv/bin/python scripts/export_openapi.py --check` | Exit 0. Typing checked 507 source files. |
| Frontend | `npm run lint`, `npm run api:types:check`, `npm test`, `npm run build`, and `./node_modules/.bin/tsc -p tsconfig.browser.json` | Exit 0. Vitest ran 120 tests. Production build and browser TypeScript compilation passed. |
| Frontend | `npm run test:browser -- e2e/quotations.e2e.ts e2e/offline-isolation.e2e.ts e2e/media-documents.e2e.ts --workers=2` | Exit 0, 16 passed in 34.5 s. Includes a captured stale quotation response, daily-report revocation, the no-window worker path, and authenticated document content. |
| Frontend | `npm run test:browser -- --workers=2` against a fresh database and the current frontend build | Exit 0, 125 passed and one single-owner-mode case skipped in 5.6 minutes. The final backend cache-header alignment was verified separately. |
| Frontend | `SUPPORT_CUSTODY_MODE=single_owner npm run test:browser -- e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action' --workers=1` | Exit 0, one passed in 6.6 s on a dedicated database. |
| Frontend | `npm run test:browser -- e2e/offline-isolation.e2e.ts -g 'lost upload receipt using' --workers=2` | Exit 0, two passed in 13.9 s. Both Web Locks and the IndexedDB fallback kept one photo and an empty queue after replay. |
| Backend | `RUN_FORWARD097_STACK=1 RUN_SYNTHETIC_MAINTENANCE_NGINX=1 BUSINESS_TIMEZONE=Asia/Qatar .venv/bin/pytest -q -rs tests/test_forward097_stack.py tests/test_maintenance_ingress.py` | Exit 0, 15 passed in 188.59 s. |
| Backend | Anonymous requests against the registered business authentication dependencies through ASGI, using a disposable test database | Exit 0. 428 returned 401 `AUTH_REQUIRED`. Five self-service time operations returned the intentional feature-off 404 before the identity dependency. This does not verify record access after authentication. |
| Backend | `.venv/bin/pytest -q -rs` in the first complete backend run | Exit 1. 3,081 passed, one failed, and six opt-in cases skipped in 28m13s. The failed disciplinary-evidence test still patched the removed signer. Its replacement now checks denial on both locator and content, and passed in the focused and fresh HR runs. |
| Backend | `.venv/bin/pytest -q -rs tests/test_hr.py tests/test_cfg15_case_boundaries.py` using a fresh disposable database | Exit 0. 143 passed in 52.63 s after the final cache-header alignment. Reusing a previous fixture database had left a published calendar and no longer supplied the expected missing-calendar prerequisite. |
| Frontend | `npm run test:browser -- e2e/business-roles.e2e.ts -g 'private reimbursement receipt|a linked employee manages their own leave' --workers=2` using a fresh disposable database | Exit 0, two passed in 30.7 s after the final backend change. On the reused fixture database, the leave scenario timed out selecting its employee in the accrual picker. The fresh run completed in 20.1 s without changing the browser timeout. |
| Backend | Existing registered business dependency probe with valid synthetic credentials taken through inactive, soft-deleted and changed-access-revision states | Exit 0. Each of the three states returned 428 `INVALID_TOKEN` denials and the five intentional feature-off 404s. The probe only verifies the common authentication boundary. |
| Backend | Ten synthetic business roles against 329 directly guarded operations, using the independently maintained effective grants in `tests/test_permissions.py` | Exit 0. All 2,636 role/operation pairs lacking a direct grant returned 403 `PERMISSION_DENIED`. Permitted record scope and workflow states require separate scenarios. |
| Backend | `.venv/bin/pytest -q -rs --garrison-shard 1` on the final source | Exit 0. 1,154 passed, five opt-in skips and 1,931 assigned to the other shard, in 238.23 s. |
| Backend | `.venv/bin/pytest -q -rs --garrison-shard 2` on the final source | Exit 0. 1,930 passed, one opt-in skip and 1,159 assigned to the other shard, in 657.86 s. |
| Root | Production Compose configuration rendering, `bash -n deploy/hostinger-release.sh`, mirror comparison, `git diff --check`, and `graphify update .` | Exit 0. The graph has 11,936 nodes, beyond the HTML visualization limit. |

An earlier Chrome sweep exposed a shared photo name in the inventory fixture and a reimbursement test still treating a temporary object URL as a storage URL. Both corrected cases passed. Another run caught a pre-commit quotation register request returning an older attachment after a successful replacement. The current regression holds that stale request while the write commits and checks that the register shows the new filename. Backend diagnostics also caught a test patching a removed signer and the HR middleware replacing private no-store content headers. HR content keeps the private no-store header and prior HR JSON keeps its existing cache contract.

Both final backend shards passed with 3,084 tests in total. The six environment-gated cases passed in the separately enabled disposable Docker run. An earlier shard attempt used a database name that failed the fixture safety check. A separate intermediate run exposed the HR JSON header regression. The final runs used guarded disposable names and retained the prior JSON header.

### Recovery boundaries

Apply `202605310118` before sequence-dependent code. An application rollback keeps the forward database revision, all project codes, and audit records. Preserve compatible API, UI and CLI versions together when rolling a candidate forward. Reverting the file transport would reintroduce the older locator behavior. Links issued before migration remain usable until their original expiry of up to 300 seconds. Previously received bytes and saved downloads cannot be recalled. Reopening or reconnecting a browser triggers a live access check. The browser cannot learn about a revocation while disconnected.

## Registered HTTP inventory

553 method/path pairs from the live FastAPI application registration under test settings. The generated OpenAPI contract lists 541 operations across 452 paths. The roles column lists direct dependencies and excludes technical identities. Owning calls list directly referenced service, repository and task functions recovered from the handler source. Follow the linked handler for indirect calls. Response contracts are taken from the registered routes. The original inventory had 541 pairs, with 27 links to audited scenarios and 514 without matrix evidence. The current inventory has 506 rows without record-level role, scope and action evidence. An evidence link covers only the cases listed above. Rows marked unverified still require independent expected policy, scope, state, revision and executable UI/API evidence.

### API root (1)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/` | [api_root](../backend/app/api/v1/router.py#L30) | Handler or framework boundary | Handler-specific | Follow handler | `dict[str, str]` | Unverified in this matrix |

### analytics (1)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/analytics/summary` | [analytics_summary](../backend/app/api/v1/analytics.py#L18) | `get_current_user` | All business roles at the authentication boundary | [AnalyticsService.summary](../backend/app/services/analytics_service.py#L54) | [AnalyticsSummaryResponse](../backend/app/schemas/analytics.py#L23) | F06, F07, F11 · Route, filters and scoped/financial aggregate results |

### approvals (9)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/approvals` | [list_approvals](../backend/app/api/v1/approvals.py#L26) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [ApprovalService.list_for_user](../backend/app/services/approval_service.py#L252) | [ApprovalListResponse](../backend/app/schemas/approvals.py#L64) | Unverified in this matrix |
| `POST /api/v1/approvals` | [create_approval](../backend/app/api/v1/approvals.py#L51) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.create_approval](../backend/app/services/approval_service.py#L123), [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `GET /api/v1/approvals/{approval_id}` | [get_approval](../backend/app/api/v1/approvals.py#L69) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [ApprovalService.get_for_actor](../backend/app/services/approval_service.py#L298) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/approve` | [approve](../backend/app/api/v1/approvals.py#L80) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.approve](../backend/app/services/approval_service.py#L447), [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/delegate` | [delegate](../backend/app/api/v1/approvals.py#L144) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.delegate](../backend/app/services/approval_service.py#L578), [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `GET /api/v1/approvals/{approval_id}/delegates` | [list_delegation_candidates](../backend/app/api/v1/approvals.py#L126) | `reports:approve` | MD/OD/GPM/MEP | [ApprovalService.list_delegation_candidates](../backend/app/services/approval_service.py#L627) | [ApprovalDelegateListResponse](../backend/app/schemas/approvals.py#L79) | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/override` | [override](../backend/app/api/v1/approvals.py#L162) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [ApprovalService.override](../backend/app/services/approval_service.py#L715) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/reject` | [reject](../backend/app/api/v1/approvals.py#L94) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [ApprovalService.reject](../backend/app/services/approval_service.py#L481) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/return` | [return_for_correction](../backend/app/api/v1/approvals.py#L108) | `get_current_user` | All business roles at the authentication boundary | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [ApprovalService.reject](../backend/app/services/approval_service.py#L481) | [ApprovalResponse](../backend/app/schemas/approvals.py#L34) | Unverified in this matrix |

### audit-logs (1)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/audit-logs` | [list_audit_logs](../backend/app/api/v1/audit.py#L17) | `audit:view` | MD/OD | [AuditService.list_logs](../backend/app/services/audit_service.py#L136) | [AuditLogListResponse](../backend/app/schemas/audit.py#L36) | Unverified in this matrix |

### auth (8)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /api/v1/auth/change-password` | [change_password](../backend/app/api/v1/auth.py#L123) | `get_current_user` | All business roles at the authentication boundary | [AuthService.change_password](../backend/app/services/auth_service.py#L459) | [MessageResponse](../backend/app/schemas/auth.py#L73) | Unverified in this matrix |
| `POST /api/v1/auth/login` | [login](../backend/app/api/v1/auth.py#L52) | Handler or framework boundary | Handler-specific | [AuthService.login](../backend/app/services/auth_service.py#L84) | [LoginChallengeResponse](../backend/app/schemas/auth.py#L27) | Unverified in this matrix |
| `POST /api/v1/auth/logout` | [logout](../backend/app/api/v1/auth.py#L106) | Handler or framework boundary | Handler-specific | [AuthService.logout](../backend/app/services/auth_service.py#L405) | [MessageResponse](../backend/app/schemas/auth.py#L73) | Unverified in this matrix |
| `GET /api/v1/auth/me` | [me](../backend/app/api/v1/auth.py#L118) | `get_current_user` | All business roles at the authentication boundary | Follow handler | [AuthUserResponse](../backend/app/schemas/auth.py#L7) | F14, F16 · Fresh identity, logout and retained former member account |
| `POST /api/v1/auth/password-reset/confirm` | [confirm_password_reset](../backend/app/api/v1/auth.py#L161) | Handler or framework boundary | Handler-specific | [AuthService.confirm_password_reset](../backend/app/services/auth_service.py#L556) | [MessageResponse](../backend/app/schemas/auth.py#L73) | Unverified in this matrix |
| `POST /api/v1/auth/password-reset/request` | [request_password_reset](../backend/app/api/v1/auth.py#L141) | Handler or framework boundary | Handler-specific | [AuthService.request_password_reset](../backend/app/services/auth_service.py#L490) | [PasswordResetChallengeResponse](../backend/app/schemas/auth.py#L59) | Unverified in this matrix |
| `POST /api/v1/auth/refresh` | [refresh](../backend/app/api/v1/auth.py#L84) | Handler or framework boundary | Handler-specific | [AuthService.refresh](../backend/app/services/auth_service.py#L352) | [RefreshResponse](../backend/app/schemas/auth.py#L46) | Unverified in this matrix |
| `POST /api/v1/auth/verify-otp` | [verify_otp](../backend/app/api/v1/auth.py#L68) | Handler or framework boundary | Handler-specific | [AuthService.verify_otp](../backend/app/services/auth_service.py#L143) | [TokenResponse](../backend/app/schemas/auth.py#L39) | Unverified in this matrix |

### dashboard (3)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/dashboard/anniversaries` | [upcoming_anniversaries](../backend/app/api/v1/dashboard.py#L44) | `get_current_user` | All business roles at the authentication boundary | [DashboardService.upcoming_anniversaries](../backend/app/services/dashboard_service.py#L183) | [AnniversaryPageResponse](../backend/app/schemas/dashboard.py#L30) | Unverified in this matrix |
| `GET /api/v1/dashboard/birthdays` | [upcoming_birthdays](../backend/app/api/v1/dashboard.py#L31) | `get_current_user` | All business roles at the authentication boundary | [DashboardService.upcoming_birthdays](../backend/app/services/dashboard_service.py#L84) | [BirthdayPageResponse](../backend/app/schemas/dashboard.py#L12) | Unverified in this matrix |
| `GET /api/v1/dashboard/summary` | [dashboard_summary](../backend/app/api/v1/dashboard.py#L18) | `get_current_user` | All business roles at the authentication boundary | [DashboardService.summary](../backend/app/services/dashboard_service.py#L54) | [DashboardSummaryResponse](../backend/app/schemas/dashboard.py#L48) | F04 · Assigned totals and limited creator summary |

### documents (10)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/documents` | [list_documents](../backend/app/api/v1/documents.py#L52) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | [DocumentService.list_documents](../backend/app/services/document_service.py#L476) | [DocumentListResponse](../backend/app/schemas/documents.py#L43) | Unverified in this matrix |
| `POST /api/v1/documents` | [upload_document](../backend/app/api/v1/documents.py#L78) | `documents:manage` | MD/OD | [DocumentService.upload_document](../backend/app/services/document_service.py#L80), [release_read_preflight](../backend/app/services/storage_service.py#L308), [validate_key](../backend/app/services/idempotency.py#L35) | `documents.DocumentResponse / documents.EvidenceUploadReceipt` | Unverified in this matrix |
| `GET /api/v1/documents/project-options` | [list_document_project_options](../backend/app/api/v1/documents.py#L36) | `get_current_user` | All business roles at the authentication boundary | [ProjectService.list_document_project_options](../backend/app/services/project_service.py#L134) | [ProjectOptionListResponse](../backend/app/schemas/projects.py#L112) | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}` | [get_document](../backend/app/api/v1/documents.py#L114) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | [DocumentService.get](../backend/app/services/document_service.py#L466) | [DocumentResponse](../backend/app/schemas/documents.py#L26) | Unverified in this matrix |
| `PATCH /api/v1/documents/{document_id}/classification` | [classify_document](../backend/app/api/v1/documents.py#L219) | `get_current_user` | All business roles at the authentication boundary | [DocumentService.classify_document](../backend/app/services/document_service.py#L501) | [DocumentResponse](../backend/app/schemas/documents.py#L26) | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}/download` | [get_document_download_url](../backend/app/api/v1/documents.py#L187) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | [DocumentService.resolve_download_version](../backend/app/services/document_service.py#L572) | [DocumentDownloadResponse](../backend/app/schemas/documents.py#L76) | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}/download/content` | [get_document_content](../backend/app/api/v1/documents.py#L206) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | [DocumentService.download_content](../backend/app/services/document_service.py#L580) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `GET /api/v1/documents/{document_id}/versions` | [list_document_versions](../backend/app/api/v1/documents.py#L156) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | [DocumentService.list_document_versions](../backend/app/services/document_service.py#L472) | `list[documents.DocumentVersionResponse]` | Unverified in this matrix |
| `POST /api/v1/documents/{document_id}/versions` | [upload_document_version](../backend/app/api/v1/documents.py#L126) | `documents:manage` | MD/OD | [DocumentService.upload_version](../backend/app/services/document_service.py#L243), [release_read_preflight](../backend/app/services/storage_service.py#L308), [validate_key](../backend/app/services/idempotency.py#L35) | `documents.DocumentResponse / documents.EvidenceUploadReceipt` | Unverified in this matrix |
| `POST /api/v1/documents/{document_id}/versions/{version_id}/approve` | [approve_document_version](../backend/app/api/v1/documents.py#L168) | `documents:manage` | MD/OD | [DocumentService.approve_version](../backend/app/services/document_service.py#L399) | [DocumentResponse](../backend/app/schemas/documents.py#L26) | Unverified in this matrix |

### export (3)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/export/management-summary` | [export_management_summary](../backend/app/api/v1/analytics.py#L94) | `get_current_user` | All business roles at the authentication boundary | [AnalyticsService.management_pdf_summary](../backend/app/services/analytics_service.py#L163) | Direct/empty body | F06, F07, F11 · Scoped PDF results and business role eligibility |
| `GET /api/v1/export/material-usage` | [export_material_usage](../backend/app/api/v1/analytics.py#L68) | `get_current_user` | All business roles at the authentication boundary | [AnalyticsService.material_usage_export](../backend/app/services/analytics_service.py#L133) | Direct/empty body | F06, F07, F11 · Inventory eligibility and scoped XLSX projection |
| `GET /api/v1/export/project-progress` | [export_project_progress](../backend/app/api/v1/analytics.py#L40) | `get_current_user` | All business roles at the authentication boundary | [AnalyticsService.project_progress_export](../backend/app/services/analytics_service.py#L86) | Direct/empty body | F06, F07, F11 · Project filter eligibility and scoped XLSX projection |

### feedback (1)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /api/v1/feedback` | [submit_feedback](../backend/app/api/v1/feedback.py#L10) | `get_current_user` | All business roles at the authentication boundary | [FeedbackService.submit](../backend/app/services/feedback_service.py#L63) | [FeedbackReceipt](../backend/app/schemas/feedback.py#L26) | Unverified in this matrix |

### finance (12)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/finance/invoices` | [list_invoices](../backend/app/api/v1/finance.py#L59) | `financial:view` | MD/OD/GPM | [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282), [FinanceService.list_invoices](../backend/app/services/finance_service.py#L228) | [InvoiceListResponse](../backend/app/schemas/finance.py#L119) | Verified ten-role read gate, assigned-only GPM results and foreign-filter denial in test_finance.py |
| `POST /api/v1/finance/invoices` | [create_invoice](../backend/app/api/v1/finance.py#L82) | `financial:view` | MD/OD/GPM | [FinanceService.create_invoice](../backend/app/services/finance_service.py#L168), [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282) | [InvoiceResponse](../backend/app/schemas/finance.py#L83) | Disabled · Ten-role rejection with no state change in test_finance.py |
| `GET /api/v1/finance/invoices/{invoice_id}` | [get_invoice](../backend/app/api/v1/finance.py#L93) | `financial:view` | MD/OD/GPM | [FinanceService.get_invoice](../backend/app/services/finance_service.py#L269), [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282) | [InvoiceResponse](../backend/app/schemas/finance.py#L83) | Verified ten-role read gate, scoped invoice detail and empty write actions in test_finance.py |
| `PATCH /api/v1/finance/invoices/{invoice_id}` | [update_invoice](../backend/app/api/v1/finance.py#L104) | `financial:view` | MD/OD/GPM | [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282), [FinanceService.update_invoice](../backend/app/services/finance_service.py#L354) | [InvoiceResponse](../backend/app/schemas/finance.py#L83) | Disabled · Ten-role rejection with no state change in test_finance.py |
| `GET /api/v1/finance/invoices/{invoice_id}/attachment` | [get_invoice_attachment_url](../backend/app/api/v1/finance.py#L132) | `financial:view` | MD/OD/GPM | [FinanceService.resolve_invoice_attachment](../backend/app/services/finance_service.py#L428) | [InvoiceAttachmentUrlResponse](../backend/app/schemas/finance.py#L132) | Unverified in this matrix |
| `POST /api/v1/finance/invoices/{invoice_id}/attachment` | [upload_invoice_attachment](../backend/app/api/v1/finance.py#L116) | `financial:view` | MD/OD/GPM | [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282), [FinanceService.upload_invoice_attachment](../backend/app/services/finance_service.py#L379) | [InvoiceResponse](../backend/app/schemas/finance.py#L83) | Disabled · Ten-role rejection and no storage write in test_finance.py |
| `GET /api/v1/finance/invoices/{invoice_id}/attachment/content` | [get_invoice_attachment_content](../backend/app/api/v1/finance.py#L147) | `financial:view` | MD/OD/GPM | [FinanceService.invoice_attachment_content](../backend/app/services/finance_service.py#L434) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `POST /api/v1/finance/invoices/{invoice_id}/payments` | [create_payment](../backend/app/api/v1/finance.py#L157) | `financial:view` | MD/OD/GPM | [FinanceService.create_payment](../backend/app/services/finance_service.py#L459), [FinanceService.invoice_responses](../backend/app/services/finance_service.py#L282), [validate_key](../backend/app/services/idempotency.py#L35) | [InvoiceResponse](../backend/app/schemas/finance.py#L83) | Disabled · Ten-role rejection with no payment in test_finance.py |
| `GET /api/v1/finance/policy` | [effective_business_policy](../backend/app/api/v1/finance.py#L30) | `get_current_user` | All business roles at the authentication boundary | Follow handler | `BusinessPolicyResponse` | Unverified in this matrix |
| `GET /api/v1/finance/policy/reconciliation` | [currency_reconciliation](../backend/app/api/v1/finance.py#L35) | `get_current_user` | All business roles at the authentication boundary | [FinanceService.currency_reconciliation](../backend/app/services/finance_service.py#L126) | [CurrencyReconciliationResponse](../backend/app/schemas/finance.py#L19) | Unverified in this matrix |
| `GET /api/v1/finance/projects/{project_id}/budget-summary` | [budget_summary](../backend/app/api/v1/finance.py#L172) | `financial:view` | MD/OD/GPM | [FinanceService.budget_summary](../backend/app/services/finance_service.py#L560) | [BudgetSummaryResponse](../backend/app/schemas/finance.py#L124) | Verified finance reader, foreign scoped project and no-finance denial in test_finance.py |
| `GET /api/v1/finance/supplier-options` | [list_supplier_options](../backend/app/api/v1/finance.py#L42) | `financial:view` | MD/OD/GPM | [FinanceService.list_supplier_options](../backend/app/services/finance_service.py#L198) | [InvoiceSupplierOptionsResponse](../backend/app/schemas/finance.py#L143) | Unverified in this matrix |

### hr (290)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/hr/access-requests` | [list_access_requests](../backend/app/api/v1/hr.py#L1431) | `dependency` | Handler-specific | [HrService.list_access_requests](../backend/app/services/hr_service.py#L2063) | [AccessRequestListResponse](../backend/app/schemas/hr.py#L697) | Unverified in this matrix |
| `POST /api/v1/hr/access-requests` | [create_access_request](../backend/app/api/v1/hr.py#L1443) | `hr:employees:manage` | HRM | [HrService.create_access_request](../backend/app/services/hr_service.py#L2033) | [AccessRequestResponse](../backend/app/schemas/hr.py#L673) | Unverified in this matrix |
| `POST /api/v1/hr/access-requests/{request_id}/decision` | [decide_access_request](../backend/app/api/v1/hr.py#L1455) | `dependency` | Handler-specific | [HrService.decide_access_request](../backend/app/services/hr_service.py#L2072) | [AccessRequestResponse](../backend/app/schemas/hr.py#L673) | Unverified in this matrix |
| `GET /api/v1/hr/advances` | [list_advances](../backend/app/api/v1/hr.py#L3362) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_advances](../backend/app/services/hr_workforce_service.py#L8630) | [EmployeeAdvanceListResponse](../backend/app/schemas/hr.py#L3183) | Unverified in this matrix |
| `POST /api/v1/hr/advances` | [submit_advance](../backend/app/api/v1/hr.py#L3378) | `hr:payroll:sensitive` | Handler-specific | [HrService.submit_advance](../backend/app/services/hr_workforce_service.py#L8587) | [EmployeeAdvanceResponse](../backend/app/schemas/hr.py#L3164) | Unverified in this matrix |
| `GET /api/v1/hr/advances/{advance_id}` | [read_advance](../backend/app/api/v1/hr.py#L3390) | `hr:payroll:sensitive` | Handler-specific | [HrService.read_advance](../backend/app/services/hr_workforce_service.py#L8625) | [EmployeeAdvanceResponse](../backend/app/schemas/hr.py#L3164) | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/decision` | [decide_advance](../backend/app/api/v1/hr.py#L3398) | `hr:payroll:approve` | Handler-specific | [HrService.decide_advance](../backend/app/services/hr_workforce_service.py#L8658) | [EmployeeAdvanceResponse](../backend/app/schemas/hr.py#L3164) | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/disburse` | [disburse_advance](../backend/app/api/v1/hr.py#L3410) | `hr:payroll:approve` | Handler-specific | [HrService.disburse_advance](../backend/app/services/hr_workforce_service.py#L8683) | [EmployeeAdvanceResponse](../backend/app/schemas/hr.py#L3164) | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/repayments` | [recover_advance](../backend/app/api/v1/hr.py#L3422) | `hr:payroll:approve` | Handler-specific | [HrService.recover_advance](../backend/app/services/hr_workforce_service.py#L8721) | [EmployeeAdvanceResponse](../backend/app/schemas/hr.py#L3164) | Unverified in this matrix |
| `GET /api/v1/hr/applications` | [list_applications](../backend/app/api/v1/hr.py#L1598) | `hr:recruitment:manage` | HRM | [HrService.list_applications](../backend/app/services/hr_workforce_service.py#L815) | [ApplicationListResponse](../backend/app/schemas/hr.py#L953) | Unverified in this matrix |
| `POST /api/v1/hr/applications` | [create_application](../backend/app/api/v1/hr.py#L1621) | `hr:recruitment:manage` | HRM | [HrService.create_application](../backend/app/services/hr_workforce_service.py#L766) | [ApplicationResponse](../backend/app/schemas/hr.py#L927) | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}` | [get_application](../backend/app/api/v1/hr.py#L1648) | `hr:recruitment:manage` | HRM | [HrService.get_application](../backend/app/services/hr_workforce_service.py#L908) | [ApplicationResponse](../backend/app/schemas/hr.py#L927) | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/activity` | [list_application_activity](../backend/app/api/v1/hr.py#L1658) | `hr:recruitment:manage` | HRM | [HrService.list_application_activity](../backend/app/services/hr_workforce_service.py#L868) | [ApplicationActivityList](../backend/app/schemas/hr.py#L965) | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/correspondence` | [list_candidate_correspondence](../backend/app/api/v1/hr.py#L1684) | `hr:recruitment:manage` | HRM | [HrService.list_candidate_correspondence](../backend/app/services/hr_workforce_service.py#L7241) | [LetterListResponse](../backend/app/schemas/hr.py#L2387) | Unverified in this matrix |
| `POST /api/v1/hr/applications/{application_id}/correspondence` | [draft_candidate_correspondence](../backend/app/api/v1/hr.py#L1699) | `hr:recruitment:manage` | HRM | [HrService.draft_candidate_correspondence](../backend/app/services/hr_workforce_service.py#L7191) | [CandidateCorrespondenceDetail](../backend/app/schemas/hr.py#L2413) | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/correspondence/{draft_id}` | [get_candidate_correspondence](../backend/app/api/v1/hr.py#L1715) | `hr:recruitment:manage` | HRM | [HrService.get_candidate_correspondence](../backend/app/services/hr_workforce_service.py#L7285) | [CandidateCorrespondenceDetail](../backend/app/schemas/hr.py#L2413) | Unverified in this matrix |
| `POST /api/v1/hr/applications/{application_id}/correspondence/{draft_id}/decision` | [decide_candidate_correspondence](../backend/app/api/v1/hr.py#L1730) | `hr:recruitment:manage` | HRM | [HrService.decide_candidate_correspondence](../backend/app/services/hr_workforce_service.py#L7295) | [CandidateCorrespondenceDetail](../backend/app/schemas/hr.py#L2413) | Unverified in this matrix |
| `PATCH /api/v1/hr/applications/{application_id}/stage` | [update_application_stage](../backend/app/api/v1/hr.py#L1635) | `hr:recruitment:manage` | HRM | [HrService.update_application_stage](../backend/app/services/hr_workforce_service.py#L1002) | [ApplicationResponse](../backend/app/schemas/hr.py#L927) | Unverified in this matrix |
| `GET /api/v1/hr/attendance` | [list_attendance](../backend/app/api/v1/hr.py#L2203) | `hr:attendance:record` | HRM | [HrService.list_attendance](../backend/app/services/hr_workforce_service.py#L3359) | [AttendanceEntryListResponse](../backend/app/schemas/hr.py#L1470) | Unverified in this matrix |
| `POST /api/v1/hr/attendance` | [record_attendance](../backend/app/api/v1/hr.py#L2219) | `hr:attendance:record` | HRM | [HrService.record_attendance](../backend/app/services/hr_workforce_service.py#L3222) | [AttendanceEntryResponse](../backend/app/schemas/hr.py#L1445) | Unverified in this matrix |
| `GET /api/v1/hr/attendance/corrections` | [list_attendance_corrections](../backend/app/api/v1/hr.py#L2273) | `hr:attendance:record` | HRM | [HrService.list_attendance_corrections](../backend/app/services/hr_workforce_service.py#L3568) | [AttendanceCorrectionListResponse](../backend/app/schemas/hr.py#L1537) | Unverified in this matrix |
| `POST /api/v1/hr/attendance/corrections` | [create_attendance_correction](../backend/app/api/v1/hr.py#L2285) | `hr:attendance:record` | HRM | [HrService.create_attendance_correction](../backend/app/services/hr_workforce_service.py#L3376) | [AttendanceCorrectionResponse](../backend/app/schemas/hr.py#L1517) | Unverified in this matrix |
| `GET /api/v1/hr/attendance/corrections/{correction_id}` | [read_attendance_correction](../backend/app/api/v1/hr.py#L2297) | `hr:attendance:record` | HRM | [HrService.get_attendance_correction](../backend/app/services/hr_workforce_service.py#L3447) | [AttendanceCorrectionResponse](../backend/app/schemas/hr.py#L1517) | Unverified in this matrix |
| `POST /api/v1/hr/attendance/corrections/{correction_id}/decision` | [decide_attendance_correction](../backend/app/api/v1/hr.py#L2307) | `hr:attendance:approve` | HRM | [HrService.decide_attendance_correction](../backend/app/services/hr_workforce_service.py#L3453) | [AttendanceCorrectionResponse](../backend/app/schemas/hr.py#L1517) | Unverified in this matrix |
| `POST /api/v1/hr/attendance/imports/apply` | [apply_attendance_import](../backend/app/api/v1/hr.py#L2254) | `hr:attendance:record` | HRM | [review_attendance_csv](../backend/app/services/hr_attendance_import.py#L50) | [AttendanceImportPreviewResponse](../backend/app/schemas/hr.py#L1493) | Unverified in this matrix |
| `POST /api/v1/hr/attendance/imports/preview` | [preview_attendance_import](../backend/app/api/v1/hr.py#L2244) | `hr:attendance:record` | HRM | [review_attendance_csv](../backend/app/services/hr_attendance_import.py#L50) | [AttendanceImportPreviewResponse](../backend/app/schemas/hr.py#L1493) | Unverified in this matrix |
| `GET /api/v1/hr/attendance/{entry_id}` | [read_attendance_entry](../backend/app/api/v1/hr.py#L2321) | `hr:attendance:record` | HRM | [HrService.get_attendance_entry](../backend/app/services/hr_workforce_service.py#L3306) | [AttendanceEntryResponse](../backend/app/schemas/hr.py#L1445) | Unverified in this matrix |
| `POST /api/v1/hr/attendance/{entry_id}/decision` | [decide_attendance_entry](../backend/app/api/v1/hr.py#L2233) | `hr:attendance:approve` | HRM | [HrService.decide_attendance](../backend/app/services/hr_workforce_service.py#L3312) | [AttendanceEntryResponse](../backend/app/schemas/hr.py#L1445) | Unverified in this matrix |
| `GET /api/v1/hr/benefits/assignments` | [list_employee_benefits](../backend/app/api/v1/hr.py#L3332) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_employee_benefits](../backend/app/services/hr_workforce_service.py#L8427) | [EmployeeBenefitListResponse](../backend/app/schemas/hr.py#L3055) | Unverified in this matrix |
| `POST /api/v1/hr/benefits/assignments` | [create_employee_benefit](../backend/app/api/v1/hr.py#L3346) | `hr:payroll:sensitive` | Handler-specific | [HrService.create_employee_benefit](../backend/app/services/hr_workforce_service.py#L8388) | [EmployeeBenefitResponse](../backend/app/schemas/hr.py#L3042) | Unverified in this matrix |
| `GET /api/v1/hr/benefits/types` | [list_benefit_types](../backend/app/api/v1/hr.py#L3298) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_benefit_types](../backend/app/services/hr_workforce_service.py#L8382) | [BenefitTypeListResponse](../backend/app/schemas/hr.py#L3029) | Unverified in this matrix |
| `POST /api/v1/hr/benefits/types` | [create_benefit_type](../backend/app/api/v1/hr.py#L3309) | `hr:payroll:sensitive` | Handler-specific | [HrService.create_benefit_type](../backend/app/services/hr_workforce_service.py#L8316) | [BenefitTypeResponse](../backend/app/schemas/hr.py#L3011) | Unverified in this matrix |
| `POST /api/v1/hr/benefits/types/{benefit_type_id}/approve` | [approve_benefit_policy](../backend/app/api/v1/hr.py#L3323) | `hr:payroll:approve` | Handler-specific | [HrService.approve_benefit_policy](../backend/app/services/hr_workforce_service.py#L8353) | [BenefitTypeResponse](../backend/app/schemas/hr.py#L3011) | Unverified in this matrix |
| `GET /api/v1/hr/calendars` | [list_calendars](../backend/app/api/v1/hr.py#L2063) | `hr:attendance:record` | HRM | [HrService.list_work_calendars](../backend/app/services/hr_workforce_service.py#L2711) | [WorkCalendarListResponse](../backend/app/schemas/hr.py#L1324) | Unverified in this matrix |
| `POST /api/v1/hr/calendars` | [create_calendar](../backend/app/api/v1/hr.py#L2071) | `hr:attendance:record` | HRM | [HrService.create_work_calendar](../backend/app/services/hr_workforce_service.py#L2549) | [WorkCalendarResponse](../backend/app/schemas/hr.py#L1299) | Unverified in this matrix |
| `PATCH /api/v1/hr/calendars/{calendar_id}` | [update_calendar](../backend/app/api/v1/hr.py#L2079) | `hr:attendance:record` | HRM | [HrService.update_work_calendar](../backend/app/services/hr_workforce_service.py#L2607) | [WorkCalendarResponse](../backend/app/schemas/hr.py#L1299) | Unverified in this matrix |
| `POST /api/v1/hr/calendars/{calendar_id}/decision` | [decide_calendar](../backend/app/api/v1/hr.py#L2090) | `hr:attendance:record` | HRM | [HrService.decide_work_calendar](../backend/app/services/hr_workforce_service.py#L2642) | [WorkCalendarResponse](../backend/app/schemas/hr.py#L1299) | Unverified in this matrix |
| `GET /api/v1/hr/candidate-correspondence/templates` | [list_candidate_letter_templates](../backend/app/api/v1/hr.py#L1673) | `hr:recruitment:manage` | HRM | [HrService.list_letter_templates](../backend/app/services/hr_workforce_service.py#L6720) | [LetterTemplateListResponse](../backend/app/schemas/hr.py#L2349) | Unverified in this matrix |
| `GET /api/v1/hr/candidates` | [list_candidates](../backend/app/api/v1/hr.py#L1563) | `hr:recruitment:manage` | HRM | [HrService.list_candidates](../backend/app/services/hr_workforce_service.py#L725) | [CandidateListResponse](../backend/app/schemas/hr.py#L857) | Unverified in this matrix |
| `POST /api/v1/hr/candidates` | [create_candidate](../backend/app/api/v1/hr.py#L1590) | `hr:recruitment:manage` | HRM | [HrService.create_candidate](../backend/app/services/hr_workforce_service.py#L693) | [CandidateResponse](../backend/app/schemas/hr.py#L839) | Unverified in this matrix |
| `GET /api/v1/hr/candidates/{candidate_id}` | [get_candidate](../backend/app/api/v1/hr.py#L1582) | `hr:recruitment:manage` | HRM | [HrService.get_candidate](../backend/app/services/hr_workforce_service.py#L756) | [CandidateResponse](../backend/app/schemas/hr.py#L839) | Unverified in this matrix |
| `GET /api/v1/hr/cases` | [list_hr_cases](../backend/app/api/v1/hr.py#L3998) | `hr:cases:restricted` | Handler-specific | [HrService.list_hr_cases](../backend/app/services/hr_workforce_service.py#L9568) | [HrCaseListResponse](../backend/app/schemas/hr.py#L3738) | Unverified in this matrix |
| `POST /api/v1/hr/cases` | [create_hr_case](../backend/app/api/v1/hr.py#L4011) | `hr:cases:restricted` | Handler-specific | [HrService.create_hr_case](../backend/app/services/hr_workforce_service.py#L9532) | [HrCaseResponse](../backend/app/schemas/hr.py#L3719) | Unverified in this matrix |
| `GET /api/v1/hr/cases/{case_id}` | [get_hr_case](../backend/app/api/v1/hr.py#L4019) | `hr:cases:restricted` | Handler-specific | [HrService.get_hr_case](../backend/app/services/hr_workforce_service.py#L9583) | [HrCaseResponse](../backend/app/schemas/hr.py#L3719) | Unverified in this matrix |
| `POST /api/v1/hr/cases/{case_id}/close` | [close_hr_case](../backend/app/api/v1/hr.py#L4033) | `hr:cases:restricted` | Handler-specific | [HrService.close_hr_case](../backend/app/services/hr_workforce_service.py#L9592) | [HrCaseResponse](../backend/app/schemas/hr.py#L3719) | Unverified in this matrix |
| `GET /api/v1/hr/certifications` | [list_certifications](../backend/app/api/v1/hr.py#L3276) | `hr:training:manage` | HRM | [HrService.list_certifications](../backend/app/services/hr_workforce_service.py#L8307) | [CertificationListResponse](../backend/app/schemas/hr.py#L2994) | Unverified in this matrix |
| `POST /api/v1/hr/certifications` | [create_certification](../backend/app/api/v1/hr.py#L3288) | `hr:training:manage` | HRM | [HrService.create_certification](../backend/app/services/hr_workforce_service.py#L8282) | [CertificationResponse](../backend/app/schemas/hr.py#L2971) | Unverified in this matrix |
| `POST /api/v1/hr/compensation` | [create_compensation](../backend/app/api/v1/hr.py#L3523) | `hr:payroll:sensitive` | Handler-specific | [HrService.create_compensation_term](../backend/app/services/hr_workforce_service.py#L9118) | [CompensationTermResponse](../backend/app/schemas/hr.py#L3202) | Unverified in this matrix |
| `GET /api/v1/hr/compensation/{employee_id}` | [list_compensation](../backend/app/api/v1/hr.py#L3507) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_compensation_terms](../backend/app/services/hr_workforce_service.py#L9237) | [CompensationTermListResponse](../backend/app/schemas/hr.py#L3220) | Unverified in this matrix |
| `POST /api/v1/hr/compensation/{term_id}/decision` | [decide_compensation](../backend/app/api/v1/hr.py#L3536) | `hr:payroll:approve` | Handler-specific | [HrService.decide_compensation_term](../backend/app/services/hr_workforce_service.py#L9157) | [CompensationTermResponse](../backend/app/schemas/hr.py#L3202) | Unverified in this matrix |
| `GET /api/v1/hr/compliance/expiring` | [list_expiring_compliance](../backend/app/api/v1/hr.py#L2051) | `hr:compliance:manage` | HRM | [HrService.list_expiring_compliance](../backend/app/services/hr_workforce_service.py#L2498) | [ExpiringComplianceResponse](../backend/app/schemas/hr.py#L1255) | Unverified in this matrix |
| `GET /api/v1/hr/departments` | [list_departments](../backend/app/api/v1/hr.py#L1087) | `hr:employees:read` | HRM | [HrService.list_departments](../backend/app/services/hr_service.py#L150) | [DepartmentListResponse](../backend/app/schemas/hr.py#L112) | Unverified in this matrix |
| `POST /api/v1/hr/departments` | [create_department](../backend/app/api/v1/hr.py#L1095) | `hr:employees:manage` | HRM | [HrService.create_department](../backend/app/services/hr_service.py#L104) | [DepartmentResponse](../backend/app/schemas/hr.py#L97) | Unverified in this matrix |
| `PATCH /api/v1/hr/departments/{department_id}` | [update_department](../backend/app/api/v1/hr.py#L1103) | `hr:employees:manage` | HRM | [HrService.update_department](../backend/app/services/hr_service.py#L129) | [DepartmentResponse](../backend/app/schemas/hr.py#L97) | Unverified in this matrix |
| `GET /api/v1/hr/documents` | [list_hr_documents](../backend/app/api/v1/hr.py#L1932) | `hr:documents:manage` | HRM | [HrService.list_hr_documents](../backend/app/services/hr_workforce_service.py#L2247) | [HrDocumentListResponse](../backend/app/schemas/hr.py#L1221) | Unverified in this matrix |
| `POST /api/v1/hr/documents` | [upload_hr_document](../backend/app/api/v1/hr.py#L1957) | `hr:documents:manage` | HRM | [HrService.upload_hr_document](../backend/app/services/hr_workforce_service.py#L2045) | [HrDocumentResponse](../backend/app/schemas/hr.py#L1198) | Unverified in this matrix |
| `GET /api/v1/hr/documents/{document_id}` | [get_hr_document](../backend/app/api/v1/hr.py#L1989) | `hr:documents:manage` | HRM | [HrService.get_hr_document_detail](../backend/app/services/hr_workforce_service.py#L2290) | [HrDocumentResponse](../backend/app/schemas/hr.py#L1198) | Unverified in this matrix |
| `GET /api/v1/hr/documents/{document_id}/download` | [download_hr_document](../backend/app/api/v1/hr.py#L2027) | `hr:documents:manage` | HRM | [HrService.get_hr_document_download_url](../backend/app/services/hr_workforce_service.py#L2307) | [HrDocumentDownloadResponse](../backend/app/schemas/hr.py#L1231) | Unverified in this matrix |
| `GET /api/v1/hr/documents/{document_id}/download/content` | [download_hr_document_content](../backend/app/api/v1/hr.py#L2040) | `hr:documents:manage` | HRM | [HrService.document_content](../backend/app/services/hr_workforce_service.py#L2418) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `POST /api/v1/hr/documents/{document_id}/versions` | [upload_hr_document_version](../backend/app/api/v1/hr.py#L1997) | `hr:documents:manage` | HRM | [HrService.upload_hr_document_version](../backend/app/services/hr_workforce_service.py#L2125) | [HrDocumentResponse](../backend/app/schemas/hr.py#L1198) | Unverified in this matrix |
| `POST /api/v1/hr/documents/{document_id}/versions/{version_number}/decision` | [decide_hr_document_version](../backend/app/api/v1/hr.py#L2012) | `hr:employees:sensitive` | HRM | [HrService.decide_hr_document_version](../backend/app/services/hr_workforce_service.py#L2191) | [HrDocumentResponse](../backend/app/schemas/hr.py#L1198) | Unverified in this matrix |
| `GET /api/v1/hr/employee-data-quality` | [list_employee_data_quality_issues](../backend/app/api/v1/hr.py#L1354) | `hr:employees:sensitive` | HRM | [HrService.list_employee_data_quality_issues](../backend/app/services/hr_service.py#L956) | [HrEmployeeDataQualityPage](../backend/app/schemas/hr.py#L455) | Unverified in this matrix |
| `GET /api/v1/hr/employees` | [list_employees](../backend/app/api/v1/hr.py#L1201) | `hr:employees:read` | HRM | [HrService.list_employees](../backend/app/services/hr_service.py#L503) | [EmployeeDirectoryListResponse](../backend/app/schemas/hr.py#L491) | Unverified in this matrix |
| `POST /api/v1/hr/employees` | [create_employee](../backend/app/api/v1/hr.py#L1221) | `hr:employees:manage` | HRM | [HrService.create_employee](../backend/app/services/hr_service.py#L421) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}` | [get_employee](../backend/app/api/v1/hr.py#L1230) | `hr:employees:read` | HRM | [HrService.get_employee_detail](../backend/app/services/hr_service.py#L571) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `PATCH /api/v1/hr/employees/{employee_id}` | [update_employee](../backend/app/api/v1/hr.py#L1237) | `hr:employees:manage` | HRM | [HrService.update_employee](../backend/app/services/hr_service.py#L747) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-changes` | [list_employment_changes](../backend/app/api/v1/hr.py#L1247) | `hr:employees:sensitive` | HRM | [HrService.list_employment_changes](../backend/app/services/hr_service.py#L1362) | [EmploymentChangeListResponse](../backend/app/schemas/hr.py#L389) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes` | [propose_employment_change](../backend/app/api/v1/hr.py#L1270) | `hr:employees:sensitive` | HRM | [HrService.propose_employment_change](../backend/app/services/hr_service.py#L1428) | [EmploymentChangeResponse](../backend/app/schemas/hr.py#L368) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}` | [get_employment_change](../backend/app/api/v1/hr.py#L1285) | `hr:employees:sensitive` | HRM | [HrService.get_employment_change](../backend/app/services/hr_service.py#L1349) | [EmploymentChangeResponse](../backend/app/schemas/hr.py#L368) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}/apply` | [apply_employment_change](../backend/app/api/v1/hr.py#L1313) | `hr:employees:sensitive` | HRM | [HrService.apply_employment_change](../backend/app/services/hr_service.py#L1509) | [EmploymentChangeResponse](../backend/app/schemas/hr.py#L368) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}/decision` | [decide_employment_change](../backend/app/api/v1/hr.py#L1296) | `hr:employees:sensitive` | HRM | [HrService.decide_employment_change](../backend/app/services/hr_service.py#L1464) | [EmploymentChangeResponse](../backend/app/schemas/hr.py#L368) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-periods` | [get_employment_periods](../backend/app/api/v1/hr.py#L1366) | `hr:employees:read` | HRM | [HrService.list_employment_periods](../backend/app/services/hr_service.py#L906) | [EmploymentPeriodListResponse](../backend/app/schemas/hr.py#L421) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/history` | [get_employee_history](../backend/app/api/v1/hr.py#L1382) | `hr:employees:read` | HRM | [HrService.list_employment_history](../backend/app/services/hr_service.py#L1741) | [EmploymentHistoryListResponse](../backend/app/schemas/hr.py#L643) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/letters` | [list_employee_letters](../backend/app/api/v1/hr.py#L2800) | `hr:requests:process` | HRM | [HrService.list_letters](../backend/app/services/hr_workforce_service.py#L6977) | [LetterListResponse](../backend/app/schemas/hr.py#L2387) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/letters/{letter_id}` | [get_employee_letter](../backend/app/api/v1/hr.py#L2814) | `hr:requests:process` | HRM | [HrService.get_letter](../backend/app/services/hr_workforce_service.py#L7009) | [LetterDetail](../backend/app/schemas/hr.py#L2392) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/letters/{letter_id}/decision` | [decide_letter](../backend/app/api/v1/hr.py#L2821) | `hr:requests:process` | HRM | [HrService.decide_letter](../backend/app/services/hr_workforce_service.py#L7038) | [LetterDetail](../backend/app/schemas/hr.py#L2392) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/link-account` | [link_employee_account](../backend/app/api/v1/hr.py#L1418) | `users:manage` | MD/OD | [HrService.link_employee_account](../backend/app/services/hr_service.py#L1960) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `PUT /api/v1/hr/employees/{employee_id}/manager-review` | [set_employee_manager_review](../backend/app/api/v1/hr.py#L1324) | `hr:policy:manage` | HRM | [HrService.set_employee_manager_review](../backend/app/services/hr_service.py#L682) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/private` | [get_employee_private](../backend/app/api/v1/hr.py#L1392) | `hr:employees:sensitive` | HRM | [HrService.get_employee_private](../backend/app/services/hr_service.py#L1756) | [EmployeeSensitiveResponse](../backend/app/schemas/hr.py#L569) | Unverified in this matrix |
| `PUT /api/v1/hr/employees/{employee_id}/private` | [upsert_employee_private](../backend/app/api/v1/hr.py#L1406) | `hr:employees:sensitive` | HRM | [HrService.upsert_employee_private](../backend/app/services/hr_service.py#L1819) | [EmployeeSensitiveResponse](../backend/app/schemas/hr.py#L569) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/project-assignment-requests` | [request_project_assignment](../backend/app/api/v1/hr.py#L1171) | `hr:employees:manage` | HRM | [HrProjectAssignmentService.create](../backend/app/services/hr_project_assignment.py#L95) | [HrProjectAssignmentResponse](../backend/app/schemas/hr.py#L198) | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/status` | [transition_employee_status](../backend/app/api/v1/hr.py#L1334) | `hr:employees:sensitive` | HRM | [HrService.transition_employee_status](../backend/app/services/hr_service.py#L1554) | [EmployeeDetailResponse](../backend/app/schemas/hr.py#L496) | Unverified in this matrix |
| `GET /api/v1/hr/employment-changes/due` | [list_due_employment_changes](../backend/app/api/v1/hr.py#L1260) | `hr:employees:sensitive` | HRM | [HrService.list_due_employment_changes](../backend/app/services/hr_service.py#L1385) | [DueEmploymentChangeList](../backend/app/schemas/hr.py#L404) | Unverified in this matrix |
| `GET /api/v1/hr/employment-periods/missing-start` | [list_employment_periods_missing_start](../backend/app/api/v1/hr.py#L1344) | `hr:employees:sensitive` | HRM | [HrService.list_employment_periods_missing_start](../backend/app/services/hr_service.py#L925) | [EmploymentPeriodMissingStartPage](../backend/app/schemas/hr.py#L434) | Unverified in this matrix |
| `GET /api/v1/hr/goals` | [list_goals](../backend/app/api/v1/hr.py#L3055) | `hr:performance:manage` | HRM | [HrService.list_goals](../backend/app/services/hr_workforce_service.py#L7858) | [GoalListResponse](../backend/app/schemas/hr.py#L2675) | Unverified in this matrix |
| `POST /api/v1/hr/goals` | [create_goal](../backend/app/api/v1/hr.py#L3065) | `hr:performance:manage` | HRM | [HrService.create_goal](../backend/app/services/hr_workforce_service.py#L7809) | [GoalResponse](../backend/app/schemas/hr.py#L2660) | Unverified in this matrix |
| `PATCH /api/v1/hr/goals/{goal_id}` | [update_goal](../backend/app/api/v1/hr.py#L3073) | `hr:performance:manage` | HRM | [HrService.update_goal](../backend/app/services/hr_workforce_service.py#L7837) | [GoalResponse](../backend/app/schemas/hr.py#L2660) | Unverified in this matrix |
| `GET /api/v1/hr/holidays` | [list_holidays](../backend/app/api/v1/hr.py#L2165) | `hr:attendance:record` | HRM | [HrService.list_holidays](../backend/app/services/hr_workforce_service.py#L2769) | [HolidayListResponse](../backend/app/schemas/hr.py#L1349) | Unverified in this matrix |
| `POST /api/v1/hr/holidays` | [create_holiday](../backend/app/api/v1/hr.py#L2175) | `hr:attendance:record` | HRM | [HrService.create_holiday](../backend/app/services/hr_workforce_service.py#L2734) | [HolidayResponse](../backend/app/schemas/hr.py#L1337) | Unverified in this matrix |
| `POST /api/v1/hr/imports/workbook-apply` | [apply_hr_workbook](../backend/app/api/v1/hr.py#L1505) | `hr:employees:manage` | HRM | [apply_workbook](../backend/app/services/hr_workbook.py#L424) | [WorkbookApplyResponse](../backend/app/schemas/hr.py#L767) | Unverified in this matrix |
| `POST /api/v1/hr/imports/workbook-preview` | [preview_hr_workbook](../backend/app/api/v1/hr.py#L1466) | `hr:employees:manage` | HRM | [AuditService.record](../backend/app/services/audit_service.py#L58), [preview_workbook_upload](../backend/app/services/hr_workbook.py#L216) | [WorkbookPreviewResponse](../backend/app/schemas/hr.py#L741) | Unverified in this matrix |
| `GET /api/v1/hr/interviews` | [list_interviews](../backend/app/api/v1/hr.py#L1748) | `hr:recruitment:manage` | HRM | [HrService.list_interviews](../backend/app/services/hr_workforce_service.py#L1195) | [InterviewListResponse](../backend/app/schemas/hr.py#L1007) | Unverified in this matrix |
| `POST /api/v1/hr/interviews` | [create_interview](../backend/app/api/v1/hr.py#L1775) | `hr:recruitment:manage` | HRM | [HrService.create_interview](../backend/app/services/hr_workforce_service.py#L1110) | [InterviewResponse](../backend/app/schemas/hr.py#L989) | Unverified in this matrix |
| `GET /api/v1/hr/interviews/interviewer-options` | [list_interviewer_options](../backend/app/api/v1/hr.py#L1760) | `hr:recruitment:manage` | HRM | [HrService.list_interviewer_options](../backend/app/services/hr_workforce_service.py#L1053) | [InterviewerOptions](../backend/app/schemas/hr.py#L1018) | Unverified in this matrix |
| `PATCH /api/v1/hr/interviews/{interview_id}` | [update_interview](../backend/app/api/v1/hr.py#L1783) | `hr:recruitment:manage` | HRM | [HrService.update_interview](../backend/app/services/hr_workforce_service.py#L1151) | [InterviewResponse](../backend/app/schemas/hr.py#L989) | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/apply` | [apply_leave_accrual](../backend/app/api/v1/hr.py#L2516) | `hr:leave:approve` | HRM | [process_leave_accrual](../backend/app/services/hr_leave_accrual.py#L984) | [LeaveAccrualResponse](../backend/app/schemas/hr.py#L1872) | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/catch-up/apply` | [apply_leave_accrual_catch_up](../backend/app/api/v1/hr.py#L2532) | `hr:leave:approve` | HRM | [process_leave_accrual_catch_up](../backend/app/services/hr_leave_accrual.py#L1042) | [LeaveAccrualCatchUpResponse](../backend/app/schemas/hr.py#L1945) | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/catch-up/preview` | [preview_leave_accrual_catch_up](../backend/app/api/v1/hr.py#L2525) | `hr:leave:approve` | HRM | [process_leave_accrual_catch_up](../backend/app/services/hr_leave_accrual.py#L1042) | [LeaveAccrualCatchUpResponse](../backend/app/schemas/hr.py#L1945) | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/preview` | [preview_leave_accrual](../backend/app/api/v1/hr.py#L2485) | `hr:leave:approve` | HRM | [process_leave_accrual](../backend/app/services/hr_leave_accrual.py#L984) | [LeaveAccrualResponse](../backend/app/schemas/hr.py#L1872) | Unverified in this matrix |
| `GET /api/v1/hr/leave/balances/{employee_id}` | [get_employee_leave_balances](../backend/app/api/v1/hr.py#L2465) | `hr:leave:manage` | HRM | [HrService.get_leave_balances](../backend/app/services/hr_workforce_service.py#L4711) | [LeaveBalanceListResponse](../backend/app/schemas/hr.py#L1993) | Unverified in this matrix |
| `GET /api/v1/hr/leave/date-evidence/candidates` | [find_legacy_leave_dates](../backend/app/api/v1/hr.py#L2670) | `hr:leave:manage` | HRM | [list_missing_leave_dates](../backend/app/services/hr_leave_date_evidence.py#L141) | [LeaveDateEvidenceCandidates](../backend/app/schemas/hr.py#L2221) | Unverified in this matrix |
| `GET /api/v1/hr/leave/employees/{employee_id}/units` | [quote_employee_leave_units](../backend/app/api/v1/hr.py#L2557) | `hr:leave:manage` | HRM | [HrService.quote_employee_leave_units](../backend/app/services/hr_workforce_service.py#L4972) | [LeaveUnitsResponse](../backend/app/schemas/hr.py#L2006) | Unverified in this matrix |
| `POST /api/v1/hr/leave/entitlement-baseline/apply` | [apply_leave_entitlement_baseline](../backend/app/api/v1/hr.py#L2504) | `hr:leave:approve` | HRM | [HrService.apply_leave_entitlement_baseline](../backend/app/services/hr_workforce_service.py#L4487) | [LeaveEntitlementBaselineResponse](../backend/app/schemas/hr.py#L1914) | Unverified in this matrix |
| `POST /api/v1/hr/leave/entitlement-baseline/preview` | [preview_leave_entitlement_baseline](../backend/app/api/v1/hr.py#L2492) | `hr:leave:approve` | HRM | [HrService.preview_leave_entitlement_baseline](../backend/app/services/hr_workforce_service.py#L4479) | [LeaveEntitlementBaselineResponse](../backend/app/schemas/hr.py#L1914) | Unverified in this matrix |
| `POST /api/v1/hr/leave/ledger` | [adjust_leave_ledger](../backend/app/api/v1/hr.py#L2475) | `hr:leave:approve` | HRM | [HrService.adjust_leave_ledger](../backend/app/services/hr_workforce_service.py#L4580) | [LeaveLedgerEntryResponse](../backend/app/schemas/hr.py#L1844) | Unverified in this matrix |
| `GET /api/v1/hr/leave/policies` | [list_leave_policies](../backend/app/api/v1/hr.py#L2447) | `hr:leave:manage` | HRM | [HrService.list_leave_policies](../backend/app/services/hr_workforce_service.py#L4167) | [LeavePolicyListResponse](../backend/app/schemas/hr.py#L1830) | Unverified in this matrix |
| `POST /api/v1/hr/leave/policies` | [create_leave_policy](../backend/app/api/v1/hr.py#L2455) | `hr:policy:manage` | HRM | [HrService.create_leave_policy](../backend/app/services/hr_workforce_service.py#L3976) | [LeavePolicyResponse](../backend/app/schemas/hr.py#L1804) | Unverified in this matrix |
| `GET /api/v1/hr/leave/policies/{policy_id}` | [get_leave_policy](../backend/app/api/v1/hr.py#L2432) | `hr:leave:manage` | HRM | [HrService.get_leave_policy](../backend/app/services/hr_workforce_service.py#L4040) | [LeavePolicyResponse](../backend/app/schemas/hr.py#L1804) | Unverified in this matrix |
| `POST /api/v1/hr/leave/policies/{policy_id}/decision` | [decide_leave_policy](../backend/app/api/v1/hr.py#L2439) | `hr:policy:manage` | HRM | [HrService.decide_leave_policy](../backend/app/services/hr_workforce_service.py#L4046) | [LeavePolicyResponse](../backend/app/schemas/hr.py#L1804) | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests` | [list_leave_requests](../backend/app/api/v1/hr.py#L2568) | `hr:leave:manage` | HRM | [HrService.list_leave_requests](../backend/app/services/hr_workforce_service.py#L6368) | [LeaveRequestListResponse](../backend/app/schemas/hr.py#L2111) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests` | [create_leave_request](../backend/app/api/v1/hr.py#L2587) | `hr:leave:manage` | HRM | [HrService.create_leave_request](../backend/app/services/hr_workforce_service.py#L5636) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{leave_request_id}/decision` | [get_leave_decision_state](../backend/app/api/v1/hr.py#L2599) | `hr:leave:approve` | HRM | [HrService.get_leave_decision_state](../backend/app/services/hr_workforce_service.py#L5766) | [LeaveRequestDecisionState](../backend/app/schemas/hr.py#L2057) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/decision` | [decide_leave_request](../backend/app/api/v1/hr.py#L2625) | `hr:leave:approve` | HRM | [HrService.decide_leave_request](../backend/app/services/hr_workforce_service.py#L5772) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/fallback` | [route_leave_request_to_hr_fallback](../backend/app/api/v1/hr.py#L2638) | `hr:leave:approve` | HRM | [HrService.set_leave_hr_fallback](../backend/app/services/hr_workforce_service.py#L6119) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/route-refresh` | [refresh_leave_request_route](../backend/app/api/v1/hr.py#L2654) | `hr:leave:approve` | HRM | [HrService.refresh_leave_route](../backend/app/services/hr_workforce_service.py#L6200) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{request_id}/date-evidence` | [read_legacy_leave_dates](../backend/app/api/v1/hr.py#L2689) | `hr:leave:manage` | HRM | [list_leave_date_evidence](../backend/app/services/hr_leave_date_evidence.py#L202) | [LeaveDateEvidencePage](../backend/app/schemas/hr.py#L2226) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{request_id}/date-evidence` | [propose_legacy_leave_dates](../backend/app/api/v1/hr.py#L2702) | `hr:leave:manage` | HRM | [propose_leave_date_evidence](../backend/app/services/hr_leave_date_evidence.py#L262) | [LeaveDateEvidenceResponse](../backend/app/schemas/hr.py#L2201) | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{request_id}/date-evidence/{proposal_id}` | [show_legacy_leave_date_proposal](../backend/app/api/v1/hr.py#L2714) | `hr:leave:manage` | HRM | [read_leave_date_evidence](../backend/app/services/hr_leave_date_evidence.py#L239) | [LeaveDateEvidenceResponse](../backend/app/schemas/hr.py#L2201) | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{request_id}/date-evidence/{proposal_id}/decision` | [decide_legacy_leave_dates](../backend/app/api/v1/hr.py#L2729) | `hr:leave:approve` | HRM | [decide_leave_date_evidence](../backend/app/services/hr_leave_date_evidence.py#L320) | [LeaveDateEvidenceResponse](../backend/app/schemas/hr.py#L2201) | Unverified in this matrix |
| `POST /api/v1/hr/leave/rollover/apply` | [apply_leave_rollover](../backend/app/api/v1/hr.py#L2548) | `hr:leave:approve` | HRM | [process_leave_rollover](../backend/app/services/hr_leave_rollover.py#L32) | [LeaveRolloverResponse](../backend/app/schemas/hr.py#L1963) | Unverified in this matrix |
| `POST /api/v1/hr/leave/rollover/preview` | [preview_leave_rollover](../backend/app/api/v1/hr.py#L2541) | `hr:leave:approve` | HRM | [process_leave_rollover](../backend/app/services/hr_leave_rollover.py#L32) | [LeaveRolloverResponse](../backend/app/schemas/hr.py#L1963) | Unverified in this matrix |
| `GET /api/v1/hr/leave/types` | [list_leave_types](../backend/app/api/v1/hr.py#L2416) | `hr:leave:manage` | HRM | [HrService.list_leave_types](../backend/app/services/hr_workforce_service.py#L3899) | [LeaveTypeListResponse](../backend/app/schemas/hr.py#L1756) | Unverified in this matrix |
| `POST /api/v1/hr/leave/types` | [create_leave_type](../backend/app/api/v1/hr.py#L2424) | `hr:policy:manage` | HRM | [HrService.create_leave_type](../backend/app/services/hr_workforce_service.py#L3878) | [LeaveTypeResponse](../backend/app/schemas/hr.py#L1742) | Unverified in this matrix |
| `GET /api/v1/hr/letter-templates` | [list_letter_templates](../backend/app/api/v1/hr.py#L2766) | `hr:requests:process` | HRM | [HrService.list_letter_templates](../backend/app/services/hr_workforce_service.py#L6720) | [LetterTemplateListResponse](../backend/app/schemas/hr.py#L2349) | Unverified in this matrix |
| `POST /api/v1/hr/letter-templates` | [create_letter_template](../backend/app/api/v1/hr.py#L2776) | `hr:policy:manage` | HRM | [HrService.create_letter_template](../backend/app/services/hr_workforce_service.py#L6690) | [LetterTemplateResponse](../backend/app/schemas/hr.py#L2335) | Unverified in this matrix |
| `POST /api/v1/hr/letters/drafts` | [draft_letter](../backend/app/api/v1/hr.py#L2793) | `hr:requests:process` | HRM | [HrService.draft_letter](../backend/app/services/hr_workforce_service.py#L6900) | [LetterDetail](../backend/app/schemas/hr.py#L2392) | Unverified in this matrix |
| `POST /api/v1/hr/letters/render` | [render_letter](../backend/app/api/v1/hr.py#L2786) | `hr:requests:process` | HRM | [HrService.render_letter](../backend/app/services/hr_workforce_service.py#L6849) | [LetterRenderResponse](../backend/app/schemas/hr.py#L2360) | Unverified in this matrix |
| `GET /api/v1/hr/manager-account-review` | [review_manager_accounts](../backend/app/api/v1/hr.py#L1188) | `hr:employees:sensitive` | HRM | [HrService.review_manager_accounts](../backend/app/services/hr_service.py#L575) | [ManagerAccountReviewPage](../backend/app/schemas/hr.py#L530) | Unverified in this matrix |
| `GET /api/v1/hr/me` | [get_my_hr_profile](../backend/app/api/v1/hr.py#L593) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_self_profile](../backend/app/services/hr_service.py#L1895) | [EmployeeSelfResponse](../backend/app/schemas/hr.py#L600) | Unverified in this matrix |
| `PATCH /api/v1/hr/me` | [update_my_hr_profile](../backend/app/api/v1/hr.py#L601) | `get_current_user` | All business roles at the authentication boundary | [HrService.update_self_profile](../backend/app/services/hr_service.py#L1916) | [EmployeeSelfResponse](../backend/app/schemas/hr.py#L600) | Unverified in this matrix |
| `GET /api/v1/hr/me/attendance` | [list_my_attendance](../backend/app/api/v1/hr.py#L921) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_attendance](../backend/app/services/hr_workforce_service.py#L3359), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [AttendanceEntryListResponse](../backend/app/schemas/hr.py#L1470) | Unverified in this matrix |
| `POST /api/v1/hr/me/attendance/corrections` | [request_my_attendance_correction](../backend/app/api/v1/hr.py#L938) | `get_current_user` | All business roles at the authentication boundary | [HrService.create_attendance_correction](../backend/app/services/hr_workforce_service.py#L3376), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [AttendanceCorrectionResponse](../backend/app/schemas/hr.py#L1517) | Unverified in this matrix |
| `GET /api/v1/hr/me/documents` | [list_my_hr_documents](../backend/app/api/v1/hr.py#L955) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_self_hr_documents](../backend/app/services/hr_workforce_service.py#L2316) | [HrDocumentListResponse](../backend/app/schemas/hr.py#L1221) | Unverified in this matrix |
| `GET /api/v1/hr/me/documents/{document_id}/download` | [download_my_hr_document](../backend/app/api/v1/hr.py#L964) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_self_hr_document_download_url](../backend/app/services/hr_workforce_service.py#L2352) | [HrDocumentDownloadResponse](../backend/app/schemas/hr.py#L1231) | Unverified in this matrix |
| `GET /api/v1/hr/me/documents/{document_id}/download/content` | [download_my_hr_document_content](../backend/app/api/v1/hr.py#L971) | `get_current_user` | All business roles at the authentication boundary | [HrService.document_content](../backend/app/services/hr_workforce_service.py#L2418) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `GET /api/v1/hr/me/leave-balances` | [get_my_leave_balances](../backend/app/api/v1/hr.py#L838) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_leave_balances](../backend/app/services/hr_workforce_service.py#L4711), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [LeaveBalanceListResponse](../backend/app/schemas/hr.py#L1993) | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-requests` | [list_my_leave_requests](../backend/app/api/v1/hr.py#L860) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_leave_requests](../backend/app/services/hr_workforce_service.py#L6368), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [LeaveRequestListResponse](../backend/app/schemas/hr.py#L2111) | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-requests` | [submit_my_leave_request](../backend/app/api/v1/hr.py#L873) | `get_current_user` | All business roles at the authentication boundary | [HrService.create_leave_request](../backend/app/services/hr_workforce_service.py#L5636), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-requests/{request_id}/cancel` | [cancel_my_leave_request](../backend/app/api/v1/hr.py#L901) | `get_current_user` | All business roles at the authentication boundary | [HrService.decide_leave_request](../backend/app/services/hr_workforce_service.py#L5772) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `PUT /api/v1/hr/me/leave-requests/{request_id}/submission` | [resubmit_my_leave_request](../backend/app/api/v1/hr.py#L888) | `get_current_user` | All business roles at the authentication boundary | [HrService.resubmit_own_leave_request](../backend/app/services/hr_workforce_service.py#L5685) | [LeaveRequestResponse](../backend/app/schemas/hr.py#L2078) | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-reviews` | [get_my_leave_reviews](../backend/app/api/v1/hr.py#L703) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_supervisor_leave_reviews](../backend/app/services/hr_workforce_service.py#L6011) | [SupervisorLeaveReviewListResponse](../backend/app/schemas/hr.py#L2130) | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-reviews/{request_id}/decision` | [decide_my_leave_review](../backend/app/api/v1/hr.py#L717) | `get_current_user` | All business roles at the authentication boundary | [HrService.decide_supervisor_leave_request](../backend/app/services/hr_workforce_service.py#L6088) | [SupervisorLeaveReviewItem](../backend/app/schemas/hr.py#L2116) | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-types` | [list_my_leave_types](../backend/app/api/v1/hr.py#L652) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_requestable_leave_types](../backend/app/services/hr_workforce_service.py#L3903), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [SelfServiceLeaveTypeListResponse](../backend/app/schemas/hr.py#L1767) | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-units` | [quote_my_leave_units](../backend/app/api/v1/hr.py#L849) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_leave_units](../backend/app/services/hr_workforce_service.py#L4983), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [LeaveUnitsResponse](../backend/app/schemas/hr.py#L2006) | Unverified in this matrix |
| `GET /api/v1/hr/me/letters` | [list_my_letters](../backend/app/api/v1/hr.py#L2832) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_letters](../backend/app/services/hr_workforce_service.py#L6977) | [LetterListResponse](../backend/app/schemas/hr.py#L2387) | Unverified in this matrix |
| `GET /api/v1/hr/me/letters/{letter_id}` | [get_my_letter](../backend/app/api/v1/hr.py#L2842) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_letter](../backend/app/services/hr_workforce_service.py#L7009) | [LetterDetail](../backend/app/schemas/hr.py#L2392) | Unverified in this matrix |
| `GET /api/v1/hr/me/manager-reviews` | [get_my_manager_reviews](../backend/app/api/v1/hr.py#L692) | `get_current_user` | All business roles at the authentication boundary | [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545), [list_manager_reviews](../backend/app/services/hr_manager_review.py#L148) | [ManagerReviewListResponse](../backend/app/schemas/hr.py#L1595) | Unverified in this matrix |
| `POST /api/v1/hr/me/manager-reviews/{kind}/{request_id}` | [recommend_direct_report_request](../backend/app/api/v1/hr.py#L734) | `get_current_user` | All business roles at the authentication boundary | [recommend_request](../backend/app/services/hr_manager_review.py#L236) | [ManagerReviewItemResponse](../backend/app/schemas/hr.py#L1585) | Unverified in this matrix |
| `GET /api/v1/hr/me/overtime` | [get_my_overtime](../backend/app/api/v1/hr.py#L802) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | [HrService.list_overtime_requests](../backend/app/services/hr_workforce_service.py#L3867), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [OvertimeRequestListResponse](../backend/app/schemas/hr.py#L1662) | Unverified in this matrix |
| `POST /api/v1/hr/me/overtime` | [create_my_overtime](../backend/app/api/v1/hr.py#L818) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | [HrService.create_overtime_request](../backend/app/services/hr_workforce_service.py#L3779), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [OvertimeRequestResponse](../backend/app/schemas/hr.py#L1644) | Unverified in this matrix |
| `GET /api/v1/hr/me/payslips` | [list_my_payslips](../backend/app/api/v1/hr.py#L633) | `get_current_user` | All business roles at the authentication boundary | [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545), [list_employee_payslips](../backend/app/services/hr_payroll_snapshot.py#L830) | [PayslipListResponse](../backend/app/schemas/hr.py#L3668) | Unverified in this matrix |
| `GET /api/v1/hr/me/payslips/{run_id}` | [get_my_payslip](../backend/app/api/v1/hr.py#L644) | `get_current_user` | All business roles at the authentication boundary | [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545), [read_employee_payslip](../backend/app/services/hr_payroll_snapshot.py#L875) | [PayslipDetail](../backend/app/schemas/hr.py#L3673) | Unverified in this matrix |
| `GET /api/v1/hr/me/policies` | [list_my_policies](../backend/app/api/v1/hr.py#L981) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_self_policies](../backend/app/services/hr_workforce_service.py#L6536) | [MyPolicyListResponse](../backend/app/schemas/hr.py#L2292) | Unverified in this matrix |
| `POST /api/v1/hr/me/policies/{policy_id}/acknowledge` | [acknowledge_hr_policy](../backend/app/api/v1/hr.py#L1006) | `get_current_user` | All business roles at the authentication boundary | [HrService.acknowledge_policy](../backend/app/services/hr_workforce_service.py#L6614) | [PolicyAcknowledgementResponse](../backend/app/schemas/hr.py#L2305) | Unverified in this matrix |
| `GET /api/v1/hr/me/policies/{policy_id}/download` | [download_my_policy](../backend/app/api/v1/hr.py#L989) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_self_policy_download_url](../backend/app/services/hr_workforce_service.py#L6588) | [MyPolicyFileResponse](../backend/app/schemas/hr.py#L1240) | Unverified in this matrix |
| `GET /api/v1/hr/me/policies/{policy_id}/download/content` | [download_my_policy_content](../backend/app/api/v1/hr.py#L996) | `get_current_user` | All business roles at the authentication boundary | [HrService.document_content](../backend/app/services/hr_workforce_service.py#L2418) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `GET /api/v1/hr/me/reimbursements` | [list_my_reimbursements](../backend/app/api/v1/hr.py#L1056) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_reimbursements](../backend/app/services/hr_workforce_service.py#L9049), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [ReimbursementListResponse](../backend/app/schemas/hr.py#L3119) | Unverified in this matrix |
| `POST /api/v1/hr/me/reimbursements` | [create_my_reimbursement](../backend/app/api/v1/hr.py#L1069) | `hr:payroll:sensitive` | Handler-specific | [HrService.create_reimbursement](../backend/app/services/hr_workforce_service.py#L8763) | [ReimbursementResponse](../backend/app/schemas/hr.py#L3097) | Unverified in this matrix |
| `GET /api/v1/hr/me/requests` | [list_my_service_requests](../backend/app/api/v1/hr.py#L1018) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_service_requests](../backend/app/services/hr_workforce_service.py#L7571), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [HrServiceRequestListResponse](../backend/app/schemas/hr.py#L2480) | Unverified in this matrix |
| `POST /api/v1/hr/me/requests` | [create_my_service_request](../backend/app/api/v1/hr.py#L1030) | `get_current_user` | All business roles at the authentication boundary | [HrService.create_service_request](../backend/app/services/hr_workforce_service.py#L7339), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `POST /api/v1/hr/me/requests/{req_id}/reopen` | [reopen_my_service_request](../backend/app/api/v1/hr.py#L1043) | `get_current_user` | All business roles at the authentication boundary | [HrService.reopen_my_service_request](../backend/app/services/hr_workforce_service.py#L7533) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `GET /api/v1/hr/me/timesheets` | [get_my_timesheets](../backend/app/api/v1/hr.py#L752) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | [HrService.list_timesheets](../backend/app/services/hr_workforce_service.py#L3770), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [TimesheetListResponse](../backend/app/schemas/hr.py#L1620) | Unverified in this matrix |
| `POST /api/v1/hr/me/timesheets` | [create_my_timesheet](../backend/app/api/v1/hr.py#L766) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | [HrService.create_timesheet](../backend/app/services/hr_workforce_service.py#L3585), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545) | [TimesheetResponse](../backend/app/schemas/hr.py#L1600) | Unverified in this matrix |
| `PUT /api/v1/hr/me/timesheets/{timesheet_id}/submission` | [resubmit_my_timesheet](../backend/app/api/v1/hr.py#L787) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | [HrService.resubmit_own_timesheet](../backend/app/services/hr_workforce_service.py#L3637) | [TimesheetResponse](../backend/app/schemas/hr.py#L1600) | Unverified in this matrix |
| `GET /api/v1/hr/me/training` | [get_my_training](../backend/app/api/v1/hr.py#L623) | `get_current_user` | All business roles at the authentication boundary | [HrService.list_self_training](../backend/app/services/hr_workforce_service.py#L7961) | [SelfTrainingListResponse](../backend/app/schemas/hr.py#L2956) | Unverified in this matrix |
| `GET /api/v1/hr/me/training/requirements` | [get_my_training_requirements](../backend/app/api/v1/hr.py#L612) | `get_current_user` | All business roles at the authentication boundary | [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545), [list_employee_requirements](../backend/app/services/hr_training_requirements.py#L145) | [TrainingRequirementStatusListResponse](../backend/app/schemas/hr.py#L2889) | Unverified in this matrix |
| `GET /api/v1/hr/me/workflow-options` | [get_my_workflow_options](../backend/app/api/v1/hr.py#L678) | `get_current_user` | All business roles at the authentication boundary | [HrService.can_decide_direct_report_leave](../backend/app/services/hr_workforce_service.py#L6072), [HrService.hr_leave_approver_configured](../backend/app/services/hr_workforce_service.py#L5288), [HrService.require_self_employee](../backend/app/services/hr_workforce_service.py#L545), [can_review_direct_reports](../backend/app/services/hr_manager_review.py#L129) | [HrWorkflowOptionsResponse](../backend/app/schemas/hr.py#L1573) | Unverified in this matrix |
| `GET /api/v1/hr/offboarding` | [list_offboarding_cases](../backend/app/api/v1/hr.py#L2919) | `hr:offboarding:manage` | HRM | [HrService.list_offboarding_cases](../backend/app/services/hr_workforce_service.py#L7771) | [OffboardingCaseListResponse](../backend/app/schemas/hr.py#L2638) | Unverified in this matrix |
| `POST /api/v1/hr/offboarding` | [initiate_offboarding](../backend/app/api/v1/hr.py#L2946) | `hr:offboarding:manage` | HRM | [HrService.initiate_offboarding](../backend/app/services/hr_workforce_service.py#L7594) | [OffboardingCaseResponse](../backend/app/schemas/hr.py#L2616) | Unverified in this matrix |
| `PATCH /api/v1/hr/offboarding/steps/{step_id}` | [update_clearance_step](../backend/app/api/v1/hr.py#L2955) | `hr:offboarding:manage` | HRM | [HrService.update_clearance_step](../backend/app/services/hr_workforce_service.py#L7654) | [OffboardingCaseResponse](../backend/app/schemas/hr.py#L2616) | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/complete` | [complete_offboarding](../backend/app/api/v1/hr.py#L3042) | `hr:offboarding:manage` | HRM | [HrService.complete_offboarding](../backend/app/services/hr_workforce_service.py#L7691) | [OffboardingCaseResponse](../backend/app/schemas/hr.py#L2616) | Unverified in this matrix |
| `GET /api/v1/hr/offboarding/{case_id}/custody` | [get_offboarding_custody](../backend/app/api/v1/hr.py#L2965) | `dependency` | Handler-specific | [list_offboarding_custody](../backend/app/services/hr_offboarding_custody.py#L170) | [OffboardingCustodyListResponse](../backend/app/schemas/hr.py#L2546) | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/custody` | [post_offboarding_custody](../backend/app/api/v1/hr.py#L2989) | `dependency` | Handler-specific | [record_offboarding_custody](../backend/app/services/hr_offboarding_custody.py#L232) | [OffboardingCustodyResponse](../backend/app/schemas/hr.py#L2532) | Unverified in this matrix |
| `GET /api/v1/hr/offboarding/{case_id}/settlement` | [get_separation_settlement](../backend/app/api/v1/hr.py#L3002) | `dependency` | Handler-specific | [list_separation_settlements](../backend/app/services/hr_separation_settlement.py#L93) | [SeparationSettlementListResponse](../backend/app/schemas/hr.py#L2588) | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/settlement` | [propose_offboarding_settlement](../backend/app/api/v1/hr.py#L3019) | `users:manage` | MD/OD | [propose_separation_settlement](../backend/app/services/hr_separation_settlement.py#L132) | [SeparationSettlementResponse](../backend/app/schemas/hr.py#L2574) | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/settlement/{event_id}/review` | [review_offboarding_settlement](../backend/app/api/v1/hr.py#L3027) | `users:manage` | MD/OD | [review_separation_settlement](../backend/app/services/hr_separation_settlement.py#L187) | [SeparationSettlementResponse](../backend/app/schemas/hr.py#L2574) | Unverified in this matrix |
| `GET /api/v1/hr/offers` | [list_offers](../backend/app/api/v1/hr.py#L1794) | `hr:recruitment:manage` | HRM | [HrService.list_offers](../backend/app/services/hr_workforce_service.py#L1433) | [OfferListResponse](../backend/app/schemas/hr.py#L1106) | Unverified in this matrix |
| `POST /api/v1/hr/offers` | [create_offer](../backend/app/api/v1/hr.py#L1831) | `hr:recruitment:manage` | HRM | [HrService.create_offer](../backend/app/services/hr_workforce_service.py#L1207) | [OfferResponse](../backend/app/schemas/hr.py#L1077) | Unverified in this matrix |
| `GET /api/v1/hr/offers/{offer_id}` | [get_offer](../backend/app/api/v1/hr.py#L1809) | `hr:recruitment:manage` | HRM | [HrService.get_offer](../backend/app/services/hr_workforce_service.py#L1459) | [OfferResponse](../backend/app/schemas/hr.py#L1077) | Unverified in this matrix |
| `POST /api/v1/hr/offers/{offer_id}/convert` | [convert_offer](../backend/app/api/v1/hr.py#L1865) | `hr:recruitment:manage` | HRM | [HrService.convert_offer_to_employee](../backend/app/services/hr_workforce_service.py#L1617) | [OnboardingCaseResponse](../backend/app/schemas/hr.py#L1143) | Unverified in this matrix |
| `POST /api/v1/hr/offers/{offer_id}/decision` | [decide_offer](../backend/app/api/v1/hr.py#L1839) | `hr:recruitment:manage` | HRM | [HrService.decide_offer](../backend/app/services/hr_workforce_service.py#L1510) | [OfferResponse](../backend/app/schemas/hr.py#L1077) | Unverified in this matrix |
| `GET /api/v1/hr/offers/{offer_id}/document` | [download_offer_document](../backend/app/api/v1/hr.py#L1814) | `hr:recruitment:manage` | HRM | [HrService.download_offer_document](../backend/app/services/hr_workforce_service.py#L1504) | [HrDocumentDownloadResponse](../backend/app/schemas/hr.py#L1231) | Unverified in this matrix |
| `GET /api/v1/hr/offers/{offer_id}/document/content` | [download_offer_document_content](../backend/app/api/v1/hr.py#L1821) | `hr:recruitment:manage` | HRM | [HrService.document_content](../backend/app/services/hr_workforce_service.py#L2418) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `POST /api/v1/hr/offers/{offer_id}/reissue` | [reissue_offer](../backend/app/api/v1/hr.py#L1850) | `hr:recruitment:manage` | HRM | [HrService.reissue_offer](../backend/app/services/hr_workforce_service.py#L1305) | [OfferResponse](../backend/app/schemas/hr.py#L1077) | Unverified in this matrix |
| `GET /api/v1/hr/onboarding` | [list_onboarding](../backend/app/api/v1/hr.py#L1875) | `hr:onboarding:manage` | HRM | [HrService.list_onboarding_cases](../backend/app/services/hr_workforce_service.py#L1864) | [OnboardingCaseListResponse](../backend/app/schemas/hr.py#L1164) | Unverified in this matrix |
| `POST /api/v1/hr/onboarding` | [create_onboarding](../backend/app/api/v1/hr.py#L1900) | `hr:onboarding:manage` | HRM | [HrService.create_onboarding_case](../backend/app/services/hr_workforce_service.py#L1828) | [OnboardingCaseResponse](../backend/app/schemas/hr.py#L1143) | Unverified in this matrix |
| `PATCH /api/v1/hr/onboarding/tasks/{task_id}` | [update_onboarding_task](../backend/app/api/v1/hr.py#L1909) | `hr:onboarding:manage` | HRM | [HrService.update_onboarding_task](../backend/app/services/hr_workforce_service.py#L1899) | [OnboardingCaseResponse](../backend/app/schemas/hr.py#L1143) | Unverified in this matrix |
| `GET /api/v1/hr/onboarding/{case_id}` | [get_onboarding_case](../backend/app/api/v1/hr.py#L1892) | `hr:onboarding:manage` | HRM | [HrService.get_onboarding_case](../backend/app/services/hr_workforce_service.py#L1892) | [OnboardingCaseResponse](../backend/app/schemas/hr.py#L1143) | Unverified in this matrix |
| `POST /api/v1/hr/onboarding/{case_id}/probation-review` | [record_probation_review](../backend/app/api/v1/hr.py#L1919) | `hr:employees:sensitive` | HRM | [HrService.record_probation_review](../backend/app/services/hr_service.py#L1642) | [OnboardingCaseResponse](../backend/app/schemas/hr.py#L1143) | Unverified in this matrix |
| `GET /api/v1/hr/org-chart` | [get_org_chart](../backend/app/api/v1/hr.py#L1141) | `hr:employees:read` | HRM | [HrService.get_org_chart](../backend/app/services/hr_service.py#L212) | [OrgChartResponse](../backend/app/schemas/hr.py#L176) | Unverified in this matrix |
| `GET /api/v1/hr/overtime` | [list_overtime_requests](../backend/app/api/v1/hr.py#L2370) | `hr:attendance:record` | HRM | [HrService.list_overtime_requests](../backend/app/services/hr_workforce_service.py#L3867) | [OvertimeRequestListResponse](../backend/app/schemas/hr.py#L1662) | Unverified in this matrix |
| `POST /api/v1/hr/overtime` | [create_overtime_request](../backend/app/api/v1/hr.py#L2382) | `hr:attendance:record` | HRM | [HrService.create_overtime_request](../backend/app/services/hr_workforce_service.py#L3779) | [OvertimeRequestResponse](../backend/app/schemas/hr.py#L1644) | Unverified in this matrix |
| `GET /api/v1/hr/overtime/{overtime_id}` | [read_overtime](../backend/app/api/v1/hr.py#L2392) | `hr:attendance:record` | HRM | [HrService.get_overtime_request](../backend/app/services/hr_workforce_service.py#L3814) | [OvertimeRequestResponse](../backend/app/schemas/hr.py#L1644) | Unverified in this matrix |
| `POST /api/v1/hr/overtime/{overtime_id}/decision` | [decide_overtime_request](../backend/app/api/v1/hr.py#L2402) | `hr:attendance:approve` | HRM | [HrService.decide_overtime_request](../backend/app/services/hr_workforce_service.py#L3820) | [OvertimeRequestResponse](../backend/app/schemas/hr.py#L1644) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/periods` | [list_payroll_periods](../backend/app/api/v1/hr.py#L3606) | `hr:payroll:prepare` | Handler-specific | [HrService.list_payroll_periods](../backend/app/services/hr_workforce_service.py#L9427) | [PayrollPeriodListResponse](../backend/app/schemas/hr.py#L3308) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods` | [create_payroll_period](../backend/app/api/v1/hr.py#L3616) | `hr:payroll:prepare` | Handler-specific | [HrService.create_payroll_period](../backend/app/services/hr_workforce_service.py#L9390) | [PayrollPeriodResponse](../backend/app/schemas/hr.py#L3296) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/leave-inputs.csv` | [download_payroll_leave_inputs](../backend/app/api/v1/hr.py#L3687) | `hr:payroll:prepare` | Handler-specific | [payroll_leave_inputs](../backend/app/services/hr_payroll_time.py#L437) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/leave-inputs/preview` | [preview_payroll_leave_inputs](../backend/app/api/v1/hr.py#L3671) | `hr:payroll:prepare` | Handler-specific | [payroll_leave_inputs](../backend/app/services/hr_payroll_time.py#L437) | [PayrollLeaveInputPreview](../backend/app/schemas/hr.py#L3409) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/time-inputs.csv` | [download_payroll_time_inputs](../backend/app/api/v1/hr.py#L3642) | `hr:payroll:prepare` | Handler-specific | [payroll_time_inputs](../backend/app/services/hr_payroll_time.py#L71) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/time-inputs/preview` | [preview_payroll_time_inputs](../backend/app/api/v1/hr.py#L3626) | `hr:payroll:prepare` | Handler-specific | [payroll_time_inputs](../backend/app/services/hr_payroll_time.py#L71) | [PayrollTimeInputPreview](../backend/app/schemas/hr.py#L3382) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/policies` | [list_payroll_policies](../backend/app/api/v1/hr.py#L3548) | `hr:payroll:prepare` | Handler-specific | [HrService.list_payroll_policies](../backend/app/services/hr_workforce_service.py#L9382) | [PayrollPolicyListResponse](../backend/app/schemas/hr.py#L3284) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/policies` | [create_payroll_policy](../backend/app/api/v1/hr.py#L3558) | `hr:payroll:prepare` | Handler-specific | [HrService.create_payroll_policy](../backend/app/services/hr_workforce_service.py#L9267) | [PayrollPolicyResponse](../backend/app/schemas/hr.py#L3268) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/policies/{policy_id}` | [get_payroll_policy](../backend/app/api/v1/hr.py#L3568) | `get_current_user` | All business roles at the authentication boundary | [HrService.get_payroll_policy](../backend/app/services/hr_workforce_service.py#L9301) | [PayrollPolicyResponse](../backend/app/schemas/hr.py#L3268) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/policies/{policy_id}/approve` | [approve_payroll_policy](../backend/app/api/v1/hr.py#L3593) | `hr:payroll:approve` | Handler-specific | [HrService.approve_payroll_policy](../backend/app/services/hr_workforce_service.py#L9343) | [PayrollPolicyResponse](../backend/app/schemas/hr.py#L3268) | Unverified in this matrix |
| `PUT /api/v1/hr/payroll/policies/{policy_id}/draft` | [update_payroll_policy_draft](../backend/app/api/v1/hr.py#L3582) | `hr:payroll:prepare` | Handler-specific | [HrService.update_payroll_policy_draft](../backend/app/services/hr_workforce_service.py#L9315) | [PayrollPolicyResponse](../backend/app/schemas/hr.py#L3268) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs` | [list_payroll_runs](../backend/app/api/v1/hr.py#L3716) | `hr:payroll:prepare` | Handler-specific | [HrService.list_payroll_runs](../backend/app/services/hr_workforce_service.py#L9470) | [PayrollRunListResponse](../backend/app/schemas/hr.py#L3695) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs` | [create_payroll_run](../backend/app/api/v1/hr.py#L3724) | `hr:payroll:prepare` | Handler-specific | [HrService.create_payroll_run](../backend/app/services/hr_workforce_service.py#L9435) | [PayrollRunResponse](../backend/app/schemas/hr.py#L3680) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}` | [read_payroll_run](../backend/app/api/v1/hr.py#L3734) | `hr:payroll:prepare` | Handler-specific | [get_payroll_run](../backend/app/services/hr_payroll_snapshot.py#L163) | [PayrollRunResponse](../backend/app/schemas/hr.py#L3680) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/adjustments` | [list_run_adjustments](../backend/app/api/v1/hr.py#L3741) | `hr:payroll:sensitive` | Handler-specific | [read_payroll_adjustments](../backend/app/services/hr_payroll_snapshot.py#L226) | [PayrollAdjustmentList](../backend/app/schemas/hr.py#L3451) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/adjustments` | [propose_run_adjustment](../backend/app/api/v1/hr.py#L3749) | `hr:payroll:prepare` | Handler-specific | [submit_payroll_adjustment](../backend/app/services/hr_payroll_snapshot.py#L257) | [PayrollAdjustmentResponse](../backend/app/schemas/hr.py#L3441) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/adjustments/{adjustment_id}/decision` | [decide_run_adjustment](../backend/app/api/v1/hr.py#L3761) | `hr:payroll:approve` | Handler-specific | [review_payroll_adjustment](../backend/app/services/hr_payroll_snapshot.py#L320) | [PayrollAdjustmentResponse](../backend/app/schemas/hr.py#L3441) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/approve` | [approve_payroll_run](../backend/app/api/v1/hr.py#L3821) | `hr:payroll:approve` | Handler-specific | [approve_payroll_snapshot](../backend/app/services/hr_payroll_snapshot.py#L707) | [PayrollRunResponse](../backend/app/schemas/hr.py#L3680) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/calculate` | [calculate_payroll_run](../backend/app/api/v1/hr.py#L3777) | `hr:payroll:prepare` | Handler-specific | [calculate_payroll_snapshot](../backend/app/services/hr_payroll_snapshot.py#L444) | [PayrollRunResponse](../backend/app/schemas/hr.py#L3680) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/close` | [close_run_period](../backend/app/api/v1/hr.py#L3879) | `hr:payroll:approve` | Handler-specific | [close_payroll_period](../backend/app/services/hr_payroll_settlement.py#L161) | [PayrollClosureResponse](../backend/app/schemas/hr.py#L3580) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections` | [get_run_payroll_corrections](../backend/app/api/v1/hr.py#L3891) | `hr:payroll:sensitive` | Handler-specific | [list_payroll_corrections](../backend/app/services/hr_payroll_correction.py#L116) | [PayrollCorrectionPage](../backend/app/schemas/hr.py#L3630) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections` | [propose_run_payroll_correction](../backend/app/api/v1/hr.py#L3909) | `hr:payroll:prepare` | Handler-specific | [propose_payroll_correction](../backend/app/services/hr_payroll_correction.py#L169) | [PayrollCorrectionResponse](../backend/app/schemas/hr.py#L3612) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections/{correction_id}` | [show_run_payroll_correction](../backend/app/api/v1/hr.py#L3925) | `hr:payroll:sensitive` | Handler-specific | [read_payroll_correction](../backend/app/services/hr_payroll_correction.py#L149) | [PayrollCorrectionResponse](../backend/app/schemas/hr.py#L3612) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections/{correction_id}/decision` | [decide_run_payroll_correction](../backend/app/api/v1/hr.py#L3941) | `hr:payroll:approve` | Handler-specific | [decide_payroll_correction](../backend/app/services/hr_payroll_correction.py#L241) | [PayrollCorrectionResponse](../backend/app/schemas/hr.py#L3612) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/payment-export` | [download_run_payment_export](../backend/app/api/v1/hr.py#L3852) | `hr:payroll:approve` | Handler-specific | [download_payroll_export](../backend/app/services/hr_payroll_export.py#L171) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/payment-export` | [register_run_payment_export](../backend/app/api/v1/hr.py#L3844) | `hr:payroll:approve` | Handler-specific | [register_payroll_export](../backend/app/services/hr_payroll_export.py#L132) | [PayrollExportReceipt](../backend/app/schemas/hr.py#L3503) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/payment-export/preview` | [preview_run_payment_export](../backend/app/api/v1/hr.py#L3837) | `hr:payroll:approve` | Handler-specific | [preview_payroll_export](../backend/app/services/hr_payroll_export.py#L112) | [PayrollExportPreview](../backend/app/schemas/hr.py#L3513) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/publish-payslips` | [publish_run_payslips](../backend/app/api/v1/hr.py#L3829) | `hr:payroll:approve` | Handler-specific | [publish_payslips](../backend/app/services/hr_payroll_snapshot.py#L792) | [PayslipPublicationResponse](../backend/app/schemas/hr.py#L3652) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements` | [get_payroll_settlement_summary](../backend/app/api/v1/hr.py#L3871) | `hr:payroll:approve` | Handler-specific | [summarize_payroll_settlements](../backend/app/services/hr_payroll_settlement.py#L89) | [PayrollSettlementSummary](../backend/app/schemas/hr.py#L3639) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements/events` | [get_payroll_settlement_events](../backend/app/api/v1/hr.py#L3958) | `hr:payroll:approve` | Handler-specific | [list_payroll_settlement_events](../backend/app/services/hr_payroll_settlement.py#L218) | [PayrollSettlementEventsResponse](../backend/app/schemas/hr.py#L3563) | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/settlements/events` | [add_payroll_settlement_event](../backend/app/api/v1/hr.py#L3989) | `hr:payroll:approve` | Handler-specific | [record_payroll_settlement](../backend/app/services/hr_payroll_settlement.py#L264) | [PayrollSettlementEventResponse](../backend/app/schemas/hr.py#L3551) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements/events/{event_id}` | [get_payroll_settlement_event](../backend/app/api/v1/hr.py#L3979) | `hr:payroll:approve` | Handler-specific | [read_payroll_settlement_event](../backend/app/services/hr_payroll_settlement.py#L250) | [PayrollSettlementEventResponse](../backend/app/schemas/hr.py#L3551) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/snapshot` | [get_payroll_snapshot](../backend/app/api/v1/hr.py#L3790) | `hr:payroll:sensitive` | Handler-specific | [read_payroll_snapshot](../backend/app/services/hr_payroll_snapshot.py#L628) | [PayrollRunSnapshotResponse](../backend/app/schemas/hr.py#L3475) | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/snapshot/sources/{source}` | [download_frozen_payroll_source](../backend/app/api/v1/hr.py#L3798) | `hr:payroll:sensitive` | Handler-specific | [read_frozen_payroll_source](../backend/app/services/hr_payroll_snapshot.py#L679) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/hr/performance/reviews` | [list_participant_reviews](../backend/app/api/v1/hr.py#L3119) | `get_current_user` | All business roles at the authentication boundary | [list_performance_reviews](../backend/app/services/hr_performance.py#L160) | [PerformanceReviewQueue](../backend/app/schemas/hr.py#L2813) | Unverified in this matrix |
| `GET /api/v1/hr/performance/reviews/{review_id}` | [get_participant_review](../backend/app/api/v1/hr.py#L3131) | `get_current_user` | All business roles at the authentication boundary | [get_performance_review](../backend/app/services/hr_performance.py#L215) | [PerformanceReviewDetail](../backend/app/schemas/hr.py#L2818) | Unverified in this matrix |
| `POST /api/v1/hr/performance/reviews/{review_id}/actions` | [act_on_performance_review](../backend/app/api/v1/hr.py#L3142) | `get_current_user` | All business roles at the authentication boundary | [record_performance_action](../backend/app/services/hr_performance.py#L268) | [PerformanceReviewDetail](../backend/app/schemas/hr.py#L2818) | Unverified in this matrix |
| `GET /api/v1/hr/policies` | [list_policies](../backend/app/api/v1/hr.py#L2748) | `hr:employees:read` | HRM | [HrService.list_policy_documents](../backend/app/services/hr_workforce_service.py#L6528) | [PolicyDocumentListResponse](../backend/app/schemas/hr.py#L2282) | Unverified in this matrix |
| `POST /api/v1/hr/policies` | [create_policy](../backend/app/api/v1/hr.py#L2756) | `hr:policy:manage` | HRM | [HrService.create_policy_document](../backend/app/services/hr_workforce_service.py#L6475) | [PolicyDocumentResponse](../backend/app/schemas/hr.py#L2263) | Unverified in this matrix |
| `GET /api/v1/hr/positions` | [list_positions](../backend/app/api/v1/hr.py#L1114) | `hr:employees:read` | HRM | [HrService.list_positions](../backend/app/services/hr_service.py#L202) | [PositionListResponse](../backend/app/schemas/hr.py#L156) | Unverified in this matrix |
| `POST /api/v1/hr/positions` | [create_position](../backend/app/api/v1/hr.py#L1122) | `hr:employees:manage` | HRM | [HrService.create_position](../backend/app/services/hr_service.py#L160) | [PositionResponse](../backend/app/schemas/hr.py#L139) | Unverified in this matrix |
| `PATCH /api/v1/hr/positions/{position_id}` | [update_position](../backend/app/api/v1/hr.py#L1130) | `hr:employees:manage` | HRM | [HrService.update_position](../backend/app/services/hr_service.py#L183) | [PositionResponse](../backend/app/schemas/hr.py#L139) | Unverified in this matrix |
| `GET /api/v1/hr/project-assignment-options` | [project_assignment_options](../backend/app/api/v1/hr.py#L1146) | `hr:employees:manage` | HRM | [HrProjectAssignmentService.project_options](../backend/app/services/hr_project_assignment.py#L39) | [ProjectOptionListResponse](../backend/app/schemas/projects.py#L112) | Unverified in this matrix |
| `GET /api/v1/hr/project-assignment-requests` | [my_project_assignment_requests](../backend/app/api/v1/hr.py#L1159) | `hr:employees:manage` | HRM | [HrProjectAssignmentService.list_requests](../backend/app/services/hr_project_assignment.py#L62) | [HrProjectAssignmentListResponse](../backend/app/schemas/hr.py#L216) | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements` | [list_reimbursements](../backend/app/api/v1/hr.py#L3434) | `hr:payroll:sensitive` | Handler-specific | [HrService.list_reimbursements](../backend/app/services/hr_workforce_service.py#L9049) | [ReimbursementOperatorListResponse](../backend/app/schemas/hr.py#L3128) | Unverified in this matrix |
| `POST /api/v1/hr/reimbursements` | [create_reimbursement](../backend/app/api/v1/hr.py#L3452) | `hr:payroll:sensitive` | Handler-specific | [HrService.create_reimbursement](../backend/app/services/hr_workforce_service.py#L8763) | [ReimbursementOperatorResponse](../backend/app/schemas/hr.py#L3124) | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements/{claim_id}` | [get_reimbursement](../backend/app/api/v1/hr.py#L3471) | `hr:payroll:sensitive` | Handler-specific | [HrService.get_reimbursement_for_review](../backend/app/services/hr_workforce_service.py#L9033) | [ReimbursementOperatorResponse](../backend/app/schemas/hr.py#L3124) | Unverified in this matrix |
| `POST /api/v1/hr/reimbursements/{claim_id}/decision` | [decide_reimbursement](../backend/app/api/v1/hr.py#L3483) | `hr:payroll:approve` | Handler-specific | [HrService.decide_reimbursement](../backend/app/services/hr_workforce_service.py#L8945) | [ReimbursementOperatorResponse](../backend/app/schemas/hr.py#L3124) | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements/{claim_id}/payable` | [get_reimbursement_payable](../backend/app/api/v1/hr.py#L3496) | `hr:payroll:sensitive` | Handler-specific | [HrService.read_reimbursement_payable](../backend/app/services/hr_workforce_service.py#L8928) | [ReimbursementPayableResponse](../backend/app/schemas/hr.py#L3091) | Unverified in this matrix |
| `GET /api/v1/hr/reports/sites` | [list_report_sites](../backend/app/api/v1/hr.py#L4052) | `hr:reports:view` | HRM | [list_hr_report_sites](../backend/app/services/hr_reporting.py#L52) | [HrReportSiteListResponse](../backend/app/schemas/hr.py#L3767) | Unverified in this matrix |
| `GET /api/v1/hr/reports/summary` | [get_hr_summary_report](../backend/app/api/v1/hr.py#L4045) | `hr:reports:view` | HRM | [get_hr_summary](../backend/app/services/hr_reporting.py#L105) | [HrSummaryReportResponse](../backend/app/schemas/hr.py#L3777) | Unverified in this matrix |
| `GET /api/v1/hr/reports/summary.{output_format}` | [export_hr_summary](../backend/app/api/v1/hr.py#L4062) | `hr:reports:view` | HRM | [build_hr_summary_export](../backend/app/services/hr_reporting.py#L233), [get_hr_summary](../backend/app/services/hr_reporting.py#L105) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/hr/requests` | [list_service_requests](../backend/app/api/v1/hr.py#L2849) | `hr:requests:process` | HRM | [HrService.list_service_requests](../backend/app/services/hr_workforce_service.py#L7571) | [HrServiceRequestListResponse](../backend/app/schemas/hr.py#L2480) | Unverified in this matrix |
| `POST /api/v1/hr/requests` | [create_service_request](../backend/app/api/v1/hr.py#L2869) | `hr:requests:process` | HRM | [HrService.create_service_request](../backend/app/services/hr_workforce_service.py#L7339) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `GET /api/v1/hr/requests/assignees` | [list_service_request_assignees](../backend/app/api/v1/hr.py#L2879) | `hr:requests:process` | HRM | [HrService.list_service_request_assignees](../backend/app/services/hr_workforce_service.py#L7377) | `list[hr.HrServiceRequestAssignee]` | Unverified in this matrix |
| `GET /api/v1/hr/requests/{req_id}` | [get_service_request](../backend/app/api/v1/hr.py#L2886) | `hr:requests:process` | HRM | [HrService.get_service_request](../backend/app/services/hr_workforce_service.py#L7366) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `POST /api/v1/hr/requests/{req_id}/assign` | [assign_service_request](../backend/app/api/v1/hr.py#L2894) | `hr:requests:process` | HRM | [HrService.assign_service_request](../backend/app/services/hr_workforce_service.py#L7390) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `POST /api/v1/hr/requests/{req_id}/resolve` | [resolve_service_request](../backend/app/api/v1/hr.py#L2905) | `hr:requests:process` | HRM | [HrService.resolve_service_request](../backend/app/services/hr_workforce_service.py#L7435) | [HrServiceRequestResponse](../backend/app/schemas/hr.py#L2459) | Unverified in this matrix |
| `GET /api/v1/hr/requisitions` | [list_requisitions](../backend/app/api/v1/hr.py#L1515) | `hr:recruitment:manage` | HRM | [HrService.list_requisitions](../backend/app/services/hr_workforce_service.py#L605) | [RequisitionListResponse](../backend/app/schemas/hr.py#L823) | Unverified in this matrix |
| `POST /api/v1/hr/requisitions` | [create_requisition](../backend/app/api/v1/hr.py#L1542) | `hr:recruitment:manage` | HRM | [HrService.create_requisition](../backend/app/services/hr_workforce_service.py#L567) | [RequisitionResponse](../backend/app/schemas/hr.py#L800) | Unverified in this matrix |
| `GET /api/v1/hr/requisitions/{requisition_id}` | [get_requisition](../backend/app/api/v1/hr.py#L1532) | `hr:recruitment:manage` | HRM | [HrService.get_requisition](../backend/app/services/hr_workforce_service.py#L631) | [RequisitionResponse](../backend/app/schemas/hr.py#L800) | Unverified in this matrix |
| `POST /api/v1/hr/requisitions/{requisition_id}/decision` | [decide_requisition](../backend/app/api/v1/hr.py#L1552) | `hr:recruitment:manage` | HRM | [HrService.decide_requisition](../backend/app/services/hr_workforce_service.py#L642) | [RequisitionResponse](../backend/app/schemas/hr.py#L800) | Unverified in this matrix |
| `GET /api/v1/hr/review-cycles` | [list_review_cycles](../backend/app/api/v1/hr.py#L3081) | `hr:performance:manage` | HRM | [HrService.list_review_cycles](../backend/app/services/hr_workforce_service.py#L7886) | [ReviewCycleListResponse](../backend/app/schemas/hr.py#L2715) | Unverified in this matrix |
| `POST /api/v1/hr/review-cycles` | [create_review_cycle](../backend/app/api/v1/hr.py#L3091) | `hr:performance:manage` | HRM | [HrService.create_review_cycle](../backend/app/services/hr_workforce_service.py#L7865) | [ReviewCycleResponse](../backend/app/schemas/hr.py#L2702) | Unverified in this matrix |
| `GET /api/v1/hr/reviews` | [list_reviews](../backend/app/api/v1/hr.py#L3101) | `hr:performance:manage` | HRM | [HrService.list_reviews](../backend/app/services/hr_workforce_service.py#L7954) | [ReviewListResponse](../backend/app/schemas/hr.py#L2746) | Unverified in this matrix |
| `POST /api/v1/hr/reviews` | [create_review](../backend/app/api/v1/hr.py#L3111) | `hr:performance:manage` | HRM | [HrService.create_review](../backend/app/services/hr_workforce_service.py#L7894) | [ReviewResponse](../backend/app/schemas/hr.py#L2731) | Unverified in this matrix |
| `GET /api/v1/hr/roster` | [list_roster](../backend/app/api/v1/hr.py#L2111) | `hr:attendance:record` | HRM | [HrService.list_roster_allocations](../backend/app/services/hr_workforce_service.py#L2841) | [RosterAllocationListResponse](../backend/app/schemas/hr.py#L1421) | Unverified in this matrix |
| `POST /api/v1/hr/roster` | [create_roster_allocation](../backend/app/api/v1/hr.py#L2144) | `hr:attendance:record` | HRM | [HrService.create_roster_allocation](../backend/app/services/hr_workforce_service.py#L2890) | [RosterAllocationResponse](../backend/app/schemas/hr.py#L1406) | Unverified in this matrix |
| `GET /api/v1/hr/roster/{allocation_id}` | [read_roster_allocation](../backend/app/api/v1/hr.py#L2135) | `hr:attendance:record` | HRM | [HrService.get_roster_allocation](../backend/app/services/hr_workforce_service.py#L2872) | [RosterAllocationResponse](../backend/app/schemas/hr.py#L1406) | Unverified in this matrix |
| `POST /api/v1/hr/roster/{allocation_id}/cancel` | [cancel_roster_allocation](../backend/app/api/v1/hr.py#L2154) | `hr:attendance:record` | HRM | [HrService.cancel_roster_allocation](../backend/app/services/hr_workforce_service.py#L2993) | [RosterAllocationResponse](../backend/app/schemas/hr.py#L1406) | Unverified in this matrix |
| `GET /api/v1/hr/schedule` | [get_work_schedule](../backend/app/api/v1/hr.py#L2101) | `hr:attendance:record` | HRM | [HrService.get_work_schedule](../backend/app/services/hr_workforce_service.py#L2837) | [WorkScheduleResponse](../backend/app/schemas/hr.py#L1386) | Unverified in this matrix |
| `GET /api/v1/hr/shifts` | [list_shifts](../backend/app/api/v1/hr.py#L2183) | `hr:attendance:record` | HRM | [HrService.list_shift_assignments](../backend/app/services/hr_workforce_service.py#L3108) | [ShiftAssignmentListResponse](../backend/app/schemas/hr.py#L1381) | Unverified in this matrix |
| `POST /api/v1/hr/shifts` | [create_shift](../backend/app/api/v1/hr.py#L2195) | `hr:policy:manage` | HRM | [HrService.create_shift_assignment](../backend/app/services/hr_workforce_service.py#L2778) | [ShiftAssignmentResponse](../backend/app/schemas/hr.py#L1365) | Unverified in this matrix |
| `GET /api/v1/hr/site-attendance` | [list_site_attendance](../backend/app/api/v1/hr.py#L4133) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.list_entries](../backend/app/services/hr_site_attendance_service.py#L235) | [SiteAttendancePageResponse](../backend/app/schemas/hr.py#L3925) | F10 · Existing supervisor and reviewer reads |
| `POST /api/v1/hr/site-attendance` | [submit_site_attendance](../backend/app/api/v1/hr.py#L4153) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.submit](../backend/app/services/hr_site_attendance_service.py#L303) | [SiteAttendanceResponse](../backend/app/schemas/hr.py#L3917) | F10 · Active and historical attendance submission |
| `GET /api/v1/hr/site-attendance/completeness` | [site_attendance_completeness](../backend/app/api/v1/hr.py#L4119) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.completeness](../backend/app/services/hr_site_attendance_service.py#L144) | [SiteAttendanceCompleteness](../backend/app/schemas/hr.py#L3859) | Unverified in this matrix |
| `GET /api/v1/hr/site-attendance/project-options` | [site_attendance_project_options](../backend/app/api/v1/hr.py#L4105) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.project_options](../backend/app/services/hr_site_attendance_service.py#L68) | `list[hr.SiteAttendanceProjectOption]` | F10 · Normal and historical submit eligibility |
| `GET /api/v1/hr/site-attendance/workers` | [list_site_attendance_workers](../backend/app/api/v1/hr.py#L4088) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.list_workers](../backend/app/services/hr_site_attendance_service.py#L105) | [SiteAttendanceWorkerPage](../backend/app/schemas/hr.py#L3877) | Unverified in this matrix |
| `POST /api/v1/hr/site-attendance/{entry_id}/correction` | [correct_site_attendance](../backend/app/api/v1/hr.py#L4171) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.correct](../backend/app/services/hr_site_attendance_service.py#L323) | [SiteAttendanceResponse](../backend/app/schemas/hr.py#L3917) | Unverified in this matrix |
| `POST /api/v1/hr/site-attendance/{entry_id}/decision` | [review_site_attendance](../backend/app/api/v1/hr.py#L4164) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.decide](../backend/app/services/hr_site_attendance_service.py#L390) | [SiteAttendanceResponse](../backend/app/schemas/hr.py#L3917) | F10 · Existing eligible engineer and HR review |
| `GET /api/v1/hr/site-attendance/{entry_id}/history` | [site_attendance_history](../backend/app/api/v1/hr.py#L4178) | `get_current_user` | All business roles at the authentication boundary | [HrSiteAttendanceService.history](../backend/app/services/hr_site_attendance_service.py#L292) | `list[hr.SiteAttendanceSubmissionResponse]` | Unverified in this matrix |
| `GET /api/v1/hr/timesheets` | [list_timesheets](../backend/app/api/v1/hr.py#L2331) | `hr:attendance:record` | HRM | [HrService.list_timesheets](../backend/app/services/hr_workforce_service.py#L3770) | [TimesheetListResponse](../backend/app/schemas/hr.py#L1620) | Unverified in this matrix |
| `POST /api/v1/hr/timesheets` | [create_timesheet](../backend/app/api/v1/hr.py#L2343) | `hr:attendance:record` | HRM | [HrService.create_timesheet](../backend/app/services/hr_workforce_service.py#L3585) | [TimesheetResponse](../backend/app/schemas/hr.py#L1600) | Unverified in this matrix |
| `GET /api/v1/hr/timesheets/{timesheet_id}` | [read_timesheet](../backend/app/api/v1/hr.py#L2351) | `hr:attendance:record` | HRM | [HrService.get_timesheet](../backend/app/services/hr_workforce_service.py#L3680) | [TimesheetResponse](../backend/app/schemas/hr.py#L1600) | Unverified in this matrix |
| `POST /api/v1/hr/timesheets/{timesheet_id}/decision` | [decide_timesheet](../backend/app/api/v1/hr.py#L2359) | `hr:attendance:approve` | HRM | [HrService.decide_timesheet](../backend/app/services/hr_workforce_service.py#L3686) | [TimesheetResponse](../backend/app/schemas/hr.py#L1600) | Unverified in this matrix |
| `GET /api/v1/hr/training/courses` | [list_training_courses](../backend/app/api/v1/hr.py#L3200) | `hr:training:manage` | HRM | [HrService.list_training_courses](../backend/app/services/hr_workforce_service.py#L8023) | [TrainingCourseListResponse](../backend/app/schemas/hr.py#L2851) | Unverified in this matrix |
| `POST /api/v1/hr/training/courses` | [create_training_course](../backend/app/api/v1/hr.py#L3210) | `hr:training:manage` | HRM | [HrService.create_training_course](../backend/app/services/hr_workforce_service.py#L8002) | [TrainingCourseResponse](../backend/app/schemas/hr.py#L2837) | Unverified in this matrix |
| `GET /api/v1/hr/training/enrollments` | [list_training_enrollments](../backend/app/api/v1/hr.py#L3220) | `hr:training:manage` | HRM | [HrService.list_training_enrollments](../backend/app/services/hr_workforce_service.py#L8271) | [TrainingEnrollmentListResponse](../backend/app/schemas/hr.py#L2940) | Unverified in this matrix |
| `POST /api/v1/hr/training/enrollments` | [create_training_enrollment](../backend/app/api/v1/hr.py#L3232) | `hr:training:manage` | HRM | [HrService.create_training_enrollment](../backend/app/services/hr_workforce_service.py#L8031) | [TrainingEnrollmentResponse](../backend/app/schemas/hr.py#L2927) | Unverified in this matrix |
| `PATCH /api/v1/hr/training/enrollments/{enrollment_id}` | [update_training_enrollment](../backend/app/api/v1/hr.py#L3244) | `hr:training:manage` | HRM | [HrService.update_training_enrollment](../backend/app/services/hr_workforce_service.py#L8073) | [TrainingEnrollmentResponse](../backend/app/schemas/hr.py#L2927) | Unverified in this matrix |
| `GET /api/v1/hr/training/enrollments/{enrollment_id}/completion` | [get_training_completion](../backend/app/api/v1/hr.py#L3255) | `hr:training:manage` | HRM | [HrService.get_training_completion](../backend/app/services/hr_workforce_service.py#L8110) | [TrainingCompletionResponse](../backend/app/schemas/hr.py#L2916) | Unverified in this matrix |
| `POST /api/v1/hr/training/enrollments/{enrollment_id}/completion` | [verify_training_completion](../backend/app/api/v1/hr.py#L3264) | `hr:training:manage` | HRM | [HrService.complete_training_enrollment](../backend/app/services/hr_workforce_service.py#L8141) | [TrainingCompletionResponse](../backend/app/schemas/hr.py#L2916) | Unverified in this matrix |
| `GET /api/v1/hr/training/requirements` | [get_training_rules](../backend/app/api/v1/hr.py#L3154) | `hr:training:manage` | HRM | [list_rules](../backend/app/services/hr_training_requirements.py#L42) | [TrainingRequirementListResponse](../backend/app/schemas/hr.py#L2878) | Unverified in this matrix |
| `POST /api/v1/hr/training/requirements` | [create_training_rule](../backend/app/api/v1/hr.py#L3164) | `hr:training:manage` | HRM | [save_rule](../backend/app/services/hr_training_requirements.py#L70) | `dict[str, uuid.UUID]` | Unverified in this matrix |
| `GET /api/v1/hr/training/requirements/employees/{employee_id}` | [get_employee_training_requirements](../backend/app/api/v1/hr.py#L3183) | `hr:training:manage` | HRM | [list_employee_requirements](../backend/app/services/hr_training_requirements.py#L145) | [TrainingRequirementStatusListResponse](../backend/app/schemas/hr.py#L2889) | Unverified in this matrix |
| `DELETE /api/v1/hr/training/requirements/{rule_id}` | [remove_training_rule](../backend/app/api/v1/hr.py#L3173) | `hr:training:manage` | HRM | [deactivate_rule](../backend/app/services/hr_training_requirements.py#L128) | Direct/empty body | Unverified in this matrix |

### imports (6)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/imports/batches` | [list_import_batches](../backend/app/api/v1/imports.py#L69) | `users:manage` | MD/OD | Follow handler | [ImportBatchListResponse](../backend/app/schemas/imports.py#L35) | Unverified in this matrix |
| `GET /api/v1/imports/batches/{batch_id}` | [get_batch_status](../backend/app/api/v1/imports.py#L46) | `users:manage` | MD/OD | [ImportService.ensure_template_access](../backend/app/services/import_service.py#L1546) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/imports/templates/{template_type}` | [download_template](../backend/app/api/v1/imports.py#L29) | `users:manage` | MD/OD | [ImportService.template_path](../backend/app/services/import_service.py#L369) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/preview` | [preview_import](../backend/app/api/v1/imports.py#L95) | `users:manage` | MD/OD | [ImportService.preview](../backend/app/services/import_service.py#L379), [spool_upload_file](../backend/app/services/import_service.py#L118) | [ImportPreviewResponse](../backend/app/schemas/imports.py#L12) | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/run` | [run_import](../backend/app/api/v1/imports.py#L109) | `users:manage` | MD/OD | [ImportService.run_import](../backend/app/services/import_service.py#L431), [spool_upload_file](../backend/app/services/import_service.py#L118), [validate_key](../backend/app/services/idempotency.py#L35) | [ImportRunResponse](../backend/app/schemas/imports.py#L21) | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/run-async` | [run_import_async_endpoint](../backend/app/api/v1/imports.py#L131) | `users:manage` | MD/OD | [ImportService.queue_import](../backend/app/services/import_service.py#L582), [dispatch_import_outbox_for_batch](../backend/app/tasks/outbox.py#L338), [spool_upload_file](../backend/app/services/import_service.py#L118), [validate_key](../backend/app/services/idempotency.py#L35) | [ImportQueueResponse](../backend/app/schemas/imports.py#L31) | Unverified in this matrix |

### inventory (30)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/inventory/assets` | [list_assets](../backend/app/api/v1/inventory.py#L193) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_assets](../backend/app/services/inventory_service.py#L216) | `list[inventory.AssetResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/assets` | [create_asset](../backend/app/api/v1/inventory.py#L199) | `inventory:manage` | MD/OD | [InventoryService.create_asset](../backend/app/services/inventory_service.py#L190) | [AssetResponse](../backend/app/schemas/inventory.py#L71) | Unverified in this matrix |
| `GET /api/v1/inventory/items` | [list_items](../backend/app/api/v1/inventory.py#L147) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_item_page](../backend/app/services/inventory_service.py#L135) | `list[inventory.InventoryItemResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/items` | [create_item](../backend/app/api/v1/inventory.py#L163) | `inventory:manage` | MD/OD | [InventoryService.create_item](../backend/app/services/inventory_service.py#L109) | [InventoryItemResponse](../backend/app/schemas/inventory.py#L38) | Unverified in this matrix |
| `GET /api/v1/inventory/items/{item_id}` | [get_item](../backend/app/api/v1/inventory.py#L173) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.get_item](../backend/app/services/inventory_service.py#L159) | [InventoryItemResponse](../backend/app/schemas/inventory.py#L38) | Unverified in this matrix |
| `GET /api/v1/inventory/items/{item_id}/stock` | [list_item_stock](../backend/app/api/v1/inventory.py#L183) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_stock](../backend/app/services/inventory_service.py#L169) | `list[inventory.StockResponse]` | Unverified in this matrix |
| `GET /api/v1/inventory/locations` | [list_locations](../backend/app/api/v1/inventory.py#L129) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_locations](../backend/app/services/inventory_service.py#L100) | `list[inventory.LocationResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/locations` | [create_location](../backend/app/api/v1/inventory.py#L137) | `inventory:manage` | MD/OD | [InventoryService.create_location](../backend/app/services/inventory_service.py#L85) | [LocationResponse](../backend/app/schemas/inventory.py#L19) | Unverified in this matrix |
| `GET /api/v1/inventory/low-stock` | [low_stock](../backend/app/api/v1/inventory.py#L245) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.low_stock](../backend/app/services/inventory_service.py#L536) | `list[inventory.StockResponse]` | Unverified in this matrix |
| `GET /api/v1/inventory/movements` | [list_movements](../backend/app/api/v1/inventory.py#L209) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_movements](../backend/app/services/inventory_service.py#L501) | `list[inventory.MovementResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/movements` | [create_movement](../backend/app/api/v1/inventory.py#L232) | `inventory:manage` | MD/OD | [InventoryService.create_movement](../backend/app/services/inventory_service.py#L234), [validate_key](../backend/app/services/idempotency.py#L35) | [MovementResponse](../backend/app/schemas/inventory.py#L117) | Unverified in this matrix |
| `GET /api/v1/inventory/registrations` | [list_inventory_registrations](../backend/app/api/v1/inventory.py#L474) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.list_registrations](../backend/app/services/inventory_registration_service.py#L48) | [InventoryRegistrationPageResponse](../backend/app/schemas/inventory.py#L375) | Unverified in this matrix |
| `POST /api/v1/inventory/registrations` | [create_inventory_registration](../backend/app/api/v1/inventory.py#L501) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.create](../backend/app/services/inventory_registration_service.py#L150) | [InventoryRegistrationResponse](../backend/app/schemas/inventory.py#L354) | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/correction` | [correct_inventory_registration](../backend/app/api/v1/inventory.py#L569) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.correct](../backend/app/services/inventory_registration_service.py#L156) | [InventoryRegistrationResponse](../backend/app/schemas/inventory.py#L354) | Unverified in this matrix |
| `GET /api/v1/inventory/registrations/{registration_id}/correction-assets` | [list_registration_correction_assets](../backend/app/api/v1/inventory.py#L541) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.list_correction_assets](../backend/app/services/inventory_registration_service.py#L97) | [RegistrationCorrectionAssets](../backend/app/schemas/inventory.py#L86) | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/decision` | [decide_inventory_registration](../backend/app/api/v1/inventory.py#L528) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.decide](../backend/app/services/inventory_registration_service.py#L223) | [InventoryRegistrationResponse](../backend/app/schemas/inventory.py#L354) | Unverified in this matrix |
| `GET /api/v1/inventory/registrations/{registration_id}/history` | [inventory_registration_history](../backend/app/api/v1/inventory.py#L491) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.history](../backend/app/services/inventory_registration_service.py#L82) | `list[inventory.InventoryRegistrationResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/submit` | [submit_inventory_registration](../backend/app/api/v1/inventory.py#L513) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryRegistrationService.submit](../backend/app/services/inventory_registration_service.py#L177) | [InventoryRegistrationResponse](../backend/app/schemas/inventory.py#L354) | Unverified in this matrix |
| `GET /api/v1/inventory/request-projects` | [list_material_request_projects](../backend/app/api/v1/inventory.py#L401) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_request_projects](../backend/app/services/inventory_service.py#L1044) | [RequestProjectOptions](../backend/app/schemas/inventory.py#L255) | QS · Project options and write scope agree |
| `GET /api/v1/inventory/requests` | [list_material_requests](../backend/app/api/v1/inventory.py#L251) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.list_material_requests](../backend/app/services/inventory_service.py#L1058) | `list[inventory.MaterialRequestResponse]` | Unverified in this matrix |
| `POST /api/v1/inventory/requests` | [create_material_request](../backend/app/api/v1/inventory.py#L267) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.create_material_request](../backend/app/services/inventory_service.py#L639) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | QS · Assigned creation, independent review and masked pricing |
| `POST /api/v1/inventory/requests/drafts` | [create_material_request_draft](../backend/app/api/v1/inventory.py#L279) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.create_material_draft](../backend/app/services/inventory_service.py#L557) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `PUT /api/v1/inventory/requests/drafts/{draft_id}` | [save_material_request_draft](../backend/app/api/v1/inventory.py#L291) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.save_material_draft](../backend/app/services/inventory_service.py#L612) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/drafts/{draft_id}/submit-correction` | [submit_material_correction_draft](../backend/app/api/v1/inventory.py#L299) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.submit_material_correction_draft](../backend/app/services/inventory_service.py#L625) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/cancel` | [cancel_material_request](../backend/app/api/v1/inventory.py#L464) | `inventory:manage` | MD/OD | [InventoryService.cancel_request](../backend/app/services/inventory_service.py#L1184) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/issue` | [issue_material_request](../backend/app/api/v1/inventory.py#L435) | `require_material_processor` | Handler-specific | [InventoryService.fulfill_quantities](../backend/app/services/inventory_service.py#L1226), [InventoryService.issue_request](../backend/app/services/inventory_service.py#L1134) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/replacement` | [replace_material_request_remainder](../backend/app/api/v1/inventory.py#L327) | `inventory:manage` | MD/OD | [InventoryService.replace_material_remainder](../backend/app/services/inventory_service.py#L736) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/reserve` | [reserve_material_request](../backend/app/api/v1/inventory.py#L417) | `require_material_processor` | Handler-specific | [InventoryService.fulfill_quantities](../backend/app/services/inventory_service.py#L1226), [InventoryService.reserve_request](../backend/app/services/inventory_service.py#L1100) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/resubmit` | [resubmit_material_request](../backend/app/api/v1/inventory.py#L314) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [InventoryService.resubmit_material_request](../backend/app/services/inventory_service.py#L658) | [MaterialRequestResponse](../backend/app/schemas/inventory.py#L271) | Unverified in this matrix |
| `GET /api/v1/inventory/requests/{request_id}/submissions` | [material_submission_history](../backend/app/api/v1/inventory.py#L344) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | [ApprovalService.describe_approvals](../backend/app/services/approval_service.py#L314), [InventoryService.material_submission_history](../backend/app/services/inventory_service.py#L951), [readable_document_ids](../backend/app/services/evidence_classification.py#L112), [readable_photo_ids](../backend/app/services/evidence_classification.py#L83) | [MaterialSubmissionHistoryResponse](../backend/app/schemas/inventory.py#L242) | Unverified in this matrix |

### log-events (2)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/log-events` | [list_log_events](../backend/app/api/v1/logs.py#L27) | `audit:view` | MD/OD | [AuditService.list_logs](../backend/app/services/audit_service.py#L136) | [AuditLogListResponse](../backend/app/schemas/audit.py#L36) | Unverified in this matrix |
| `GET /api/v1/log-events/stream` | [stream_log_events](../backend/app/api/v1/logs.py#L104) | `get_bearer_token` | Handler-specific | [admit_business_log_stream](../backend/app/services/business_log_stream.py#L51), [business_log_events](../backend/app/services/business_log_stream.py#L113) | Direct/empty body | Unverified in this matrix |

### notifications (6)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/notifications` | [list_notifications](../backend/app/api/v1/notifications.py#L16) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.actionability_for_user](../backend/app/services/notification_service.py#L63), [NotificationService.list_for_user](../backend/app/services/notification_service.py#L58) | [NotificationListResponse](../backend/app/schemas/notifications.py#L26) | Unverified in this matrix |
| `POST /api/v1/notifications/mark-all-read` | [mark_all_read](../backend/app/api/v1/notifications.py#L84) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.mark_all_read](../backend/app/services/notification_service.py#L91) | `dict[str, int]` | Unverified in this matrix |
| `GET /api/v1/notifications/unread-count` | [unread_count](../backend/app/api/v1/notifications.py#L39) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.unread_count](../backend/app/services/notification_service.py#L79) | [UnreadCountResponse](../backend/app/schemas/notifications.py#L31) | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/mute` | [mute_notification](../backend/app/api/v1/notifications.py#L56) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.set_muted](../backend/app/services/notification_service.py#L96) | [NotificationResponse](../backend/app/schemas/notifications.py#L7) | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/read` | [mark_read](../backend/app/api/v1/notifications.py#L46) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.mark_read](../backend/app/services/notification_service.py#L82) | [NotificationResponse](../backend/app/schemas/notifications.py#L7) | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/unmute` | [unmute_notification](../backend/app/api/v1/notifications.py#L70) | `get_current_user` | All business roles at the authentication boundary | [NotificationService.set_muted](../backend/app/services/notification_service.py#L96) | [NotificationResponse](../backend/app/schemas/notifications.py#L7) | Unverified in this matrix |

### photos (10)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/photos` | [list_files](../backend/app/api/v1/photos.py#L155) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.deletable_ids](../backend/app/services/photo_service.py#L679), [PhotoService.list_deleted](../backend/app/services/photo_service.py#L768), [PhotoService.list_for_entity](../backend/app/services/photo_service.py#L372), [PhotoService.list_recent](../backend/app/services/photo_service.py#L395) | [PhotoListResponse](../backend/app/schemas/photos.py#L36) | F05, F12 · Supervisor-update attachments and recent-feed authorization |
| `POST /api/v1/photos/upload` | [upload_files](../backend/app/api/v1/photos.py#L33) | `reports:submit` | MD/OD/GPM/MEP/QS/SSS/SS | [PhotoService.upload](../backend/app/services/photo_service.py#L101), [release_read_preflight](../backend/app/services/storage_service.py#L308), [validate_key](../backend/app/services/idempotency.py#L35) | `list[photos.PhotoResponse]` | F05 · Existing evidence replay denied after revocation |
| `DELETE /api/v1/photos/{photo_id}` | [delete_file](../backend/app/api/v1/photos.py#L303) | `reports:submit` | MD/OD/GPM/MEP/QS/SSS/SS | [PhotoService.delete](../backend/app/services/photo_service.py#L794) | Direct/empty body | F05 · Revoked supervisor evidence write denied |
| `GET /api/v1/photos/{photo_id}` | [get_file](../backend/app/api/v1/photos.py#L218) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.get](../backend/app/services/photo_service.py#L435) | [PhotoResponse](../backend/app/schemas/photos.py#L8) | F05 · Revoked supervisor evidence metadata concealed |
| `PATCH /api/v1/photos/{photo_id}/classification` | [classify_photo](../backend/app/api/v1/photos.py#L283) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.classify](../backend/app/services/photo_service.py#L467) | [PhotoResponse](../backend/app/schemas/photos.py#L8) | Unverified in this matrix |
| `GET /api/v1/photos/{photo_id}/download` | [get_file_download_url](../backend/app/api/v1/photos.py#L230) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.describe_content](../backend/app/services/photo_service.py#L543) | [ProtectedFileUrlResponse](../backend/app/schemas/photos.py#L45) | F05 · New URLs denied after membership revocation |
| `GET /api/v1/photos/{photo_id}/download/content` | [get_file_content](../backend/app/api/v1/photos.py#L259) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.download_content](../backend/app/services/photo_service.py#L558) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `POST /api/v1/photos/{photo_id}/recover` | [recover_file](../backend/app/api/v1/photos.py#L313) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.recover](../backend/app/services/photo_service.py#L843) | [PhotoResponse](../backend/app/schemas/photos.py#L8) | Unverified in this matrix |
| `GET /api/v1/photos/{photo_id}/thumbnail` | [get_thumbnail_url](../backend/app/api/v1/photos.py#L244) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.describe_content](../backend/app/services/photo_service.py#L543) | [ProtectedFileUrlResponse](../backend/app/schemas/photos.py#L45) | F05 · New thumbnail URLs denied after membership revocation |
| `GET /api/v1/photos/{photo_id}/thumbnail/content` | [get_thumbnail_content](../backend/app/api/v1/photos.py#L271) | `get_current_user` | All business roles at the authentication boundary | [PhotoService.download_content](../backend/app/services/photo_service.py#L558) | Direct/empty body | FILE-01 · See current integrity matrix above |

### projects (13)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/projects` | [list_projects](../backend/app/api/v1/projects.py#L83) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | [ProjectService.list_projects](../backend/app/services/project_service.py#L98) | [ProjectListResponse](../backend/app/schemas/projects.py#L99) | F04 · Creator summaries and membership scope |
| `POST /api/v1/projects` | [create_project](../backend/app/api/v1/projects.py#L110) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.create_or_replay_project](../backend/app/services/project_service.py#L161), [validate_key](../backend/app/services/idempotency.py#L35) | [ProjectResponse](../backend/app/schemas/projects.py#L73) | F03 · Interactive status and role boundaries · See current integrity matrix above |
| `GET /api/v1/projects/{project_id}` | [get_project](../backend/app/api/v1/projects.py#L123) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | [ProjectService.allowed_actions](../backend/app/services/project_service.py#L426), [ProjectService.can_manage_manual_membership](../backend/app/services/project_service.py#L409), [ProjectService.get_project_detail](../backend/app/services/project_service.py#L153), [ProjectService.project_is_editable](../backend/app/services/project_service.py#L422) | [ProjectDetailResponse](../backend/app/schemas/projects.py#L249) | F04, F08, F09, F14 · Assigned detail, revoked scope, finalized and team projection · See current integrity matrix above |
| `PATCH /api/v1/projects/{project_id}` | [update_project](../backend/app/api/v1/projects.py#L165) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.update_project](../backend/app/services/project_service.py#L365) | [ProjectResponse](../backend/app/schemas/projects.py#L73) | F01, F08 · Operational update, budget redaction, stale and finalized writes |
| `POST /api/v1/projects/{project_id}/boq-items` | [create_project_boq_item](../backend/app/api/v1/projects.py#L150) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.add_boq_item](../backend/app/services/project_service.py#L294) | [BoqItemResponse](../backend/app/schemas/projects.py#L158) | Unverified in this matrix |
| `GET /api/v1/projects/{project_id}/hr-assignment-requests` | [project_assignment_requests](../backend/app/api/v1/projects.py#L186) | `projects:manage` | MD/OD/GPM/MEP | [HrProjectAssignmentService.list_requests](../backend/app/services/hr_project_assignment.py#L62) | [HrProjectAssignmentListResponse](../backend/app/schemas/hr.py#L216) | Unverified in this matrix |
| `POST /api/v1/projects/{project_id}/hr-assignment-requests/{request_id}/decision` | [decide_project_assignment](../backend/app/api/v1/projects.py#L199) | `projects:manage` | MD/OD/GPM/MEP | [HrProjectAssignmentService.decide](../backend/app/services/hr_project_assignment.py#L143) | [HrProjectAssignmentResponse](../backend/app/schemas/hr.py#L198) | F09 · Reviewed, independent, exact HR request |
| `GET /api/v1/projects/{project_id}/members` | [list_project_members](../backend/app/api/v1/projects.py#L176) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | [ProjectService.list_members](../backend/app/services/project_service.py#L553) | `list[projects.ProjectMemberResponse]` | F02 · Director team read and post-removal refresh |
| `POST /api/v1/projects/{project_id}/members` | [assign_project_member](../backend/app/api/v1/projects.py#L213) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.assign_member](../backend/app/services/project_service.py#L440) | [ProjectMemberResponse](../backend/app/schemas/projects.py#L125) | F09 · Manual director grant and project manager denial · See current integrity matrix above |
| `DELETE /api/v1/projects/{project_id}/members/{user_id}` | [revoke_project_member](../backend/app/api/v1/projects.py#L229) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.revoke_member](../backend/app/services/project_service.py#L496) | [ProjectMemberRevocationResponse](../backend/app/schemas/projects.py#L136) | F02, F09 · Manual director revocation, revision and audit |
| `POST /api/v1/projects/{project_id}/tasks` | [create_project_task](../backend/app/api/v1/projects.py#L264) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.create_task](../backend/app/services/project_service.py#L564) | [ProjectTaskResponse](../backend/app/schemas/projects.py#L221) | Unverified in this matrix |
| `PATCH /api/v1/projects/{project_id}/tasks/{task_id}` | [update_project_task](../backend/app/api/v1/projects.py#L279) | `projects:manage` | MD/OD/GPM/MEP | [ProjectService.update_task](../backend/app/services/project_service.py#L589) | [ProjectTaskResponse](../backend/app/schemas/projects.py#L221) | Unverified in this matrix |
| `GET /api/v1/projects/{project_id}/timeline` | [get_project_timeline](../backend/app/api/v1/projects.py#L245) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | [ProjectService.list_timeline](../backend/app/services/project_service.py#L557), [UserRepository.display_names](../backend/app/repositories/user_repository.py#L108) | [ProjectTimelineResponse](../backend/app/schemas/projects.py#L258) | Unverified in this matrix |

### quotations (9)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/quotations` | [list_quotations](../backend/app/api/v1/quotations.py#L149) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.list_quotations](../backend/app/services/quotation_service.py#L206) | [QuotationListResponse](../backend/app/schemas/quotations.py#L120) | Unverified in this matrix |
| `POST /api/v1/quotations` | [create_quotation](../backend/app/api/v1/quotations.py#L185) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | [QuotationService.create](../backend/app/services/quotation_service.py#L266), [read_quotation_pdf](../backend/app/services/quotation_service.py#L80) | [QuotationResponse](../backend/app/schemas/quotations.py#L86) | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}` | [get_quotation](../backend/app/api/v1/quotations.py#L177) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.get](../backend/app/services/quotation_service.py#L262) | [QuotationResponse](../backend/app/schemas/quotations.py#L86) | Unverified in this matrix |
| `PATCH /api/v1/quotations/{quotation_id}` | [update_quotation](../backend/app/api/v1/quotations.py#L206) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | [QuotationService.update](../backend/app/services/quotation_service.py#L332) | [QuotationResponse](../backend/app/schemas/quotations.py#L86) | Unverified in this matrix |
| `POST /api/v1/quotations/{quotation_id}/attachment` | [attach_quotation_pdf](../backend/app/api/v1/quotations.py#L218) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | [QuotationService.attach](../backend/app/services/quotation_service.py#L361), [QuotationService.check_attachment_scope](../backend/app/services/quotation_service.py#L187), [read_quotation_pdf](../backend/app/services/quotation_service.py#L80) | [QuotationResponse](../backend/app/schemas/quotations.py#L86) | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}/download` | [download_quotation](../backend/app/api/v1/quotations.py#L247) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.attachment_locator](../backend/app/services/quotation_service.py#L446) | [QuotationDownloadResponse](../backend/app/schemas/quotations.py#L126) | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}/download/content` | [download_quotation_content](../backend/app/api/v1/quotations.py#L263) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.attachment_content](../backend/app/services/quotation_service.py#L456) | Direct/empty body | FILE-01 · See current integrity matrix above |
| `GET /api/v1/quotations/{quotation_id}/preview` | [preview_quotation](../backend/app/api/v1/quotations.py#L255) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.attachment_locator](../backend/app/services/quotation_service.py#L446) | [QuotationDownloadResponse](../backend/app/schemas/quotations.py#L126) | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}/preview/content` | [preview_quotation_content](../backend/app/api/v1/quotations.py#L273) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | [QuotationService.attachment_content](../backend/app/services/quotation_service.py#L456) | Direct/empty body | FILE-01 · See current integrity matrix above |

### reports (12)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/reports` | [list_reports](../backend/app/api/v1/reports.py#L54) | `get_current_user` | All business roles at the authentication boundary | [ReportService.list_reports](../backend/app/services/report_service.py#L415) | [DailyReportListResponse](../backend/app/schemas/daily_reports.py#L141) | Unverified in this matrix |
| `POST /api/v1/reports` | [create_report](../backend/app/api/v1/reports.py#L76) | `get_current_user` | All business roles at the authentication boundary | [ReportService.create_report](../backend/app/services/report_service.py#L58), [validate_key](../backend/app/services/idempotency.py#L35) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | See current integrity matrix above |
| `GET /api/v1/reports/project-options` | [list_report_project_options](../backend/app/api/v1/reports.py#L28) | `get_current_user` | All business roles at the authentication boundary | [ProjectService.list_report_project_options](../backend/app/services/project_service.py#L124) | [ProjectOptionListResponse](../backend/app/schemas/projects.py#L112) | Unverified in this matrix |
| `GET /api/v1/reports/project-options/{project_id}` | [get_report_project_option](../backend/app/api/v1/reports.py#L44) | `get_current_user` | All business roles at the authentication boundary | [ReportService.get_draft_project](../backend/app/services/report_service.py#L403) | [ProjectOption](../backend/app/schemas/projects.py#L104) | See current integrity matrix above |
| `GET /api/v1/reports/{report_id}` | [get_report](../backend/app/api/v1/reports.py#L108) | `get_current_user` | All business roles at the authentication boundary | [ReportService.get_report](../backend/app/services/report_service.py#L398) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `PUT /api/v1/reports/{report_id}` | [update_report](../backend/app/api/v1/reports.py#L146) | `get_current_user` | All business roles at the authentication boundary | [ReportService.update_report](../backend/app/services/report_service.py#L132) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/approve` | [approve_report](../backend/app/api/v1/reports.py#L167) | `get_current_user` | All business roles at the authentication boundary | [ReportService.approve_report](../backend/app/services/report_service.py#L270) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/override` | [override_report](../backend/app/api/v1/reports.py#L198) | `get_current_user` | All business roles at the authentication boundary | [ReportService.override_report](../backend/app/services/report_service.py#L329) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `GET /api/v1/reports/{report_id}/pdf` | [download_report_pdf](../backend/app/api/v1/reports.py#L118) | `get_current_user` | All business roles at the authentication boundary | [ReportExportService.get_or_create_pdf](../backend/app/services/report_export_service.py#L151) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/reject` | [reject_report](../backend/app/api/v1/reports.py#L183) | `get_current_user` | All business roles at the authentication boundary | [ReportService.reject_report](../backend/app/services/report_service.py#L345) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/submit` | [submit_report](../backend/app/api/v1/reports.py#L157) | `get_current_user` | All business roles at the authentication boundary | [ReportService.submit_report](../backend/app/services/report_service.py#L196) | [DailyReportResponse](../backend/app/schemas/daily_reports.py#L106) | Unverified in this matrix |
| `GET /api/v1/reports/{report_id}/supervisor-updates` | [list_report_supervisor_updates](../backend/app/api/v1/reports.py#L138) | `get_current_user` | All business roles at the authentication boundary | [ReportService.list_supervisor_evidence](../backend/app/services/report_service.py#L407), [ReportingService.describe_updates](../backend/app/services/reporting_service.py#L59) | `list[supervisor_updates.SupervisorUpdateResponse]` | Unverified in this matrix |

### super-admin (4)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /api/v1/super-admin/auth/login` | [login](../backend/app/api/v1/super_admin.py#L49) | `require_portal_host` | Handler-specific | [AuthService.create_technical_login_challenge](../backend/app/services/auth_service.py#L211) | [SuperAdminChallenge](../backend/app/schemas/super_admin.py#L15) | Unverified in this matrix |
| `POST /api/v1/super-admin/auth/logout` | [logout](../backend/app/api/v1/super_admin.py#L69) | `require_portal_host`, `portal_token` | Handler-specific | [AuthService.logout_technical_session](../backend/app/services/auth_service.py#L341) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/super-admin/auth/verify-otp` | [verify_otp](../backend/app/api/v1/super_admin.py#L59) | `require_portal_host` | Handler-specific | [AuthService.verify_technical_login](../backend/app/services/auth_service.py#L263) | [SuperAdminToken](../backend/app/schemas/super_admin.py#L20) | Unverified in this matrix |
| `GET /api/v1/super-admin/overview` | [read_overview](../backend/app/api/v1/super_admin.py#L78) | `require_portal_host`, `portal_token` | Handler-specific | [AuthService.get_technical_session](../backend/app/services/auth_service.py#L317) | [SuperAdminOverview](../backend/app/schemas/super_admin.py#L8) | Unverified in this matrix |

### supervisor-updates (7)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/supervisor-updates` | [list_supervisor_updates](../backend/app/api/v1/supervisor_updates.py#L23) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.describe_updates](../backend/app/services/reporting_service.py#L59), [ReportingService.list_supervisor_updates](../backend/app/services/reporting_service.py#L529) | [SupervisorUpdateListResponse](../backend/app/schemas/supervisor_updates.py#L92) | F05 · Project-scoped list and deleted-project concealment |
| `POST /api/v1/supervisor-updates` | [create_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L50) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.create_supervisor_update](../backend/app/services/reporting_service.py#L122) | [SupervisorUpdateResponse](../backend/app/schemas/supervisor_updates.py#L57) | Unverified in this matrix |
| `PUT /api/v1/supervisor-updates/{update_id}` | [update_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L125) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.update_supervisor_update](../backend/app/services/reporting_service.py#L194) | [SupervisorUpdateResponse](../backend/app/schemas/supervisor_updates.py#L57) | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/correction` | [correct_verified_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L60) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.correct_verified_update](../backend/app/services/reporting_service.py#L177) | [SupervisorUpdateResponse](../backend/app/schemas/supervisor_updates.py#L57) | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/review` | [review_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L91) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.describe_updates](../backend/app/services/reporting_service.py#L59), [ReportingService.review_supervisor_update](../backend/app/services/reporting_service.py#L391) | [SupervisorUpdateResponse](../backend/app/schemas/supervisor_updates.py#L57) | Unverified in this matrix |
| `GET /api/v1/supervisor-updates/{update_id}/submissions` | [supervisor_submission_history](../backend/app/api/v1/supervisor_updates.py#L103) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.supervisor_submission_history](../backend/app/services/reporting_service.py#L488), [readable_photo_ids](../backend/app/services/evidence_classification.py#L83) | `list[supervisor_updates.SupervisorUpdateSubmissionResponse]` | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/submit` | [submit_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L77) | `get_current_user` | All business roles at the authentication boundary | [ReportingService.describe_updates](../backend/app/services/reporting_service.py#L59), [ReportingService.submit_supervisor_update](../backend/app/services/reporting_service.py#L299) | [SupervisorUpdateResponse](../backend/app/schemas/supervisor_updates.py#L57) | Unverified in this matrix |

### suppliers (7)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/suppliers` | [list_suppliers](../backend/app/api/v1/suppliers.py#L25) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.list_suppliers](../backend/app/services/supplier_service.py#L68) | [SupplierListResponse](../backend/app/schemas/suppliers.py#L94) | Unverified in this matrix |
| `POST /api/v1/suppliers` | [create_supplier](../backend/app/api/v1/suppliers.py#L48) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.create_supplier](../backend/app/services/supplier_service.py#L53) | [SupplierResponse](../backend/app/schemas/suppliers.py#L68) | Unverified in this matrix |
| `DELETE /api/v1/suppliers/{supplier_id}` | [deactivate_supplier](../backend/app/api/v1/suppliers.py#L116) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.deactivate_supplier](../backend/app/services/supplier_service.py#L140) | [SupplierResponse](../backend/app/schemas/suppliers.py#L68) | Unverified in this matrix |
| `PATCH /api/v1/suppliers/{supplier_id}` | [update_supplier](../backend/app/api/v1/suppliers.py#L58) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.update_supplier](../backend/app/services/supplier_service.py#L106) | [SupplierResponse](../backend/app/schemas/suppliers.py#L68) | Unverified in this matrix |
| `GET /api/v1/suppliers/{supplier_id}/tds-document` | [get_tds_document_url](../backend/app/api/v1/suppliers.py#L91) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.resolve_tds_attachment](../backend/app/services/supplier_service.py#L368) | [SupplierDocumentUrlResponse](../backend/app/schemas/suppliers.py#L99) | Unverified in this matrix |
| `POST /api/v1/suppliers/{supplier_id}/tds-document` | [upload_tds_document](../backend/app/api/v1/suppliers.py#L69) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.upload_tds_document](../backend/app/services/supplier_service.py#L160), [release_read_preflight](../backend/app/services/storage_service.py#L308), [validate_key](../backend/app/services/idempotency.py#L35) | [SupplierResponse](../backend/app/schemas/suppliers.py#L68) | Unverified in this matrix |
| `GET /api/v1/suppliers/{supplier_id}/tds-document/content` | [get_tds_attachment_content](../backend/app/api/v1/suppliers.py#L106) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | [SupplierService.tds_attachment_content](../backend/app/services/supplier_service.py#L375) | Direct/empty body | FILE-01 · See current integrity matrix above |

### support (91)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /api/v1/support/auth/cli-proof/options` | [cli_proof_options](../backend/app/api/v1/support.py#L441) | `require_support_ingress` | Handler-specific | [SupportCliProofs.options](../backend/app/services/support_cli_proof.py#L131) | `SupportCliProofOptions` | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/start` | [start_cli_proof](../backend/app/api/v1/support.py#L430) | `require_support_ingress` | Handler-specific | [SupportCliProofs.start](../backend/app/services/support_cli_proof.py#L76) | `SupportCliProofReference` | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/submit` | [submit_cli_proof](../backend/app/api/v1/support.py#L456) | `require_support_ingress` | Handler-specific | [SupportCliProofs.submit](../backend/app/services/support_cli_proof.py#L139) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/take` | [take_cli_proof](../backend/app/api/v1/support.py#L462) | `require_support_ingress` | Handler-specific | [SupportCliProofs.take](../backend/app/services/support_cli_proof.py#L145) | `SupportCliProofEnvelope` | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/options` | [cli_login_options](../backend/app/api/v1/support.py#L400) | `require_support_ingress` | Handler-specific | [SupportIdentity.cli_options](../backend/app/services/support_identity.py#L170) | `SupportLoginOptions` | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/start` | [start_cli_login](../backend/app/api/v1/support.py#L392) | `require_support_ingress` | Handler-specific | [SupportIdentity.options](../backend/app/services/support_identity.py#L124) | `SupportCliHandoff` | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/verify` | [verify_cli_login](../backend/app/api/v1/support.py#L411) | `require_support_ingress` | Handler-specific | [SupportIdentity.verify](../backend/app/services/support_identity.py#L187) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/auth/logout` | [logout](../backend/app/api/v1/support.py#L595) | `require_support_ingress` | Handler-specific | [SupportIdentity.logout](../backend/app/services/support_identity.py#L454) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/support/auth/mode` | [login_mode](../backend/app/api/v1/support.py#L316) | `require_support_ingress` | Handler-specific | Follow handler | `SupportAuthModeRead` | Unverified in this matrix |
| `POST /api/v1/support/auth/options` | [login_options](../backend/app/api/v1/support.py#L331) | `require_support_ingress` | Handler-specific | [SupportIdentity.options](../backend/app/services/support_identity.py#L124) | `SupportLoginOptions` | Unverified in this matrix |
| `POST /api/v1/support/auth/request-otp` | [request_login_otp](../backend/app/api/v1/support.py#L321) | `require_support_ingress` | Handler-specific | [SupportIdentity.request_email_otp](../backend/app/services/support_identity.py#L226) | `SupportOtpRequired` | Unverified in this matrix |
| `POST /api/v1/support/auth/verify` | [verify_login](../backend/app/api/v1/support.py#L340) | `require_support_ingress` | Handler-specific | [SupportIdentity.verify](../backend/app/services/support_identity.py#L187) | `app.api.v1.support.SupportSessionRead / app.api.v1.support.SupportOtpRequired` | Unverified in this matrix |
| `POST /api/v1/support/auth/verify-otp` | [verify_login_otp](../backend/app/api/v1/support.py#L376) | `require_support_ingress` | Handler-specific | [SupportIdentity.verify_otp](../backend/app/services/support_identity.py#L304) | `SupportSessionRead` | Unverified in this matrix |
| `GET /api/v1/support/cases` | [list_cases](../backend/app/api/v1/support.py#L690) | `require_support_ingress` | Handler-specific | [SupportCases.list](../backend/app/services/support_cases.py#L155) | [SupportCasePage](../backend/app/schemas/support_cases.py#L43) | Unverified in this matrix |
| `POST /api/v1/support/cases` | [create_case](../backend/app/api/v1/support.py#L678) | `require_support_ingress` | Handler-specific | [SupportCases.create](../backend/app/services/support_cases.py#L126) | [SupportCaseRead](../backend/app/schemas/support_cases.py#L29) | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}` | [read_case](../backend/app/api/v1/support.py#L702) | `require_support_ingress` | Handler-specific | [SupportCases.detail](../backend/app/services/support_cases.py#L185) | [SupportCaseRead](../backend/app/schemas/support_cases.py#L29) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions` | [propose_business_action](../backend/app/api/v1/support.py#L1120) | `require_support_ingress` | Handler-specific | [SupportBusinessActions.propose](../backend/app/services/support_business_actions.py#L197) | [BusinessActionRead](../backend/app/schemas/support_business_actions.py#L42) | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/account-actions/{action_id}/recovery-status` | [support_recovery_status](../backend/app/api/v1/support.py#L1193) | `require_support_ingress` | Handler-specific | [SupportBusinessActions.recovery_status](../backend/app/services/support_business_actions.py#L505) | [SupportRecoveryStatus](../backend/app/schemas/support_business_actions.py#L70) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions/{action_id}/{stage}` | [decide_business_action](../backend/app/api/v1/support.py#L1168) | `require_support_ingress` | Handler-specific | [SupportBusinessActions.decide](../backend/app/services/support_business_actions.py#L646) | [BusinessActionRead](../backend/app/schemas/support_business_actions.py#L42) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions/{action_id}/{stage}/options` | [business_action_options](../backend/app/api/v1/support.py#L1138) | `require_support_ingress` | Handler-specific | [SupportBusinessActions.options](../backend/app/services/support_business_actions.py#L602) | `BusinessActionProofOptions` | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/accounts` | [support_case_account](../backend/app/api/v1/support.py#L1066) | `require_support_ingress` | Handler-specific | [read_support_account](../backend/app/services/support_directory.py#L83) | `SupportAccountRead` | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/accounts/search` | [search_support_case_account](../backend/app/api/v1/support.py#L1085) | `require_support_ingress` | Handler-specific | [read_support_account](../backend/app/services/support_directory.py#L83) | `SupportAccountRead` | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/accounts/{user_id}` | [support_account](../backend/app/api/v1/support.py#L1075) | `require_support_ingress` | Handler-specific | [read_support_account](../backend/app/services/support_directory.py#L83) | `SupportAccountRead` | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions` | [propose_case_action](../backend/app/api/v1/support.py#L1009) | `require_support_ingress` | Handler-specific | [SupportCaseActions.propose](../backend/app/services/support_case_actions.py#L123) | [CaseActionRead](../backend/app/schemas/support_case_actions.py#L47) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions/{action_id}/apply` | [apply_case_action](../backend/app/api/v1/support.py#L1047) | `require_support_ingress` | Handler-specific | [SupportCaseActions.apply](../backend/app/services/support_case_actions.py#L454) | [CaseActionRead](../backend/app/schemas/support_case_actions.py#L47) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions/{action_id}/options` | [case_action_options](../backend/app/api/v1/support.py#L1027) | `require_support_ingress` | Handler-specific | [SupportCaseActions.options](../backend/app/services/support_case_actions.py#L275) | `CaseActionOptions` | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/audit` | [support_case_audit](../backend/app/api/v1/support.py#L1205) | `require_support_ingress` | Handler-specific | [read_case_audit](../backend/app/services/support_case_audit.py#L59) | `SupportAuditPage` | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports` | [propose_evidence_export](../backend/app/api/v1/support.py#L502) | `require_support_ingress` | Handler-specific | [SupportEvidenceExports.propose](../backend/app/services/support_evidence_export.py#L197) | [SupportEvidenceExportRead](../backend/app/schemas/support_evidence_export.py#L25) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/download` | [download_evidence_export](../backend/app/api/v1/support.py#L546) | `require_support_ingress` | Handler-specific | [SupportEvidenceExports.decide](../backend/app/services/support_evidence_export.py#L339) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/review` | [review_evidence_export](../backend/app/api/v1/support.py#L531) | `require_support_ingress` | Handler-specific | [SupportEvidenceExports.decide](../backend/app/services/support_evidence_export.py#L339) | [SupportEvidenceExportRead](../backend/app/schemas/support_evidence_export.py#L25) | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/{stage}/options` | [evidence_export_options](../backend/app/api/v1/support.py#L512) | `require_support_ingress` | Handler-specific | [SupportEvidenceExports.options](../backend/app/services/support_evidence_export.py#L301) | `SupportEvidenceProofOptions` | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/logs` | [get_case_logs](../backend/app/api/v1/support.py#L490) | `require_support_ingress` | Handler-specific | [read_case_request_logs](../backend/app/services/support_case_logs.py#L71) | `SupportRequestLogPage` | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/logs/stream` | [stream_case_logs](../backend/app/api/v1/support.py#L568) | `require_support_ingress` | Handler-specific | [case_log_events](../backend/app/services/support_log_stream.py#L122), [open_case_log_stream](../backend/app/services/support_log_stream.py#L42) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/timeline` | [support_case_timeline](../backend/app/api/v1/support.py#L1095) | `require_support_ingress` | Handler-specific | [read_case_timeline](../backend/app/services/support_timeline.py#L37) | `SupportTimelineRead` | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/transitions` | [transition_case](../backend/app/api/v1/support.py#L709) | `require_support_ingress` | Handler-specific | [SupportCases.transition](../backend/app/services/support_cases.py#L193) | [SupportCaseRead](../backend/app/schemas/support_cases.py#L29) | Unverified in this matrix |
| `POST /api/v1/support/company/commands/plan` | [plan_company_admin_command](../backend/app/api/v1/support.py#L1561) | `require_support_ingress` | Handler-specific | [SupportAdminCommands.plan](../backend/app/services/support_admin_commands.py#L192) | [SupportAdminCommandRead](../backend/app/schemas/support_company_admin.py#L414) | Unverified in this matrix |
| `GET /api/v1/support/company/commands/{command_id}` | [read_company_admin_command](../backend/app/api/v1/support.py#L1622) | `require_support_ingress` | Handler-specific | [SupportAdminCommands.get_command](../backend/app/services/support_admin_commands.py#L169) | [SupportAdminCommandRead](../backend/app/schemas/support_company_admin.py#L414) | Unverified in this matrix |
| `POST /api/v1/support/company/commands/{command_id}/execute` | [execute_company_admin_command](../backend/app/api/v1/support.py#L1601) | `require_support_ingress` | Handler-specific | [SupportAdminCommands.execute](../backend/app/services/support_admin_commands.py#L379) | [SupportAdminCommandRead](../backend/app/schemas/support_company_admin.py#L414) | Unverified in this matrix |
| `POST /api/v1/support/company/commands/{command_id}/proof/options` | [company_admin_command_proof_options](../backend/app/api/v1/support.py#L1581) | `require_support_ingress` | Handler-specific | [SupportAdminCommands.options](../backend/app/services/support_admin_commands.py#L335) | `SupportAdminCommandProofOptions` | Unverified in this matrix |
| `GET /api/v1/support/company/context` | [support_company_context](../backend/app/api/v1/support.py#L1466) | `require_support_ingress` | Handler-specific | [read_company_context](../backend/app/services/support_admin_policy.py#L359) | [SupportCompanyContextRead](../backend/app/schemas/support_company_admin.py#L62) | Unverified in this matrix |
| `GET /api/v1/support/company/data-inspector/entities` | [support_company_data_inspector_catalog](../backend/app/api/v1/support.py#L1649) | `require_support_ingress` | Handler-specific | [read_data_inspector_catalog](../backend/app/services/support_account_directory.py#L1319) | [SupportDataInspectorCatalogRead](../backend/app/schemas/support_company_admin.py#L470) | Unverified in this matrix |
| `GET /api/v1/support/company/data-inspector/{entity_key}` | [support_company_data_inspector_query](../backend/app/api/v1/support.py#L1661) | `require_support_ingress` | Handler-specific | [query_data_inspector_entity](../backend/app/services/support_account_directory.py#L1351) | [SupportDataInspectorPage](../backend/app/schemas/support_company_admin.py#L475) | Unverified in this matrix |
| `GET /api/v1/support/company/owner-security` | [support_company_owner_security](../backend/app/api/v1/support.py#L1640) | `require_support_ingress` | Handler-specific | [read_owner_security](../backend/app/services/support_admin_policy.py#L554) | [SupportOwnerSecurityRead](../backend/app/schemas/support_company_admin.py#L500) | Unverified in this matrix |
| `GET /api/v1/support/company/settings` | [support_company_safe_settings](../backend/app/api/v1/support.py#L1631) | `require_support_ingress` | Handler-specific | [read_safe_settings](../backend/app/services/support_admin_policy.py#L509) | [SupportSafeSettingsRead](../backend/app/schemas/support_company_admin.py#L455) | Unverified in this matrix |
| `GET /api/v1/support/company/users` | [support_company_users](../backend/app/api/v1/support.py#L1475) | `require_support_ingress` | Handler-specific | [list_company_users](../backend/app/services/support_account_directory.py#L147) | [SupportCompanyUserPage](../backend/app/schemas/support_company_admin.py#L98) | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}` | [support_company_user_profile](../backend/app/api/v1/support.py#L1497) | `require_support_ingress` | Handler-specific | [read_company_user_profile](../backend/app/services/support_account_directory.py#L296) | [SupportCompanyUserProfileRead](../backend/app/schemas/support_company_admin.py#L121) | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/access` | [support_company_user_access](../backend/app/api/v1/support.py#L1506) | `require_support_ingress` | Handler-specific | [read_company_user_access](../backend/app/services/support_account_directory.py#L569) | [SupportCompanyUserAccessRead](../backend/app/schemas/support_company_admin.py#L188) | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/activity` | [support_company_user_activity](../backend/app/api/v1/support.py#L1531) | `require_support_ingress` | Handler-specific | [read_company_user_activity](../backend/app/services/support_account_directory.py#L1055) | [SupportUserActivityPage](../backend/app/schemas/support_company_admin.py#L232) | Unverified in this matrix |
| `POST /api/v1/support/company/users/{user_id}/diagnose-case` | [support_company_user_diagnose_case](../backend/app/api/v1/support.py#L1540) | `require_support_ingress` | Handler-specific | [diagnose_or_link_user_case](../backend/app/services/support_account_directory.py#L1165) | [SupportDiagnoseCaseRead](../backend/app/schemas/support_company_admin.py#L242) | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/sessions` | [support_company_user_sessions](../backend/app/api/v1/support.py#L1522) | `require_support_ingress` | Handler-specific | [read_company_user_sessions](../backend/app/services/support_account_directory.py#L949) | [SupportUserSessionInventoryRead](../backend/app/schemas/support_company_admin.py#L214) | Unverified in this matrix |
| `GET /api/v1/support/config/status` | [support_config_status](../backend/app/api/v1/support.py#L1438) | `require_support_ingress` | Handler-specific | [read_config_status](../backend/app/services/support_monitors.py#L569) | [SupportConfigStatusRead](../backend/app/schemas/support_oversight.py#L233) | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes` | [propose_grant_change](../backend/app/api/v1/support.py#L747) | `require_support_ingress` | Handler-specific | [SupportCustody.propose](../backend/app/services/support_custody.py#L145) | `GrantChangeRead` | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes/{change_id}/{stage}` | [decide_grant_change](../backend/app/api/v1/support.py#L792) | `require_support_ingress` | Handler-specific | [SupportCustody.decide](../backend/app/services/support_custody.py#L264) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes/{change_id}/{stage}/options` | [grant_change_options](../backend/app/api/v1/support.py#L768) | `require_support_ingress` | Handler-specific | [SupportCustody.options](../backend/app/services/support_custody.py#L232) | `GrantChangeOptions` | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations` | [propose_registration](../backend/app/api/v1/support.py#L834) | `require_support_ingress` | Handler-specific | [SupportCustody.propose](../backend/app/services/support_custody.py#L145) | `RegistrationProposalRead` | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}` | [decide_registration](../backend/app/api/v1/support.py#L875) | `require_support_ingress` | Handler-specific | [SupportCustody.decide](../backend/app/services/support_custody.py#L264) | `RegistrationDecision` | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}/options` | [registration_proof_options](../backend/app/api/v1/support.py#L853) | `require_support_ingress` | Handler-specific | [SupportCustody.options](../backend/app/services/support_custody.py#L232) | `RegistrationProofOptions` | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions` | [propose_suspension](../backend/app/api/v1/support.py#L622) | `require_support_ingress` | Handler-specific | [SupportCustody.propose](../backend/app/services/support_custody.py#L145) | `SuspensionRead` | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions/{suspension_id}/{stage}` | [decide_suspension](../backend/app/api/v1/support.py#L656) | `require_support_ingress` | Handler-specific | [SupportCustody.decide](../backend/app/services/support_custody.py#L264) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions/{suspension_id}/{stage}/options` | [suspension_options](../backend/app/api/v1/support.py#L637) | `require_support_ingress` | Handler-specific | [SupportCustody.options](../backend/app/services/support_custody.py#L232) | `SuspensionOptions` | Unverified in this matrix |
| `GET /api/v1/support/feedback` | [support_feedback_inbox](../backend/app/api/v1/support.py#L1686) | `require_support_ingress` | Handler-specific | [FeedbackService.list_inbox](../backend/app/services/feedback_service.py#L189) | [FeedbackInboxPage](../backend/app/schemas/feedback.py#L55) | Unverified in this matrix |
| `PATCH /api/v1/support/feedback/{feedback_id}/status` | [support_feedback_status](../backend/app/api/v1/support.py#L1703) | `require_support_ingress` | Handler-specific | [FeedbackService.change_status](../backend/app/services/feedback_service.py#L228) | [FeedbackInboxItem](../backend/app/schemas/feedback.py#L40) | Unverified in this matrix |
| `GET /api/v1/support/health` | [support_health](../backend/app/api/v1/support.py#L998) | `require_support_ingress` | Handler-specific | [read_support_health](../backend/app/services/support_health.py#L89) | `SupportHealthRead` | Unverified in this matrix |
| `GET /api/v1/support/incidents/summary` | [support_incidents_summary](../backend/app/api/v1/support.py#L1447) | `require_support_ingress` | Handler-specific | [read_incidents_summary](../backend/app/services/support_monitors.py#L662) | [SupportIncidentsSummaryRead](../backend/app/schemas/support_oversight.py#L261) | Unverified in this matrix |
| `GET /api/v1/support/me` | [read_me](../backend/app/api/v1/support.py#L473) | `require_support_ingress` | Handler-specific | [SupportIdentity.current](../backend/app/services/support_identity.py#L417) | `SupportProfile` | Unverified in this matrix |
| `GET /api/v1/support/monitor/backups` | [support_backups_monitor](../backend/app/api/v1/support.py#L1429) | `require_support_ingress` | Handler-specific | [read_backups_monitor](../backend/app/services/support_monitors.py#L361) | [SupportBackupsMonitorRead](../backend/app/schemas/support_oversight.py#L205) | Unverified in this matrix |
| `GET /api/v1/support/monitor/jobs` | [support_jobs_monitor](../backend/app/api/v1/support.py#L1418) | `require_support_ingress` | Handler-specific | [read_jobs_monitor](../backend/app/services/support_monitors.py#L154) | [SupportJobsMonitorRead](../backend/app/schemas/support_oversight.py#L165) | Unverified in this matrix |
| `GET /api/v1/support/overview` | [support_company_overview](../backend/app/api/v1/support.py#L1321) | `require_support_ingress` | Handler-specific | [read_company_overview](../backend/app/services/support_overview.py#L275) | [SupportCompanyOverviewRead](../backend/app/schemas/support_oversight.py#L121) | Unverified in this matrix |
| `GET /api/v1/support/overview/approvals` | [support_approvals_overview](../backend/app/api/v1/support.py#L1398) | `require_support_ingress` | Handler-specific | [read_approvals_overview](../backend/app/services/support_overview.py#L1167) | [SupportApprovalsOverviewRead](../backend/app/schemas/support_oversight.py#L116) | Unverified in this matrix |
| `GET /api/v1/support/overview/documents` | [support_documents_overview](../backend/app/api/v1/support.py#L1380) | `require_support_ingress` | Handler-specific | [read_documents_overview](../backend/app/services/support_overview.py#L981) | [SupportDocumentsOverviewRead](../backend/app/schemas/support_oversight.py#L98) | Unverified in this matrix |
| `GET /api/v1/support/overview/finance` | [support_finance_overview](../backend/app/api/v1/support.py#L1389) | `require_support_ingress` | Handler-specific | [read_finance_overview](../backend/app/services/support_overview.py#L1068) | [SupportFinanceOverviewRead](../backend/app/schemas/support_oversight.py#L102) | Unverified in this matrix |
| `GET /api/v1/support/overview/inventory` | [support_inventory_overview](../backend/app/api/v1/support.py#L1355) | `require_support_ingress` | Handler-specific | [read_inventory_overview](../backend/app/services/support_overview.py#L725) | [SupportInventoryOverviewRead](../backend/app/schemas/support_oversight.py#L90) | Unverified in this matrix |
| `GET /api/v1/support/overview/projects` | [support_projects_overview](../backend/app/api/v1/support.py#L1330) | `require_support_ingress` | Handler-specific | [read_projects_overview](../backend/app/services/support_overview.py#L445) | [SupportProjectsOverviewRead](../backend/app/schemas/support_oversight.py#L65) | Unverified in this matrix |
| `GET /api/v1/support/overview/suppliers` | [support_suppliers_overview](../backend/app/api/v1/support.py#L1371) | `require_support_ingress` | Handler-specific | [read_suppliers_overview](../backend/app/services/support_overview.py#L871) | [SupportSuppliersOverviewRead](../backend/app/schemas/support_oversight.py#L94) | Unverified in this matrix |
| `GET /api/v1/support/overview/workforce` | [support_workforce_overview](../backend/app/api/v1/support.py#L1346) | `require_support_ingress` | Handler-specific | [read_workforce_overview](../backend/app/services/support_overview.py#L597) | [SupportWorkforceOverviewRead](../backend/app/schemas/support_oversight.py#L83) | Unverified in this matrix |
| `GET /api/v1/support/policy/explain` | [support_policy_explain](../backend/app/api/v1/support.py#L1407) | `require_support_ingress` | Handler-specific | [explain_role_policy](../backend/app/services/support_overview.py#L1267) | [SupportPolicyExplainRead](../backend/app/schemas/support_oversight.py#L131) | Unverified in this matrix |
| `DELETE /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.record_portal_preview_denial](../backend/app/services/support_permission_views.py#L420) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/support/portal-preview/{view_id}` | [read_portal_preview](../backend/app/api/v1/support.py#L1269) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read_portal_preview](../backend/app/services/support_permission_views.py#L366) | `SupportPortalPreview` | Unverified in this matrix |
| `PATCH /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.record_portal_preview_denial](../backend/app/services/support_permission_views.py#L420) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.record_portal_preview_denial](../backend/app/services/support_permission_views.py#L420) | Direct/empty body | Unverified in this matrix |
| `PUT /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.record_portal_preview_denial](../backend/app/services/support_permission_views.py#L420) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/portal-preview/{view_id}/end` | [end_portal_preview](../backend/app/api/v1/support.py#L1298) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.end](../backend/app/services/support_permission_views.py#L456) | Direct/empty body | Unverified in this matrix |
| `POST /api/v1/support/registration/options` | [passkey_registration_options](../backend/app/api/v1/support.py#L975) | `require_support_ingress` | Handler-specific | [SupportRegistrationService.options](../backend/app/services/support_registration.py#L125) | `RegistrationCreationOptions` | Unverified in this matrix |
| `POST /api/v1/support/registration/status` | [registration_status](../backend/app/api/v1/support.py#L967) | `require_support_ingress` | Handler-specific | [SupportRegistrationService.status](../backend/app/services/support_registration.py#L119) | `RegistrationStatus` | Unverified in this matrix |
| `POST /api/v1/support/registration/verify` | [register_passkey](../backend/app/api/v1/support.py#L986) | `require_support_ingress` | Handler-specific | [SupportRegistrationService.register](../backend/app/services/support_registration.py#L172) | `RegistrationResult` | Unverified in this matrix |
| `POST /api/v1/support/views/{view_id}/end` | [end_permission_view](../backend/app/api/v1/support.py#L1310) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.end](../backend/app/services/support_permission_views.py#L456) | Direct/empty body | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/navigation` | [support_navigation](../backend/app/api/v1/support.py#L1240) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read_navigation](../backend/app/services/support_permission_views.py#L293) | `SupportNavigationProjection` | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/permission-explanation` | [support_permission_view](../backend/app/api/v1/support.py#L1217) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read](../backend/app/services/support_permission_views.py#L252) | `SupportPermissionExplanation` | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/project-detail-summary` | [support_project_detail](../backend/app/api/v1/support.py#L1258) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read_project_detail](../backend/app/services/support_permission_views.py#L339) | `SupportProjectDetail` | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/project-list` | [support_project_list](../backend/app/api/v1/support.py#L1249) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read_projects](../backend/app/services/support_permission_views.py#L313) | `SupportProjectList` | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/request-summary` | [support_request_summary](../backend/app/api/v1/support.py#L1231) | `require_support_ingress` | Handler-specific | [SupportPermissionViews.read_request_summary](../backend/app/services/support_permission_views.py#L273) | `SupportRequestSummary` | Unverified in this matrix |

### users (7)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /api/v1/users` | [list_users](../backend/app/api/v1/users.py#L34) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | [UserService.list_users](../backend/app/services/user_service.py#L30) | [UserListResponse](../backend/app/schemas/users.py#L22) | Unverified in this matrix |
| `POST /api/v1/users` | [create_user](../backend/app/api/v1/users.py#L59) | `users:manage` | MD/OD | [UserService.create_user](../backend/app/services/user_service.py#L50) | [UserResponse](../backend/app/schemas/users.py#L7) | Unverified in this matrix |
| `GET /api/v1/users/roles` | [list_user_roles](../backend/app/api/v1/users.py#L69) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | Follow handler | [UserRoleListResponse](../backend/app/schemas/users.py#L38) | Unverified in this matrix |
| `DELETE /api/v1/users/{user_id}` | [deactivate_user](../backend/app/api/v1/users.py#L104) | `users:manage` | MD/OD | [UserService.deactivate_user](../backend/app/services/user_service.py#L196) | [UserResponse](../backend/app/schemas/users.py#L7) | Unverified in this matrix |
| `GET /api/v1/users/{user_id}` | [get_user](../backend/app/api/v1/users.py#L84) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | [UserService.get_user](../backend/app/services/user_service.py#L92) | [UserDetailResponse](../backend/app/schemas/users.py#L27) | Unverified in this matrix |
| `PATCH /api/v1/users/{user_id}` | [update_user](../backend/app/api/v1/users.py#L93) | `users:manage` | MD/OD | [UserService.update_user](../backend/app/services/user_service.py#L98) | [UserResponse](../backend/app/schemas/users.py#L7) | Unverified in this matrix |
| `POST /api/v1/users/{user_id}/reset-password` | [admin_reset_password](../backend/app/api/v1/users.py#L117) | `users:manage` | MD/OD | [UserService.admin_reset_password](../backend/app/services/user_service.py#L205) | [UserResponse](../backend/app/schemas/users.py#L7) | Unverified in this matrix |

### docs (4)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /docs` | [swagger_ui_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1138) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |
| `HEAD /docs` | [swagger_ui_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1138) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |
| `GET /docs/oauth2-redirect` | [swagger_ui_redirect](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1156) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |
| `HEAD /docs/oauth2-redirect` | [swagger_ui_redirect](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1156) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |

### health (2)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /health` | [health](../backend/app/main.py#L316) | Handler or framework boundary | Handler-specific | Follow handler | `dict[str, str]` | Unverified in this matrix |
| `GET /health/readiness` | [readiness](../backend/app/main.py#L325) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |

### openapi.json (2)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /openapi.json` | [openapi](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1123) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |
| `HEAD /openapi.json` | [openapi](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1123) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |

### redoc (2)

| Method and path | Handler | Direct guard | Baseline roles | Owning calls | Response contract | Action parity |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /redoc` | [redoc_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1166) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |
| `HEAD /redoc` | [redoc_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1166) | Handler or framework boundary | Handler-specific | Follow handler | Direct/empty body | Unverified in this matrix |

## Registered browser paths

Paths found in the React route declarations. Navigation follows the mirrored portal policy and the additional role checks in the route components. Rows are unverified unless a finding lists executed browser evidence.

| Path | Route declaration |
| --- | --- |
| `/login` | [App.tsx:131](../frontend/src/App.tsx#L131) |
| `/password-reset` | [App.tsx:132](../frontend/src/App.tsx#L132) |
| `/change-password` | [App.tsx:141](../frontend/src/App.tsx#L141) |
| `/profile` | [App.tsx:142](../frontend/src/App.tsx#L142) |
| `/hr` | [App.tsx:143](../frontend/src/App.tsx#L143) |
| `/hr/employees` | [App.tsx:144](../frontend/src/App.tsx#L144) |
| `/hr/cases` | [App.tsx:145](../frontend/src/App.tsx#L145) |
| `/me/hr` | [App.tsx:146](../frontend/src/App.tsx#L146) |
| `/roles` | [App.tsx:147](../frontend/src/App.tsx#L147) |
| `/dashboard` | [App.tsx:148](../frontend/src/App.tsx#L148) |
| `/hr/site-attendance` | [App.tsx:149](../frontend/src/App.tsx#L149) |
| `/projects` | [App.tsx:150](../frontend/src/App.tsx#L150) |
| `/admin/users` | [App.tsx:158](../frontend/src/App.tsx#L158) |
| `/admin/audit-logs` | [App.tsx:166](../frontend/src/App.tsx#L166) |
| `/admin/imports` | [App.tsx:174](../frontend/src/App.tsx#L174) |
| `/documents` | [App.tsx:182](../frontend/src/App.tsx#L182) |
| `/quotations` | [App.tsx:190](../frontend/src/App.tsx#L190) |
| `/photos` | [App.tsx:200](../frontend/src/App.tsx#L200) |
| `/materials` | [App.tsx:201](../frontend/src/App.tsx#L201) |
| `/suppliers` | [App.tsx:209](../frontend/src/App.tsx#L209) |
| `/finance` | [App.tsx:217](../frontend/src/App.tsx#L217) |
| `/analytics` | [App.tsx:225](../frontend/src/App.tsx#L225) |
| `/security` | [App.tsx:233](../frontend/src/App.tsx#L233) |
| `/delivery` | [App.tsx:241](../frontend/src/App.tsx#L241) |
| `/reports` | [App.tsx:249](../frontend/src/App.tsx#L249) |
| `/reports/daily` | [App.tsx:250](../frontend/src/App.tsx#L250) |
| `/reports/supervisor-update` | [App.tsx:258](../frontend/src/App.tsx#L258) |
| `/approvals` | [App.tsx:259](../frontend/src/App.tsx#L259) |
| `/notifications` | [App.tsx:260](../frontend/src/App.tsx#L260) |
| `/manual` | [App.tsx:261](../frontend/src/App.tsx#L261) |
| `/` | [App.tsx:262](../frontend/src/App.tsx#L262) |
| `*` | [App.tsx:263](../frontend/src/App.tsx#L263) |

## Initial local parity implementation

This update starts from clean `main` at
`f064f35b7fd81c674cf4c70583a499c28f1085b9`. A read-only fetch confirmed the
same remote main. Decisions D01–D09, the ten business roles, the historical
business fixture, the permission catalogue, and the 30 technical capabilities
were preserved. The prior tables remain historical evidence for their original
candidates.

### Executable registry and coverage

The [operation manifest](../backend/tests/rbac_operation_cases.json) records
actual handler and dependency names for **553** registered HTTP method/path
pairs and **541** OpenAPI operations. It also inventories **32** business route
patterns, **8** technical sections, **9** technical tool keys, **298** CLI leaf
commands and **22** registered application worker tasks. The
[registry test](../backend/tests/test_rbac_operation_parity.py) compares those
identities to the live FastAPI, CLI and Celery registration, React route and
section declarations, and exported OpenAPI contract. The HTTP and OpenAPI
counts match the previous audit.

The common HTTP authentication test uses 440 registered business operations
for each of six identity profiles. Anonymous requests returned 435
`401 AUTH_REQUIRED` results. Inactive users, soft-deleted users, stale access
revisions, revoked sessions and expired sessions each received 435
`401 INVALID_TOKEN` results. Five intentionally disabled self-service time
operations per profile returned
`404 SELF-SERVICE TIME SUBMISSION_NOT_FOUND`. These 2,640 responses verify
the common identity or disabled-feature boundary. The role/state matrices
still require valid record payloads and independent actors.

Seven named scenario families link twelve HTTP operation IDs to new or expanded
evidence, with the material inbox stage scenario executed at the service
layer. **541 HTTP rows have no independent record-case linkage in this new
manifest**, and complete role/resource/state closure remains open. Earlier
tests and historical evidence retain their original scope. The unresolved
operation IDs can be obtained by taking all keys in `inventory.http` except
those in `cases[].operations`. A linked operation can still be partial.

### Verified changes

| Finding | Status | Current evidence |
| --- | --- | --- |
| RBAC-01 | Partial | Reproduced a material request appearing in the register after its parent was soft-deleted. The owning service now conceals that request from the register, total, history and write entry points. The approved request was still visible to directors before deletion. A Quantity Surveyor lost list visibility and received `403 PROJECT_FORBIDDEN` when trying to resubmit after membership revocation. The independent report and finance matrix now includes the HR Executive and exercises all ten roles. |
| RBAC-02 | Partial | Three stale approval fixtures previously advertised actions which live execution rejected. Obsolete submission, unmatched stage and completed project now produce empty action lists and retain `409 REQUEST_STATUS_INVALID`. The inbox batch and decision guard use the same current-stage predicate. Invoice inbox actions stay disabled. The database's material-only submission constraint precludes the proposed versioned-invoice fixture. Valid unversioned invoice denials remain covered by the existing approval boundary tests. |
| RBAC-02 | Partial | Material request list, filtered detail and confirmed writes return typed `allowed_actions` from [InventoryService](../backend/app/services/inventory_service.py). Three SQL statements load director action context for both a one-row and a three-row approved request page once request rows and lines are loaded. Responses preserve cost masking. A replay at an older revision returns its original receipt data and empty actions. The browser obtains actual selected reserve/issue eligibility without reading history on closed rows. The UI keys register and history reads by actor and session generation and conceals a previously loaded linked record after a denied or empty exact lookup. |
| FE-01 | Partial | See the [matched browser and bundle benchmark](UI_PERFORMANCE_BENCHMARK.md#rbac-parity-and-technical-startup-follow-up). Technical initial JS transfer and material history request count fell. Full render profiling and the business bundle target remain open. |

The current patch retains the existing typed project, approval, leave, and HR
performance projections; withheld finance write actions; quotation's
owner-specific `can_edit` for its shared update/PDF-write scope; photo
`can_delete`; and technical step-up and reviewed options. A full per-record
action rollout still has to cover the remaining report, inventory registration,
document, supplier, HR, and technical cases. Existing CLI and worker tests
remain separate from this operation snapshot.

### Local verification and rollback

The new identity grid ran on PostgreSQL with synthetic login sessions. The
browser used disposable OTP and technical passkey fixtures. Test run details,
matched asset measurements and workspace checkpoint are in the
[benchmark receipt](UI_PERFORMANCE_BENCHMARK.md#rbac-parity-and-technical-startup-follow-up).
Reverse only the scoped candidate against a matching checkout. If reverting
the additive material response field, revert the corresponding frontend
consumers and generated types together. No migration, role, permission, or
stored client format changed, and all evidence here describes local work.

## Parity follow-up candidate

The operation manifest now binds all 553 registered HTTP operations to named
tests. Its five domain groups exercise business, HR, public and authentication,
technical and non-HTTP boundaries on disposable services. The manifest also
binds the 32 business routes, eight technical sections, nine technical tool
keys, 298 CLI commands and 22 registered worker tasks. Binding an operation
means a test accounts for its entry point. Several domain tests intentionally
use missing records or validation failures to exercise the boundary. Those
results do not establish a successful action or complete record-state coverage.
The independent role matrix, grants and technical capability catalogue did
not change.

| Finding | Follow-up evidence | Remaining acceptance |
| --- | --- | --- |
| RBAC-01 | The executable registry and domain tests account for all recorded operations. Six synthetic identity profiles exercise the shared business authentication boundary. | Confirmed denials, reachability checks and successful record actions are distinct. The full per-role, per-record and per-state positive and negative matrix remains open. |
| RBAC-02 | Added typed actions for daily reports, supervisor updates, inventory registrations, document versions and suppliers. Focused PostgreSQL tests exercise eligible and denied projections, decisions and bounded page queries. | Some existing HR and technical record actions still use their own scoped contracts. Exhaustive per-action browser and stale-state coverage remains open. |
| FE-01 | Deferred online HR and technical panels and the business feedback dialog. Focused browser regressions cover technical deep-link focus and preservation of feedback retry state across close and reopen. | The matched measurements cover selected startup and material workflows. Full interaction profiling and representative first use of every deferred panel remain open. |

See the [follow-up benchmark and verification receipts](UI_PERFORMANCE_BENCHMARK.md#branch-follow-up)
for current runtime measurements and check counts. The earlier results above
apply to the initial parity candidate.

## Local authorization follow-up, 2 December 2026

The local `main` and read-only `origin/main` lookup both resolved to
`5247d101b563f892b012c07df1d3f8f11287ac39` at intake. The index and working
tree were clean. The starting tree was `71d76213e0129d02a0777345d4126a977a09058c`.
The private local checkpoint contains the tracked source archive, status, and
both staged and unstaged patch files. Alembic reported `202605310121`, which
was also reached by fresh disposable databases. The independent business
matrix, role and permission catalogues, technical capability catalogue, and
navigation mirrors have identical contents before and after the change.
The source, generated contract, and test patch SHA-256 is
`805fda6dce74713131729d2ae8c28fa3b626a47ccb4422c5daaaa139c80d3924`.

### RBAC-01 evidence and corrected scope

The [executable registry](../backend/tests/test_rbac_operation_parity.py)
recounts 575 HTTP method/path pairs, 563 OpenAPI operations, 32 business
routes, eight technical sections, nine technical tools, 298 CLI commands,
and 22 Celery tasks. The [case manifest](../backend/tests/rbac_operation_cases.json)
records 39 HTTP cases and eight non-HTTP cases. Pytest collection verifies
the cited nodes. The [test harness](../backend/tests/conftest.py) checks for
actual ASGI responses for the 575 mapped HTTP operations when the cited
tests run, including explicit response status sets for 33 operations.
The results include entry checks for 540 distinct operations and specific
record or delivery cases for 67, with overlap. The remaining role,
ownership, state, and revision combinations require direct record assertions.

- A baseline trace of the manifest tests found 13 technical operations
  attributed to a domain test that never invoked them. Dedicated OTP,
  registration, terminal handoff, and sealed-proof tests now cover those
  routes with real operator sessions, bound invitations and proofs,
  denied foreign/replayed proof use, and verified consumption.
- The domain test checks `403 PERMISSION_DENIED` on 60 withheld HR routes
  for each of the ten business roles. The common business identity suite
  exercises 462 operations with anonymous, inactive, deleted, expired,
  revoked, and stale-revision identities. Disabled self-service routes
  retain their concealed responses. These checks establish entry behavior.
- An otherwise authorized project member retained a document locator after
  the parent project was deleted. A director could also create a new document
  in the deleted project. Scoped membership now requires a current project,
  and document creation checks that project before storage and receipt
  creation. The upload regression checks `404 PROJECT_NOT_FOUND` and the
  absence of new documents, objects, receipts, upload events, and notices.
- Legacy project evidence and current material and registration evidence
  returned list data after their parent project was deleted. Inventory
  registration history still returned its retained records. Linked media
  and history now use the current project check. Regressions read the real
  file first, then verify concealment before storage I/O on metadata,
  locator, thumbnail, and content paths. The evidence rows remain stored.
- CLI help and Celery registration cases identify entry points. Separate
  execution cases cover the authenticated offer CLI read and dry run,
  retired import actors, and retain-only log processing. Archive and
  recovery suites exercise signed inputs, exact versions, and the
  `ARCHIVE_RECLAIM_NOT_AUTHORIZED` runner denial on disposable data.

**RBAC-01 remains Partial.** The scoped defects above are repaired. Per-operation
valid-record matrices still need additional role, owner, reviewer, stale-state,
and side-effect assertions. Additional scoped executions are needed for the
CLI and worker registrations that currently have registration evidence.
Policy-dependent payroll, restricted cases, finance writes, and archive
reclamation retain their existing denials. Recruitment maker/checker policy
continues to be tracked in the [HR ledger](HR_COMPLETION_LEDGER.md).

### RBAC-02 offer actions and policy publication

Chrome offered **Mark expired** before the deadline and **Start onboarding
from offer** on an accepted offer whose requisition was on hold. The API
returned `OFFER_NOT_EXPIRED` and `REQUISITION_NOT_OPEN` respectively, with
unchanged records. The [offer service](../backend/app/services/hr_workforce_service.py)
now projects typed `OfferResponse.allowed_actions` for decisions on the
current terms and conversion. The projections reuse state and deadline,
approval-permission, and vacancy rules applied by the locked writes. The
portal uses the returned actions and refreshes after a stale decision or
conversion. Older responses without the field withhold those controls.
The tests cover current actions, a past deadline, a filled vacancy, exact
conversion replay, stale versions/timestamps, denied valid input, and
matching actions across detail and a 100-row page.

The [hosted browser run](https://github.com/nirzaf/garrison-investments/actions/runs/46852083781)
for `5247d101` had 140 passes, one failure and one custody skip. Its trace
shows service-request data arriving as the policy title was being filled.
The newly required service-request controls triggered the shared HR
loading fallback. The required title was empty and focused at submission.
No policy POST was recorded. A local Chrome test held the actual service
request and control chunk and reproduced loss of title focus. A local
loading boundary for those controls preserves the publication form while
they load. Chrome then completed the original publication, replacement,
and acknowledgement journey. The [deployment run](https://github.com/nirzaf/garrison-investments/actions/runs/46855203408)
was skipped for the reference commit.

**RBAC-02 remains Partial.** The verified recruitment and policy cases pass.
Remaining work includes per-action stale-state and browser coverage in the
other domains. The existing approval, finance, payroll, and technical
authority contracts remain in effect.

### Matched local measurements

With PostgreSQL 19, Python 3.14.7, and the same authenticated ASGI fixture
of 100 accepted offers, 20 measured calls per endpoint followed five
warm-ups. Query counts include authentication and test transaction
statements. Timing samples are local and sequential.

| Read | SQL statements, baseline → candidate | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| Offer detail | 8 → 8 | 5.078 → 4.053 | 9.853 → 8.230 |
| Offer list, one record | 9 → 9 | 5.209 → 4.300 | 10.645 → 8.486 |
| Offer list, 100 records | 9 → 9 | 6.391 → 5.815 | 7.598 → 6.681 |

`node scripts/measure-startup.mjs` on Node 24.19.0 and pinned Bun 1.4.5
measured 182,160 → 182,167 gzip bytes for the business startup closure and
88,372 → 88,366 for support. Raw closures were 575,635 and 288,654 bytes
respectively for both builds. Total distribution bytes were 2,660,820 →
2,660,802. There was no observed material regression in these fixtures.

### Verification receipts

The database suites used disposable PostgreSQL 19.0, Redis 8.10.1, and
the CI-pinned Moto 5.2.2 image. Chrome 158 ran the production frontend
build against separate browser databases. Outbound mail was confined
to the disposable test setup.

| Check | Result |
| --- | --- |
| Baseline backend RBAC suite | Exit 0. 176 passed in 47.96 s. |
| `.venv/bin/python -m pytest --collect-only -q` | Exit 0. 3,219 collected. |
| `.venv/bin/python -m pytest -q -rs` with the six RBAC modules from the contract | Exit 0. 177 passed in 66.48 s. |
| `.venv/bin/python -m pytest -q -rs` with all 41 unique manifest test references | Exit 0. 151 passed in 63.14 s. |
| Targeted recruitment, document, photo, PDF, quotation, archive, recovery, session and selector modules | Exit 0. 91 passed in 46.77 s. |
| `.venv/bin/pytest -q -rs` with the initial WARNING log setting | Exit 1. 3,210 passed, three logging assertions failed, six skipped in 1,071.25 s. |
| `.venv/bin/pytest -q -rs --garrison-shard 1` | Exit 0. 1,165 passed, 2,054 deselected in 319.40 s. |
| `.venv/bin/pytest -q -rs --garrison-shard 2` | Exit 0. 2,048 passed, six skipped, 1,165 deselected in 490.07 s. |
| Ruff, mypy, OpenAPI export check | Exit 0 each. Mypy checked 526 source files. |
| Frozen Bun install, frontend lint, API types check, production build | Exit 0 each. |
| `bun run test` | Exit 0. 165 passed in 23 files. |
| `bun run test:browser --list` and changed-path selector | Exit 0. 142 collected across 22 specs. The selector chose all 22. |
| Chrome recruitment and policy replacement with the delayed-service-request fixture | Exit 0. Two passed. |
| `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | Exit 1. 140 passed, one failed, one skipped in 5.5 min. Policy replacement passed. |
| Dedicated `SUPPORT_CUSTODY_MODE=single_owner` browser case | Exit 0. One passed on a fresh database. |
| `graphify update .`, `git diff --check`, mirrored navigation and added relative links | Passed. |

The ordinary Chrome failure is the Escape assertion in
[document version and replacement coverage](../frontend/e2e/media-documents.e2e.ts).
It reproduced on the clean reference build. On the instrumented reference
run, Chrome moved focus from **Close preview** into the PDF iframe during
the key action, and the dialog stayed open. Bringing the page to the
foreground did not change the result. The existing assertion remains in
place. The custody opt-in accounts for the ordinary browser skip.

An intermediate manifest expected a 201 response for a successful document
version update. The existing API returns 200. The corrected manifest and
archived-version regression pass together. The initial full backend
environment also suppressed INFO application logs. With `LOG_LEVEL=INFO`, the
logging module passed all 28 tests. The complete CI-style selection passed
3,213 tests across two separate databases. Its six skips were the five
disposable Docker migration cases and one opt-in maintenance ingress case.

### Rollback

The local checkpoint contains the pre-change tree. A reviewed rollback
reverts the scoped source and tests. Revert the offer controls, optional
response field, and generated OpenAPI and TypeScript together when rolling
back the offer projection. The scope checks and HR loading boundary are
separate source changes. There is no migration or data repair to reverse.

### Release follow-up, 2 December 2026

The release work began on local and remote `main` at `5247d101`. A private
binary patch checkpoint retained the 21 pending paths before the release
edits. Its SHA-256 is
`3ed31f4cc598211f1fef759c611d5b7545370fb57c8fdecfc4f54f0f380f5b0f`.
The independent role matrix, permission and technical capability catalogues,
navigation mirrors, migrations, release workflows, and locks match the base.

The [case manifest](../backend/tests/rbac_operation_cases.json) now records
46 HTTP cases and 12 non-HTTP cases with unchanged registry counts. It
includes entry evidence for 540 HTTP operations, record or delivery
evidence for 88, and explicit response statuses for 55. These sets overlap.
The added mappings cover revision-checked membership revocation, BOQ
delivery after a mid-render scope change, and the current actions on site
registrations, supervisor updates, daily reports, documents and suppliers.
An early engineer decision and a site supervisor's valid supplier
deactivation request return `403 PERMISSION_DENIED` with unchanged state.
CLI cases exercise exact-actor leave review, replay refusal and ledger
effects. Worker cases cover the same report export across dispatch retries
and skipping an inactive recipient with a synthetic delivery adapter.
These are targeted cases. The remaining role, state and scope combinations
and registration-only CLI and worker boundaries remain Partial.

Chrome reproduced the report above of Escape leaving the document preview
open. The preview now opens the authorized PDF in a separate tab, following
the generated PDF pattern in the portal. JPEG and PNG previews render
inline. The pinned version, authenticated bytes, denial handling, refresh
and Blob revocation remain in the preview flow. The regression checks the
exact bytes, the new tab, Escape and focus restoration to **View**.
See [document preview](../frontend/src/pages/documents/DocumentsPage.tsx)
and [Chrome coverage](../frontend/e2e/media-documents.e2e.ts).

The first full local run of `220fc26` had 140 passes, one failure and one
custody skip. The new JPEG fixture needed independent version approval
before View could appear. A repeated run also found that a long title in
the results grid placed the archive badge's right edge at 356 px in a
320 px viewport. The fixture now approves the operational JPEG under the
second director's session. The document card wraps long text within the
grid. The existing viewport and archive checks now exercise a long title.

| Local release check | Result |
| --- | --- |
| Original document replacement browser test | Exit 1. Reproduced the Escape failure in one test. |
| `bun run test:browser --workers=2` with media, business-role and quotation specs | Exit 0. 51 passed in 4.2 min, including policy replacement and prepared PDF preview. |
| `bun run test:browser --workers=1 --repeat-each=2 e2e/media-documents.e2e.ts` after fixture and layout corrections | Exit 0. Eight passed in 35.0 s. |
| Focused release, document, media, recruitment, parity and browser selector pytest | Exit 0. 324 passed in 71.76 s. |
| Updated registry and projection, membership, delivery, CLI and worker pytest | Exit 0. 23 passed in 26.86 s on a fresh fixture. The first iteration's verification GET omitted the QS review filter and returned 422. |
| Ruff, mypy, OpenAPI and frontend API types | Exit 0 each. |
| Frozen Bun install, lint, build and Vitest | Exit 0 each. 165 unit tests across 23 files. |
| Browser collection | Exit 0. 142 tests across 22 specs. |
| Compose config, release script syntax and navigation mirrors | Exit 0 each. |

The same startup script and toolchain measured 182,166 gzip bytes for the
business startup closure and 88,368 for support, compared with 182,160 and
88,372 on the original base. Raw closures remain 575,635 and 288,654 bytes.
The distribution totals 2,661,110 bytes. The new preview is in the lazy
Documents route. Full hosted CI and a matching deployment receipt are
required for release verification. The preview UI and test can be reverted
independently of the scope fixes and offer contract.

## Local RBAC closure, 2 December 2026

Local and remote `main` started at
`a372f36fc0494c7d69ce896bf40f59b99c5e0d2a` (tree
`056450e3392bef062bb6a264ab2f395c8084b45b`). The index and working tree
were clean. The private intake archive has SHA-256
`b844b84143a61c1d14272e2966bab00e31824df5d534eacc63331557e4a6d37f`.
The final implementation and synchronized contracts are represented by
`e5f7ee6467f64862164c81b8e0ac115be574a48c`, excluding
this receipt. This local tree has no release commit.

The independent business fixtures, permissions and capability catalogues,
role and navigation mirrors, migrations, dependency locks, and release
configuration matched intake byte for byte. Alembic head is `202605310121`.
The tests used Python 3.14.7 and synthetic identities with separate disposable
PostgreSQL 19.0, Redis 8.10.1 and CI-pinned Moto 5.2.2 storage. Settings
included `LOG_LEVEL=INFO` and `LOG_PURGE_ENABLED=false`. Browser checks
used Chrome 158.0.8127.89 with Node 24.19.0, Bun 1.4.5 and the production
frontend build.

### Verified change and policy register

| Finding | Local disposition | Executed policy boundary and remaining verification |
| --- | --- | --- |
| RBAC-01-01 | Verified | The runtime registry matches 575 HTTP operations, 563 OpenAPI operations, 32 business routes, eight technical sections, nine technical tools, 298 CLI leaves and 22 worker tasks. Separate role and route mirror checks preserve current authority. |
| RBAC-01-02 | Partial | The [case manifest](../backend/tests/rbac_operation_cases.json) adds scenario-specific outcomes and effects. The [pytest harness](../backend/tests/conftest.py) checks the exact dispatched handler, route, response status and error code for individually named scenarios. Tests reproduce false case claims for missing nodes, absent or unexpected status, incorrect error or route, stale inventory and unsupported applicability. Older grouped cases retain their assertions. The complete operation-by-equivalence-class review is open. |
| RBAC-01-03 | Partial | Named cases exercise never-assigned project creator replay and revocation, finalized project actions, report approval and lock, material and stock transitions, supplier state, scoped quotation edits and finance read-only policy. Scoped analytics JSON, XLSX and PDF assertions compare exact amounts and exclude unrelated or deleted records. Record cases for remaining project options/timeline, inventory asset/item reads, imports and notifications still need individual accounting. |
| RBAC-01-04 | Partial | All 22 worker registrations now have a mapped executed task or handler case, including the two image handlers that return text without a resource operation. Queued analytics tests check active, inactive and deleted actors, scope loss and foreign project filters against real storage. CLI execution mappings cover 14 leaves including actual scoped technical case create, transition and read. The other 284 leaves lack execution mappings. Worker registration coverage leaves individual input, retry and effect classes open. |
| RBAC-01-05 | Partial | The [document stream case](../backend/tests/test_documents.py) checks exact full and range bytes, then revokes project membership at a controlled storage boundary. The response stops after one admitted chunk and a later request returns `404 DOCUMENT_NOT_FOUND` before storage. Retained reports, quotations, BOQ revocation, approved and archived versions, and operator guarded inputs remain covered by the existing suites. Delivery and concurrency are verified for these fixtures. Per-family stale, concurrent and no-side-effect assertions still require the operation review. |
| RBAC-02-01 | Verified for offer reissue | `OfferResponse.allowed_actions` includes `reissue` only with the current application, version, competing-offer and attachment eligibility. The writer preserves its application-to-offer lock order and optional older-client timestamp contract. Tests check exact action sets, closed and legacy version state, replacement PDF bytes, stale revision, a permitted retry after withdrawing a competitor, and one successor and audit from two concurrent requests. Chrome proves missing action fails closed, retained form input after conflict and a successful authorized replacement. |
| RBAC-02-02 | Partial | `OnboardingCaseResponse.can_complete_tasks` uses current employee linkage and case state. The completion write independently checks that linkage and evidence, with the current task timestamp from the portal. API and Chrome compare the same subject and independent reviewer on a real case. Existing leave, probation, rehire, letters, payroll denial and other HR tests remain authoritative for their cases. Per-control parity for ordinary HR outside these cases remains open. |
| RBAC-02-03 | Partial | `SupportUserActionAvailability.allowed_role_targets` shares the anti-lockout rule with the planner and executor. The last usable director retains a lateral director target. Demotion returns `LAST_ACCESS_MANAGER_REQUIRED`, with no account or revision change. Chrome verifies a real directory capability loss clears open profile details and preparation controls. Other technical tools still need individually mapped action and denial cases. |
| RBAC-02-04 | Partial | Recruitment and account controls follow their projected actions and handle refresh, conflict and denied access. Existing business-role, offline, guidance, quotation, document and custody browser cases were retained. Per-action browser coverage for other ordinary HR records and technical tools remains open. |

[Offer projection and writer](../backend/app/services/hr_workforce_service.py),
[recruitment controls](../frontend/src/pages/hr/HRHiringPanel.tsx),
[technical profile projection](../backend/app/services/support_account_directory.py),
and [technical profile controls](../frontend/src/pages/support/SupportUserDetailPage.tsx)
implement the additive contracts. The service continues to authorize writes under
their existing locks, with existing proof, payload and state checks.

The two registered analytics export tasks previously accepted an inactive
actor with a valid project assignment. Real workbook and PDF execution
reproduced the issue. The [worker](../backend/app/tasks/report.py) now rejects
inactive and deleted users before export, using the existing missing-actor
outcome. It still resolves live project scope using the analytics service.
The [paired task scenarios](../backend/tests/test_analytics.py) compare exact
authorized file contents and confirm foreign, revoked, inactive and deleted
cases create no additional object. Scheduled report delivery retains its
service-owned approved-report contract.

Representative ordinary HR cases use the existing controls and policies.
The table identifies verified paths within each group. A group can have
additional actions or role and state pairs beyond these cases.

| Controls | Owning eligibility | Executed regression |
| --- | --- | --- |
| Requisition review, application stages and offer decisions | Recruitment grant, application stage and review requirements, current revision, vacancy for conversion | [Recruitment transactions](../backend/tests/test_hr_recruitment_existing_behavior.py) |
| Checklist completion and probation | Current employee linkage and independent reviewer, remaining checklist, employee revision | [Checklist independence](../backend/tests/test_hr_recruitment_existing_behavior.py) and `test_probation_review_extends_then_confirms_with_current_revision` in [HR tests](../backend/tests/test_hr.py) |
| Employment changes and project access requests | Independent review, effective date and current project authority with session revocation | `test_hr_employment_change_independent_dated_and_applied_once` and `test_hr_c_three_party_access_requests_and_session_revocation` in [HR tests](../backend/tests/test_hr.py) |
| Calendar, attendance and time reviews | Published calendar, reviewer scope, approved historical records and locked periods | [Site attendance cases](../backend/tests/test_site_attendance.py) and `test_work_calendar_requires_independent_review_and_preserves_published_rules` in [HR tests](../backend/tests/test_hr.py) |
| Leave queue, fallback and My HR | Current supervisor or valid fallback, employee linkage, decision revision, private employee projection | [Leave action cases](../backend/tests/test_hr_leave_actions.py) and [CLI route, actor and receipt cases](../backend/tests/test_garrisonctl_hr_leave_api.py) |
| Service requests, issued letters, policy replacement and offboarding | Current employee or authorized reader, versioned approval and linked account scope | `test_hr_i_policies_letters_requests_and_offboarding` and `test_policy_editions_keep_exact_versions_and_employee_receipts` in [HR tests](../backend/tests/test_hr.py). Policy replacement and preserved input also ran in [Chrome](../frontend/e2e/business-roles.e2e.ts). |
| Training and performance | Approved evidence, distinct participants, current transition and final version | `test_hr_training_completion_binds_approved_evidence_and_prevents_duplicates` and `test_hr_performance_review_participants_and_immutable_final_history` in [HR tests](../backend/tests/test_hr.py) |

The technical workspace uses the [support route handlers](../backend/app/api/v1/support.py)
and [section and tool owners](../frontend/src/pages/support/SupportShell.tsx).
Paths below are relative to `/api/v1/support`.

| Section and tool | Registered path and current authority | Local evidence boundary |
| --- | --- | --- |
| Overview and Projects & Operations, analytics | `GET /overview` and the GET routes under `/overview/` for `projects`, `workforce`, `inventory`, `suppliers`, `documents`, `finance` and `approvals` use individual `overview.*.read` capabilities. Project-scoped reads apply case and project constraints. | [Oversight tests](../backend/tests/test_support_oversight.py) exercise suppression and redaction. [Chrome](../frontend/e2e/support-identity.e2e.ts) opens the analytics deep link and loads company, workforce and finance views. |
| Projects & Operations, health and jobs | `GET /health` uses `health.read`. `GET /monitor/jobs` uses `jobs.read`. The non-sensitive inspector uses `GET /company/data-inspector/{entity_key}` with `company.data.inspect`. | [Health tests](../backend/tests/test_support_health.py) check live revocation. Chrome loads job and inspector results and checks dashboard visibility with health capability absent. |
| Projects & Operations, safe retry | `retry_safe_job` uses `POST /company/commands/plan` with `company.jobs.retry`. Execution uses the existing command proof and terminal-job checks. | [Company command tests](../backend/tests/test_support_company_admin.py) exercise the registered command. Full per-state browser coverage remains open. |
| Support & Audit, incidents and case audit | `GET /incidents/summary` uses `incidents.read`. `GET /cases/{case_id}/audit` uses live `logs.audit` and case scope. Other case, log and preview actions retain their individual capabilities and case checks. | Chrome loads incident summary. Executed case and delivery tests exercise scoped reads and reviewed exports. The exact audit operation's paired record mapping remains open. |
| Recovery, backups | `GET /monitor/backups` uses `backups.read` and reads existing receipts. Recovery status uses its separate account and case scope. | [Oversight tests](../backend/tests/test_support_oversight.py) exercise signed receipt readback. Chrome opens the recovery monitor. |
| Settings, configuration and safe settings | `GET /config/status` uses `config.read`. `GET /company/settings` accepts `config.read` or `company.settings.manage`. The `update_safe_setting` command requires the latter and its plan and passkey checks. | Company command tests and Chrome exercise current settings and the configuration monitor. |
| People & Access | `GET /company/users` and User 360 require `company.directory.read`. The profile projects action-specific account, access and session capabilities. Command planning and execution independently check their proofs and target. | Company command tests cover current director targets, and [Chrome](../frontend/e2e/support-company-control.e2e.ts) exercises capability loss on an open record. |
| Feedback inbox | `GET /feedback` and `PATCH /feedback/{feedback_id}/status` use current technical `operator.manage` authority. | [Feedback tests](../backend/tests/test_feedback.py) and Chrome exercise redacted triage. |
| Owner Security | `GET /company/owner-security` resolves the live technical operator and returns that operator's credential posture. Operator-management actions use distinct custody or registration checks. | [Identity tests](../backend/tests/test_support_identity.py) and the dedicated custody browser case exercise passkey and session boundaries. |

### Executable coverage and open cases

| Inventory measure | Intake | Candidate |
| --- | ---: | ---: |
| Named HTTP cases | 46 | 73 |
| Named non-HTTP cases | 12 | 35 |
| HTTP operations mapped to entry evidence | 540 | 540 |
| HTTP operations mapped to record or delivery evidence | 88 | 127 |
| HTTP operations mapped to explicit response statuses | 55 | 98 |
| HTTP operations with exact scenario-level outcomes | 0 | 12 |
| CLI leaves with execution evidence | 5 | 14 |
| Worker tasks with execution evidence | 5 | 22 |

The HTTP sets overlap. The 127 operations include 88 with record mappings
and 47 with delivery mappings. The 14 exact cases consist of six record
denials, four transitions, one stale revision, one concurrent write and
two protected deliveries. Their exact traces cover allowed outcomes on
12 operations and 403/404/409 outcomes on seven. The accompanying test
assertions check record relationships, persistence and relevant bytes or
fields.

There are 448 operations with entry-only mappings. These include public
and authentication entry points where a record-scope case is inapplicable,
and record-sensitive operations where individual applicability still
needs review. Existing full suites exercise more behavior than these
explicit mappings express. The list below returns the exact operations
and leaves still lacking those mappings, using the single reviewed
inventory.

```sh
python3 - <<'PY'
import json
from pathlib import Path

ledger = json.loads(Path("backend/tests/rbac_operation_cases.json").read_text())
record_or_delivery = {
    operation
    for case in ledger["cases"] if case["evidence"] in {"record", "delivery"}
    for operation in case["operations"]
}
print("HTTP operations without record or delivery evidence")
for operation in sorted(set(ledger["inventory"]["http"]) - record_or_delivery):
    print(operation)
for surface in ("cli", "worker_tasks"):
    executed = {
        entry for case in ledger["non_http_cases"]
        if case["evidence"] == "execution" and case["surface"] == surface
        for entry in case["entries"]
    }
    print(f"{surface} without an execution mapping")
    for entry in sorted(set(ledger["inventory"][surface]) - executed):
        print(entry)
PY
```

The 284 registration-only CLI leaves comprise 276 remote, four host, and
four local commands. Local command and worker timing results apply to the
disposable environment. Host-specific successful execution requiring a
production operator or live destination remains outside scope. The six
historical Docker opt-in tests use separate synthetic projects. Their
results are recorded below.

The [HR completion ledger](HR_COMPLETION_LEDGER.md) retains unresolved HR
and configuration policy decisions, including recruitment maker/checker
and restricted payroll or case authority. Finance mutations remain
blocked under `FINANCE_WRITE_FORBIDDEN`. Archive tests retain
`ARCHIVE_RECLAIM_NOT_AUTHORIZED`, signed-source checks and authorized
availability states. The [SharePoint archive and recovery guide](SHAREPOINT_ARCHIVE.md)
owns separately approved operator activation. This work used synthetic
services with controlled mail and recovery effects.

### Matched local measurements

RBAC-01-06 verified query bounds on the changed projections. The matched
ASGI runs used an Apple M4 Pro and the same pinned toolchain, with five
warm-ups and 20 samples per read. Counts include authentication and test
transaction statements. Fixtures contain 3,600 offers over 2,400
applications and eight requisitions, 100 onboarding cases and 500 tasks,
and two technical profiles accessed by independently authenticated
operators. The first technical benchmark hit the existing oversight
read limit when both profiles shared one operator. The matched runs use
25 reads per operator within the normal limit.

| Read | SQL statements, intake → candidate | Median ms, intake → candidate | p95 ms, intake → candidate |
| --- | ---: | ---: | ---: |
| Offer detail | 8 → 8 | 3.970 → 4.550 | 4.338 → 4.820 |
| Offer list, one row | 9 → 9 | 6.456 → 6.456 | 8.029 → 8.145 |
| Offer list, 100 rows | 9 → 9 | 7.970 → 8.029 | 9.155 → 9.898 |
| Onboarding detail | 9 → 10 | 3.428 → 4.105 | 3.779 → 8.210 |
| Onboarding list, one row | 11 → 11 | 3.615 → 4.184 | 3.958 → 8.328 |
| Onboarding list, 100 rows | 159 → 11 | 32.189 → 8.986 | 34.415 → 9.766 |
| Technical last-director profile | 22 → 22 | 7.340 → 7.285 | 7.610 → 7.611 |
| Technical supervisor profile | 21 → 21 | 7.017 → 7.005 | 7.348 → 7.482 |

The initial batched offer query reached a 5.260 ms detail median. The
final detail query uses a single correlated existence check by offer ID,
reducing that median to 4.550 ms. The residual 0.580 ms relative to
intake covers the new competitor eligibility check. The list uses one
aggregate for the selected applications. On the 100-row statement,
PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` measured 2.527 → 2.042 ms.
The offers scans each ran once, including the additional scan for the
aggregate. The evaluated per-offer alternative ran its competitor scan
100 times and took 28.142 ms on the full page.

The onboarding list cut its 100-row median by 72% and removed 148 SQL
statements. A single non-probation case now requires one extra read to
check employee linkage. Detail and one-row onboarding tails were slower
on these local samples. The page test verifies constant query counts
from one through 100 rows. These are disposable fixture measurements.

`node scripts/measure-startup.mjs` measured 182,166 → 182,145 gzip bytes
for the business startup closure and 88,368 → 88,360 for support.
Raw closures are 575,635 and 288,654 bytes respectively. Distribution
size was 2,661,110 → 2,661,843 bytes. The portal entry points and lazy
HR and technical profile boundaries are preserved.

### Local verification receipts

Commands ran from the owning workspace unless noted. The focused receipts
overlap with the complete selections. The first complete iteration used
tree `d2b1df63ed3454e5b6cd304c086363c00ea923c9` before the offer-detail
query adjustment.

| Check | Observed result |
| --- | --- |
| Intake six RBAC modules plus recruitment | Exit 0. 191 passed in 55.94 s. |
| Candidate `.venv/bin/python -m pytest --collect-only -q` | Exit 0. 3,247 collected. Shards select 1,180 and 2,067 nodes. Their combined set matches full collection and has no overlap after normalizing the one existing collection-time timestamp in a release-contract test ID. |
| `.venv/bin/python -m pytest -q -rs` with permissions, authorization matrix, role scope guards, RBAC operation/domain parity and action projections | Exit 0. 186 passed in 82.97 s. |
| `.venv/bin/python -m pytest -q -rs` with all 102 distinct manifest test references | Exit 0. 216 passed in 116.73 s. |
| `.venv/bin/pytest -q -rs` with recruitment, documents, photos, PDF, quotations, archive, recovery, sessions, support, HR CLI, approval boundaries, concurrency, inventory, attendance and the browser selector tests | First complete iteration, exit 0. 420 passed in 196.62 s. Final complete shards include these modules. |
| `.venv/bin/pytest -q -rs tests/test_hr_recruitment_existing_behavior.py tests/test_support_company_admin.py tests/test_analytics.py` | Final query change, exit 0. 50 passed in 16.85 s. |
| `.venv/bin/pytest -q -rs --garrison-shard 1` | Exit 0. 1,180 passed in 314.39 s. |
| `.venv/bin/pytest -q -rs --garrison-shard 2` | Exit 0. 2,061 passed, six opt-in skips in 592.55 s. The ordinary selection skipped five forward-migration cases and one maintenance ingress case. |
| `RUN_SYNTHETIC_MAINTENANCE_NGINX=1 RUN_FORWARD097_STACK=1 .venv/bin/python -m pytest -q -rs tests/test_maintenance_ingress.py tests/test_forward097_stack.py` | Exit 0. 15 passed in 183.91 s. |
| `.venv/bin/ruff check .`, `.venv/bin/mypy .` and `.venv/bin/python scripts/export_openapi.py --check` | Exit 0 each. Mypy checked 526 files. |
| `bun install --frozen-lockfile`, `bun run lint`, `bun run api:types:check`, `bun run test`, `bun run build` | Exit 0 each. Vitest ran 165 tests across 23 files. |
| `bun run test:browser --list` | Exit 0. 143 scenarios across 22 specs. The existing push selector selects all 22 for the changed schema paths. |
| `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | Exit 0. 142 passed, one custody opt-in skipped, 332.5 s. Includes HR policy replacement, file previews and focus return, guidance, denied routes and offline identity isolation. |
| `SUPPORT_CUSTODY_MODE=single_owner BROWSER_TEST_PREBUILT=true bun run test:browser --workers=1 e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action'` | Exit 0. One passed in 6.3 s using its dedicated database. |
| `docker compose --env-file .env.example -f docker-compose.prod.yml config --no-env-resolution --quiet`, `bash -n deploy/hostinger-release.sh`, navigation mirror comparison | Exit 0 each. |
| `graphify update .`, relative link verification and `git diff --check` | Exit 0 each. Graph updated. HTML output exceeded Graphify's graph-size limit. |

The deployment and CI receipts above this section belong to earlier commits.
The candidate's ordinary backend total is 3,241 passes, six opt-in skips
and zero failures. The dedicated Docker run exercised those six cases.
Celery queue and HTTPX per-request cookie deprecation warnings remain.
RBAC-01-07 verified the final implementation with these local suites.
The coverage gaps above keep RBAC-01 and RBAC-02 Partial.
This candidate has local verification evidence only.

### Rollback of this local change

Use the intake checkpoint to review or revert the scoped file changes. Roll
back each HR or technical response change with its consuming frontend and the
regenerated OpenAPI and TypeScript. The worker guard, evidence tracing and
manifest updates are separately scoped. No schema or data rollback is needed.
Offer lineage, protected files, archive state and backup receipts remain in
their existing stores.

## HR leave refresh follow-up, 2 December 2026

Local and remote `main` started at `588432049b7e99e3d4033eadcea74bc43fc6e4c7`.
The release skill and operations notes already had local edits. The checkpoint
preserved those edits before this slice. The binary diff of the two HR components,
two browser specs, browser selector and selector test has SHA-256
`3fcfb32d1ea9d35b38e8f49c3fb19070a6dedbfb4f1e7da6099eae43544c0cf5`.

The existing Chrome restoration case failed against the baseline build when a
reconnect held the fresh leave queue response. The submit button remained enabled
during that read. Review and routing controls now require a settled successful
queue read. The restoration dialog belongs to the advertised action and its
revision. An unchanged revision retains the reason during refresh. A newer
revision closes the old confirmation even if the action remains available.
The writer still validates the actor and exact revision under its lock.
[Leave panel](../frontend/src/pages/hr/HRLeavePanel.tsx) · [Chrome regression](../frontend/e2e/hr-dropdowns.e2e.ts) · [Server checks](../backend/tests/test_hr.py).

In the first broader Chrome run, the role-revocation test stopped at its setup
assertion. Its employee was outside the first page of an 81-record register.
The test now uses the directory search to find the fixture before changing the
role. It still checks that the open record disappears and the denied route makes
zero protected HR requests. [Role-revocation case](../frontend/e2e/business-roles.e2e.ts).

The backend tests used Python 3.14.7 and disposable PostgreSQL 19 at revision
`202605310122`, Redis 8.10.1 and Moto 5.2.2. These commands ran from `backend/`.
The three groups exited 0 with 687, 167 and one pass respectively, with zero
failures or skips. Pytest took 50.12, 14.53 and 1.33 seconds respectively. The
later groups emitted existing Celery deprecation warnings.

```sh
.venv/bin/python -m pytest -q -rs tests/test_browser_test_selection.py \
  tests/test_release_rollback.py tests/test_release_contract.py \
  tests/test_hr_leave_actions.py tests/test_hr_leave_accrual.py \
  tests/test_hr_restricted_permissions.py tests/test_hr_payroll_correction_boundaries.py \
  tests/test_cfg15_case_boundaries.py tests/test_permissions.py \
  tests/test_authorization_matrix.py tests/test_role_scope_guards.py
.venv/bin/python -m pytest -q -rs tests/test_hr_annual_block_basis.py \
  tests/test_hr_additional_leave_gates.py tests/test_hr_payroll_policy_validation.py \
  tests/test_hr_payroll_policy_versions.py tests/test_hr_case_scope.py \
  tests/test_hr_case_retained_boundaries.py
.venv/bin/python -m pytest -q -rs \
  tests/test_hr.py::test_leave_route_refresh_persists_current_routes_and_audit_notifications
```

From `frontend/`, Node 24.19.0 and Bun 1.4.5 passed the frozen install, lint,
API types check, build and all 165 Vitest tests. Playwright collected 144 tests
in 22 specs. The following selection ran on a freshly prepared separate browser
database and passed all 88 cases in 4.6 minutes, with zero failures or skips.
The restore test checks focus return, a preserved reason during the same-revision
read and exactly one browser write after explicit confirmation.

```sh
BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2 \
  e2e/business-roles.e2e.ts e2e/hr-data-quality.e2e.ts e2e/hr-dropdowns.e2e.ts \
  e2e/hr-leave-policy.e2e.ts e2e/role-navigation.e2e.ts \
  e2e/reliability-accessibility.e2e.ts e2e/contextual-guidance.e2e.ts
```

This slice addresses the leave confirmation refresh case within RBAC-02-04.
The remaining operation mappings and policy decisions retain their own scope.
For an application rollback, revert the two HR components together.
[Policy disposition](HR_COMPLETION_LEDGER.md#implementation-disposition).

## Engineering completion verification

Local and read-only remote `main` both resolved to
`588432049b7e99e3d4033eadcea74bc43fc6e4c7` on 2 December 2026. The private
intake checkpoint preserved the ten unstaged edits and the empty index.
The SHA-256 digests of sorted application, test, generated contract and
deployment path/content pairs are
`45aefc8ad2b7a4078b4c461b8f0a06e3ebc4c97c2937951394078b10a1802fa6` (intake)
and `ed4e77af89fa94436db816b5678cb9f1ecd778e5d03706365e8bda994e1c6592`
(earlier local candidate). Final formatting in the extracted report section
produced 128 byte-identical production build files. The tested build
content digest is
`a631d53f6003a67f0547bc1292c580ae0aa5cedb28fda9824cde36401b070520`.
The comparison verified byte equality across 188
protected paths, including role grants, the independent role fixture,
technical capabilities, navigation mirrors, locks, migrations, generated
contracts, CI workflows and release runners. The navigation mirrors also
matched each other.

The runtime and generated inventories matched the
[manifest](../backend/tests/rbac_operation_cases.json). It contains 576 HTTP
operations, 564 OpenAPI operations, 32 business routes, eight technical
sections, nine technical portal tools, 325 CLI leaves and 22 worker tasks.
The separate MCP realm counts are seven business and two technical tools.
The shared session name appears in both realms.

| Scope | Intake | Candidate |
| --- | ---: | ---: |
| HTTP case mappings | 75 | 76 |
| Non-HTTP case mappings | 38 | 38 |
| Distinct operations with entry evidence | 541 | 541 |
| Distinct operations with real-record or delivery evidence | 130 | 131 |
| Distinct operations with explicit status mapping | 101 | 102 |
| CLI leaves with execution mapping | 22 | 22 |
| Worker registrations with execution mapping | 22 | 22 |

The sets overlap. The added
`test_offboarding_register_projects_clearance_in_fixed_queries` case
checks current HR Manager reads, a filtered existing employee, the
soft-deleted employee name mask, and HTTP 403 `PERMISSION_DENIED` for a
real site-supervisor session on the same existing employee. The fixture
checks ordered clearance at one and 100 cases, fixed SQL totals and absence
of the denied name. Every one of the 114 manifest case mappings resolved to
a passed node or passed parameterized nodes in the two backend shard reports.
This accounts for executed mappings, with the full per-operation
equivalence-class matrix still partial. Unclosed areas include exact
record and revision pairs on entry-only routes, remaining valid-record CLI
leaves, per-tool MCP stale/foreign cases and per-worker retry, input and
side-effect variations. Finance writes, restricted payroll and case
permissions, and archive reclamation retain their existing denials.

### Local gates

Disposable PostgreSQL 19.0 was migrated from empty to `202605310122` in
each database. Each run used an isolated Redis instance, S3-compatible Moto
store and discarded local SMTP. The backend ran with `LOG_LEVEL=INFO` and
`LOG_PURGE_ENABLED=false`. The frontend used Node 24.19.0, Bun 1.4.5 and
Chrome 158.0.8127.108.

| Gate | Execution receipt |
| --- | --- |
| Intake focused backend and Chrome | 197 passed in 73.05 s. Chrome 34 passed in about 1.1 min. |
| Backend `.venv/bin/python -m pytest --collect-only -q` and shard collections | 3,286 nodes. Shards contain 1,879 and 1,407. The union is exact and the intersection empty after normalizing the clock-generated UTC case ID in the comparison only. |
| Backend `.venv/bin/pytest -q -rs --garrison-shard 1` and `--garrison-shard 2` | Exit 0 each. First shard 1,866 passed, 13 skipped, 315.08 s. Second shard 1,407 passed, zero skipped, 548.93 s. Total 3,273 unique ordinary passes and zero failures. |
| Focused RBAC, inventory, delivery, HR, archive, recovery and release selection | Exit 0. 681 passed in 260.35 s. These nodes overlap the complete backend execution. |
| Isolated MCP environment, `python -m pytest -q -rs tests/test_garrisonctl_mcp.py` | Exit 0. Eight passed in 4.46 s, including the stdio subprocess. Seven were skipped in the ordinary environment because the optional MCP SDK is separately pinned. |
| `RUN_SYNTHETIC_MAINTENANCE_NGINX=1 RUN_FORWARD097_STACK=1 .venv/bin/python -m pytest -q -rs tests/test_maintenance_ingress.py tests/test_forward097_stack.py` | Initial exit 1 with 14 passes and the synthetic Nginx first request failing. The single existing intake case passed on its own. The complete candidate opt-in rerun exited 0 with 15 passes in 194.78 s. Six opt-in nodes were skipped in ordinary pytest. |
| Backend Ruff, mypy and `scripts/export_openapi.py --check` | Exit 0. Mypy checked 531 source files. OpenAPI matched. |
| Frontend `bun install --frozen-lockfile`, lint, API type check, unit and production build | Exit 0 each. Vitest 165 passed across 23 files. |
| Frontend `bun run test:browser --list` and focused changed paths | 150 across 22 specs. Six focused checks passed in 8.9 s before the full run. |
| `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | Exit 0. 148 ordinary Chrome cases passed and two dedicated custody/recovery cases skipped in 5.8 min. Includes delayed HR policy publishing, PDF and image preview/focus, revised browser action guidance and offline ownership/replay. |
| Same Playwright command with the ten contract-selected spec paths | Exit 0. 101 passed and one dedicated recovery case skipped in 4.8 min. These cases overlap ordinary Chrome. |
| Dedicated `SUPPORT_CUSTODY_MODE=single_owner` Playwright invocations with `--workers=1` | Exit 0 in two separate databases. The proposing-session account action passed in 6.8 s. The sole operator backup and isolated restore flow passed in 21.1 s and exercised exact confirmation, cancellation, double click and failure status via the synthetic runner. All 150 unique collected Chrome nodes passed across ordinary and dedicated modes. |
| Production Compose config, release and recovery shell syntax, navigation comparison and diff whitespace | Exit 0 locally. |

The suite exercised authenticated local backup/restore round trips, corrupt
manifest rejection, SharePoint publish/fetch retries through a synthetic
Graph transport, and exact archive-only staging in separate cases. The
runner wrapper tests cover writer recovery, the same-set retry and an
owner-triggered backup outside the scheduled window. No single live
SharePoint or off-host recovery operation is represented by those checks.

Changed-path Prettier comparison found 15 warnings on the same files in
intake and candidate. The new report section warning was fixed without
reformatting those files. ESLint, Vitest and the generated-type check were
rerun after formatting and passed.

The matched timing and behavior evidence is in
[UI performance](UI_PERFORMANCE_BENCHMARK.md#local-engineering-completion-measurements),
[UI and accessibility](UI_UX_REFINEMENT.md#local-engineering-completion-candidate),
[PDF verification](PDF_DOCUMENTS.md#local-engineering-completion-candidate) and
[pipeline timing](OPERATIONS_AND_DEPLOYMENT.md#review-pipeline-time-on-every-release).
The local scope remains partial where the matrix exceeds the executed
scenarios. The checks used synthetic fixtures and did not activate a
business policy or perform live release, backup or restore operations.

### Release qualification follow-up

The payroll review browser regression reproduced a stale snapshot after
the PDF and snapshot requests were denied. The test replays real HTTP 403
responses from the employee fixture in the open reviewer tab. It now
checks that an unsuccessful refresh clears private amounts, controls and
record-specific guidance. The authorized retry reopens the same review.
The focused scenario passed in 25.1 seconds after the fix. The pre-fix
build failed on the visible snapshot assertion.

The existing MCP test now checks both quotation metadata tools against an
unrelated account. It also verifies that logout invalidates the session
lookup and both quotation tools for a previously authorized account.
All eight tests in the pinned MCP environment passed in 5.58 seconds.
These additions leave the existing authorization and HTTP contracts in place.
The measured production build closures were 182,198 gzip bytes for business
and 88,487 for technical, compared with 182,143 and 88,514 at intake.

## Focused engineering audit follow-up, 2 December 2026

The local intake and read-only remote main were
`8214ce5eff8c22bf620cb478ee2a515091ff54f0` on a clean worktree. The runtime
inventory still reports 576 HTTP operations, 564 OpenAPI operations, 32
business routes, eight technical sections, nine technical tools, 325 CLI
leaves and 22 worker registrations. MCP discovery exposes seven business
and two technical tools. Role and capability catalogues, the independent
role matrix, navigation mirrors, generated contracts, dependency locks,
migration lineage, and CI workflows match intake.

| Finding | Candidate evidence | Open boundary |
| --- | --- | --- |
| TASK-00 | Inspected exact local and remote intake, rebuilt its frontend separately, and recorded disposable test and candidate measurements. | Hosted checks attach to the intake SHA. |
| TASK-01 | Reflow, mobile readiness, workbook labels, and the User 360 project picker covered in Chrome. The readiness and long-project-name regressions failed before their fixes and passed afterward. | Native assistive technology and a route-by-overlay acceptance matrix. |
| TASK-02 | One workbook mutation owner, report evidence presentation and scoped history loading extracted. Existing page owns the report draft and submission lifecycle. | Other proposed extraction boundaries require separate behavioral comparisons. |
| TASK-03 | Authenticated read, write, replay, and observed stock-lock profiles on synthetic PostgreSQL. | No database optimization was justified by this workload. |
| TASK-04 | Queued IndexedDB upgrade regression, draft retention and worker upgrade replay. | The full browser/version/claim-outcome matrix remains open. |
| TASK-05 | Offer and onboarding guidance follows current server actions. The affected browser cases assert both withheld and permitted copy. | Full per-action state coverage for materials, supervisor review, quotation and payroll, and per-route layout-shift closure. |
| TASK-06 | Raster reviewed 23 authorized endpoint examples. Shared rendering capacity tested after cancellation and timeout. | Full long-text, maximum-row, and authorized-delivery stress evidence per adapter. |
| TASK-07 | MCP document metadata succeeds on an assigned project and returns `DOCUMENT_NOT_FOUND` after a real membership revocation. Stable release-test case ID gives an exact shard partition. | Per-leaf CLI, tool and worker behavior matrices and matched hosted acceleration evidence. |
| TASK-08 | Existing production baseline readback and disposable custody scenarios. | Live tenant permissions, holds, signed publication, and off-site restore acceptance. |

The PDF and release test changes exercise existing contracts. The renderer
test preserves both occupied slots until abandoned workers close their
streams. The release test names the mismatched UTC parameter explicitly.
Its assertion and dynamic fixture timestamp remain the same, and 1,880
plus 1,408 unique shard nodes now equal full collection, with no overlap.

The previous release has successful [CI](https://github.com/nirzaf/garrison-investments/actions/runs/46940155237)
and [deployment](https://github.com/nirzaf/garrison-investments/actions/runs/46943698109)
for the intake SHA. At 22:26 Qatar time, public liveness, login and readiness
returned HTTP 200 and the public worker matched that SHA. The hosted
deployment and runtime evidence applies to the intake only.

Rollback for the local runtime changes is a source revert of the report
and HR feature modules, guide steps, connection indicator and worker
change, followed by a matched frontend build. The worker changes keep the
same cache name and IndexedDB version and require no draft or evidence
migration. Continue to use the existing backup and archive policy.

The blocked offline-storage test queues a second IndexedDB upgrade behind
a tab holding the version-1 database. The intake worker stayed activating
because its pending request did not receive a blocked event. The candidate
closes late connections and completes activation with the existing storage
failure handling. The verification code remains usable, and the legacy
unowned row stays quarantined. Chrome and Firefox passed this regression.
A separate Chrome comparison used the actual intake and candidate builds.
A failed install kept the prior controller and cached shell, and recovery
with two old tabs retained one draft and uploaded its queued file once.

### Local verification

- The two `pytest -q -rs --garrison-shard` runs used the pinned MCP environment
  and independent disposable stacks at Alembic `202605310122`. Shard 1 had
  1,874 passes and six documented Docker skips. Shard 2 had 1,408 passes.
  The six skipped nodes were covered in the separate Docker opt-in command,
  which passed all 15 maintenance-ingress and forward-stack scenarios.
- The release, rollback, launch-evidence, observability, and capture-wrapper
  selection passed 319 tests. The focused authenticated CLI/MCP and browser
  selector selection passed 54 tests. These selections overlap other suites.
- Firefox 159 passed blocked-upgrade, cross-tab sign-out, and lost-response
  draft recovery. The separate Chrome custody run passed both the protected
  account action and the synthetic backup and isolated restore workflows.
- Ruff, Mypy, OpenAPI drift, frontend lint, generated API types, 165 Vitest
  tests, the production frontend build, Compose validation, Bash syntax,
  navigation mirror comparison and `git diff --check` passed. Graphify
  rebuilt the code graph.
- The final prebuilt Chrome run used `bun run test:browser --workers=2`.
  It passed 151 of 153 collected scenarios in 5.8 minutes, with the two
  intentional custody skips passed in their separate run. The worktree
  selector included all 22 browser specs.

## December 3 acceptance follow-up

The local continuation starts from `3cbf23ee3fe1ec0de3c0061607e3f4feccb1c014`.
The release candidate contains the verified engineering audit fixes plus a
test-only date repair. The first [CI run](https://github.com/nirzaf/garrison-investments/actions/runs/47023475067)
failed the HR leave baseline CLI receipt test when ledger fixture timestamps
derived from wall time moved beyond its fixed review date. The same failure
reproduced locally. Anchoring historical fixture timestamps to the review date
preserved the existing authorization, review cutoff, and replay assertions.

The corrected candidate's [push CI](https://github.com/nirzaf/garrison-investments/actions/runs/47024784247)
passed all five jobs. Its reports record 3,274 backend passes and 14 skips
(six Docker opt-ins and eight MCP cases requiring the separate locked
environment), 165 Vitest passes, and 151 Chrome passes with two custody
scenarios deferred to the separate mode. The browser selector ran all 22 specs.
The [production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/47027073890)
recorded the exact candidate and triggering CI run after live image and
readiness verification. Independent HTTPS checks at 06:23 Qatar time returned
HTTP 200 from liveness, readiness and login, with the database connected.
The login loaded the recorded frontend asset. The served service worker
matched the candidate bytes. Those hosted results apply to `3cbf23ee`.
The checks below qualify the follow-up separately.

| Acceptance area | Local evidence | Remaining acceptance |
| --- | --- | --- |
| Dashboard and contextual guidance | Delayed-summary Chrome regression and three matched mobile trials. Median unexpected initial shift fell from 0.198 to 0. The material-request guide withholds reserve, issue, and cancel when the record is concealed, final, or lacks projected actions. | Role and state coverage for the remaining guide and tooltip routes, native assistive technology and device checks. See [UI refinement](UI_UX_REFINEMENT.md) and [performance measurements](UI_PERFORMANCE_BENCHMARK.md). |
| PDF layout and delivery | Two authorized site-attendance PDFs rasterized at 110 DPI. Attendance, Overtime, and Revision remain on one line. In separate BOQ tests, membership revocation and a source change stopped delivery after the first 128 bytes at the stream producer. | Per-adapter maximum payloads and authorization boundaries, and matched endpoint load tests. See [PDF documents](PDF_DOCUMENTS.md). |
| CLI, MCP, and authorization | Pinned MCP tests exercised removal of the reissue action after offer supersession, reviewer-scoped leave actions, and recovery status after capability revocation. The browser calendar test identifies the approved attendance entry using the employee created by that scenario, including when the register displays its ID. | Remaining per-command and worker equivalence classes, repeated comparable hosted timings. |
| Recovery and storage | Existing local test fixtures and deployed recovery configuration remain applicable. | Live tenant access and hold inventory, signed publication, and off-site restore acceptance. |

The local changes require no migration or generated API change. Roll back the
dashboard behavior with its frontend build and its focused test. Roll back the
attendance PDF column widths with the associated layout assertions. Existing
retained versions, checksums, offline drafts and recovery state continue to use
their existing formats. The release skill records the fixed-date fixture lesson.

### Local follow-up checks

The backend and frontend source diff against the deployed commit has SHA-256
`9d02ab6013c457bdd7879494b1340cdd2501fb259299758449e62fb14982f91e`.
The checks used Python 3.14.7, Node 24.19.0, Bun 1.4.5, Chrome 158, and
fresh disposable PostgreSQL 19 databases migrated to `202605310122`.

- `pytest --collect-only -q` collected 3,292 backend cases. The same command
  with `--garrison-shard 1` and `--garrison-shard 2` collected 1,882 and 1,410
  unique cases. Their union equals the full collection with zero overlap.
- `pytest -q -rs --garrison-shard 1` passed 1,876 cases in 343.83s with six
  Docker opt-in skips. `pytest -q -rs --garrison-shard 2` passed 1,410 in
  523.69s. These runs used the locked MCP environment, including stdio.
  The separate `RUN_SYNTHETIC_MAINTENANCE_NGINX=1 RUN_FORWARD097_STACK=1`
  ingress and forward-stack selection passed 15 in 183.42s, including
  all six skipped nodes. Each command exited successfully.
- `bun run test` passed 165 cases. Lint, generated API types, the production
  frontend build, and the browser selector passed. The selector included
  all 22 browser specs. Standard Chrome passed 152 and skipped two custody
  cases. The dedicated single-owner Chrome run passed both, including the
  synthetic backup and isolated restore workflow.
- Firefox 159 passed 10 offline scenarios on the same production build. The
  two Chromium-specific cases use Background Sync dispatch and Chromium
  network throttling and passed in the ordinary Chrome run.
- Ruff, Mypy, OpenAPI drift, the role and navigation file comparisons,
  Compose, Bash syntax, relative links, and `git diff --check` passed.
  Graphify rebuilt the source graph. The permission, navigation, dependency,
  migration, and workflow files match the deployed commit.

## Quantity Surveyor universal project scope follow-up, 7 December 2026

The local follow-up changes the existing effective-scope rule for
`quantity_surveyor`: projects that are not soft-deleted are visible in that
role's already-authorized workflows when no membership history exists. An
active explicit membership continues to grant scope; a prior membership with
no active row remains an opt-out. The rule is evaluated from current database
state and creates no membership rows. Other roles continue to require their
existing project assignment or company-wide grant.

`ProjectService._list_project_options` now passes the shared
`accessible_project_ids` result into its bounded repository query. This keeps
the report and document selectors, their search/count/page behavior, option
detail reads, and existing report/document record checks on the same current
scope. The existing material-request selector still returns active projects
only; its real API regression verifies the QS sees unassigned active/new
projects while a revoked or deleted project and non-active lifecycle states
remain absent. Existing lifecycle action checks, report ownership, document
classification, assigned review, and `projects:read` gates are unchanged.

Implementation commit `b44848aef143e0bd4cb76eaec74172006228b0e4`, based on
`a90259aa`:

- The final focused backend selection on this candidate passed 210 tests across
  scope authorization, dashboard, analytics, the independent authorization
  matrix, business-role transitions, and RBAC operation/domain parity. This
  includes the real project-option pages and valid-record denials. Earlier
  affected-scope/inventory (14), authorization-matrix (102), and RBAC/role
  transition (45) results overlap this final selection and are not added to its
  count. The final run emitted 21 existing Celery deprecation warnings.
  The existing cross-role material request option/write parity case passed
  separately (1 passed), confirming QS active-only material options and the
  other roles' existing assignment boundaries.
- The real production-build browser scenario
  `quantity_surveyor submits daily reports via report-options without
  reports:view or projects list` passed. It uses an unassigned QS, submits a
  report, then selects the same current project in Documents without exposing
  Upload. The material-request browser scenario also submitted on an
  unassigned active project. The Site Progress Verification scenario now
  confirms that a QS can select a visible unassigned project as a filter but
  receives no review items or decision controls; a direct linked read by an
  unassigned QS remains concealed. Its old exact option-count assertion and
  “assigned project” prompt were stale after the scope change, so the UI copy
  and regression now reflect project visibility separately from assigned
  reviewer eligibility. The existing offline browser scenario
  `a revoked member cannot reopen a persisted daily report or replay its queued
  file` also passed.
- Vitest passed 166 tests and the production frontend build succeeded after the
  copy and regression updates. Ruff, Mypy, and OpenAPI drift checks passed. No
  API schema, permission grant, role matrix, navigation mirror, dependency, or
  migration changed.

Release verification for `b44848aef143e0bd4cb76eaec74172006228b0e4`:

- Exact-main push CI run [47781972729](https://github.com/nirzaf/garrison-investments/actions/runs/47781972729)
  completed successfully with all five required jobs green. The full browser
  selector ran 22 specs: 153 passed and 2 skipped, with no failed scenarios.
  Its selected-browser step took 911 seconds. The existing informational
  `bun audit` step reported four transitive development-tool advisories and
  exited nonzero under its configured `continue-on-error`; dependency and lock
  files were not changed by this candidate.
- Production deployment run [47784496031](https://github.com/nirzaf/garrison-investments/actions/runs/47784496031)
  succeeded. The Hostinger receipt states that this SHA was deployed from CI
  run `47781972729`; backend, worker, beat, Nginx, Loki, Alloy, and Grafana
  reported healthy. Public `/health` and `/health/readiness` returned HTTP 200
  with the database connected. The portal root, its referenced JavaScript and
  CSS assets, and `/sw.js` returned HTTP 200. Served asset SHA-256 values were
  `a0bb914063d244a4c97b5f4d87afc416e57bce19719955fa6c0e08e90eb9a2b7`
  (JavaScript), `6bb03988dfa806400983bf78f15c70f14657fc686c5e13cf1634a89c3900c537`
  (CSS), and `0213d451de2f9a4a74b981c439b6f004941314ebcabe7b76b104c29bf342b723`
  (service worker). No signed-in production workflow or production user data
  was used.
- For timing review, the preceding successful main CI run `47767036032` and
  this candidate both ran the same 22 browser specs with 153 passes and 2
  skips. The browser step took 972 seconds on the preceding run and 911 seconds
  here; the complete five-job wall was approximately 17m25s and 16m12s,
  respectively. This is one matched pair and does not establish a repeatable
  speed improvement.

Rollback reverts the effective-scope predicate, selector allowlist, and their
paired regressions/documentation. Existing authorization checks and retained
records remain on the same schema and formats.

## Quantity Surveyor material selectors follow-up, 7 December 2026

The material request form allowed shared locations (`project_id IS NULL`), and
its writer accepts them, but the scoped `InventoryService.list_locations()`
query filtered only by effective project IDs. A Quantity Surveyor therefore
could not see a valid shared store. The location-options endpoint now asks for
active shared locations plus project locations in the actor's existing scope;
soft-deleted locations and locations in explicitly revoked projects remain
excluded. Other service uses of the location query keep the strict project
filter, including stock PDF lookup. The inventory role grants and item cost
masking are unchanged.

The form now distinguishes loading, request failure, and an empty active option
catalogue for locations and items. It tells the user when inventory master data
needs an existing inventory manager. It does not create or activate catalogue
data or give QS inventory-management authority. Production catalogue contents
were not inspected or changed.

Verification on this local candidate:

- `test_request_project_lookup_and_write_share_active_role_and_membership_scope`
  passed against disposable PostgreSQL. It checks shared and in-scope project
  locations, a location in an explicitly revoked project, active item selection,
  and masked item cost.
- `test_quantity_surveyor_submits_material_request_for_independent_review`
  passed, preserving the current independent review workflow.
- The production-build Playwright scenario
  `a Quantity Surveyor submits an active-project request from a shared store`
  passed. It selected a shared store and item, submitted the request, then
  verified clear location/item empty-state messages.
- Vitest passed 166 tests; frontend lint, API type check and production build
  passed. Ruff, targeted Mypy, and OpenAPI drift check passed. No public API
  contract or permission catalogue changed.

The first pushed candidate `6ef96b30` passed the local focused checks but its
full CI exposed an overbroad shared-location lookup in the protected stock PDF
path: `test_inventory_stock_request_reserve_issue_and_negative_stock_block`
expected the project-scoped reader to receive the existing concealed 404 and
received 200. The service helper is now opt-in for shared locations, and only
the `/api/v1/inventory/locations` option endpoint opts in. This preserves the
material-request selector while retaining stock/PDF scope. The failed result is
retained here and is not counted as passing evidence. After narrowing, all three
focused inventory regressions passed, including the stock PDF denial; the
production-build Playwright QS request scenario also passed again. Ruff, Mypy,
OpenAPI drift, and the 259 release rollback/contract tests passed on the
narrowed local source. Exact-SHA CI/deployment results remain separate from
these local checks.

The change is isolated to the inventory location scope predicate, its API/UI
regressions, and the current behavior notes. Rollback reverts that predicate and
its paired tests and documentation; it needs no data or schema rollback.

Final source and release verification for corrected candidate
`0cf582fa82849005aaab48b8ede460b0fb4d679f`:

- Exact-main CI run [47800910992](https://github.com/nirzaf/garrison-investments/actions/runs/47800910992)
  passed all five required jobs. The two disjoint backend shards reported
  3,279 passed, 16 skipped, and zero failures. The skips were the existing local
  Docker opt-ins and MCP-specific cases whose optional `mcp` package is not in
  the general backend environment. Vitest passed 166 tests. The selected
  browser suite ran 20 tests from three inventory/project specs; all passed.
  Ruff, Mypy, OpenAPI drift, frontend lint, generated types, build, and Compose
  validation were green.
- Production run
  [47804253013](https://github.com/nirzaf/garrison-investments/actions/runs/47804253013)
  succeeded. Its host receipt states `Deployed
  0cf582fa82849005aaab48b8ede460b0fb4d679f from CI run 47800910992` and
  verified `/assets/index-OfwE823U.js`. Backend, worker, beat, Nginx, Loki,
  Alloy, and Grafana reported healthy.
- Independent public probes after that receipt returned HTTP 200 for
  `/health` (`status=ok`, database connected), `/health/readiness`
  (`status=ready`, database connected), the portal root, its referenced
  JavaScript and CSS, and `/sw.js`. No signed-in production workflow or
  production user data was used.
- Pipeline timing review: this CI run took 20m18s, with backend shard 2 taking
  20m15s. The preceding `47785486742` run took 14m41s to its last job. This is
  not a matched performance comparison and does not establish a repeatable
  regression; shard 2 is the observed critical path for follow-up timing work.

The first pushed commit `6ef96b30` had one CI failure in the existing stock PDF
scope regression; its deployment was skipped. That failure prompted the
caller-specific `include_shared` option and the regression check. This
follow-up also records the reusable release-skill rule to check every caller
when widening a domain query. It changes no application behavior.
