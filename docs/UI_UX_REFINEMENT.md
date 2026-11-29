# Garrisons UI and workflow refinement

The local implementation started at `d3fd94f`. That checkout included the
quotation refinements and PostgreSQL 19 work. The final code and browser
assertions are recorded at `1fcd994`. The UI candidate keeps the
existing business route paths, permission predicates, generated contracts,
offline queue, and separate technical portal entry.

## Implemented workflows

| Spec | Local implementation | Remaining scope |
| --- | --- | --- |
| UX-01 | Operations overview with role-filtered actions, verified counts, retry and stale status | Additional per-role ordering and browser request traces |
| UX-02 | Grouped sidebar, narrow icon mode, mobile drawer and quick navigation, breadcrumbs, and account menu | Broader keyboard and viewport review beyond the selected routes |
| UX-03 | Native modal lifecycle for the drawer, document preview and classification, photo removal and classification, admin account actions, and supervisor corrections | HR restoration and the remaining legacy overlays |
| UX-04 | Semantic light and dark control, focus, muted-text, link, and navigation tokens | Full page-level accessibility audit |
| UX-05 | Shared presentation states, scoped route recovery, and explicit denial and missing-route views | Migration of other registers to the shared states |
| UX-06 | URL-backed visible HR tabs. Workspace loads the resources for the selected tab. Directory filtering refreshes the directory alone and ignores superseded results | Decomposition of the full HR workspace and self-service screens |
| UX-07 | Readiness-based availability with visible-page polling, one active request, obsolete-response cancellation, and existing queue integration | Complete offline workflow and service-worker transition matrix |
| UX-08 | On-demand chunks for authorized online workspaces. Daily reports and supervisor workflows remain eagerly available in the business entry | Cold and warm browser transfer medians and the full offline asset matrix |
| UX-09 | Mobile project cards, safe-area-aware navigation, and sticky report actions | Conversion of remaining dense registers and field workflows |
| UX-10 | Account-scoped notification data, shared unread invalidation, and feedback after confirmed writes | Broader approval and notification workflow adoption |
| UX-11 | Allowlisted login return targets limited to the current page load, explicit denied and missing routes, and URL-backed approvals, HR, and material section navigation | Project and HR self-service record and tab URLs |
| UX-12 | Materials section shortcuts, progress correction with an explicit reason, reader workflow history, and mobile save/submit controls | Complete form and evidence-section redesign |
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

## Verification and rollback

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

Run `npm run lint`, `npm run api:types:check`, `npm test`, and
`npm run build` from `frontend/`. Use the existing disposable-service and
Chrome instructions for browser coverage. [Project verification](../README.md#verification)

The UI changes are isolated from the existing server and deployment
configuration. Reverting the local UI commits restores the preceding frontend.
