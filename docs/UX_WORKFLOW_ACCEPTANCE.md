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

## Usability follow-up

This change narrows some open findings. It does not claim full acceptance for any row above.

| Finding | Change | Evidence | Still open |
| --- | --- | --- | --- |
| P1-02, P0-01 resume view | The dashboard's My Work list shows open approvals (overdue first), site updates returned to the supervisor, unread alerts that link to a step, and drafts kept on this device with a link to resume. Each source loads on its own; a failed source is named, so the list is never read as "nothing to do". `/projects?create=1` reopens a saved project draft. | [myWork.test.ts](../frontend/src/pages/dashboard/myWork.test.ts), [localWork.test.ts](../frontend/src/api/localWork.test.ts) | Server-side pending-work index, daily reports awaiting approval in the list, a full drafts workspace. |
| P1-08 | Material request register filters: search by request number, project code or project name; status (open, closed or one status); urgency. Rows show project, urgency, required date and plain status text. A project name filters the register to that project. | `test_material_request_register_filters_by_project_status_urgency_and_number`, [materialRequestRegister.test.ts](../frontend/src/pages/inventory/materialRequestRegister.test.ts) | Date range filter, saved views. |
| P0-02, P1-07 | Daily report and site update forms show a "Find project" box for long lists and ask the server for matches beyond the first 100 options. | [projectOptionSearch.test.ts](../frontend/src/pages/reports/projectOptionSearch.test.ts) | Searchable material item picker. |
| Past-dated reports | Engineers can date a report before today if they say why (at least 10 characters). The reason field appears under the date, approvers and report history show a Late badge with the reason, and the PDF export lists it. A draft submitted on a later day asks for the reason first. Business decision by Fazrin, Dec 12 2026. | `test_past_dated_report_needs_a_late_reason_and_keeps_it`, `test_draft_submitted_on_a_later_day_asks_for_a_reason_first`, [dailyReportForm.test.ts](../frontend/src/pages/reports/dailyReportForm.test.ts) | A limit on how far back a report may be dated. |
| Dashboard layout | The dashboard opens with a greeting and today's date, then "Action needed" (overdue first, five items, View all), then three role-specific numbers. Approvers see Waiting on you and Overdue from the approval inbox (new `approvals_waiting` and `approvals_overdue` summary fields). Quick create offers up to four named buttons and stays at the bottom of the screen on phones. Other counts sit under a closed "Site status" section; Approved reports and Confirmed inventory registrations are gone. Recent activity lines link to the report and say who acted and when (new `recent_activity_items`). Birthdays and anniversaries sit in one small strip at the bottom. | [dashboardLayout.test.ts](../frontend/src/pages/dashboard/dashboardLayout.test.ts), `test_role_scope_guards`, `test_dashboard`; browser tests updated, not run | Activity links for records other than daily reports; count-to-list parity. |
| Stock check on daily reports | Material rows suggest stocked items for the project and warn, without blocking, when a quantity is above what the store shows. | [materialCheck.test.ts](../frontend/src/pages/reports/materialCheck.test.ts) | Server-side reservation at submit. |
| Approvals | Plain status words, "1–20 of N" page ranges, a waiting count on the Approvals menu item, and a remembered collapsed sidebar. | [approvalLabels.test.ts](../frontend/src/pages/approvals/approvalLabels.test.ts), [sidebarPreference.test.ts](../frontend/src/components/layout/sidebarPreference.test.ts) | Bulk approve. |
| Notifications | All/Unread toggle and a type filter, kept in the address so links can open a filtered view. | `test_notification_list_filters_by_unread_and_category` | Mark-all-read per filter. |
| Long lists | Daily report history, the users list and import history page with true totals. | `test_import_history_pages_with_true_total` | Saved page size. |

## Verification and rollback

Baseline: `cd frontend && bun run test src/api/offlineQueue.test.ts` (18 passed). The initial integration test could not start without PostgreSQL. Subsequent runs used a separate disposable Compose project and synthetic browser-test database. Run the following from the frontend directory with the [documented fixture prerequisites](../README.md#verification):

```bash
bun run lint && bun run api:types:check && bun run test && bun run build
BROWSER_TEST_PREBUILT=true BROWSER_TEST_PYTHON="$PWD/../backend/.venv/bin/python" bun run test:browser --workers=2 e2e/form-draft-storage.e2e.ts e2e/project-setup.e2e.ts e2e/offline-isolation.e2e.ts e2e/supervisor-draft.e2e.ts
```

Final local result: frontend lint, generated API type check and production build exited 0; **200 unit tests** and **37 focused Chrome tests** passed with no skips. The browser runs exercised actual IndexedDB in Chrome and the project-creation flow against the disposable API. The full browser suite and a before/after performance comparison were not run.

To roll back the project-form integration, remove its UI wiring but keep **both** IndexedDB openers compatible with version 4 and retain the owner-purge path. Do not delete or downgrade the database. This change adds no server schema, business mutation endpoint or generic background replay.
