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

The signer currently uses a 300-second expiry and sets a no-store response directive. The local PostgreSQL and object-storage test confirmed that a previously issued URL still read the synthetic file after membership revocation, while portal metadata and new URL requests returned 404. The maximum remaining validity at revocation is five minutes. The application cannot recall bytes already downloaded. A disconnected browser needs a live access check before it restores a project-linked supervisor draft.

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

## Registered HTTP inventory

541 method/path pairs from the FastAPI application with test settings. The baseline roles column reflects direct dependency grants and excludes technical identities. Handler-specific permissions, record scope, state, revision, response projection and caller parity require the linked handler and owning service. 27 rows link to selected audited scenarios in the finding matrix above. The remaining 514 rows are unverified in this matrix. A finding link does not establish coverage of every role, scope or state.

### API root (1)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/` | [api_root](../backend/app/api/v1/router.py#L30) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

### analytics (1)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/analytics/summary` | [analytics_summary](../backend/app/api/v1/analytics.py#L18) | `get_current_user` | All business roles at the authentication boundary | F06, F07, F11 · Route, filters and scoped/financial aggregate results |

### approvals (9)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/approvals` | [list_approvals](../backend/app/api/v1/approvals.py#L26) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/approvals` | [create_approval](../backend/app/api/v1/approvals.py#L51) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/approvals/{approval_id}` | [get_approval](../backend/app/api/v1/approvals.py#L69) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/approve` | [approve](../backend/app/api/v1/approvals.py#L80) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/delegate` | [delegate](../backend/app/api/v1/approvals.py#L144) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/approvals/{approval_id}/delegates` | [list_delegation_candidates](../backend/app/api/v1/approvals.py#L126) | `reports:approve` | MD/OD/GPM/MEP | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/override` | [override](../backend/app/api/v1/approvals.py#L162) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/reject` | [reject](../backend/app/api/v1/approvals.py#L94) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/approvals/{approval_id}/return` | [return_for_correction](../backend/app/api/v1/approvals.py#L108) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |

### audit-logs (1)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/audit-logs` | [list_audit_logs](../backend/app/api/v1/audit.py#L17) | `audit:view` | MD/OD | Unverified in this matrix |

