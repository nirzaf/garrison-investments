# Garrisons UI and workflow refinement

## Business PDF actions

Preview and Download appear beside the currently authorized source document.
The controls make a request only after user activation and show progress,
cancel, and safe recovery feedback. A prepared preview uses a temporary
browser URL. Closing it or losing access releases that URL.

The quotation composer keeps item inputs in memory. It requires a matching
preview and explicit confirmation before saving a new version. A register
filter refresh keeps the selected source and composition intact while the
composer checks the record through the existing detail route.
[Business PDFs](PDF_DOCUMENTS.md)

## Unified errors and guided workflows

Project setup and editing use normalized API errors with field-level feedback and a
keyboard-focusable summary. Correcting an input clears only that input’s issue.
Operational managers receive guidance for the fields they are authorized to edit.
When a project save may have reached the server, **Retry project save** uses the
original payload and key. A key conflict gives a project-register reconciliation
step. A revision conflict requires reviewing the current saved project before
explicitly saving again.

Workflow notices cover project finalization, daily report entry, material
request review and processing, site attendance, and the read-only finance
workspace. These notices describe prerequisites and existing stages. Available
controls continue to use the current workflow’s permissions and record actions.

The HR workspace keeps tab, selection, and mutations in the route. Directory
and leave presentation are feature-local, and the core data loader cancels
obsolete reads. The daily report form keeps its single local draft and sync
lifecycle. After project access is revoked, the user sees generic unavailable
guidance and the offline workflow can still identify and remove the affected
project’s protected draft and queued files.

Document Library downloads show received progress where size is known, an
indeterminate progress bar otherwise, and a cancel action. Protected content
stops after 30 seconds without new bytes or after 600 seconds in total. A
stopped transfer requires an explicit new download. The file request still
uses authenticated content, current access checks, and the existing byte limit.

The [UI performance benchmark](UI_PERFORMANCE_BENCHMARK.md) records the scope of
this work, local measurements, test evidence, and remaining surface coverage.

## Contextual guidance

The business portal mounts a guidance owner inside the existing authentication
and routing providers. [The registry](../frontend/src/guidance/registry.ts)
makes copy and IDs reusable. [Selectors](../frontend/src/guidance/selectors.ts)
require the authenticated owner, current session generation, and the eligibility
supplied by the existing screen. Route-level permission arrays retain their ANY
semantics. Detail guidance also requires every applicable record, state and
action check. The selectors grant no additional access.

