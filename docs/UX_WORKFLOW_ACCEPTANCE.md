# Workflow reliability acceptance

Local implementation based on `main` at `0e6722e9dded7b29d3c2aba7261400cbed641eb1`, which includes audited revision `01003724`. No hosted CI, deployment, employee or physical-device acceptance is claimed.

| Finding | Status | Evidence and remaining work |
| --- | --- | --- |
| P0-01 | Partial | [Coverage inventory](FORM_PERSISTENCE_COVERAGE.md). Application and service worker upgrade fresh/v1/v2/v3 databases to v4. [Chrome storage tests](../frontend/e2e/form-draft-storage.e2e.ts) exercise owner purge, preserved legacy rows, competing revisions, stale acknowledgment and delayed writes after discard. [Project setup](../frontend/e2e/project-setup.e2e.ts) exercises independent drafts, intermediate BOQ input and retry after a committed response is lost across reload. Other adapters, complete inventory, centralized resume view, generic attachment UX and coverage enforcement remain open. |
| P0-02, P1-07 | Unverified | Project and material selector acceptance not completed. |
| P1-01, P1-05 | Unverified | No claim of business-clock or readiness acceptance from existing date recovery tests. |
| P1-03, P1-04, P1-02 | Unverified | Pending-work index, notification lifecycle and My Work. |
| P1-08, P1-14, P1-16 | Unverified | Register filters and section-driven inventory loading. |
| P1-09, P1-10, P1-06 | Unverified | Roster, payroll selection and source-to-report composition. |
| P1-11, P1-12, P1-13, P1-15 | Unverified | Evidence, imports, complete exports and period analytics. |
| P2-01 through P2-07 | Unverified | Connected workflows and form reuse. |
| UX-ACCEPT | Unverified | Full viewport, accessibility, measured performance, export and task-completion matrix outstanding. |

## Verification and rollback

Baseline: `cd frontend && bun run test src/api/offlineQueue.test.ts` (18 passed). The initial integration test could not start without PostgreSQL. Subsequent runs used a separate disposable Compose project and synthetic browser-test database. Run the following from the frontend directory with the [documented fixture prerequisites](../README.md#verification):

```bash
bun run lint && bun run api:types:check && bun run test && bun run build
BROWSER_TEST_PREBUILT=true BROWSER_TEST_PYTHON="$PWD/../backend/.venv/bin/python" bun run test:browser --workers=2 e2e/form-draft-storage.e2e.ts e2e/project-setup.e2e.ts e2e/offline-isolation.e2e.ts e2e/supervisor-draft.e2e.ts
```

Final local result: frontend lint, generated API type check and production build exited 0; **200 unit tests** and **37 focused Chrome tests** passed with no skips. The browser runs exercised actual IndexedDB in Chrome and the project-creation flow against the disposable API. The full browser suite and a before/after performance comparison were not run.

To roll back the project-form integration, remove its UI wiring but keep **both** IndexedDB openers compatible with version 4 and retain the owner-purge path. Do not delete or downgrade the database. This change adds no server schema, business mutation endpoint or generic background replay.
