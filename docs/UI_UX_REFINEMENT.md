# Garrisons UI and workflow refinement

## Portal design system and skill workflow

Keep the construction ERP readable at a desk and usable on site. Give each
screen a clear purpose and make the next authorized action easy to find. Keep
registers dense enough for comparison and give validation and recovery messages
enough space to be understood.

[DESIGN.md](../DESIGN.md) is the reference for design tokens, component patterns,
responsive layout, accessibility and motion. This guide records the skill
workflow and verification evidence.

Follow the sequence in [AGENTS.md](../AGENTS.md#uiux-engineering). For each
relevant change, exercise the real workflow with existing Playwright fixtures
or an authorized local browser. Check the permitted role and failure states,
keyboard focus, long text, extreme values, mobile scrolling, and reduced motion
as applicable. Run the affected lint, type, build, and regression checks. Use
source inspection to guide the audit and distinguish it from reproduced behavior.

### Design skills and restoration

| Collection | Location and verified revision | Load when |
| --- | --- | --- |
| UI/UX Pro Max | Existing project `.agents/skills/ui-ux-pro-max` at `968fb3156775cd86f2b2be8652fa25971b9ecacd`. Its instructions match the pinned upstream file. The pre-existing global copy is preserved and the project copy takes precedence. | Designing a system, dashboard, information hierarchy, responsive layout, or accessible visual treatment. Use its design suggestions with the established theme. |
| Impeccable | Existing `~/.codex/skills/impeccable-reviewed`, a customized instruction-only copy based on `d41d9860b0094dcb68030657da63461212835aaa`. The full upstream installer is `npx impeccable install`. This project reuses the reviewed copy. | Auditing or refining existing screens. Use its product-interface and critique references. |
| Taste | Project `.agents/skills/design-taste-frontend`, version 2.5.1 at `952435f63acece7d2fcb4b4d3c1786c1c43603e0`. Installed as a project agent skill with the upstream Claude stop hook removed. | Visual composition, branding, onboarding, and customer-facing pages. Keep award-site effects and template rules out of the operational portal unless the brief calls for them. |
| Emil's Skills | Project `.agents/skills/{review-animations,mobile-native,animation-performance,break-ui}` from `cdc447ac47ade70daa931b5134a56f9ba0b26e95`. | Select one for motion review, mobile platform behavior, measured animation performance, or stress testing. |

The downloaded project copies follow the ignored-install convention. The pins
and installed hashes are in [skills-lock.json](../skills-lock.json). To restore,
check out the pinned source in a temporary directory and review it before
installation. Run the commands below from a disposable workspace because the
installer records a local path in that workspace's lockfile. Copy the missing
skill directories it creates under `.agents/skills/` into the repository and
keep the repository's GitHub pins intact. For Emil, the supported Codex command is
`npx skills@1.9.1 add <reviewed-checkout> --agent codex --skill review-animations mobile-native animation-performance break-ui --copy`.
For Taste, copy `skills/taste-skill` to a staging folder and remove the
top-level `hooks` stanza from `SKILL.md` front matter, leaving the name,
description, and body intact. Add that reviewed copy with
`npx skills@1.9.1 add <reviewed-copy> --agent codex --skill design-taste-frontend --copy`.
The Taste lock entry marks this restoration step. Use existing Playwright for
portal verification. Run a third-party helper only after reviewing its inputs,
file access, browser profile, and network behavior. Avoid third-party browser
profiles for production or authenticated portal data.

Keep the reviewed Impeccable copy on workstations where it is already available.
On other workstations, obtain the reviewed instruction-only copy before using
it on the portal. The upstream project installer also provisions executable
features and should receive a separate review before use. Keep the existing
UI/UX Pro Max pin and restore it using the project skill restoration policy.

### Initial read-only design audit

On 2026-12-01, rendered Chrome was inspected against build
`def53822960181d19ca6fa8f51e2a41b996e9abb` with a disposable Managing Director
fixture. Sign-in, dashboard, project register and detail, daily reports,
inventory, audit logs, notifications, and HR were sampled. The probe measured
panels and controls at 320, 390, 768, and 1440 CSS px after sign-in with reduced
motion emulated. The dashboard, project register, and daily report mobile
screens were captured. No page-level horizontal overflow was observed in
those sampled states.

| ID / priority | Route and component | Observed evidence and impact | Minimal correction and verification |
| --- | --- | --- | --- |
| DUX-01 / P1 | `/reports/daily`, [DailyReportPage manpower rows][dux-manpower] | The initial row shows two number inputs without labels, placeholders, or ARIA naming. Count and overtime are hard to distinguish, especially in the stacked phone layout. | Reuse the report field pattern for persistent Trade, Count, and Overtime hours labels. Impeccable and UI/UX Pro Max. Verify that each row exposes separate accessible names, retains labels when populated, and does not change the submitted values or validation. |
| DUX-02 / P2 | `/materials`, [InventoryPage creation forms][dux-inventory] | Visible fields such as Location name, Item name, Unit cost (USD), and Reorder level rely on placeholder text. Their prompt disappears when a value is entered. | Add persistent shared field labels without changing the submission. Impeccable. Verify labels with filled fields, keyboard navigation, and mobile reflow. |
| DUX-03 / P2 | `/dashboard` and other portal routes, [FeedbackButton][dux-feedback] | At 390 px the accessible Send feedback control's button box measured 38 × 40 CSS px. Its neighboring header targets use 44 px sizing. | Use the established shared header minimum size. Emil's `mobile-native`. Verify a target of at least 44 × 44 CSS px, independent targets, visible focus, and no overflow at 320 px. |
| DUX-04 / P2 | `/materials`, [MaterialRequestForm][dux-material-request] and [InventoryPage movement form][dux-movement] | At 390 px, Add line measured 58 × 24 CSS px and Record movement measured 154 × 36 CSS px. Repeated entry has small targets on touch screens. | Use existing mobile action sizing on both forms. Emil's `mobile-native`. Verify at least 44 px of usable touch height without changing row validation or movement confirmation. These measurements are against the project touch target guidance. |
| DUX-05 / P3 | `/dashboard`, [DashboardPage action groups][dux-dashboard] | The Director view renders Open approvals under both My work and Quick actions, and mobile navigation already includes Approvals. The repeated link takes space before the metrics. | Keep one inline entry in the most relevant group when both would render. Impeccable. Check the Director and a scoped role for a visible authorized entry and unchanged destination. |

[dux-manpower]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/pages/reports/DailyReportPage.tsx#L1230
[dux-inventory]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/pages/inventory/InventoryPage.tsx#L294
[dux-feedback]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/components/shared/FeedbackButton.tsx#L18
[dux-material-request]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/pages/inventory/MaterialRequestControls.tsx#L370
[dux-movement]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/pages/inventory/InventoryPage.tsx#L675
[dux-dashboard]: https://github.com/nirzaf/garrison-investments/blob/def53822960181d19ca6fa8f51e2a41b996e9abb/frontend/src/pages/dashboard/DashboardPage.tsx#L84

The existing reliability/accessibility and project-setup browser suites passed
18 cases, including the light and dark viewport and keyboard dialog scenario.
High-volume data, native assistive technology, physical mobile devices, and
technical portal screens were outside this probe. The findings above describe
sampled defects and follow-up acceptance checks, with no application changes
made in this setup.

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

Both portals use the same guidance components. Help stays closed until someone
opens it. There are no tours, overlays, beacons or automatic pop-ups.

The business portal mounts [GuidanceProvider](../frontend/src/components/help/GuidanceProvider.tsx)
inside its authentication and routing providers. The technical portal mounts
[SupportGuidanceProvider](../frontend/src/pages/support/SupportGuidanceProvider.tsx),
which knows only the operator reference and imports no business session,
query or offline code. [Selectors](../frontend/src/guidance/selectors.ts)
require the signed-in owner, the current session generation, and the
eligibility supplied by the screen. They grant no access.

Copy for the views that load at startup is in
[the registry](../frontend/src/guidance/registry.ts). Every other view keeps its
copy in [guidance/content](../frontend/src/guidance/content/), so it downloads
with the page that uses it. Each module lists the code or guide that controls
each entry, and a unit test fails when one is missing.

A guide states what the feature does, then lists up to six steps. A step can
also say what is needed first, what happens next, and the mistake to avoid. The
screen passes only the steps that apply. Follow these rules when adding one:

- Write the purpose so that every reader of the view may see it.
- Offer an action step only when its control is available. Use the same
  permission, record state or `allowed_actions` check as the control.
- List a step under `offline` only when it reads visible records or does
  supported work on this device.
- Give each guide its own label, so two on one page can be told apart.
- Skip help for controls that explain themselves.

The [guidance coverage matrix](GUIDANCE_COVERAGE.md) lists every route and
the check behind each guide. These surfaces have more detailed rules:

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

In the technical portal, opening a guide also makes no request. Its steps follow
the session's capabilities. A person's profile uses the actions the server
returns for that account.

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
If a saved draft cannot open, **Start new report** opens a separate editor
with its own draft key, revision and upload list. Return to the original from
**Dashboard → Action needed → Resume**. For a previous session's device-only
draft with no project, **Recover saved draft** verifies the signed-in owner and
report submission permission online, then lets the owner choose an eligible
project. A linked report, pending creation attempt or linked supervisor update
cannot use this path. Recovery never transfers files to the new report.

The recovery screen and browser console show a fixed reason code only
(`PROJECT_MISSING`, `REPORT_LOCKED`, `REVIEW_REQUIRED`, `ACCESS_DENIED` or
`CHECK_FAILED`). Include the code in Feedback for support. Local refusals
may have no server request ID. Retry a temporary connection failure after
reconnecting. Keep the browser's site data intact while recovering work.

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

## Local engineering completion candidate

| Finding | Change and observed browser behavior |
| --- | --- |
| DUX-01 | [Report resource rows](../frontend/src/pages/reports/DailyReportFormSections.tsx) give manpower, equipment and material fields persistent labels. Rows retain their identity when another row is removed. The regression checks field-error focus, distinct remove controls, the submitted decimal strings and the saved report. |
| DUX-02 | [Inventory creation forms](../frontend/src/pages/inventory/InventoryCreateForms.tsx) retain values through a definitive HTTP 422. A lost response after a committed location write refreshes the register, retains the entered values and withholds a second submit. The browser verifies one saved location. The displayed cost unit uses the configured business currency when available. |
| DUX-03/04 | At 390 CSS pixels the intake measured feedback at 38 × 40, Add line at about 58 × 24 and Record movement at about 154 × 36. Candidate browser assertions require feedback to be at least 44 × 44, and the material and movement actions to be at least 44 high. |
| DUX-05 | The [dashboard](../frontend/src/pages/dashboard/DashboardPage.tsx) excludes the existing My work approvals destination before selecting quick links. Synthetic directors and assigned GPMs see one inline approvals link and retain the navigation link. |
| UX-06 | The general reliability suite checks dashboard overflow at 320, 375, 768, 1024 and 1440 CSS pixels in light and dark, drawer keyboard focus and reduced motion. Guidance and document suites exercise dialog Escape, tooltip bounds, separate-tab PDF and inline image preview. The full cross-route contrast, landscape and assistive-technology matrix remains open. |
| MOD-01 | [DailyReportPage](../frontend/src/pages/reports/DailyReportPage.tsx) owns the form, draft, submission and evidence state. ReportResourceRows renders and edits the three resource collections through one callback. [InventoryPage](../frontend/src/pages/inventory/InventoryPage.tsx) owns scoped reads, movement attempts and refresh; each creation form owns its pending submission and input. HR's existing workspace data hooks and technical and document preview owners were retained. The remaining extraction review across those surfaces is partial. |

The targeted Chrome nodes are in [reports](../frontend/e2e/daily-report.e2e.ts),
[materials](../frontend/e2e/materials-analytics.e2e.ts) and
[dashboard readiness](../frontend/e2e/dashboard-readiness.e2e.ts).
The release viewport sweep reproduced the Documents upload form extending
to 1,094 CSS pixels in a 1,024-pixel viewport. A responsive one-, two- or
three-column form now keeps the file picker and Upload button in view.
The [accessibility regression](../frontend/e2e/reliability-accessibility.e2e.ts)
checks five viewport widths against the signed-in document register.
See the [candidate verification](role-parity-audit.md#engineering-completion-verification)
for the combined run. Revert the report page and its resource section together,
or the inventory page and its creation forms together. The stored draft format
and retained document versions need no changes during rollback.

## Focused audit follow-up

The [connection indicator](../frontend/src/components/shared/OfflineIndicator.tsx)
announces a pending readiness check in its status region. The pending message
occupies no visual space. Offline and unavailable conditions still display a
visible notice. The [dashboard readiness regression](../frontend/e2e/dashboard-readiness.e2e.ts)
held a synthetic successful response and measured the main content moving from
106 to 69 CSS px on the previous build. The same check passed after the change.

The [User 360 project diagnostic picker](../frontend/src/pages/support/SupportUserDetailPage.tsx)
now fits the access panel. With a long synthetic project name, the picker
extended to x=618 on a 320 px viewport before the change.
The [technical portal regression](../frontend/e2e/support-company-control.e2e.ts)
checks the picker and page width while preserving the subsequent permission
revocation and account-action assertions.

The [workbook panel](../frontend/src/pages/hr/HRWorkbookPanel.tsx) names its file
and role-mapping controls and uses the shared buttons. The mounted HR workspace
owns one [workbook operation](../frontend/src/pages/hr/useHRWorkbook.ts) across
tab changes. A pending preview or apply has one request owner.

Daily Report now composes an
[evidence panel](../frontend/src/pages/reports/DailyReportEvidencePanel.tsx)
and [report-history loader](../frontend/src/pages/reports/useDailyReportHistory.ts).
The page still owns form, draft, and upload orchestration. The history loader
cancels superseded list requests and scopes deep-link detail to the current
account and offline generation.

Recruitment guides use current server-projected offer actions and onboarding
task eligibility. The [HR browser cases](../frontend/e2e/business-roles.e2e.ts)
exercise opening draft-offer help, withholding it after supersession, and
withholding completion help from the subject of an onboarding checklist.

The [director navigation reflow case](../frontend/e2e/role-navigation.e2e.ts)
covers 22 authorized routes at 320, 375, 390, 768, 1024, and 1440 CSS px.
Existing keyboard, dialog, tooltip, and permission cases remain in the browser
suite. Application-wide native screen-reader, technical route and legacy
overlay acceptance still requires a dedicated pass. The measured cold
dashboard shift also included summary cards moving the separately loaded
celebration panel. That loading layout remains outside the connection-status
fix.

### Dashboard loading follow-up, 3 December 2026

[The dashboard](../frontend/src/pages/dashboard/DashboardPage.tsx) continues
to fetch birthdays and anniversaries in parallel with the operations summary.
On initial online load, the date cards appear after the first summary layout
settles, so a faster date response does not place interactive content where
the summary will move it. A settled summary failure still permits the date
cards, and later summary refetches keep previously rendered cards mounted.
The [delayed response regression](../frontend/e2e/dashboard-readiness.e2e.ts)
exercises both independent reads at 390 CSS px before releasing the summary.

### Shared register alignment and pagination

The Projects register reproduced a left-aligned Progress heading even though the
column was marked numeric. The [shared table](../frontend/src/components/shared/DataTable.tsx)
aligns numeric headings and tabular, unsplit values on the right. Long text can
wrap within the existing named scroll region. The [shared paginator](../frontend/src/components/shared/Pagination.tsx)
exposes the visible range as a status and defers its announcement while the
request is pending. The existing paging lock and filter state remain in use.

The new Playwright case checks the Projects register against the real fixture API,
both themes, and 768, 1024, 1440, and 1920 CSS px. The audit paging regression checks
the announced range. Native assistive-technology announcements and physical devices
still require direct testing.

Verification against the local production build on 4 December 2026 passed
153 ordinary Chrome scenarios. The two custody-mode skips passed in the
dedicated run. The suite includes the ten business-role navigation cases and
technical operator workflows. The separate focused run passed 48 scenarios and
the backend authorization selection passed 157 tests. Both themes were sampled
in the shared register and selected shell checks. This evidence does not cover
every route at every viewport.

## Role-by-role review, 12 December 2026

The local review started at `539e717a` on main. The design keeps the familiar
navigation, permission boundaries and role-specific workflows. A single page
heading and matching browser title orient keyboard and screen-reader users.
Larger controls give touch users more room. The dashboard limits the first
list to five actions and lets users expand it without changing screens.
These choices apply Jakob’s, Fitts’s and Hick’s laws respectively.

### Roles and destinations

A destination means a distinct route or technical section reached by that
synthetic account. Counts include profile and password changes, and the
manual, notifications and employee directory where available. The two HR
entry paths count separately. The technical profile used synthetic capabilities
for the directory and recovery status, with Settings deliberately restricted.

| Role | Destinations | Main findings and changes |
| --- | ---: | --- |
| Managing Director | 26 | Quick create covered dashboard content on phones. It now follows the totals. Overdue opens only late workflow decisions. |
| Operations Director | 26 | Imports, approvals and invoice navigation have larger actions. User creation requires an explicitly entered temporary password. |
| Group Project Manager | 20 | Finance triggered two forbidden supplier-directory reads. It retains the project filter and no longer requests company-only supplier options. Both director roles retain the filter. |
| MEP Project Manager | 19 | Quotations now has a page heading, a distinct sidebar icon and larger date actions. |
| Quantity Surveyor | 15 | The shared supervisor route identifies Site Progress Verification in the breadcrumb, heading and browser tab. |
| Senior Site Supervisor | 15 | The Materials section switcher and phone inputs use larger targets. Existing read and request scope applies. |
| Site Supervisor | 15 | Compact header and larger report inputs keep the form usable alongside the existing draft and submit controls. |
| HR Manager | 14 | Distinct workforce navigation, a page heading and larger access-request actions preserve the existing workspace boundaries. |
| HR Executive (`hr_executive_reader`) | 11 | The permission comparison has a named keyboard scroll region and larger view controls. |
| Administrative Executive | 14 | User search and filters keep visible labels. Approval view buttons announce their selected state. |
| Inventory Catalogue Manager | 3 | One main landmark, no redundant More button, and row controls wait for the refreshed revision after edits or lifecycle changes. |
| Super Admin | 8 | A scrollable section bar keeps the active tool group visible on rotation. Empty groups explain how to request access. A fresh server time bounds case audit reads. |

### Reproduction and verification

Use the [local browser setup](../README.md#verification) and synthetic fixtures.
Open every visible sidebar destination and the account destinations above,
wait for the target title and heading, then check 1440, 1024, 768, 667, 390 and
320 CSS pixels. The 667 × 375 view uses reduced motion. Check the document
width, visible main heading, field labels, active section, alert state,
editable text size and keyboard access to wide tables. Compare the same
routes with the dark theme. Use the guarded test server only for the extra
HR fixtures. No production role or employee link is required.

- The ordinary role pass disabled the browser suite’s extra payroll and case
  flags. It covered 186 role/destination pairs at six widths (1,116 views).
  The dark pass enabled those fixture flags and included Employee Relations
  for the HR Manager (187 pairs, 1,122 views). Both passed the layout checks.
  Ten synthetic accounts lacked linked employee profiles. Their My HR
  requests returned the expected 404. Linked workflows have separate tests.
- Across the 930 comparable observations at the five original widths, missing
  main headings fell from 680 to zero. Fields without label associations
  appeared on 50 observations before and zero after. Phone inputs below
  16 CSS pixels appeared on 224 observations before and zero after. These
  counts are repeated screen observations, not unique defects. The 320 px
  technical header went from 435 to 239 px in Settings.
- [Role navigation](../frontend/e2e/role-navigation.e2e.ts) checks the account
  menu, Escape, keyboard focus, mobile navigation and denied destinations.
  [User creation](../frontend/e2e/user-role.e2e.ts) verifies the empty password
  field, successful creation, role change and audit history.
- [Dashboard](../frontend/e2e/dashboard-readiness.e2e.ts) covers unread
  actions, explicit expansion, late decisions, browser history and supplier
  filter scope. [Finance](../frontend/e2e/finance-workflows.e2e.ts) opens a
  real synthetic invoice from the keyboard, checks payment history and
  returns focus to the selected invoice after closing at 320 px.
- [Analytics](../frontend/e2e/materials-analytics.e2e.ts) reproduced a
  transient 68 px page overflow during rotation. The plot now contains its
  previous width during the resize. The test checks both SVG widths settle
  to their containers and verifies the filtered files.
- [Catalogue](../frontend/e2e/inventory-catalogue.e2e.ts) delays the refresh
  between activation and archival. Previously the next action could use an
  old revision and return 409. No automatic write retry was introduced.
- [Operator sessions](../frontend/e2e/support-identity.e2e.ts) cover empty
  Settings, section visibility after rotation, and a just-applied decision.
  A sign-in clock estimate had put the exclusive audit cutoff 4 ms before
  that event. Each requested read now verifies the operator and capability
  against a fresh profile and anchors the same window to its UTC instant.
- The initial integration run also exposed a blocked BOQ help button at
  200% zoom. Removing the global scroll-padding experiment retained the
  [existing zoom and contrast checks](../frontend/e2e/contextual-guidance.e2e.ts).
  Diagnostic dark-theme runs initially sampled loading placeholders. The
  final pass waited for each intended route title and heading before measuring.

### Sign-out under load

A separate test opened simultaneous dashboards, cancelled sign-out and then
confirmed it. On the original session lifetime, two director accounts could
reach the login page without a server logout receipt. Fifteen connections
were idle in open transactions while request auditing waited for another
connection. The [backend session lifetime](../backend/ARCHITECTURE.md#http-session-lifetime)
now releases the handler connection before auditing. A one-slot test failed
before the fix because a successful dashboard read had no request audit row.
It now finds exactly one row per tested read and verifies session revocation.

The first diagnostic script dismissed the native confirmation by default and
was stopped. Explicit cancellation and confirmation reproduced the timeout
with both two and three workers. With the fix, all 11 business roles passed
two iterations at two workers and three iterations at three workers. Each
of the 55 checks verified the warning, zero logout requests on cancellation,
a 200 logout response on confirmation and the signed-out state after reload.
No pool size, authentication rule or retry policy changed.

### Local qualification

The implementation and test diff against `539e717a` has SHA-256
`073d4bd4fc17a8f9235e71c3735b1f793539b47b80b56b6725a2a22fc4eff9d8`
from `git diff 539e717a --binary -- frontend backend/app backend/tests`.
This excludes the three documentation files.

- Frontend lint, generated types, browser TypeScript checks and the
  production build passed. Vitest passed 225 tests across 33 files.
- The final production-build Chrome suite collected 179 tests in 24 files.
  `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` passed 177
  in 6.6 minutes. The two conditional tests passed separately with isolated
  single-owner fixtures and one worker. They exercised protected account
  confirmation and the synthetic backup and isolated restore controls.
  All 179 distinct cases passed. No live recovery operation ran.
- In the built-in browser, the Group Project Manager opened and cleared
  the overdue filter, visited Finance and used the account menu in landscape.
  The interactive session timed out before sign-out and viewport reset could
  be confirmed. The 55 automated sign-out checks above are separate evidence.
- Ruff, mypy (536 files) and the OpenAPI drift check passed. Two disjoint
  targeted pytest selections passed 470 and 115 tests, covering 36 modules
  including permissions, dashboards, request audits, sign-out, concurrent
  writes, protected file and PDF delivery, offline uploads and support access.
  This was a focused backend run.
- With `VITE_API_BASE_URL=/api/v1` on both builds, running
  `node scripts/measure-startup.mjs` measured business startup at 204,793
  then 206,002 gzip bytes (+0.59%) and technical startup at 89,872 then
  90,220 (+0.39%). The bootstrap went from 69,546 to 69,552 gzip bytes.
  These figures measure downloaded script size. They do not measure speed.

These are Chrome checks using local fixtures. They do not certify physical
devices, assistive technology or every possible record state. Keep the
compact inline help controls and inline operations-guide link in their
existing context. To roll back, restore the prior frontend and its tests
together. The API dependency change can be reverted independently, with
the risk of reintroducing request-audit contention under load. Preserve
all user records, offline drafts, grants, audit events and recovery state.
No backend contract or migration changed.