| Surface | Guidance and controlling evidence |
| --- | --- |
| [Project register](../frontend/src/pages/projects/ProjectListPage.tsx) and [detail](../frontend/src/pages/projects/ProjectDetailPanel.tsx) | Register and creation steps use the existing create gate. Never-assigned summaries have no detail help. BOQ terminology is visible in authorized details. Priced BOQ, edits, tasks and direct team guidance depend on the applicable [project projections](../backend/app/services/project_service.py#L410). Finalized projects retain review guidance. |
| [Daily reports](../frontend/src/pages/reports/DailyReportPage.tsx) and [draft status](../frontend/src/pages/reports/DailyReportDraftStatus.tsx) | The author guide uses the eligible project picker, verified draft context and [report actions](../backend/app/services/report_service.py#L130). It distinguishes local drafts, server saves and conflict recovery. The report reader receives read and history steps. |
| [Supervisor entry](../frontend/src/pages/reports/SupervisorUpdatePage.tsx) and [review](../frontend/src/pages/reports/SupervisorReviewPage.tsx) | Submission guidance follows the current draft and eligible project. Correction, QS and engineer instructions use the [project- and actor-scoped update projection](../backend/app/services/reporting_service.py#L126). The available review action governs the stage presented. |
| [Inventory](../frontend/src/pages/inventory/InventoryPage.tsx) and [material requests](../frontend/src/pages/inventory/MaterialRequestControls.tsx) | Request setup uses the eligible project options. Authorized request rows supply correction, reserve and issue steps through the [material action projection](../backend/app/services/inventory_service.py#L1074). Opening guidance does not open submission history. |
| [Approvals](../frontend/src/pages/approvals/ApprovalInboxPage.tsx) | The current inbox tab, matching query result, submission revision and [available approval actions](../backend/app/schemas/approvals.py#L59) govern guidance. The outbox explains tracking the actor’s submissions. |
| [Finance](../frontend/src/pages/finance/FinancePage.tsx) | Existing financial route access governs filters. The authorized project response governs budget guidance. The [finance service](../backend/app/services/finance_service.py#L119) continues to withhold invoice and payment writes. |
| [HR workspace](../frontend/src/pages/hr/HRWorkspacePage.tsx), [leave](../frontend/src/pages/hr/HRLeavePanel.tsx), [payroll](../frontend/src/pages/hr/HRPayroll.tsx) and [My HR](../frontend/src/pages/hr/HRMePage.tsx) | The active authorized tab or linked employee owns the help. Leave decisions and rerouting follow the [current action projection](../backend/app/services/hr_workforce_service.py#L480). The snapshot definition is inside the existing payroll-read gate. My HR explains owned leave and available self-service actions. |
| [Quotations](../frontend/src/pages/quotations/QuotationsPage.tsx) | Register access permits search and status guidance. Attachments control PDF guidance. The existing create gate and [record edit capability](../backend/app/schemas/quotations.py#L86) control mutation instructions. |

The **Guide** button expands a labeled inline region on request. It starts
collapsed, keeps focus on its trigger, and closes from inside with Escape.
Expansion deliberately moves the following content. Micro-help uses a native
top-layer popover with a 200 ms mouse delay and a 100 ms crossing grace. Escape
closes the active tooltip before its parent Dialog or Drawer. A tooltip that
cannot fit safely opens the same definition inline when explicitly activated.
Browsers without native popovers use that inline presentation on activation.

Optional report and material-request hints store a dismissal marker under
`garrisons:guidance:<encoded namespace>:business:<encoded user ID>:<view>:<hint ID>:<revision>`.
The value contains only schema version and the dismissal flag. Matching
open tabs synchronize dismissal. Storage failure falls back to page-lifetime
memory and the open guide explains the limitation. The word **Guide** remains
available after dismissal and opening it never replays a workflow action.

Guidance has no API endpoints, asset fetch on open, or persisted record
capabilities. An already available authorized view can display appropriate
terminology and local-draft steps while offline. Server-action instructions
wait for current data after reconnect. The existing session and offline draft
rules determine whether the view itself is available. A disconnected browser
cannot discover a server-side revocation until contact resumes.

See the [contextual guidance measurements](UI_PERFORMANCE_BENCHMARK.md#contextual-guidance)
for browser, layout and bundle evidence.

## Previous refinement baseline

The local implementation started at `d3fd94f`. That checkout included the
quotation refinements and PostgreSQL 19 work. The first review candidate
was recorded at `1fcd994`. The follow-up code is recorded at `fb320ba`.
The UI candidate keeps the
existing business route paths, permission predicates, generated contracts,
offline queue, and separate technical portal entry.

## Implemented workflows

| Spec | Local implementation | Remaining scope |
| --- | --- | --- |
| UX-01 | Operations overview with role-filtered actions, verified counts, retry and stale status | Additional per-role ordering and browser request traces |
| UX-02 | Grouped sidebar, narrow icon mode, mobile drawer and quick navigation, breadcrumbs, and account menu | Broader keyboard and viewport review beyond the selected routes |
| UX-03 | Native modal lifecycle for the drawer, document preview and classification, photo removal and classification, admin account actions, supervisor corrections, and HR supervisor restoration | Remaining legacy overlays |
| UX-04 | Semantic light and dark control, focus, muted-text, link, and navigation tokens | Full page-level accessibility audit |
| UX-05 | Shared presentation states, scoped route recovery, explicit denied and missing views, and responsive audit results with server pagination | Migration of other registers to the shared states |
| UX-06 | URL-backed HR workspace and self-service sections. My HR loads its own records after profile authorization and when their section is selected. Debounced directory filtering refreshes the directory alone and ignores superseded results | Extraction of the full HR workspace into feature-local modules |
| UX-07 | Readiness-based availability, scoped sync after local writes that finish during reconnection, and bounded retry for background work that has a transient failure | Complete offline workflow and service-worker transition matrix |
| UX-08 | On-demand chunks for authorized online workspaces. Daily reports and supervisor workflows remain eagerly available in the business entry | Cold and warm browser transfer medians and the full offline asset matrix |
| UX-09 | Mobile project cards, safe-area-aware navigation, and sticky report actions | Conversion of remaining dense registers and field workflows |
| UX-10 | Account-scoped notification data, shared unread invalidation, and feedback after confirmed writes | Broader approval and notification workflow adoption |
| UX-11 | Allowlisted login return targets, explicit denied and missing routes, and URL-backed approvals, projects, HR, invoices, and material sections. Denied or missing invoice details discard the displayed data | Unsaved project edits on browser history traversal and remaining presentation normalization |
| UX-12 | Materials section shortcuts, progress correction with an explicit reason, reader workflow history, mobile save/submit controls, and a separate BOQ view that retains the selected project and form state across detail tabs | Complete form and evidence-section redesign |
| UX-13 | Shared controls, headers, states, dialogs, drawers, tables, filters, metrics, timeline, and upload presentation | Adoption across the remaining feature areas |
| UX-14 | Pinned dependency check, local contract and UI test runs, contrast calculation, and comparable manifest builds | The full browser suite and complete release verification |

Each work package is partial against the attached specification. The final
column identifies the outstanding implementation or acceptance work.

The shell and route guards live in [AppLayout](../frontend/src/components/layout/AppLayout.tsx),
[navigation](../frontend/src/components/layout/navigation.ts), and
[App](../frontend/src/App.tsx). The main data and connectivity changes are in
[DashboardPage](../frontend/src/pages/dashboard/DashboardPage.tsx),
[HRWorkspacePage](../frontend/src/pages/hr/HRWorkspacePage.tsx),
[OfflineIndicator](../frontend/src/components/shared/OfflineIndicator.tsx), and
[NotificationsPage](../frontend/src/pages/notifications/NotificationsPage.tsx).

## Contrast and bundle comparison

On card backgrounds, light and dark muted text measured 5.61:1 and 6.85:1.
Links measured 5.47:1 and 11.37:1. Control boundaries measured 3.46:1 and
3.50:1. Active navigation text measured 6.64:1 and 8.31:1. The measured status
text and background combinations were at least 5.57:1, including composited
dark theme colors.

Builds used the existing lockfile. The initial static JavaScript graph is
measured from the entry and its transitive static imports in the Vite manifest.
It fell from 920,736 to 650,690 uncompressed bytes and from 257,153 to 201,565
gzip bytes, a 21.6% reduction after compression.
This measurement excludes dynamically fetched workspaces and browser network
overhead.

## Local draft access and protected previews

Daily-report recovery restores current-generation, local-only input offline.
The form waits for authorized live project and record checks before reopening
persisted server-linked content. Connection and storage failures keep work
sealed for later recovery. Confirmed loss of project access clears only the
affected owner's project drafts and queued files. Upload replay checks the
current editable report and preserves the original attempt key and revision.
Protected previews use authenticated requests and temporary object URLs.
Reconnect, access denial and session changes clear protected preview state.

## Dashboard and offline follow-up

The dashboard resolves assigned projects once per summary and aggregates active
projects and both report states in one SQL statement. Document totals and recent
report details still apply their own access scope. In a local PostgreSQL
benchmark against `9b2f8bc`, 30 alternating warm calls for one assigned Group
Project Manager with one submitted report produced identical summaries. SQL
statements per call fell from 10 to 6 and median service time fell from
11.39 ms to 9.22 ms. These timings describe the local fixture and exclude HTTP
and authentication.

Project search now cancels obsolete requests and linked dashboard metrics have
a visible keyboard focus outline. If the browser cannot load the sync rules,
the photo remains queued without taking a claim. Background registration no
longer delays feedback that a file was saved locally.

## Verification and rollback

See the [role parity audit](role-parity-audit.md) for the later project team
confirmation, assignment guidance, analytics controls, historical attendance
selection, session recovery, and protected evidence behavior. The audit
distinguishes source traces from executed browser and PostgreSQL evidence.

### Follow-up verification

The follow-up frontend passed lint, the generated API type check, the
production build and 109 unit tests. Playwright collected all 110 cases across
20 files. The focused offline run stopped at sign-in on both cases, before the
report or background photo write. Those end-to-end fixes remain unverified.
The unfiltered Chrome run on the follow-up candidate encountered sign-in and
page-loading timeouts and had no complete result when this entry was written.

The full Windows backend run stopped with 43 collection errors involving the
Unix-only `fcntl` module. A full retry against disposable services in Linux
had not produced a final pytest result.

### Initial candidate verification

The locked production build, lint, generated API type check and 108 frontend
tests across 19 files passed. The OpenAPI export check passed. Chrome discovered
110 cases. The 28-case browser run on `c7f77a3` passed 23 and failed five.
After the login return fix, all four focused Chrome cases passed in 53.1
seconds. They covered cross-tab sign-out, draft isolation after session expiry,
authorized deep-link return, and denied deep-link return without a protected
request. The Senior Site Supervisor navigation rerun passed. The quotation
account-switch rerun passed with an explicit access denial, no browser
quotation requests from the denied route, and an independent API 403.
The standalone background upload case additionally failed at the same photo
assertion on the initial UI candidate and the saved `d3fd94f` baseline.
The daily-report workflow timed out on both builds, at different steps. The
final candidate did not observe the synced report and photos within the test
deadline. The baseline reached the rejection step and timed out resuming the
report. End-to-end offline recovery remains unverified.
Chrome covered keyboard focus restoration and selected routes at 375, 768 and
1440 pixels. The transfer medians and HR resource traces remain unmeasured.
The combined backend regression runs did not produce a completed result.

Run `bun run lint`, `bun run api:types:check`, `bun run test`, and
`bun run build` from `frontend/`. Use the existing disposable-service and
Chrome instructions for browser coverage. [Project verification](../README.md#verification)

The UI changes are isolated from the existing server and deployment
configuration. Reverting the local UI commits restores the preceding frontend.

## Hardening pass — 2026-11-29 (UI UX PRO MAX + Playwright)

Targeted advisory queries against the local `ui-ux-pro-max` skill (`SKILL.md` SHA-256 `409f57edd5...`, `scripts/search.py` SHA-256 `d54e648fe0...`):

| Query | Domain / Stack | Adopted recommendation | Updated components |
| --- | --- | --- | --- |
| `dialog focus return` | `ux` | Stabilize dialog mount effect dependencies (`[open]`) to prevent child state reset, keep native `showModal()` focus restoration and `busy` close guard, and give full-height drawers `h-dvh max-h-dvh` | [`Dialog.tsx`](../frontend/src/components/shared/Dialog.tsx) |
| `error summary validation` | `ux` / `react` | Pair polite status regions (`role="status"`) with error alerts (`role="alert"`), reset stale mutation errors on list retry, and check live server state before retrying failed notification writes | [`NotificationsPage.tsx`](../frontend/src/pages/notifications/NotificationsPage.tsx), [`ErrorBoundary.tsx`](../frontend/src/components/shared/ErrorBoundary.tsx), [`lazyWithRetry.tsx`](../frontend/src/components/shared/lazyWithRetry.tsx) |
| `live count announcement` | `ux` | Invalidate both notification queries and `['dashboard-summary']` on confirmed changes; cap badge text at `99+` with full screen-reader `aria-label` and compact stale marker (`!`) | [`AppLayout.tsx`](../frontend/src/components/layout/AppLayout.tsx), [`NotificationsPage.tsx`](../frontend/src/pages/notifications/NotificationsPage.tsx) |
| `pagination keyboard feedback` | `tailwind` / `react` | Use shared 50-row `Pagination`, `keepPreviousData` scoped by `user?.id`, visible `focus-within` search rings, `>=44px` (`min-h-11`) touch targets, `prefers-reduced-motion`, and `forced-colors` alert borders | [`AuditLogPage.tsx`](../frontend/src/pages/admin/AuditLogPage.tsx), [`Button.tsx`](../frontend/src/components/shared/Button.tsx), [`index.css`](../frontend/src/styles/index.css) |

### Portal bootstrap split & HR data flow

- [`main.tsx`](../frontend/src/main.tsx) dynamically imports [`BusinessPortal.tsx`](../frontend/src/BusinessPortal.tsx) only on business hostnames so `superadmin.garrisons.lk` never fetches `App`, `AuthProvider`, `QueryClient`, or router bundles. Entry `index.html` static JS closure dropped from 8 files (`649,892` raw / `199,387` gzip bytes) to 2 files (`223,246` raw / `69,442` gzip bytes); `SupportLoginPage` remains isolated (`181,377` raw / `39,151` gzip bytes). Daily report and supervisor offline routes remain eager in [`App.tsx`](../frontend/src/App.tsx).
- [`HRWorkspacePage.tsx`](../frontend/src/pages/hr/HRWorkspacePage.tsx) and [`HRMePage.tsx`](../frontend/src/pages/hr/HRMePage.tsx) cancel superseded/departed requests via `AbortSignal` (`isAbortError`), fetch `/api/v1/hr/employees` only on `directory`, clear cached state on account switch, and replace inline dropdowns/datalists with paginated searchable [`HREmployeePicker.tsx`](../frontend/src/pages/hr/HREmployeePicker.tsx).
- Chrome Playwright verification ([`reliability-accessibility.e2e.ts`](../frontend/e2e/reliability-accessibility.e2e.ts), 5/5 passed in 19.4 s against prebuilt preview + disposable API): >=151-row audit pagination (`1–50` to `151–155`, backward nav, in-flight lock), notification state-checked retry + dashboard invalidation, local transient lazy-chunk retry vs bounded `Reload portal`, HR >50-employee picker without background enumeration, `light`/`dark` `320`/`375`/`768`/`1024`/`1440` zero horizontal overflow, `prefers-reduced-motion`, and 5-run startup medians (`cold`: 75 ms, `warm`: 114 ms).

Dashboard summary sections share one availability state. Celebrations load
independently, and denied requests suppress cached values. The notification
badge marks cached counts as stale when a refresh fails. The connectivity
indicator requires a successful readiness response with both ready status and
a connected database before it triggers queue recovery.