### auth (8)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `POST /api/v1/auth/change-password` | [change_password](../backend/app/api/v1/auth.py#L123) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/auth/login` | [login](../backend/app/api/v1/auth.py#L52) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `POST /api/v1/auth/logout` | [logout](../backend/app/api/v1/auth.py#L106) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `GET /api/v1/auth/me` | [me](../backend/app/api/v1/auth.py#L118) | `get_current_user` | All business roles at the authentication boundary | F14, F16 · Fresh identity, logout and retained former member account |
| `POST /api/v1/auth/password-reset/confirm` | [confirm_password_reset](../backend/app/api/v1/auth.py#L161) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `POST /api/v1/auth/password-reset/request` | [request_password_reset](../backend/app/api/v1/auth.py#L141) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `POST /api/v1/auth/refresh` | [refresh](../backend/app/api/v1/auth.py#L84) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `POST /api/v1/auth/verify-otp` | [verify_otp](../backend/app/api/v1/auth.py#L68) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

### dashboard (3)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/dashboard/anniversaries` | [upcoming_anniversaries](../backend/app/api/v1/dashboard.py#L44) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/dashboard/birthdays` | [upcoming_birthdays](../backend/app/api/v1/dashboard.py#L31) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/dashboard/summary` | [dashboard_summary](../backend/app/api/v1/dashboard.py#L18) | `get_current_user` | All business roles at the authentication boundary | F04 · Assigned totals and limited creator summary |

### documents (9)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/documents` | [list_documents](../backend/app/api/v1/documents.py#L52) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | Unverified in this matrix |
| `POST /api/v1/documents` | [upload_document](../backend/app/api/v1/documents.py#L78) | `documents:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/documents/project-options` | [list_document_project_options](../backend/app/api/v1/documents.py#L36) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}` | [get_document](../backend/app/api/v1/documents.py#L114) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | Unverified in this matrix |
| `PATCH /api/v1/documents/{document_id}/classification` | [classify_document](../backend/app/api/v1/documents.py#L208) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}/download` | [get_document_download_url](../backend/app/api/v1/documents.py#L187) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | Unverified in this matrix |
| `GET /api/v1/documents/{document_id}/versions` | [list_document_versions](../backend/app/api/v1/documents.py#L156) | `documents:view` | MD/OD/GPM/MEP/QS/SSS/SS/HRE/AE | Unverified in this matrix |
| `POST /api/v1/documents/{document_id}/versions` | [upload_document_version](../backend/app/api/v1/documents.py#L126) | `documents:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/documents/{document_id}/versions/{version_id}/approve` | [approve_document_version](../backend/app/api/v1/documents.py#L168) | `documents:manage` | MD/OD | Unverified in this matrix |

### export (3)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/export/management-summary` | [export_management_summary](../backend/app/api/v1/analytics.py#L94) | `get_current_user` | All business roles at the authentication boundary | F06, F07, F11 · Scoped PDF results and business role eligibility |
| `GET /api/v1/export/material-usage` | [export_material_usage](../backend/app/api/v1/analytics.py#L68) | `get_current_user` | All business roles at the authentication boundary | F06, F07, F11 · Inventory eligibility and scoped XLSX projection |
| `GET /api/v1/export/project-progress` | [export_project_progress](../backend/app/api/v1/analytics.py#L40) | `get_current_user` | All business roles at the authentication boundary | F06, F07, F11 · Project filter eligibility and scoped XLSX projection |

### feedback (1)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `POST /api/v1/feedback` | [submit_feedback](../backend/app/api/v1/feedback.py#L10) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |

### finance (11)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/finance/invoices` | [list_invoices](../backend/app/api/v1/finance.py#L59) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `POST /api/v1/finance/invoices` | [create_invoice](../backend/app/api/v1/finance.py#L82) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `GET /api/v1/finance/invoices/{invoice_id}` | [get_invoice](../backend/app/api/v1/finance.py#L93) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `PATCH /api/v1/finance/invoices/{invoice_id}` | [update_invoice](../backend/app/api/v1/finance.py#L104) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `GET /api/v1/finance/invoices/{invoice_id}/attachment` | [get_invoice_attachment_url](../backend/app/api/v1/finance.py#L132) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `POST /api/v1/finance/invoices/{invoice_id}/attachment` | [upload_invoice_attachment](../backend/app/api/v1/finance.py#L116) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `POST /api/v1/finance/invoices/{invoice_id}/payments` | [create_payment](../backend/app/api/v1/finance.py#L144) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `GET /api/v1/finance/policy` | [effective_business_policy](../backend/app/api/v1/finance.py#L30) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/finance/policy/reconciliation` | [currency_reconciliation](../backend/app/api/v1/finance.py#L35) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/finance/projects/{project_id}/budget-summary` | [budget_summary](../backend/app/api/v1/finance.py#L159) | `financial:view` | MD/OD/GPM | Unverified in this matrix |
| `GET /api/v1/finance/supplier-options` | [list_supplier_options](../backend/app/api/v1/finance.py#L42) | `financial:view` | MD/OD/GPM | Unverified in this matrix |

### hr (286)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/hr/access-requests` | [list_access_requests](../backend/app/api/v1/hr.py#L1413) | `dependency` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/access-requests` | [create_access_request](../backend/app/api/v1/hr.py#L1425) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/access-requests/{request_id}/decision` | [decide_access_request](../backend/app/api/v1/hr.py#L1437) | `dependency` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/advances` | [list_advances](../backend/app/api/v1/hr.py#L3325) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/advances` | [submit_advance](../backend/app/api/v1/hr.py#L3341) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/advances/{advance_id}` | [read_advance](../backend/app/api/v1/hr.py#L3353) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/decision` | [decide_advance](../backend/app/api/v1/hr.py#L3361) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/disburse` | [disburse_advance](../backend/app/api/v1/hr.py#L3373) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/advances/{advance_id}/repayments` | [recover_advance](../backend/app/api/v1/hr.py#L3385) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/applications` | [list_applications](../backend/app/api/v1/hr.py#L1580) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/applications` | [create_application](../backend/app/api/v1/hr.py#L1603) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}` | [get_application](../backend/app/api/v1/hr.py#L1630) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/activity` | [list_application_activity](../backend/app/api/v1/hr.py#L1640) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/correspondence` | [list_candidate_correspondence](../backend/app/api/v1/hr.py#L1666) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/applications/{application_id}/correspondence` | [draft_candidate_correspondence](../backend/app/api/v1/hr.py#L1681) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/applications/{application_id}/correspondence/{draft_id}` | [get_candidate_correspondence](../backend/app/api/v1/hr.py#L1697) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/applications/{application_id}/correspondence/{draft_id}/decision` | [decide_candidate_correspondence](../backend/app/api/v1/hr.py#L1712) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/applications/{application_id}/stage` | [update_application_stage](../backend/app/api/v1/hr.py#L1617) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/attendance` | [list_attendance](../backend/app/api/v1/hr.py#L2166) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance` | [record_attendance](../backend/app/api/v1/hr.py#L2182) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/attendance/corrections` | [list_attendance_corrections](../backend/app/api/v1/hr.py#L2236) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance/corrections` | [create_attendance_correction](../backend/app/api/v1/hr.py#L2248) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/attendance/corrections/{correction_id}` | [read_attendance_correction](../backend/app/api/v1/hr.py#L2260) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance/corrections/{correction_id}/decision` | [decide_attendance_correction](../backend/app/api/v1/hr.py#L2270) | `hr:attendance:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance/imports/apply` | [apply_attendance_import](../backend/app/api/v1/hr.py#L2217) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance/imports/preview` | [preview_attendance_import](../backend/app/api/v1/hr.py#L2207) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/attendance/{entry_id}` | [read_attendance_entry](../backend/app/api/v1/hr.py#L2284) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/attendance/{entry_id}/decision` | [decide_attendance_entry](../backend/app/api/v1/hr.py#L2196) | `hr:attendance:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/benefits/assignments` | [list_employee_benefits](../backend/app/api/v1/hr.py#L3295) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/benefits/assignments` | [create_employee_benefit](../backend/app/api/v1/hr.py#L3309) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/benefits/types` | [list_benefit_types](../backend/app/api/v1/hr.py#L3261) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/benefits/types` | [create_benefit_type](../backend/app/api/v1/hr.py#L3272) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/benefits/types/{benefit_type_id}/approve` | [approve_benefit_policy](../backend/app/api/v1/hr.py#L3286) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/calendars` | [list_calendars](../backend/app/api/v1/hr.py#L2026) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/calendars` | [create_calendar](../backend/app/api/v1/hr.py#L2034) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/calendars/{calendar_id}` | [update_calendar](../backend/app/api/v1/hr.py#L2042) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/calendars/{calendar_id}/decision` | [decide_calendar](../backend/app/api/v1/hr.py#L2053) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/candidate-correspondence/templates` | [list_candidate_letter_templates](../backend/app/api/v1/hr.py#L1655) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/candidates` | [list_candidates](../backend/app/api/v1/hr.py#L1545) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/candidates` | [create_candidate](../backend/app/api/v1/hr.py#L1572) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/candidates/{candidate_id}` | [get_candidate](../backend/app/api/v1/hr.py#L1564) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/cases` | [list_hr_cases](../backend/app/api/v1/hr.py#L3961) | `hr:cases:restricted` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/cases` | [create_hr_case](../backend/app/api/v1/hr.py#L3974) | `hr:cases:restricted` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/cases/{case_id}` | [get_hr_case](../backend/app/api/v1/hr.py#L3982) | `hr:cases:restricted` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/cases/{case_id}/close` | [close_hr_case](../backend/app/api/v1/hr.py#L3996) | `hr:cases:restricted` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/certifications` | [list_certifications](../backend/app/api/v1/hr.py#L3239) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/certifications` | [create_certification](../backend/app/api/v1/hr.py#L3251) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/compensation` | [create_compensation](../backend/app/api/v1/hr.py#L3486) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/compensation/{employee_id}` | [list_compensation](../backend/app/api/v1/hr.py#L3470) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/compensation/{term_id}/decision` | [decide_compensation](../backend/app/api/v1/hr.py#L3499) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/compliance/expiring` | [list_expiring_compliance](../backend/app/api/v1/hr.py#L2014) | `hr:compliance:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/departments` | [list_departments](../backend/app/api/v1/hr.py#L1069) | `hr:employees:read` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/departments` | [create_department](../backend/app/api/v1/hr.py#L1077) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/departments/{department_id}` | [update_department](../backend/app/api/v1/hr.py#L1085) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/documents` | [list_hr_documents](../backend/app/api/v1/hr.py#L1905) | `hr:documents:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/documents` | [upload_hr_document](../backend/app/api/v1/hr.py#L1930) | `hr:documents:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/documents/{document_id}` | [get_hr_document](../backend/app/api/v1/hr.py#L1962) | `hr:documents:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/documents/{document_id}/download` | [download_hr_document](../backend/app/api/v1/hr.py#L2000) | `hr:documents:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/documents/{document_id}/versions` | [upload_hr_document_version](../backend/app/api/v1/hr.py#L1970) | `hr:documents:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/documents/{document_id}/versions/{version_number}/decision` | [decide_hr_document_version](../backend/app/api/v1/hr.py#L1985) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employee-data-quality` | [list_employee_data_quality_issues](../backend/app/api/v1/hr.py#L1336) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees` | [list_employees](../backend/app/api/v1/hr.py#L1183) | `hr:employees:read` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees` | [create_employee](../backend/app/api/v1/hr.py#L1203) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}` | [get_employee](../backend/app/api/v1/hr.py#L1212) | `hr:employees:read` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/employees/{employee_id}` | [update_employee](../backend/app/api/v1/hr.py#L1219) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-changes` | [list_employment_changes](../backend/app/api/v1/hr.py#L1229) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes` | [propose_employment_change](../backend/app/api/v1/hr.py#L1252) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}` | [get_employment_change](../backend/app/api/v1/hr.py#L1267) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}/apply` | [apply_employment_change](../backend/app/api/v1/hr.py#L1295) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/employment-changes/{change_id}/decision` | [decide_employment_change](../backend/app/api/v1/hr.py#L1278) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/employment-periods` | [get_employment_periods](../backend/app/api/v1/hr.py#L1348) | `hr:employees:read` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/history` | [get_employee_history](../backend/app/api/v1/hr.py#L1364) | `hr:employees:read` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/letters` | [list_employee_letters](../backend/app/api/v1/hr.py#L2763) | `hr:requests:process` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/letters/{letter_id}` | [get_employee_letter](../backend/app/api/v1/hr.py#L2777) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/letters/{letter_id}/decision` | [decide_letter](../backend/app/api/v1/hr.py#L2784) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/link-account` | [link_employee_account](../backend/app/api/v1/hr.py#L1400) | `users:manage` | MD/OD | Unverified in this matrix |
| `PUT /api/v1/hr/employees/{employee_id}/manager-review` | [set_employee_manager_review](../backend/app/api/v1/hr.py#L1306) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employees/{employee_id}/private` | [get_employee_private](../backend/app/api/v1/hr.py#L1374) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `PUT /api/v1/hr/employees/{employee_id}/private` | [upsert_employee_private](../backend/app/api/v1/hr.py#L1388) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/project-assignment-requests` | [request_project_assignment](../backend/app/api/v1/hr.py#L1153) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/employees/{employee_id}/status` | [transition_employee_status](../backend/app/api/v1/hr.py#L1316) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employment-changes/due` | [list_due_employment_changes](../backend/app/api/v1/hr.py#L1242) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/employment-periods/missing-start` | [list_employment_periods_missing_start](../backend/app/api/v1/hr.py#L1326) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/goals` | [list_goals](../backend/app/api/v1/hr.py#L3018) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/goals` | [create_goal](../backend/app/api/v1/hr.py#L3028) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/goals/{goal_id}` | [update_goal](../backend/app/api/v1/hr.py#L3036) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/holidays` | [list_holidays](../backend/app/api/v1/hr.py#L2128) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/holidays` | [create_holiday](../backend/app/api/v1/hr.py#L2138) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/imports/workbook-apply` | [apply_hr_workbook](../backend/app/api/v1/hr.py#L1487) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/imports/workbook-preview` | [preview_hr_workbook](../backend/app/api/v1/hr.py#L1448) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/interviews` | [list_interviews](../backend/app/api/v1/hr.py#L1730) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/interviews` | [create_interview](../backend/app/api/v1/hr.py#L1757) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/interviews/interviewer-options` | [list_interviewer_options](../backend/app/api/v1/hr.py#L1742) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/interviews/{interview_id}` | [update_interview](../backend/app/api/v1/hr.py#L1765) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/apply` | [apply_leave_accrual](../backend/app/api/v1/hr.py#L2479) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/catch-up/apply` | [apply_leave_accrual_catch_up](../backend/app/api/v1/hr.py#L2495) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/catch-up/preview` | [preview_leave_accrual_catch_up](../backend/app/api/v1/hr.py#L2488) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/accrual/preview` | [preview_leave_accrual](../backend/app/api/v1/hr.py#L2448) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/balances/{employee_id}` | [get_employee_leave_balances](../backend/app/api/v1/hr.py#L2428) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/date-evidence/candidates` | [find_legacy_leave_dates](../backend/app/api/v1/hr.py#L2633) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/employees/{employee_id}/units` | [quote_employee_leave_units](../backend/app/api/v1/hr.py#L2520) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/entitlement-baseline/apply` | [apply_leave_entitlement_baseline](../backend/app/api/v1/hr.py#L2467) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/entitlement-baseline/preview` | [preview_leave_entitlement_baseline](../backend/app/api/v1/hr.py#L2455) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/ledger` | [adjust_leave_ledger](../backend/app/api/v1/hr.py#L2438) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/policies` | [list_leave_policies](../backend/app/api/v1/hr.py#L2410) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/policies` | [create_leave_policy](../backend/app/api/v1/hr.py#L2418) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/policies/{policy_id}` | [get_leave_policy](../backend/app/api/v1/hr.py#L2395) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/policies/{policy_id}/decision` | [decide_leave_policy](../backend/app/api/v1/hr.py#L2402) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests` | [list_leave_requests](../backend/app/api/v1/hr.py#L2531) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests` | [create_leave_request](../backend/app/api/v1/hr.py#L2550) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{leave_request_id}/decision` | [get_leave_decision_state](../backend/app/api/v1/hr.py#L2562) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/decision` | [decide_leave_request](../backend/app/api/v1/hr.py#L2588) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/fallback` | [route_leave_request_to_hr_fallback](../backend/app/api/v1/hr.py#L2601) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{leave_request_id}/route-refresh` | [refresh_leave_request_route](../backend/app/api/v1/hr.py#L2617) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{request_id}/date-evidence` | [read_legacy_leave_dates](../backend/app/api/v1/hr.py#L2652) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{request_id}/date-evidence` | [propose_legacy_leave_dates](../backend/app/api/v1/hr.py#L2665) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/requests/{request_id}/date-evidence/{proposal_id}` | [show_legacy_leave_date_proposal](../backend/app/api/v1/hr.py#L2677) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/requests/{request_id}/date-evidence/{proposal_id}/decision` | [decide_legacy_leave_dates](../backend/app/api/v1/hr.py#L2692) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/rollover/apply` | [apply_leave_rollover](../backend/app/api/v1/hr.py#L2511) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/rollover/preview` | [preview_leave_rollover](../backend/app/api/v1/hr.py#L2504) | `hr:leave:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/leave/types` | [list_leave_types](../backend/app/api/v1/hr.py#L2379) | `hr:leave:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/leave/types` | [create_leave_type](../backend/app/api/v1/hr.py#L2387) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/letter-templates` | [list_letter_templates](../backend/app/api/v1/hr.py#L2729) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/letter-templates` | [create_letter_template](../backend/app/api/v1/hr.py#L2739) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/letters/drafts` | [draft_letter](../backend/app/api/v1/hr.py#L2756) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/letters/render` | [render_letter](../backend/app/api/v1/hr.py#L2749) | `hr:requests:process` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/manager-account-review` | [review_manager_accounts](../backend/app/api/v1/hr.py#L1170) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/me` | [get_my_hr_profile](../backend/app/api/v1/hr.py#L593) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PATCH /api/v1/hr/me` | [update_my_hr_profile](../backend/app/api/v1/hr.py#L601) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/attendance` | [list_my_attendance](../backend/app/api/v1/hr.py#L921) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/attendance/corrections` | [request_my_attendance_correction](../backend/app/api/v1/hr.py#L938) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/documents` | [list_my_hr_documents](../backend/app/api/v1/hr.py#L955) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/documents/{document_id}/download` | [download_my_hr_document](../backend/app/api/v1/hr.py#L964) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-balances` | [get_my_leave_balances](../backend/app/api/v1/hr.py#L838) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-requests` | [list_my_leave_requests](../backend/app/api/v1/hr.py#L860) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-requests` | [submit_my_leave_request](../backend/app/api/v1/hr.py#L873) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-requests/{request_id}/cancel` | [cancel_my_leave_request](../backend/app/api/v1/hr.py#L901) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PUT /api/v1/hr/me/leave-requests/{request_id}/submission` | [resubmit_my_leave_request](../backend/app/api/v1/hr.py#L888) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-reviews` | [get_my_leave_reviews](../backend/app/api/v1/hr.py#L703) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/leave-reviews/{request_id}/decision` | [decide_my_leave_review](../backend/app/api/v1/hr.py#L717) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-types` | [list_my_leave_types](../backend/app/api/v1/hr.py#L652) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/leave-units` | [quote_my_leave_units](../backend/app/api/v1/hr.py#L849) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/letters` | [list_my_letters](../backend/app/api/v1/hr.py#L2795) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/letters/{letter_id}` | [get_my_letter](../backend/app/api/v1/hr.py#L2805) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/manager-reviews` | [get_my_manager_reviews](../backend/app/api/v1/hr.py#L692) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/manager-reviews/{kind}/{request_id}` | [recommend_direct_report_request](../backend/app/api/v1/hr.py#L734) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/overtime` | [get_my_overtime](../backend/app/api/v1/hr.py#L802) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/overtime` | [create_my_overtime](../backend/app/api/v1/hr.py#L818) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/payslips` | [list_my_payslips](../backend/app/api/v1/hr.py#L633) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/payslips/{run_id}` | [get_my_payslip](../backend/app/api/v1/hr.py#L644) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/policies` | [list_my_policies](../backend/app/api/v1/hr.py#L972) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/policies/{policy_id}/acknowledge` | [acknowledge_hr_policy](../backend/app/api/v1/hr.py#L988) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/policies/{policy_id}/download` | [download_my_policy](../backend/app/api/v1/hr.py#L980) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/reimbursements` | [list_my_reimbursements](../backend/app/api/v1/hr.py#L1038) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/me/reimbursements` | [create_my_reimbursement](../backend/app/api/v1/hr.py#L1051) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/me/requests` | [list_my_service_requests](../backend/app/api/v1/hr.py#L1000) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/requests` | [create_my_service_request](../backend/app/api/v1/hr.py#L1012) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/requests/{req_id}/reopen` | [reopen_my_service_request](../backend/app/api/v1/hr.py#L1025) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/timesheets` | [get_my_timesheets](../backend/app/api/v1/hr.py#L752) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/me/timesheets` | [create_my_timesheet](../backend/app/api/v1/hr.py#L766) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PUT /api/v1/hr/me/timesheets/{timesheet_id}/submission` | [resubmit_my_timesheet](../backend/app/api/v1/hr.py#L787) | `require_self_time_submission`, `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/training` | [get_my_training](../backend/app/api/v1/hr.py#L623) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/training/requirements` | [get_my_training_requirements](../backend/app/api/v1/hr.py#L612) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/me/workflow-options` | [get_my_workflow_options](../backend/app/api/v1/hr.py#L678) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/offboarding` | [list_offboarding_cases](../backend/app/api/v1/hr.py#L2882) | `hr:offboarding:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offboarding` | [initiate_offboarding](../backend/app/api/v1/hr.py#L2909) | `hr:offboarding:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/offboarding/steps/{step_id}` | [update_clearance_step](../backend/app/api/v1/hr.py#L2918) | `hr:offboarding:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/complete` | [complete_offboarding](../backend/app/api/v1/hr.py#L3005) | `hr:offboarding:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/offboarding/{case_id}/custody` | [get_offboarding_custody](../backend/app/api/v1/hr.py#L2928) | `dependency` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/custody` | [post_offboarding_custody](../backend/app/api/v1/hr.py#L2952) | `dependency` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/offboarding/{case_id}/settlement` | [get_separation_settlement](../backend/app/api/v1/hr.py#L2965) | `dependency` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/settlement` | [propose_offboarding_settlement](../backend/app/api/v1/hr.py#L2982) | `users:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/hr/offboarding/{case_id}/settlement/{event_id}/review` | [review_offboarding_settlement](../backend/app/api/v1/hr.py#L2990) | `users:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/hr/offers` | [list_offers](../backend/app/api/v1/hr.py#L1776) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offers` | [create_offer](../backend/app/api/v1/hr.py#L1804) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/offers/{offer_id}` | [get_offer](../backend/app/api/v1/hr.py#L1791) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offers/{offer_id}/convert` | [convert_offer](../backend/app/api/v1/hr.py#L1838) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offers/{offer_id}/decision` | [decide_offer](../backend/app/api/v1/hr.py#L1812) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/offers/{offer_id}/document` | [download_offer_document](../backend/app/api/v1/hr.py#L1796) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/offers/{offer_id}/reissue` | [reissue_offer](../backend/app/api/v1/hr.py#L1823) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/onboarding` | [list_onboarding](../backend/app/api/v1/hr.py#L1848) | `hr:onboarding:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/onboarding` | [create_onboarding](../backend/app/api/v1/hr.py#L1873) | `hr:onboarding:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/onboarding/tasks/{task_id}` | [update_onboarding_task](../backend/app/api/v1/hr.py#L1882) | `hr:onboarding:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/onboarding/{case_id}` | [get_onboarding_case](../backend/app/api/v1/hr.py#L1865) | `hr:onboarding:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/onboarding/{case_id}/probation-review` | [record_probation_review](../backend/app/api/v1/hr.py#L1892) | `hr:employees:sensitive` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/org-chart` | [get_org_chart](../backend/app/api/v1/hr.py#L1123) | `hr:employees:read` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/overtime` | [list_overtime_requests](../backend/app/api/v1/hr.py#L2333) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/overtime` | [create_overtime_request](../backend/app/api/v1/hr.py#L2345) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/overtime/{overtime_id}` | [read_overtime](../backend/app/api/v1/hr.py#L2355) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/overtime/{overtime_id}/decision` | [decide_overtime_request](../backend/app/api/v1/hr.py#L2365) | `hr:attendance:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/payroll/periods` | [list_payroll_periods](../backend/app/api/v1/hr.py#L3569) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods` | [create_payroll_period](../backend/app/api/v1/hr.py#L3579) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/leave-inputs.csv` | [download_payroll_leave_inputs](../backend/app/api/v1/hr.py#L3650) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/leave-inputs/preview` | [preview_payroll_leave_inputs](../backend/app/api/v1/hr.py#L3634) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/time-inputs.csv` | [download_payroll_time_inputs](../backend/app/api/v1/hr.py#L3605) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/periods/{period_id}/time-inputs/preview` | [preview_payroll_time_inputs](../backend/app/api/v1/hr.py#L3589) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/policies` | [list_payroll_policies](../backend/app/api/v1/hr.py#L3511) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/policies` | [create_payroll_policy](../backend/app/api/v1/hr.py#L3521) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/policies/{policy_id}` | [get_payroll_policy](../backend/app/api/v1/hr.py#L3531) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/payroll/policies/{policy_id}/approve` | [approve_payroll_policy](../backend/app/api/v1/hr.py#L3556) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `PUT /api/v1/hr/payroll/policies/{policy_id}/draft` | [update_payroll_policy_draft](../backend/app/api/v1/hr.py#L3545) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs` | [list_payroll_runs](../backend/app/api/v1/hr.py#L3679) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs` | [create_payroll_run](../backend/app/api/v1/hr.py#L3687) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}` | [read_payroll_run](../backend/app/api/v1/hr.py#L3697) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/adjustments` | [list_run_adjustments](../backend/app/api/v1/hr.py#L3704) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/adjustments` | [propose_run_adjustment](../backend/app/api/v1/hr.py#L3712) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/adjustments/{adjustment_id}/decision` | [decide_run_adjustment](../backend/app/api/v1/hr.py#L3724) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/approve` | [approve_payroll_run](../backend/app/api/v1/hr.py#L3784) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/calculate` | [calculate_payroll_run](../backend/app/api/v1/hr.py#L3740) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/close` | [close_run_period](../backend/app/api/v1/hr.py#L3842) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections` | [get_run_payroll_corrections](../backend/app/api/v1/hr.py#L3854) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections` | [propose_run_payroll_correction](../backend/app/api/v1/hr.py#L3872) | `hr:payroll:prepare` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections/{correction_id}` | [show_run_payroll_correction](../backend/app/api/v1/hr.py#L3888) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/lines/{line_id}/corrections/{correction_id}/decision` | [decide_run_payroll_correction](../backend/app/api/v1/hr.py#L3904) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/payment-export` | [download_run_payment_export](../backend/app/api/v1/hr.py#L3815) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/payment-export` | [register_run_payment_export](../backend/app/api/v1/hr.py#L3807) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/payment-export/preview` | [preview_run_payment_export](../backend/app/api/v1/hr.py#L3800) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/publish-payslips` | [publish_run_payslips](../backend/app/api/v1/hr.py#L3792) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements` | [get_payroll_settlement_summary](../backend/app/api/v1/hr.py#L3834) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements/events` | [get_payroll_settlement_events](../backend/app/api/v1/hr.py#L3921) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/payroll/runs/{run_id}/settlements/events` | [add_payroll_settlement_event](../backend/app/api/v1/hr.py#L3952) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/settlements/events/{event_id}` | [get_payroll_settlement_event](../backend/app/api/v1/hr.py#L3942) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/snapshot` | [get_payroll_snapshot](../backend/app/api/v1/hr.py#L3753) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/payroll/runs/{run_id}/snapshot/sources/{source}` | [download_frozen_payroll_source](../backend/app/api/v1/hr.py#L3761) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/performance/reviews` | [list_participant_reviews](../backend/app/api/v1/hr.py#L3082) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/performance/reviews/{review_id}` | [get_participant_review](../backend/app/api/v1/hr.py#L3094) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/performance/reviews/{review_id}/actions` | [act_on_performance_review](../backend/app/api/v1/hr.py#L3105) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/policies` | [list_policies](../backend/app/api/v1/hr.py#L2711) | `hr:employees:read` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/policies` | [create_policy](../backend/app/api/v1/hr.py#L2719) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/positions` | [list_positions](../backend/app/api/v1/hr.py#L1096) | `hr:employees:read` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/positions` | [create_position](../backend/app/api/v1/hr.py#L1104) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/positions/{position_id}` | [update_position](../backend/app/api/v1/hr.py#L1112) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/project-assignment-options` | [project_assignment_options](../backend/app/api/v1/hr.py#L1128) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/project-assignment-requests` | [my_project_assignment_requests](../backend/app/api/v1/hr.py#L1141) | `hr:employees:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements` | [list_reimbursements](../backend/app/api/v1/hr.py#L3397) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/reimbursements` | [create_reimbursement](../backend/app/api/v1/hr.py#L3415) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements/{claim_id}` | [get_reimbursement](../backend/app/api/v1/hr.py#L3434) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/hr/reimbursements/{claim_id}/decision` | [decide_reimbursement](../backend/app/api/v1/hr.py#L3446) | `hr:payroll:approve` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/reimbursements/{claim_id}/payable` | [get_reimbursement_payable](../backend/app/api/v1/hr.py#L3459) | `hr:payroll:sensitive` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/hr/reports/sites` | [list_report_sites](../backend/app/api/v1/hr.py#L4015) | `hr:reports:view` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/reports/summary` | [get_hr_summary_report](../backend/app/api/v1/hr.py#L4008) | `hr:reports:view` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/reports/summary.{output_format}` | [export_hr_summary](../backend/app/api/v1/hr.py#L4025) | `hr:reports:view` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/requests` | [list_service_requests](../backend/app/api/v1/hr.py#L2812) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/requests` | [create_service_request](../backend/app/api/v1/hr.py#L2832) | `hr:requests:process` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/requests/assignees` | [list_service_request_assignees](../backend/app/api/v1/hr.py#L2842) | `hr:requests:process` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/requests/{req_id}` | [get_service_request](../backend/app/api/v1/hr.py#L2849) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/requests/{req_id}/assign` | [assign_service_request](../backend/app/api/v1/hr.py#L2857) | `hr:requests:process` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/requests/{req_id}/resolve` | [resolve_service_request](../backend/app/api/v1/hr.py#L2868) | `hr:requests:process` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/requisitions` | [list_requisitions](../backend/app/api/v1/hr.py#L1497) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/requisitions` | [create_requisition](../backend/app/api/v1/hr.py#L1524) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/requisitions/{requisition_id}` | [get_requisition](../backend/app/api/v1/hr.py#L1514) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/requisitions/{requisition_id}/decision` | [decide_requisition](../backend/app/api/v1/hr.py#L1534) | `hr:recruitment:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/review-cycles` | [list_review_cycles](../backend/app/api/v1/hr.py#L3044) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/review-cycles` | [create_review_cycle](../backend/app/api/v1/hr.py#L3054) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/reviews` | [list_reviews](../backend/app/api/v1/hr.py#L3064) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/reviews` | [create_review](../backend/app/api/v1/hr.py#L3074) | `hr:performance:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/roster` | [list_roster](../backend/app/api/v1/hr.py#L2074) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/roster` | [create_roster_allocation](../backend/app/api/v1/hr.py#L2107) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/roster/{allocation_id}` | [read_roster_allocation](../backend/app/api/v1/hr.py#L2098) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/roster/{allocation_id}/cancel` | [cancel_roster_allocation](../backend/app/api/v1/hr.py#L2117) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/schedule` | [get_work_schedule](../backend/app/api/v1/hr.py#L2064) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/shifts` | [list_shifts](../backend/app/api/v1/hr.py#L2146) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/shifts` | [create_shift](../backend/app/api/v1/hr.py#L2158) | `hr:policy:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/site-attendance` | [list_site_attendance](../backend/app/api/v1/hr.py#L4096) | `get_current_user` | All business roles at the authentication boundary | F10 · Existing supervisor and reviewer reads |
| `POST /api/v1/hr/site-attendance` | [submit_site_attendance](../backend/app/api/v1/hr.py#L4116) | `get_current_user` | All business roles at the authentication boundary | F10 · Active and historical attendance submission |
| `GET /api/v1/hr/site-attendance/completeness` | [site_attendance_completeness](../backend/app/api/v1/hr.py#L4082) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/site-attendance/project-options` | [site_attendance_project_options](../backend/app/api/v1/hr.py#L4068) | `get_current_user` | All business roles at the authentication boundary | F10 · Normal and historical submit eligibility |
| `GET /api/v1/hr/site-attendance/workers` | [list_site_attendance_workers](../backend/app/api/v1/hr.py#L4051) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/site-attendance/{entry_id}/correction` | [correct_site_attendance](../backend/app/api/v1/hr.py#L4134) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/hr/site-attendance/{entry_id}/decision` | [review_site_attendance](../backend/app/api/v1/hr.py#L4127) | `get_current_user` | All business roles at the authentication boundary | F10 · Existing eligible engineer and HR review |
| `GET /api/v1/hr/site-attendance/{entry_id}/history` | [site_attendance_history](../backend/app/api/v1/hr.py#L4141) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/hr/timesheets` | [list_timesheets](../backend/app/api/v1/hr.py#L2294) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/timesheets` | [create_timesheet](../backend/app/api/v1/hr.py#L2306) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/timesheets/{timesheet_id}` | [read_timesheet](../backend/app/api/v1/hr.py#L2314) | `hr:attendance:record` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/timesheets/{timesheet_id}/decision` | [decide_timesheet](../backend/app/api/v1/hr.py#L2322) | `hr:attendance:approve` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/training/courses` | [list_training_courses](../backend/app/api/v1/hr.py#L3163) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/training/courses` | [create_training_course](../backend/app/api/v1/hr.py#L3173) | `hr:training:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/training/enrollments` | [list_training_enrollments](../backend/app/api/v1/hr.py#L3183) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/training/enrollments` | [create_training_enrollment](../backend/app/api/v1/hr.py#L3195) | `hr:training:manage` | HRM | Unverified in this matrix |
| `PATCH /api/v1/hr/training/enrollments/{enrollment_id}` | [update_training_enrollment](../backend/app/api/v1/hr.py#L3207) | `hr:training:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/training/enrollments/{enrollment_id}/completion` | [get_training_completion](../backend/app/api/v1/hr.py#L3218) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/training/enrollments/{enrollment_id}/completion` | [verify_training_completion](../backend/app/api/v1/hr.py#L3227) | `hr:training:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/training/requirements` | [get_training_rules](../backend/app/api/v1/hr.py#L3117) | `hr:training:manage` | HRM | Unverified in this matrix |
| `POST /api/v1/hr/training/requirements` | [create_training_rule](../backend/app/api/v1/hr.py#L3127) | `hr:training:manage` | HRM | Unverified in this matrix |
| `GET /api/v1/hr/training/requirements/employees/{employee_id}` | [get_employee_training_requirements](../backend/app/api/v1/hr.py#L3146) | `hr:training:manage` | HRM | Unverified in this matrix |
| `DELETE /api/v1/hr/training/requirements/{rule_id}` | [remove_training_rule](../backend/app/api/v1/hr.py#L3136) | `hr:training:manage` | HRM | Unverified in this matrix |

### imports (6)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/imports/batches` | [list_import_batches](../backend/app/api/v1/imports.py#L69) | `users:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/imports/batches/{batch_id}` | [get_batch_status](../backend/app/api/v1/imports.py#L46) | `users:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/imports/templates/{template_type}` | [download_template](../backend/app/api/v1/imports.py#L29) | `users:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/preview` | [preview_import](../backend/app/api/v1/imports.py#L95) | `users:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/run` | [run_import](../backend/app/api/v1/imports.py#L109) | `users:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/imports/{template_type}/run-async` | [run_import_async_endpoint](../backend/app/api/v1/imports.py#L131) | `users:manage` | MD/OD | Unverified in this matrix |

### inventory (30)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/inventory/assets` | [list_assets](../backend/app/api/v1/inventory.py#L193) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/assets` | [create_asset](../backend/app/api/v1/inventory.py#L199) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/inventory/items` | [list_items](../backend/app/api/v1/inventory.py#L147) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/items` | [create_item](../backend/app/api/v1/inventory.py#L163) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/inventory/items/{item_id}` | [get_item](../backend/app/api/v1/inventory.py#L173) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/items/{item_id}/stock` | [list_item_stock](../backend/app/api/v1/inventory.py#L183) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/locations` | [list_locations](../backend/app/api/v1/inventory.py#L129) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/locations` | [create_location](../backend/app/api/v1/inventory.py#L137) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/inventory/low-stock` | [low_stock](../backend/app/api/v1/inventory.py#L245) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/movements` | [list_movements](../backend/app/api/v1/inventory.py#L209) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/movements` | [create_movement](../backend/app/api/v1/inventory.py#L232) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/inventory/registrations` | [list_inventory_registrations](../backend/app/api/v1/inventory.py#L474) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/registrations` | [create_inventory_registration](../backend/app/api/v1/inventory.py#L501) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/correction` | [correct_inventory_registration](../backend/app/api/v1/inventory.py#L569) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/registrations/{registration_id}/correction-assets` | [list_registration_correction_assets](../backend/app/api/v1/inventory.py#L541) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/decision` | [decide_inventory_registration](../backend/app/api/v1/inventory.py#L528) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/registrations/{registration_id}/history` | [inventory_registration_history](../backend/app/api/v1/inventory.py#L491) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/registrations/{registration_id}/submit` | [submit_inventory_registration](../backend/app/api/v1/inventory.py#L513) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/request-projects` | [list_material_request_projects](../backend/app/api/v1/inventory.py#L401) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | QS · Project options and write scope agree |
| `GET /api/v1/inventory/requests` | [list_material_requests](../backend/app/api/v1/inventory.py#L251) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/requests` | [create_material_request](../backend/app/api/v1/inventory.py#L267) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | QS · Assigned creation, independent review and masked pricing |
| `POST /api/v1/inventory/requests/drafts` | [create_material_request_draft](../backend/app/api/v1/inventory.py#L279) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `PUT /api/v1/inventory/requests/drafts/{draft_id}` | [save_material_request_draft](../backend/app/api/v1/inventory.py#L291) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/requests/drafts/{draft_id}/submit-correction` | [submit_material_correction_draft](../backend/app/api/v1/inventory.py#L299) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/cancel` | [cancel_material_request](../backend/app/api/v1/inventory.py#L464) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/issue` | [issue_material_request](../backend/app/api/v1/inventory.py#L435) | `require_material_processor` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/replacement` | [replace_material_request_remainder](../backend/app/api/v1/inventory.py#L327) | `inventory:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/reserve` | [reserve_material_request](../backend/app/api/v1/inventory.py#L417) | `require_material_processor` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/inventory/requests/{request_id}/resubmit` | [resubmit_material_request](../backend/app/api/v1/inventory.py#L314) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |
| `GET /api/v1/inventory/requests/{request_id}/submissions` | [material_submission_history](../backend/app/api/v1/inventory.py#L344) | `inventory:view` | MD/OD/GPM/MEP/QS/SSS/SS/AE | Unverified in this matrix |

### log-events (2)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/log-events` | [list_log_events](../backend/app/api/v1/logs.py#L27) | `audit:view` | MD/OD | Unverified in this matrix |
| `GET /api/v1/log-events/stream` | [stream_log_events](../backend/app/api/v1/logs.py#L104) | `get_bearer_token` | Handler-specific | Unverified in this matrix |

### notifications (6)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/notifications` | [list_notifications](../backend/app/api/v1/notifications.py#L16) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/notifications/mark-all-read` | [mark_all_read](../backend/app/api/v1/notifications.py#L84) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/notifications/unread-count` | [unread_count](../backend/app/api/v1/notifications.py#L39) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/mute` | [mute_notification](../backend/app/api/v1/notifications.py#L56) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/read` | [mark_read](../backend/app/api/v1/notifications.py#L46) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PATCH /api/v1/notifications/{notification_id}/unmute` | [unmute_notification](../backend/app/api/v1/notifications.py#L70) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |

### photos (8)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/photos` | [list_files](../backend/app/api/v1/photos.py#L155) | `get_current_user` | All business roles at the authentication boundary | F05, F12 · Supervisor-update attachments and recent-feed authorization |
| `POST /api/v1/photos/upload` | [upload_files](../backend/app/api/v1/photos.py#L33) | `reports:submit` | MD/OD/GPM/MEP/QS/SSS/SS | F05 · Existing evidence replay denied after revocation |
| `DELETE /api/v1/photos/{photo_id}` | [delete_file](../backend/app/api/v1/photos.py#L274) | `reports:submit` | MD/OD/GPM/MEP/QS/SSS/SS | F05 · Revoked supervisor evidence write denied |
| `GET /api/v1/photos/{photo_id}` | [get_file](../backend/app/api/v1/photos.py#L218) | `get_current_user` | All business roles at the authentication boundary | F05 · Revoked supervisor evidence metadata concealed |
| `PATCH /api/v1/photos/{photo_id}/classification` | [classify_photo](../backend/app/api/v1/photos.py#L254) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/photos/{photo_id}/download` | [get_file_download_url](../backend/app/api/v1/photos.py#L230) | `get_current_user` | All business roles at the authentication boundary | F05 · New URLs denied after membership revocation |
| `POST /api/v1/photos/{photo_id}/recover` | [recover_file](../backend/app/api/v1/photos.py#L284) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/photos/{photo_id}/thumbnail` | [get_thumbnail_url](../backend/app/api/v1/photos.py#L242) | `get_current_user` | All business roles at the authentication boundary | F05 · New thumbnail URLs denied after membership revocation |

### projects (13)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/projects` | [list_projects](../backend/app/api/v1/projects.py#L77) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | F04 · Creator summaries and membership scope |
| `POST /api/v1/projects` | [create_project](../backend/app/api/v1/projects.py#L113) | `projects:manage` | MD/OD/GPM/MEP | F03 · Interactive status and role boundaries |
| `GET /api/v1/projects/{project_id}` | [get_project](../backend/app/api/v1/projects.py#L123) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | F04, F08, F09, F14 · Assigned detail, revoked scope, finalized and team projection |
| `PATCH /api/v1/projects/{project_id}` | [update_project](../backend/app/api/v1/projects.py#L163) | `projects:manage` | MD/OD/GPM/MEP | F01, F08 · Operational update, budget redaction, stale and finalized writes |
| `POST /api/v1/projects/{project_id}/boq-items` | [create_project_boq_item](../backend/app/api/v1/projects.py#L148) | `projects:manage` | MD/OD/GPM/MEP | Unverified in this matrix |
| `GET /api/v1/projects/{project_id}/hr-assignment-requests` | [project_assignment_requests](../backend/app/api/v1/projects.py#L184) | `projects:manage` | MD/OD/GPM/MEP | Unverified in this matrix |
| `POST /api/v1/projects/{project_id}/hr-assignment-requests/{request_id}/decision` | [decide_project_assignment](../backend/app/api/v1/projects.py#L197) | `projects:manage` | MD/OD/GPM/MEP | F09 · Reviewed, independent, exact HR request |
| `GET /api/v1/projects/{project_id}/members` | [list_project_members](../backend/app/api/v1/projects.py#L174) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | F02 · Director team read and post-removal refresh |
| `POST /api/v1/projects/{project_id}/members` | [assign_project_member](../backend/app/api/v1/projects.py#L211) | `projects:manage` | MD/OD/GPM/MEP | F09 · Manual director grant and project manager denial |
| `DELETE /api/v1/projects/{project_id}/members/{user_id}` | [revoke_project_member](../backend/app/api/v1/projects.py#L227) | `projects:manage` | MD/OD/GPM/MEP | F02, F09 · Manual director revocation, revision and audit |
| `POST /api/v1/projects/{project_id}/tasks` | [create_project_task](../backend/app/api/v1/projects.py#L262) | `projects:manage` | MD/OD/GPM/MEP | Unverified in this matrix |
| `PATCH /api/v1/projects/{project_id}/tasks/{task_id}` | [update_project_task](../backend/app/api/v1/projects.py#L277) | `projects:manage` | MD/OD/GPM/MEP | Unverified in this matrix |
| `GET /api/v1/projects/{project_id}/timeline` | [get_project_timeline](../backend/app/api/v1/projects.py#L243) | `projects:read` | MD/OD/GPM/MEP/SSS/SS | Unverified in this matrix |

### quotations (7)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/quotations` | [list_quotations](../backend/app/api/v1/quotations.py#L149) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/quotations` | [create_quotation](../backend/app/api/v1/quotations.py#L185) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}` | [get_quotation](../backend/app/api/v1/quotations.py#L177) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `PATCH /api/v1/quotations/{quotation_id}` | [update_quotation](../backend/app/api/v1/quotations.py#L206) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/quotations/{quotation_id}/attachment` | [attach_quotation_pdf](../backend/app/api/v1/quotations.py#L218) | `quotations:manage`, `get_current_user` | GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}/download` | [download_quotation](../backend/app/api/v1/quotations.py#L247) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/quotations/{quotation_id}/preview` | [preview_quotation](../backend/app/api/v1/quotations.py#L255) | `quotations:view`, `get_current_user` | MD/OD/GPM/MEP; All business roles at the authentication boundary | Unverified in this matrix |

### reports (11)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/reports` | [list_reports](../backend/app/api/v1/reports.py#L44) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/reports` | [create_report](../backend/app/api/v1/reports.py#L66) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/reports/project-options` | [list_report_project_options](../backend/app/api/v1/reports.py#L28) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/reports/{report_id}` | [get_report](../backend/app/api/v1/reports.py#L98) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PUT /api/v1/reports/{report_id}` | [update_report](../backend/app/api/v1/reports.py#L136) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/approve` | [approve_report](../backend/app/api/v1/reports.py#L157) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/override` | [override_report](../backend/app/api/v1/reports.py#L188) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/reports/{report_id}/pdf` | [download_report_pdf](../backend/app/api/v1/reports.py#L108) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/reject` | [reject_report](../backend/app/api/v1/reports.py#L173) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/reports/{report_id}/submit` | [submit_report](../backend/app/api/v1/reports.py#L147) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/reports/{report_id}/supervisor-updates` | [list_report_supervisor_updates](../backend/app/api/v1/reports.py#L128) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |

### super-admin (4)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `POST /api/v1/super-admin/auth/login` | [login](../backend/app/api/v1/super_admin.py#L49) | `require_portal_host` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/super-admin/auth/logout` | [logout](../backend/app/api/v1/super_admin.py#L69) | `require_portal_host`, `portal_token` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/super-admin/auth/verify-otp` | [verify_otp](../backend/app/api/v1/super_admin.py#L59) | `require_portal_host` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/super-admin/overview` | [read_overview](../backend/app/api/v1/super_admin.py#L78) | `require_portal_host`, `portal_token` | Handler-specific | Unverified in this matrix |

### supervisor-updates (7)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/supervisor-updates` | [list_supervisor_updates](../backend/app/api/v1/supervisor_updates.py#L23) | `get_current_user` | All business roles at the authentication boundary | F05 · Project-scoped list and deleted-project concealment |
| `POST /api/v1/supervisor-updates` | [create_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L50) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `PUT /api/v1/supervisor-updates/{update_id}` | [update_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L125) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/correction` | [correct_verified_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L60) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/review` | [review_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L91) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `GET /api/v1/supervisor-updates/{update_id}/submissions` | [supervisor_submission_history](../backend/app/api/v1/supervisor_updates.py#L103) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |
| `POST /api/v1/supervisor-updates/{update_id}/submit` | [submit_supervisor_update](../backend/app/api/v1/supervisor_updates.py#L77) | `get_current_user` | All business roles at the authentication boundary | Unverified in this matrix |

### suppliers (6)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/suppliers` | [list_suppliers](../backend/app/api/v1/suppliers.py#L25) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |
| `POST /api/v1/suppliers` | [create_supplier](../backend/app/api/v1/suppliers.py#L48) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |
| `DELETE /api/v1/suppliers/{supplier_id}` | [deactivate_supplier](../backend/app/api/v1/suppliers.py#L103) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |
| `PATCH /api/v1/suppliers/{supplier_id}` | [update_supplier](../backend/app/api/v1/suppliers.py#L58) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |
| `GET /api/v1/suppliers/{supplier_id}/tds-document` | [get_tds_document_url](../backend/app/api/v1/suppliers.py#L91) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |
| `POST /api/v1/suppliers/{supplier_id}/tds-document` | [upload_tds_document](../backend/app/api/v1/suppliers.py#L69) | `suppliers:manage` | MD/OD/GPM/MEP/QS/AE | Unverified in this matrix |

### support (91)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `POST /api/v1/support/auth/cli-proof/options` | [cli_proof_options](../backend/app/api/v1/support.py#L441) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/start` | [start_cli_proof](../backend/app/api/v1/support.py#L430) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/submit` | [submit_cli_proof](../backend/app/api/v1/support.py#L456) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli-proof/take` | [take_cli_proof](../backend/app/api/v1/support.py#L462) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/options` | [cli_login_options](../backend/app/api/v1/support.py#L400) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/start` | [start_cli_login](../backend/app/api/v1/support.py#L392) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/cli/verify` | [verify_cli_login](../backend/app/api/v1/support.py#L411) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/logout` | [logout](../backend/app/api/v1/support.py#L595) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/auth/mode` | [login_mode](../backend/app/api/v1/support.py#L316) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/options` | [login_options](../backend/app/api/v1/support.py#L331) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/request-otp` | [request_login_otp](../backend/app/api/v1/support.py#L321) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/verify` | [verify_login](../backend/app/api/v1/support.py#L340) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/auth/verify-otp` | [verify_login_otp](../backend/app/api/v1/support.py#L376) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases` | [list_cases](../backend/app/api/v1/support.py#L690) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases` | [create_case](../backend/app/api/v1/support.py#L678) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}` | [read_case](../backend/app/api/v1/support.py#L702) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions` | [propose_business_action](../backend/app/api/v1/support.py#L1120) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/account-actions/{action_id}/recovery-status` | [support_recovery_status](../backend/app/api/v1/support.py#L1193) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions/{action_id}/{stage}` | [decide_business_action](../backend/app/api/v1/support.py#L1168) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/account-actions/{action_id}/{stage}/options` | [business_action_options](../backend/app/api/v1/support.py#L1138) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/accounts` | [support_case_account](../backend/app/api/v1/support.py#L1066) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/accounts/search` | [search_support_case_account](../backend/app/api/v1/support.py#L1085) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/accounts/{user_id}` | [support_account](../backend/app/api/v1/support.py#L1075) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions` | [propose_case_action](../backend/app/api/v1/support.py#L1009) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions/{action_id}/apply` | [apply_case_action](../backend/app/api/v1/support.py#L1047) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/actions/{action_id}/options` | [case_action_options](../backend/app/api/v1/support.py#L1027) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/audit` | [support_case_audit](../backend/app/api/v1/support.py#L1205) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports` | [propose_evidence_export](../backend/app/api/v1/support.py#L502) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/download` | [download_evidence_export](../backend/app/api/v1/support.py#L546) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/review` | [review_evidence_export](../backend/app/api/v1/support.py#L531) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/exports/{export_id}/{stage}/options` | [evidence_export_options](../backend/app/api/v1/support.py#L512) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/logs` | [get_case_logs](../backend/app/api/v1/support.py#L490) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/logs/stream` | [stream_case_logs](../backend/app/api/v1/support.py#L568) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/cases/{case_id}/timeline` | [support_case_timeline](../backend/app/api/v1/support.py#L1095) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/cases/{case_id}/transitions` | [transition_case](../backend/app/api/v1/support.py#L709) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/company/commands/plan` | [plan_company_admin_command](../backend/app/api/v1/support.py#L1561) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/commands/{command_id}` | [read_company_admin_command](../backend/app/api/v1/support.py#L1622) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/company/commands/{command_id}/execute` | [execute_company_admin_command](../backend/app/api/v1/support.py#L1601) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/company/commands/{command_id}/proof/options` | [company_admin_command_proof_options](../backend/app/api/v1/support.py#L1581) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/context` | [support_company_context](../backend/app/api/v1/support.py#L1466) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/data-inspector/entities` | [support_company_data_inspector_catalog](../backend/app/api/v1/support.py#L1649) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/data-inspector/{entity_key}` | [support_company_data_inspector_query](../backend/app/api/v1/support.py#L1661) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/owner-security` | [support_company_owner_security](../backend/app/api/v1/support.py#L1640) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/settings` | [support_company_safe_settings](../backend/app/api/v1/support.py#L1631) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/users` | [support_company_users](../backend/app/api/v1/support.py#L1475) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}` | [support_company_user_profile](../backend/app/api/v1/support.py#L1497) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/access` | [support_company_user_access](../backend/app/api/v1/support.py#L1506) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/activity` | [support_company_user_activity](../backend/app/api/v1/support.py#L1531) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/company/users/{user_id}/diagnose-case` | [support_company_user_diagnose_case](../backend/app/api/v1/support.py#L1540) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/company/users/{user_id}/sessions` | [support_company_user_sessions](../backend/app/api/v1/support.py#L1522) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/config/status` | [support_config_status](../backend/app/api/v1/support.py#L1438) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes` | [propose_grant_change](../backend/app/api/v1/support.py#L747) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes/{change_id}/{stage}` | [decide_grant_change](../backend/app/api/v1/support.py#L792) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/grant-changes/{change_id}/{stage}/options` | [grant_change_options](../backend/app/api/v1/support.py#L768) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations` | [propose_registration](../backend/app/api/v1/support.py#L834) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}` | [decide_registration](../backend/app/api/v1/support.py#L875) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}/options` | [registration_proof_options](../backend/app/api/v1/support.py#L853) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions` | [propose_suspension](../backend/app/api/v1/support.py#L622) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions/{suspension_id}/{stage}` | [decide_suspension](../backend/app/api/v1/support.py#L656) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/custody/suspensions/{suspension_id}/{stage}/options` | [suspension_options](../backend/app/api/v1/support.py#L637) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/feedback` | [support_feedback_inbox](../backend/app/api/v1/support.py#L1686) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `PATCH /api/v1/support/feedback/{feedback_id}/status` | [support_feedback_status](../backend/app/api/v1/support.py#L1703) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/health` | [support_health](../backend/app/api/v1/support.py#L998) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/incidents/summary` | [support_incidents_summary](../backend/app/api/v1/support.py#L1447) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/me` | [read_me](../backend/app/api/v1/support.py#L473) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/monitor/backups` | [support_backups_monitor](../backend/app/api/v1/support.py#L1429) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/monitor/jobs` | [support_jobs_monitor](../backend/app/api/v1/support.py#L1418) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview` | [support_company_overview](../backend/app/api/v1/support.py#L1321) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/approvals` | [support_approvals_overview](../backend/app/api/v1/support.py#L1398) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/documents` | [support_documents_overview](../backend/app/api/v1/support.py#L1380) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/finance` | [support_finance_overview](../backend/app/api/v1/support.py#L1389) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/inventory` | [support_inventory_overview](../backend/app/api/v1/support.py#L1355) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/projects` | [support_projects_overview](../backend/app/api/v1/support.py#L1330) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/suppliers` | [support_suppliers_overview](../backend/app/api/v1/support.py#L1371) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/overview/workforce` | [support_workforce_overview](../backend/app/api/v1/support.py#L1346) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/policy/explain` | [support_policy_explain](../backend/app/api/v1/support.py#L1407) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `DELETE /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/portal-preview/{view_id}` | [read_portal_preview](../backend/app/api/v1/support.py#L1269) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `PATCH /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `PUT /api/v1/support/portal-preview/{view_id}` | [refuse_portal_preview_mutation](../backend/app/api/v1/support.py#L1282) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/portal-preview/{view_id}/end` | [end_portal_preview](../backend/app/api/v1/support.py#L1298) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/registration/options` | [passkey_registration_options](../backend/app/api/v1/support.py#L975) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/registration/status` | [registration_status](../backend/app/api/v1/support.py#L967) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/registration/verify` | [register_passkey](../backend/app/api/v1/support.py#L986) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `POST /api/v1/support/views/{view_id}/end` | [end_permission_view](../backend/app/api/v1/support.py#L1310) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/navigation` | [support_navigation](../backend/app/api/v1/support.py#L1240) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/permission-explanation` | [support_permission_view](../backend/app/api/v1/support.py#L1217) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/project-detail-summary` | [support_project_detail](../backend/app/api/v1/support.py#L1258) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/project-list` | [support_project_list](../backend/app/api/v1/support.py#L1249) | `require_support_ingress` | Handler-specific | Unverified in this matrix |
| `GET /api/v1/support/views/{view_id}/projection/request-summary` | [support_request_summary](../backend/app/api/v1/support.py#L1231) | `require_support_ingress` | Handler-specific | Unverified in this matrix |

### users (7)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /api/v1/users` | [list_users](../backend/app/api/v1/users.py#L34) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | Unverified in this matrix |
| `POST /api/v1/users` | [create_user](../backend/app/api/v1/users.py#L59) | `users:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/users/roles` | [list_user_roles](../backend/app/api/v1/users.py#L69) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | Unverified in this matrix |
| `DELETE /api/v1/users/{user_id}` | [deactivate_user](../backend/app/api/v1/users.py#L104) | `users:manage` | MD/OD | Unverified in this matrix |
| `GET /api/v1/users/{user_id}` | [get_user](../backend/app/api/v1/users.py#L84) | `users:read` | MD/OD/GPM/MEP/QS/SSS/SS/HRM/HRE/AE | Unverified in this matrix |
| `PATCH /api/v1/users/{user_id}` | [update_user](../backend/app/api/v1/users.py#L93) | `users:manage` | MD/OD | Unverified in this matrix |
| `POST /api/v1/users/{user_id}/reset-password` | [admin_reset_password](../backend/app/api/v1/users.py#L117) | `users:manage` | MD/OD | Unverified in this matrix |

### docs (4)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /docs` | [swagger_ui_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1138) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `HEAD /docs` | [swagger_ui_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1138) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `GET /docs/oauth2-redirect` | [swagger_ui_redirect](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1156) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `HEAD /docs/oauth2-redirect` | [swagger_ui_redirect](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1156) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

### health (2)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /health` | [health](../backend/app/main.py#L316) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `GET /health/readiness` | [readiness](../backend/app/main.py#L325) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

### openapi.json (2)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /openapi.json` | [openapi](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1123) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `HEAD /openapi.json` | [openapi](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1123) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

### redoc (2)

| Method and path | Handler | Direct guard | Baseline roles | Action parity |
| --- | --- | --- | --- | --- |
| `GET /redoc` | [redoc_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1166) | Handler or framework boundary | Handler-specific | Unverified in this matrix |
| `HEAD /redoc` | [redoc_html](../backend/.venv/lib/python3.14/site-packages/fastapi/applications.py#L1166) | Handler or framework boundary | Handler-specific | Unverified in this matrix |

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
