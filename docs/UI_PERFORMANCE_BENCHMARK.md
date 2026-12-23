# UI and workflow performance benchmark

## Candidate and environment

The local candidate is an uncommitted patch on main at
`568247aa7153dc56fe3f886e047308b34557454a`. The local remote-tracking
`origin/main` was at the same commit. The baseline checkout was clean.
The code-only patch hash is `f8d3fab913ce9e205716c6b53bf55272be1157c41ef45c2917703eda7843f507` (SHA-256 over the Git diff
against HEAD for backend and frontend, followed by diffs for their new files
in Git path order). The recovery archive, pre-edit diff and raw local evidence
were saved outside the repository in `/tmp/garrison-ui.i12vVU`. The benchmark
uses disposable data only. Hosted CI and production performance are unverified.

Tests used Apple silicon Mac16,11 with 24 GiB RAM, macOS 27.2.1, Node.js
24.19.0, Bun 1.4.5, Vite 8.3.8, Vitest 5.1.0, Playwright 1.65.0,
Google Chrome 158.0.8127.89 and Docker engine 29.8.2.
PostgreSQL 19.0, Redis 7 and Silo object storage ran on loopback. Browser
fixtures use synthetic accounts, disabled outbound delivery and dedicated
databases. The normal and single-owner support browser runs use separate
databases. No production credentials, customer data or traces are included
here. No dependency, lockfile, database migration, permission catalogue,
API contract, worker replay code, or navigation policy was changed.

## Work packages and surface coverage

| Package | Implemented evidence | Remaining acceptance work |
| --- | --- | --- |
| ERR-01 | One normalized wire adapter and accessible notice. Tested cancellation, safe fields, both validation shapes, same-display 404 concealment, and project field focus and retry behavior. | Page-specific structured errors and recovery are incomplete outside converted screens, including quotation revisions, HR case conflicts and administrative actions. |
| UX-01 | Existing theme tokens, visible invalid control border, 44px mobile project controls and HR directory tabs, shared semantic notices. Dashboard and HR directory sampled in both themes at all five widths. | Screen-by-screen AA contrast, touch, keyboard, forced-colors, zoom, and screenshot acceptance for every business and technical route. |
| FLOW-01 | Existing project, daily report, material, attendance, and finance stages or prerequisites surfaced with shared guidance. Existing independent review, permissions, and allowed actions still control writes. | Complete prerequisite and recovery coverage for all stages, roles and capability profiles. |
| MOD-01 | Five project components extracted. HR directory, leave queue and core loader extracted. Daily report metadata, form fields, draft status and transformations extracted. | Other HR employee/vault details and large report form sections remain with their current route owners. |
| FE-01 | Correct distribution measurements and separate host/route closures, canceled obsolete reads, denial-safe picker labels, and a measured slow-download fix. | Broader route timings, render profiling, memory and storage-call measurements, in-flight revocation measurements, and the full photo and document-size matrix. |
| DB-01 | Directory catalogue lookups bounded to returned page IDs with identical results, measured PostgreSQL plans, no migration, and a small authenticated route survey. | Scale and before/after benchmarks for dashboard, approvals, analytics, projects, leave attention, photos and protected content. The available evidence did not justify more query changes or indexes. |

The coverage below maps current route groups in [App](../frontend/src/App.tsx),
[SupportShell](../frontend/src/pages/support/SupportShell.tsx) and existing
test files. Source evidence identifies the current controls and guards. The
browser receipt below gives the scope of the executed runs.

| Surface | Current actor or state and covered action | Evidence or remaining coverage |
| --- | --- | --- |
| Sign-in, reset, profile and route fallback | Anonymous, authenticated or denied entry; session and permission recovery use existing routing | [App](../frontend/src/App.tsx), [login and role navigation](../frontend/e2e/role-navigation.e2e.ts). No new auth UI or exhaustive sign-in/reset visual review. |
| Dashboard, navigation, notifications and audit | Role-filtered summary, retry, no visible records, unread invalidation and audit pagination | [Dashboard readiness](../frontend/e2e/dashboard-readiness.e2e.ts) and [reliability and accessibility](../frontend/e2e/reliability-accessibility.e2e.ts). Existing route and menu rules preserved. |
| Projects, detail, BOQ, teams and HR assignments | Project creation and comparison after a conflict, completed or cancelled records, director team actions, manager status edits without financial fields | [Project creation](../frontend/src/pages/projects/ProjectCreateForm.tsx), [detail routing](../frontend/src/pages/projects/ProjectDetailPanel.tsx), [project browser scenarios](../frontend/e2e/project-setup.e2e.ts). Additional action-by-state audit remains open. |
| Daily reports and supervisor evidence | Eligible author, independent reviewer, same-session draft, lost response and revoked project | [Daily reports](../frontend/src/pages/reports/DailyReportPage.tsx), [offline isolation](../frontend/e2e/offline-isolation.e2e.ts), [daily report browser scenarios](../frontend/e2e/daily-report.e2e.ts). Existing server-linked draft authorization remains required. |
| HR directory, employment and leave, HR self-service, restricted cases | Authorized HR tabs and selected employee, leave review and fallback, linked employee’s own requests | [Core loader](../frontend/src/pages/hr/useHRWorkspaceData.ts), [HR directory](../frontend/src/pages/hr/HRDirectoryPanel.tsx), [leave review](../frontend/src/pages/hr/HRLeavePanel.tsx), [business roles](../frontend/e2e/business-roles.e2e.ts). Restricted HR grants and case/payroll workflow controls unchanged. |
| Current and historical site attendance | Supervisor eligibility and evidence; existing engineer and HR review | [Site attendance](../frontend/src/pages/hr/SiteAttendancePage.tsx). Guidance and structured read/write errors added. No complete historical visual and role matrix. |
| Materials and approvals | Existing requester, independent engineering and manager decisions, and authorized processing | [Material controls](../frontend/src/pages/inventory/MaterialRequestControls.tsx), [material and analytics scenarios](../frontend/e2e/materials-analytics.e2e.ts). No broadened QS, supervisor, or approval eligibility. |
| Documents and photos | Authorized current or historical version, review, classification, protected transfer | [Document Library](../frontend/src/pages/documents/DocumentsPage.tsx), [protected transport](../frontend/src/api/fileUrls.ts), [media scenarios](../frontend/e2e/media-documents.e2e.ts). The document library exposes progress and cancellation. Other file screens keep their existing UI. |
| Finance, quotations, suppliers and analytics | Read-only finance, existing quotation and supplier workflow and scoped analysis | [Finance](../frontend/src/pages/finance/FinancePage.tsx), [finance scenarios](../frontend/e2e/finance-workflows.e2e.ts), [quotations](../frontend/e2e/quotations.e2e.ts). Finance guidance added. Remaining visual and workflow adoption incomplete. |
| Users, roles, imports, security, delivery and manual | Existing authorized administration, bulk action prerequisites and read-only navigation | [App route gates](../frontend/src/App.tsx). No new controls or changes to permission scope; surface-specific review remains open. |
| Technical login, overview, people, operations, support, feedback, recovery, settings and security | Existing separate operator session, case review, grants and custody | [SupportShell](../frontend/src/pages/support/SupportShell.tsx), [support identity](../frontend/e2e/support-identity.e2e.ts). No business-session or access changes. Complete accessibility and guidance audit remains open. |

## Bundle and browser measurements

The repaired [measurement script](../frontend/scripts/measure-startup.mjs)
executes the installed Vite binary with Node and a manifest. The distribution
sum includes each emitted file once. Entry and lazy-route numbers count
transitive static JavaScript imports once; dynamic children are reported
separately and host-shared chunks are excluded from each incremental route
closure. Gzip is per file. Neither closure sizes nor the distribution sum
measure actual network transfer.

From `frontend/`, run `bun install --frozen-lockfile` and
`node scripts/measure-startup.mjs`. To compare an archived build with the
same settings, build it with `bun run build --manifest` in the archived
checkout, then use `node scripts/measure-startup.mjs --dist /path/to/build`.
The original source was built with the baseline lockfile and the same Node
and Bun. The browser harness uses two local Vite preview ports, one API and
the same synthetic HR manager. It alternates the baseline and candidate order
across five pairs. It opens a fresh browser context for cold sign-in and
uses a previously authenticated context for the warm dashboard and directory.
Directory time includes waiting for the employee list’s loading indicator
to clear. Other local tests and services can affect wall-clock samples.

| Metric | Baseline bytes | Candidate bytes | Change |
| --- | --- | --- | --- |
| All emitted files | 2,653,934 | 2,663,065 | +0.34% |
| Manifest only | 17,922 | 18,373 | +2.52% |
| Bootstrap JS raw | 223,246 | 223,285 | +0.02% |
| Bootstrap JS gzip | 69,443 | 69,465 | +0.03% |
| Business JS raw | 663,710 | 669,955 | +0.94% |
| Business JS gzip | 206,679 | 209,173 | +1.21% |
| Technical JS raw | 407,871 | 407,910 | +0.01% |
| Technical JS gzip | 110,147 | 110,168 | +0.02% |
| Analytics route JS gzip | 3,933 | 3,925 | -0.20% |
| Documents route JS gzip | 6,931 | 7,193 | +3.78% |
| HR workspace route JS gzip | 73,148 | 74,199 | +1.44% |
| Projects route JS gzip | 14,769 | 14,866 | +0.66% |

| Browser milestone | Baseline samples (ms) | Candidate samples (ms) | Median change |
| --- | --- | --- | --- |
| Cold login input | 91.5, 64.0, 62.4, 64.6, 65.2 (median 64.6; range 62.4–91.5) | 56.9, 68.7, 57.8, 64.6, 66.6 (median 64.6; range 56.9–68.7) | +0.00% |
| Warm dashboard heading | 128.0, 115.6, 115.9, 110.3, 109.5 (median 115.6; range 109.5–128.0) | 121.4, 123.9, 119.8, 120.0, 112.3 (median 120.0; range 112.3–123.9) | +3.81% |
| Warm directory data | 822.0, 803.7, 807.1, 805.4, 805.0 (median 805.4; range 803.7–822.0) | 811.0, 810.1, 823.1, 813.7, 810.4 (median 811.0; range 810.1–823.1) | +0.70% |

Cold login resource timing measured 219,908 baseline and 222,751 candidate transferred bytes in each run (+1.29%). The warm directory’s recorded assets were already cached (0 transferred bytes). Opening the directory issued five HR requests on both builds. A committed search issued one directory request on both builds. The sampled timing ranges overlap, and the change does not establish an overall startup or workspace latency improvement. Business initial gzip bytes grew 1.21% due to the shared UI and report recovery code.

The daily report request harness confirmed a narrower browser reduction.
Five alternating pairs signed in as synthetic directors, selected an active
project, filled the required report fields and waited for the confirmed first
draft save. For that save, Chrome recorded **2, 2, 2, 2, 2** project-filtered
report register GETs on the baseline and **1, 1, 1, 1, 1** on the candidate.
The save still explicitly refreshes the register. Loading linked supervisor
evidence no longer triggers a second refresh when the new report ID arrives.
The reproducible helper is `daily_report_requests.mjs` in the evidence folder.

The browser captured 40 baseline and candidate screenshots across dashboard and HR directory, both themes, and 320, 375, 768, 1024 and 1440 CSS px. It reported no page-level horizontal overflow in those samples. The directory tab measured 127×44 CSS px at 375px. With Chromium forced-colors and reduced-motion emulation, that focused tab retained a visible solid outline and the page had no overflow. A sample at 1440px with 200% **CSS** zoom on the HR directory had no overflow. These checks are narrower than a complete browser-zoom or accessibility audit.

| Sampled semantic contrast | Light | Dark |
| --- | --- | --- |
| Invalid field border against input | 6.47:1 | 6.08:1 |
| Alert text on card-based alert surface | 5.91:1 | 5.77:1 |
| HR section label against page | 5.09:1 | 12.63:1 |

## PostgreSQL directory benchmark

The measured function is [HrService.list_employees](../backend/app/services/hr_service.py),
rather than HTTP/authentication. It still executes the original count and
page statements, preserving authorization in its existing route, sort by
unique employee code, total and exact response. The two reference lookups
read only page IDs and select the ID and label. Unassigned or deleted rows
keep null labels and empty ID sets avoid lookups.

The script `directory_bench.py` in the local evidence folder seeds
1,000 employees with ordered codes `BENCH-E-00001` to `BENCH-E-01000`,
10,000 departments and 10,000 positions with sequential codes. Every seventh
department and eleventh position is deleted; employee reference fields are
null every seventeenth department and nineteenth position assignment. It
runs `ANALYZE`, installs SQLAlchemy’s cursor event hook, executes the baseline
and candidate methods in alternating order on the same database, rolls the
read transaction back after every call, and asserts identical serialized
rows and totals for every pair. There is one warmup and ten measured pairs
per page. The empty page uses offset 2,000 and limit 25. Raw query plans
are captured using `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` on the actual
department and position statements. Point-in-time plan data is from the
warmup. The harness is reproducible from repository root by extracting
`git show HEAD:backend/app/services/hr_service.py` into
`hr_service_baseline.py` in the evidence folder and running
`PYTHONPATH=backend backend/.venv/bin/python /tmp/garrison-ui.i12vVU/directory_bench.py /tmp/garrison-ui.i12vVU/hr_service_baseline.py seed`
against a freshly migrated disposable database. Change `seed` to `compare`
to sample the same fixture again.

| Page rows | Baseline samples (ms) | Candidate samples (ms) | Median change | SQL statements |
| --- | --- | --- | --- | --- |
| 25 | 113.07, 70.71, 115.28, 119.78, 70.84, 106.10, 70.77, 113.47, 116.77, 74.71 (median 109.59; range 70.71–119.78) | 3.35, 5.19, 3.93, 4.38, 4.13, 6.41, 5.57, 5.33, 4.45, 4.40 (median 4.43; range 3.35–6.41) | -95.96% | 4 → 4 |
| 100 | 110.35, 66.76, 107.20, 111.90, 74.09, 113.07, 117.55, 71.41, 113.42, 121.46 (median 111.12; range 66.76–121.46) | 5.97, 4.82, 3.77, 8.04, 7.30, 7.56, 6.93, 6.40, 5.69, 8.32 (median 6.67; range 3.77–8.32) | -94.00% | 4 → 4 |
| 200 | 116.08, 117.10, 71.32, 111.34, 121.84, 121.90, 69.42, 117.30, 118.68, 74.97 (median 116.59; range 69.42–121.90) | 6.86, 10.34, 9.22, 8.81, 9.99, 10.71, 9.30, 9.62, 9.15, 8.84 (median 9.26; range 6.86–10.71) | -92.06% | 4 → 4 |
| Empty | 108.91, 71.12, 118.94, 120.60, 62.43, 104.33, 66.62, 107.85, 107.90, 69.73 (median 106.09; range 62.43–120.60) | 2.85, 3.33, 2.71, 3.84, 3.29, 3.84, 2.98, 4.00, 2.69, 2.75 (median 3.13; range 2.69–4.00) | -97.05% | 4 → 2 |

| 25-row page plan | Relation | Node | Rows returned | Shared hit blocks |
| --- | --- | --- | --- | --- |
| baseline | hr_departments | Seq Scan | 8572 | 136 |
| baseline | hr_positions | Seq Scan | 9091 | 164 |
| candidate | hr_departments | Bitmap Heap Scan | 21 | 39 |
| candidate | hr_positions | Bitmap Heap Scan | 22 | 41 |

These timings demonstrate catalogue-size savings on a synthetic stress
fixture. They do not estimate a typical production speedup. The count and
page statements retain their original size and SQL. The candidate uses
existing primary key indexes; there is no plan evidence supporting a new
index. The one/full/empty-page and existing deleted-reference behavior run
against real PostgreSQL in [test_hr.py](../backend/tests/test_hr.py).

### Authenticated route survey

Each route below returned 200 using existing fixture login and OTP verification
via FastAPI's in-process ASGI transport. The fixture contains one active project,
one confirmed supervisor update, one submitted report and 1,000 employees
without department or position assignments. One unmeasured warmup preceded
five samples. SQLAlchemy engine events counted statements and read transaction
spans, including authorization, and captured real statement/parameter pairs
for PostgreSQL `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` on the SELECT queries.
The reproducible helper is `query_survey.py` in the evidence folder. The times
include ASGI and authentication work. They exclude external network and are a
small-fixture diagnostic, with no baseline claim. The survey did not fill the
leave-attention or approval lists to scale.

| GET route | Five wall-clock samples in ms | SQL statements | Median summed transaction ms |
| --- | --- | --- | --- |
| `/api/v1/dashboard/summary` | 19.37, 15.76, 21.81, 129.82, 24.49 | 9 | 21.11 |
| `/api/v1/projects?limit=25` | 14.50, 11.47, 12.37, 12.65, 12.63 | 5 | 10.72 |
| `/api/v1/hr/employees?limit=25` | 10.82, 9.59, 8.24, 7.24, 7.47 | 5 | 6.96 |
| `/api/v1/hr/leave/requests?limit=25` | 17.53, 7.88, 9.33, 9.11, 9.28 | 5 | 7.62 |
| `/api/v1/approvals` | 12.18, 12.32, 10.34, 9.21, 10.11 | 7 | 9.41 |
| `/api/v1/analytics/summary` | 14.44, 11.42, 14.26, 11.68, 11.22 | 6 | 10.14 |
| `/api/v1/photos?limit=25` | 16.86, 15.51, 13.44, 9.99, 10.95 | 7 | 11.01 |

Every route’s sampled plan had two top-level index scans. The rest of the
top-level plans were sorts, aggregates, results or limits. The sampled
dashboard’s wall-clock maximum of 129.82 ms is a local outlier. A stable p95
would require more trials on a controlled, representative workload.

## Protected transfer benchmark

The browser harness used one authorized document uploader and a second
director to approve the version. It used exact authenticated content paths,
no-store and no redirects. Five alternating pairs of direct Chrome fetches
checked 200 and exact bytes for 1 KiB and 12 MiB PDFs with 1, 4 and 8 parallel
transfers. This workload measured server and browser transport. It bypassed
the application deadline and so cannot attribute any throughput change to it.

| Bytes × parallel transfers | Baseline samples (ms) | Candidate samples (ms) | Median change |
| --- | --- | --- | --- |
| 1,024 × 1 | 20.0, 15.3, 19.0, 19.2, 19.8 (median 19.2; range 15.3–20.0) | 18.1, 16.8, 19.8, 22.4, 15.1 (median 18.1; range 15.1–22.4) | -5.73% |
| 1,024 × 4 | 53.8, 38.8, 43.7, 36.7, 71.1 (median 43.7; range 36.7–71.1) | 49.5, 38.1, 51.5, 56.1, 39.2 (median 49.5; range 38.1–56.1) | +13.27% |
| 1,024 × 8 | 82.8, 75.2, 84.4, 68.7, 95.1 (median 82.8; range 68.7–95.1) | 107.1, 65.1, 94.0, 97.8, 69.6 (median 94.0; range 65.1–107.1) | +13.53% |
| 12,582,912 × 1 | 97.0, 103.8, 81.5, 91.7, 118.4 (median 97.0; range 81.5–118.4) | 105.4, 103.4, 85.3, 120.5, 83.3 (median 103.4; range 83.3–120.5) | +6.60% |
| 12,582,912 × 4 | 234.9, 191.6, 203.0, 198.0, 285.0 (median 203.0; range 191.6–285.0) | 225.5, 221.1, 185.4, 223.6, 202.2 (median 221.1; range 185.4–225.5) | +8.92% |
| 12,582,912 × 8 | 439.8, 434.4, 525.8, 435.8, 421.4 (median 435.8; range 421.4–525.8) | 382.1, 480.0, 428.1, 387.1, 394.7 (median 394.7; range 382.1–480.0) | -9.43% |

Separately, Chrome network emulation at 600,000 bytes/s and 60 ms latency
exercised the actual Document Library download button for the same 12 MiB
approved PDF in five alternating pairs. The baseline reached its 15-second
client deadline on all five attempts (15,944, 15,927, 15,928, 15,955, and
15,432 ms, median 15,928 ms). The candidate delivered **12,582,912 bytes in
all five attempts** (21,529, 21,549, 21,544, 21,691, and 21,289 ms, median
21,544 ms). The elapsed figures compare failure and completion time, so they
do not indicate a throughput improvement. The local harness
`node /tmp/garrison-ui.i12vVU/slow_download_pairs.mjs /tmp/garrison-ui.i12vVU slow`
uses the same loopback API and disposable data. The parallel direct-fetch
matrix uses `browser_bench_final.mjs` with the `downloads` argument. The code
keeps per-chunk access reauthorization and read bounds unchanged. The focused
unit cases verify
stall detection, no early stop while making progress, the absolute deadline,
caller cancellation, and the hard byte limit. A separate authenticated ASGI
check uploaded a synthetic JPEG of exactly 10,485,760 bytes (201), rejected
one byte more (413) and read back the original bytes through the protected
endpoint (200). The five reads took 140.87, 126.43, 135.00, 147.61 and 162.00 ms.
This was a size-boundary check with real object storage and no comparison to
the baseline. The existing PostgreSQL photo test also revokes project access
after one 1 MiB server-side chunk and verifies that the iterator stops and a
new request returns 404.

A further Chrome check fetched an approved 60 MiB document as an assigned
Group Project Manager (200, 62,914,560 bytes, 536.7 ms unthrottled). A separate
interactive cancellation closed the progress UI, re-enabled the download
button and did not create a download or display an error. For the revocation
check, the manager started the transfer and a director removed that project
membership after the first bytes arrived. Chromium received 7,340,032 bytes
before the existing response stopped. A new authenticated GET returned 404.
Buffered and previously downloaded bytes remain outside portal control. The
single-trial harness `download_boundaries.mjs` is in the evidence folder. Peak
memory, DB round trips during streaming and full photo and document throughput
at all size/concurrency combinations remain unmeasured.

## Verification receipt

The baseline accessibility case passed at five viewport widths in both themes.
An intermediate browser run uncovered two regressions. Generic 404 text
initially discarded the machine code needed to purge a revoked project’s
offline drafts. The candidate keeps the safe internal code while preserving
a common display. The dashboard’s scoped retry was initially outside the
alert region. It now stays inside that accessible region. Subsequent receipts
identify which checks ran on the final patch.

| Working directory | Command or check | Exit and result |
| --- | --- | --- |
| `frontend/` | `bun install --frozen-lockfile` | 0. Bun 1.4.5, checked 295 installs across 343 packages, no changes. |
| `frontend/` | `bun run lint`, `bun run api:types:check`, `bun run build --manifest`, `node scripts/measure-startup.mjs` | All 0. Lint clean, types current, TypeScript and production Vite build passed. |
| `frontend/` | `bun run test` | 0. 135 passed across 19 Vitest files, 0 failed, 0 skipped. |
| `frontend/` | `bun run format:check`, compared with pinned Prettier in an archived baseline | Both 1. Exactly the same 164 paths had format warnings. No new warning paths. |
| `frontend/` | `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | 0. 128 passed, 0 failed, 1 dedicated custody case skipped (5.5 minutes). Included the two added project scenarios, dashboard retry, scope and offline replay, HR, documents, quotations, finance, analytics, and accessibility scenarios. |
| `frontend/` | `SUPPORT_CUSTODY_MODE=single_owner BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2 e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action'` | 0. 1 passed, 0 failed, 0 skipped (6.5 seconds) on the dedicated custody database. |
| `backend/` | `.venv/bin/ruff check .`, `.venv/bin/mypy .`, `.venv/bin/python scripts/export_openapi.py --check` | All 0. Mypy checked 507 source files. OpenAPI current. |
| `backend/` | `.venv/bin/pytest -q tests/test_hr.py::test_employee_directory_limits_catalogue_reads_to_page_ids` | 0. 1 passed (1.20 seconds). New directory lookup regression. |
| `backend/` | `.venv/bin/pytest -q -rs` | 0. 3,086 passed, 0 failed, 6 skipped, 18 warnings (19 minutes 24 seconds). Five forward-097 Docker opt-ins and one maintenance-ingress opt-in were outside the changed migration/ingress scope. No DB availability skips. |
| Root | `docker compose --env-file .env.example -f docker-compose.prod.yml config --no-env-resolution --quiet`, `bash -n deploy/hostinger-release.sh` | Both 0. Configuration validation only. |
| Root | Disposable `linux/arm64` frontend Docker `dist` build and Nginx static smoke | 0. `/login` and `/projects` matched index fallback; the JavaScript entry and `/sw.js` matched built bytes. Only disposable containers were started. |
| Root | `cmp frontend/src/components/layout/portalNavigation.json backend/app/portal_navigation.json`, `git diff --check` | Both 0. Permission fixture, navigation, API contract and Bun lock unchanged. |
| Root | `graphify update .` | 0. Code graph updated. HTML visualization was omitted by Graphify because the graph exceeded its built-in size limit. |

## Rollback

The baseline archive and `candidate.patch` are kept in the local evidence
folder outside the worktree. Inspect
`git diff` first, and reverse this patch only after checking that all affected
files still match the candidate and `git apply --check --reverse` succeeds.
Use the retained baseline and the existing lockfile to rebuild assets if
needed. The patch introduced no schema or persisted-format changes; no
database downgrade, draft removal, cache purge or data repair is required.

## RBAC parity and technical startup follow-up

The baseline is a new build of `f064f35b7fd81c674cf4c70583a499c28f1085b9`.
The worktree was clean at discovery. Baseline, action-projection-only, and
final production builds used the same Bun 1.4.5 lockfile, Node 24.19.0,
Vite 8.3.8, Apple silicon host, Chrome 158, and local settings. The fixture
uses loopback PostgreSQL 19, Redis, and object storage and disables mail
delivery. No hosted or production measurements were taken.

The first technical split deferred the entire authenticated workspace. It
lowered transfers but moved work onto the sign-in path. Median click-to-
workspace time increased from 205 ms to 831 ms in that experiment. A second
split kept the technical shell eager but deferred the directory, raising
first-directory loading time. The retained build keeps the shell and directory
eager. It defers User 360, feedback, and owner security. Authorized section
navigation keeps the existing screen available until a deferred section is
ready. The protected API calls remain tied to the same session and capability
checks.

| Asset metric | Fresh baseline | Projection only | Final | Final change |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap JS, raw / gzip bytes | 223,285 / 69,465 | 223,285 / 69,468 | 223,293 / 69,469 | +8 / +4 |
| Business startup, raw / gzip bytes | 669,955 / 209,173 | 669,955 / 209,174 | 669,839 / 209,180 | −116 / +7 |
| Technical startup, raw / gzip bytes | 407,910 / 110,168 | 407,910 / 110,176 | 366,968 / 103,267 | −40,942 / −6,901 |
| All emitted JS, raw / gzip bytes | 1,983,988 / 543,920 | 1,984,098 / 544,013 | 1,986,517 / 548,458 | +2,529 / +4,538 |
| Entire distribution, bytes | 2,663,065 | 2,663,175 | 2,666,890 | +3,825 |

The technical static gzip closure decreased **6.26%**, with **9.94%**
less actual JS transferred through the technical login and overview in Chrome.
The 10% gzip goals remain open for both hosts. Total emitted JS increased
0.13% raw and 0.83% gzip. The business and offline-required entry paths remain
eager. No overall latency improvement is established.

These selected route closures exclude files already in the host startup
closure. They describe required static imports for each route independently.
For example, Analytics charts can share files already loaded by the Analytics
screen, so the two rows should not be added to estimate a transfer.

| Incremental route closure | Baseline raw / gzip bytes | Projection only raw / gzip bytes | Final raw / gzip bytes |
| --- | ---: | ---: | ---: |
| Projects | 57,920 / 14,866 | 57,920 / 14,871 | 57,928 / 14,876 |
| HR Workspace | 361,394 / 74,199 | 361,394 / 74,206 | 361,394 / 74,200 |
| Analytics | 10,025 / 3,925 | 10,025 / 3,929 | 10,063 / 3,942 |
| Analytics charts | 369,778 / 105,269 | 369,778 / 105,271 | 369,778 / 105,269 |
| Materials | 61,051 / 15,425 | 61,161 / 15,453 | 61,406 / 15,548 |
| Technical User 360 | Eager | Eager | 27,314 / 6,354 |
| Technical feedback | Eager | Eager | 6,171 / 2,242 |
| Technical owner security | Eager | Eager | 11,946 / 3,683 |

The [benchmark](../frontend/scripts/benchmark-portal-performance.mjs)
alternates five matched pairs after a warm-up. It drives the real synthetic
business OTP and technical passkey flows on the compiled production previews.
Technical requests for the support origin are routed to a loopback API with
the required technical Host header. JS transfer totals are cumulative Chrome
DevTools encoded bytes. Timings are per interaction; directory completion
requires a successful directory response. Warm directory return reuses the
session. Materials opens five assigned requests as their synthetic processor.
The first expansion waits for the visible submission. The browser request
count thus distinguishes automatically requested history from explicitly
requested history.

| Milestone | Baseline ms, in trial order | Final ms, in trial order | Median JS bytes, baseline → final |
| --- | --- | --- | ---: |
| Business login field | 64, 63, 54, 81, 65 | 56, 62, 50, 59, 70 | 215,037 → 214,471 |
| Business dashboard | 111, 117, 102, 98, 220 | 199, 99, 197, 101, 110 | 215,037 → 214,471 |
| Technical sign-in enabled | 81, 59, 82, 99, 64 | 63, 70, 98, 62, 74 | 409,000 → 368,337 |
| Technical authenticated overview | 204, 206, 225, 218, 223 | 202, 202, 244, 155, 225 | 409,000 → 368,337 |
| Technical directory first use | 88, 58, 90, 71, 59 | 70, 47, 107, 66, 59 | 409,000 → 368,337 |
| Technical directory warm return | 73, 80, 80, 66, 61 | 86, 78, 75, 70, 63 | 409,000 → 368,337 |
| Materials, five collapsed rows | 755, 724, 741, 745, 730 | 674, 701, 681, 685, 688 | 215,037 → 214,471 |
| Materials, same navigation through first history expansion | 774, 741, 757, 757, 741 | 758, 781, 766, 783, 780 | 215,037 → 214,471 |

Technical cumulative API request counts were 2 at login, 6 at overview, 7
after opening the directory, and 8 after returning to it in each trial. The
Materials register made **5 → 0** history reads when closed, and **5 → 1**
after opening one history, in all five pairs. The direct single-row expansion
defers a confirmed authorized read until needed. The collapsed milestone
includes a network-idle wait. The first history expansion now pays the cost
of that one request. Overview and directory latency ranges overlap. A separate
paired Chrome run confirmed one daily report register GET after the first save
in each of the five baseline and five candidate trials. Cold User 360 and
other technical panels, HR renders, daily report row commits, full route
transfer timings, production long tasks, memory and p95 remain unmeasured.

Separate React profiling builds recorded five matched directory interactions.
The initial directory median stayed at three commits (baseline 3–4, final
3–4). Median summed render duration was 6.6 ms → 6.8 ms (6.4–7.0 and
6.3–6.9 ms). The warm return stayed at three commits in every trial, with
median duration 0.7 ms → 0.9 ms (0.6–0.8 and 0.8–1.0 ms).
These measurements do not establish a render improvement. Profiler code is
absent from the production build.

Reproduce with local guarded services and a fresh disposable browser fixture
database at the checked-in Alembic head. Run `bun install --frozen-lockfile`
and `bun run build --manifest --outDir <absolute-dist>` from `frontend/` for
each source snapshot. Run `node scripts/measure-startup.mjs --dist <absolute-dist>`
on each frozen output, then run
`node scripts/benchmark-portal-performance.mjs <baseline-dist> <candidate-dist>`
with the existing `BROWSER_TEST_*` variables. The raw receipts, source
checkpoint and reversible patch are kept outside the repository at
`/tmp/garrison-parity.EOL6bW`.

### Verification receipt for this follow-up

The candidate is an uncommitted patch on the baseline SHA. The checkout still
points to `main` at the same commit as `origin/main`. The local evidence
folder contains `candidate.patch` and a separate copy of the application and
test diff (`candidate-code.patch`, SHA-256
`cef77e4206eeea94beafda1b4fbabe16632bd28d50a9edac8e3249f6934fddff`).
Concurrent schema and service edits in the shared checkout are outside these
receipts. The scoped patch omits those paths. The historical receipts above
relate to the preceding candidate.

| Directory | Command or scenario | Current result |
| --- | --- | --- |
| `backend/` | `.venv/bin/ruff check .`, `.venv/bin/mypy .`, `.venv/bin/python scripts/export_openapi.py --check` | All exit 0. Mypy checked 508 source files. |
| `backend/` | `.venv/bin/pytest --collect-only -q` | Exit 0. 3,114 collected in 2.00 s. |
| `backend/` | Specified role, project, material, report, attendance, media, workflow, finance and support suites, plus parity and release selectors | Exit 0. 1,072 passed in 488.17 s (`final-targeted-backend.log`). |
| `backend/` | `.venv/bin/pytest -q -rs` | Exit 0. 3,101 passed, six skipped, 34 warnings, 20m 09s. This runtime run started before five additional identity profiles, the bounded projection test and the final manifest linkage update. The changed parity and accounting cases were rerun below. |
| `backend/` | `.venv/bin/pytest -q -rs tests/test_rbac_operation_parity.py tests/test_inventory_accounting.py -k 'registered or reviewed_cases or actions_load_fulfillment or selected_quantities'` | Exit 0. 10 passed, 20 deselected in 42.52 s. Covers all six identity profiles, registry, case links, query count and receipt replay. |
| `backend/` | `.venv/bin/pytest -q -rs tests/test_browser_test_selection.py tests/test_openapi_contract.py tests/test_release_rollback.py tests/test_release_contract.py` | Exit 0. 270 passed in 24.14 s. |
| Isolated baseline plus scoped patch | OpenAPI export check, generated client type check, Ruff, and `pytest -q -rs tests/test_cfg12_approval_boundaries.py tests/test_inventory.py tests/test_inventory_accounting.py -k 'stale_material_stage or quantity_surveyor_submits or material_actions_load or selected_quantities'` | All exit 0. Six PostgreSQL cases passed in 2.61 s after applying the existing migrations to a fresh disposable database. |
| `frontend/` | `bun install --frozen-lockfile`, `bun run api:types`, `bun run api:types:check`, `bun run lint`, `bun run build --manifest`, `node scripts/measure-startup.mjs --dist dist`, `bun run test:browser --list` | All exit 0. The generated client and manifest checks used the retained production source. |
| `frontend/` | `bun run test` | Exit 0. 135 tests in 19 files passed in 0.59 s. |
| `frontend/` | `bun run format:check` and the archived baseline with the same Prettier | Both exit 1. Precisely the same 164 warning paths. |
| `frontend/` | `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | Exit 0. 128 passed, one custody opt-in skipped, 5.8 minutes. Uses the final application build. |
| `frontend/` | `SUPPORT_CUSTODY_MODE=single_owner BROWSER_TEST_PREBUILT=true bun run test:browser --workers=1 e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action'` | Exit 0. One passed in 6.8 s on the dedicated custody database. |
| `frontend/` | `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=1 e2e/support-company-control.e2e.ts -g 'single owner uses Company Control Centre'` | Exit 0. One passed in 6.7 s. This separately reran the enhanced technical test, which blocked the first User 360 download, recovered on the second request, and verified the technical session stayed active. |
| Root | Mirrored navigation comparison, `git diff --check`, production Compose configuration and release shell syntax | All exit 0. |
| Root | Disposable `linux/arm64` frontend Docker build and Nginx static smoke | Exit 0. Both deep-link routes returned the shell. Worker and JavaScript entry bytes matched the built files. |
| Root | `graphify update .` | Exit 0. Code graph rebuilt. Graphify skipped the HTML visualization for exceeding its size limit. |

The six full-backend skips are five forward-097 Docker opt-ins and one
maintenance-ingress opt-in. The patch does not modify those areas. Rollback
instructions above apply to the corresponding code and generated client
contract together. No database or browser state migration is required.

## Branch follow-up

The revised candidate keeps offline entry routes eager and defers online HR
tabs, selected technical sections and the business feedback dialog. The
technical benchmark waits for the actual Operations overview heading after
sign-in. It uses the same synthetic directory-enabled operator and five
alternating matched trials. Full data for every technical capability profile
or deferred HR tab was outside this sample.

| Metric | Baseline | Follow-up | Change |
| --- | ---: | ---: | ---: |
| Business startup closure, raw / gzip bytes | 669,955 / 209,173 | 546,320 / 171,142 | 18.18% less gzip |
| Technical startup closure, raw / gzip bytes | 407,910 / 110,168 | 288,511 / 88,294 | 19.86% less gzip |
| Total distribution bytes | 2,663,065 | 2,593,156 | 2.63% less |
| Chrome JS through business dashboard, median encoded bytes | 215,037 | 176,407 | 17.96% less |
| Chrome JS through technical overview, median encoded bytes | 409,000 | 290,128 | 29.06% less |
| Materials history calls for five collapsed rows | 5 | 0 | Five calls removed |
| Materials history calls after opening one row | 5 | 1 | Four calls removed |

The static gzip reductions meet both 10% size targets. The five dashboard
elapsed samples were 96, 100, 116, 120 and 97 ms before, and 112, 114, 201,
109 and 98 ms after. Technical sign-in through the overview took 151, 136,
120, 124 and 205 ms before, and 122, 134, 205, 207 and 226 ms after.
Both ranges overlap and the medians increased. The byte reductions do not
establish a startup latency improvement. The raw receipt is
`exact-browser.json` in `/tmp/garrison-parity-followup-perf.MARgKA`.

Backend lint, mypy, OpenAPI and the generated client check passed. The
focused authorization, record projection and domain suite passed 19 tests.
The separate affected backend regression selection passed 435 tests.
Vitest passed 136 tests. Both Docker images built, and the backend image
passed `pip check` and application import. The focused Chrome rerun passed
technical deep-link focus and feedback close, reopen and idempotent retry.
These results and the measurements use local disposable services.

## Contextual guidance

### Portal-wide guidance, 23 December 2026

Guidance grew from 16 guides to 83, covering the screens in the
[coverage matrix](GUIDANCE_COVERAGE.md). Both builds used the same lockfile and
`VITE_API_BASE_URL=/api/v1`, measured with
[measure-startup](../frontend/scripts/measure-startup.mjs). The baseline is
`b74e32c9`.

| Measure | Baseline | With guidance | Change |
| --- | ---: | ---: | ---: |
| Business startup JS | 662,976 B | 657,532 B | -5,444 B |
| Business startup JS gzip | 206,632 B | 205,101 B | -1,531 B |
| Technical startup JS | 293,899 B | 295,782 B | +1,883 B |
| Technical startup JS gzip | 90,220 B | 90,892 B | +672 B |
| Distribution | 2,935,886 B | 3,005,567 B | +69,681 B |

Business startup is smaller because copy for pages that load on demand moved
out of the startup registry. The technical portal now loads a small guidance
owner at startup. Its guides and their copy stay in on-demand files. The build
with guidance also contains the unreleased rest-day and final-day settings.
No dependency was added, and opening a guide makes no request.

The sections below record the first guidance release.

### Candidate and measurement method

The inspected local `main`, fetched remote `main` and reference revision all
resolved to `def53822960181d19ca6fa8f51e2a41b996e9abb`. The initial working
tree already had edits in `AGENTS.md`, `docs/README.md`,
`docs/UI_UX_REFINEMENT.md`, `docs/local-handoffs/GARR-87-OPS-04.md` and
`skills-lock.json`. The local recovery directory
`/tmp/garrisons-guidance-checkpoint.BrUmzO` contains the preexisting diff and
dirty-file archive and a pristine `git archive HEAD frontend`. The archive
was made when the detailed contract arrived, after initial guidance work had
started. Its baseline frontend comes from the pinned commit.

The final frontend patch covers 39 files. Its SHA-256 fingerprint is
`8f8f039a91a75befd46835880ac4373add7b78852dbed3708cc6659fc7be238f`,
calculated over sorted changed paths and their file hashes.

The same arm64 macOS host, frozen Bun 1.4.5 lockfile, Node 24.19.0, Vite 8.3.8
and `VITE_API_BASE_URL=/api/v1` were used for both fresh builds. From each
frontend directory, `node scripts/measure-startup.mjs` built an isolated
manifest and measured the deduplicated JavaScript closures. Distribution
bytes include all emitted files. Closure gzip numbers measure static output
and are independent of browser request timings.

| Measure | Pinned baseline | Candidate | Change |
| --- | ---: | ---: | ---: |
| Business startup JS | 546,320 B | 568,226 B | +21,906 B |
| Business startup JS gzip | 171,142 B | 179,302 B | +8,160 B |
| Technical startup JS gzip | 88,294 B | 88,343 B | +49 B |
| Distribution | 2,593,156 B | 2,630,390 B | +37,234 B |

The business startup addition is 32 bytes under the 8 KiB gzip budget. The
technical branch imports no guidance renderer or guidance stylesheet. The
shared Vite entry grew by 103 raw bytes, including preload bookkeeping for
the other branch. The technical closure therefore misses the strict zero-byte
growth target by 49 gzip bytes even though its guidance imports remain empty.
The raw manifests and measurements are represented in `baseline-bundle.json`
and `candidate-bundle.json` in the recovery directory.

### Browser methodology

[The guidance browser scenarios](../frontend/e2e/contextual-guidance.e2e.ts)
run in Chrome 158.0.8127.89 with synthetic credentials and OTPs against
disposable PostgreSQL 19.0, Redis 7.4.12 and object storage. Browser assertions
inspect actual hover, touch, keyboard,
accessibility descriptions, top-layer hit testing and geometry. The BOQ
interaction test records five pointer-to-visible samples, raw layout-shift
entries and API/readiness requests during an idle interval and help use.
Guide expansion is a deliberate input and is recorded separately as a pixel
change in the underlying control position.

The final five hover-to-visible samples were **212, 219, 214, 221 and 226 ms**
with a 219 ms median. They include browser and assertion scheduling after the
configured 200 ms delay. The observer recorded zero raw layout-shift entries.
The tested BOQ action held the same bounding box in all five cycles. Opening
the inline disclosure moved that action down 210 px and closing it restored
its original position. The idle interval and the hover, guide-open and
guide-close cycles each recorded zero API or readiness requests.

The touch drawer was exercised at 320 CSS px. The BOQ scenario checked 375,
390, 768, 1024 and 1440 CSS px, a 667 × 375 landscape viewport and 2× Chromium
visual viewport scaling. The browser exercised dark mode, reduced motion and
forced colors. Cross-tab dismissal kept the project picker in the same place
in both tabs. Screenshots and raw samples are in `verified-evidence` under
the recovery directory.

The tested interaction model follows the
[WAI disclosure pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/),
[WAI tooltip pattern](https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/) and
[hover and focus accessibility criterion](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html).
The browser layer behavior comes from the
[native Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using).

The semantic text and background colors produce measured contrast ratios of
17.87:1 in light mode and 13.78:1 in dark mode for tooltip text. The inline
guide ratios are 17.10:1 and 12.54:1, respectively. These calculations use the
effective theme tokens for the two surfaces. Browser coverage separately
exercises forced colors, reduced motion and focus behavior.

### Verification receipts

| Directory | Executed check | Result |
| --- | --- | --- |
| `frontend/` | `bun install --frozen-lockfile` | Exit 0. The manifest and lockfile stayed byte-identical. |
| `frontend/` | `bun run lint`, `bun run api:types:check`, `bun run build --manifest` | Exit 0. API clients matched the existing OpenAPI contract and the production build included the business help styles. |
| `frontend/` | `bun run test` | Exit 0. 160 passed across 23 Vitest files. |
| `frontend/` | `bun run test:browser --list` | Exit 0. 138 scenarios across 22 files, including nine guidance scenarios. The existing selector collected the new spec by filename and selected full coverage for a primitive or registry edit. |
| `frontend/` | `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2 e2e/contextual-guidance.e2e.ts e2e/reliability-accessibility.e2e.ts e2e/offline-isolation.e2e.ts e2e/project-setup.e2e.ts e2e/business-roles.e2e.ts e2e/materials-analytics.e2e.ts e2e/quotations.e2e.ts` | Exit 0. 85 passed in 5.0 minutes on the preceding candidate. The later drawer adjustment is covered by the focused navigation rerun and final ordinary suite. |
| `frontend/` | Navigation and guidance rerun with `--workers=2 -g 'touch navigation\|tooltip bounds\|mobile navigation contains'` | Exit 0. Three passed on the final build in 9.3 seconds. |
| `frontend/` | `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` with a separate local artifact directory | Exit 0. 137 passed in 5.7 minutes and the dedicated custody case skipped by design in this invocation. All nine context guidance cases passed. |
| `frontend/` | `SUPPORT_CUSTODY_MODE=single_owner BROWSER_TEST_PREBUILT=true bun run test:browser --workers=1 e2e/support-identity.e2e.ts -g 'single owner confirms a protected account action'` with a separate local artifact directory | Exit 0. One passed in 6.9 seconds against a dedicated custody database. |
| `backend/` | `.venv/bin/pytest -q -rs tests/test_permissions.py tests/test_authorization_matrix.py tests/test_role_scope_guards.py tests/test_rbac_action_projections.py tests/test_browser_test_selection.py` | Exit 0. 171 passed on disposable PostgreSQL in 28.57 seconds. |
| Root | Mirrored navigation `cmp`, `graphify update .`, `git diff --check` | Exit 0. The source graph was rebuilt and the navigation policies match. |

During the first combined browser run, closed guide content and explicitly
labeled quotation headers caused five locator collisions. The guide now
mounts its content only when expanded, and quotation form labels remain
distinct. The linked-employee scenario timed out because its synthetic
employees were outside the first picker page. The scenario now uses the
existing search fields before selecting the same IDs and retains its original
workflow assertions. The first full run also exposed the drawer Tab-order
regression and two leave tests that relied on the heading's parent element.
The tooltip now follows the drawer links, and the leave checks select the
exact seeded request. The zoom scenario checks the rendered inline fallback
when a native popup cannot fit.

### Finding disposition

| Finding | Status | Evidence and remaining scope |
| --- | --- | --- |
| HLP-00 | Complete | Pinned and fetched SHAs matched. The preserved files and checkpoint timing are recorded above. |
| HLP-01 | Complete | The inventory traces eligibility to existing scopes and record actions. The owner, generation and denied-view selectors have targeted unit and browser evidence. |
| HLP-02 | Complete | Static, typed IDs and bounded copy compiled. Source references and hints are centralized in the registry. |
| HLP-03 | Complete | Reload, account and view isolation, cross-tab dismissal, malformed records, revision changes and blocked storage were exercised. |
| HLP-04 | Complete on Chrome | Real hover, focus, touch, Escape, modal, drawer and overflow-table checks passed. The constrained inline fallback and unavailable native API were exercised. |
| HLP-05 | Partial | Inline expansion, collapse and the two-tab hint geometry were measured. Unsolicited layout shifts during hydration across every portal route remain unmeasured. |
| HLP-06 | Partial | The integrations and owning action gates are in place. Browser coverage pairs allowed and denied cases for selected states. Dedicated guidance coverage for every material and supervisor review action remains open. |
| HLP-07 | Partial | Role-specific Finance and quotation guidance, owned My HR leave and HR rerouting passed. Dedicated guidance coverage for every quotation attachment and payroll snapshot state remains open. |
| HLP-08 | Complete for warmed views | Help opened with networking disabled on the reporting view. Existing session, access-loss and offline isolation regressions passed. |
| HLP-09 | Complete | Vitest covered eligibility, preferences, timers and geometry. Existing error normalization tests ran in the same suite. |
| HLP-10 | Complete for the local suite | The ordinary Chrome suite and the separate custody case passed. Touch and zoom evidence uses Chrome emulation. Physical devices and other browser engines were outside the measured run. |
| HLP-11 | Partial | The business gzip budget passed. The technical entry misses the strict zero-byte growth target by 49 gzip bytes. |

Use the [integration inventory](UI_UX_REFINEMENT.md#contextual-guidance) for
the source-to-copy mapping. Roll back guidance by reverting its scoped
frontend and documentation changes. Existing dismissal markers are inert
when the registry no longer references them. They require no storage cleanup
or changes to records.

## Local engineering completion measurements

The intake includes the ten pre-existing workspace edits on `588432049b7e`.
These measurements used Mac16,11, Python 3.14.7, PostgreSQL 19.0, Node 24.19.0,
Bun 1.4.5 and Chrome 158.0.8127.108 with disposable fixtures. Raw samples and
plans remain in the private verification checkpoint.

### FE-01 and FE-02

Five alternating builds per source produced identical byte counts within each
variant. The build used [measure-startup](../frontend/scripts/measure-startup.mjs)
with the production Vite configuration.

| Variant | Business raw / gzip bytes | Technical raw / gzip bytes |
| --- | ---: | ---: |
| Intake | 575,635 / 182,143 | 289,266 / 88,514 |
| Candidate with the four guidance integrations and registry changes reverted | 577,084 / 182,043 | 289,232 / 88,490 |
| Candidate | 577,609 / 182,210 | 289,232 / 88,488 |

The integrated gzip changes were +0.037% and −0.029%, within the 2% caps.
Guidance added 167 gzip bytes to the business closure and no raw bytes to
the technical closure. The technical gzip difference was −2 bytes.

| Report typing workload | Intake scripting | Labeled rows before memoization | Candidate scripting |
| --- | ---: | ---: | ---: |
| 1 manpower row | 60.546 ms | 63.345 ms | 56.695 ms |
| 25 manpower rows | 79.523 ms | 109.140 ms | 42.700 ms |
| 100 manpower rows | 194.000 ms | 304.000 ms | 43.076 ms |

Each typing sample used 30 interactions after five warmups, 3× Chromium CPU
throttling and the production build. The 100-row interaction median/p95
was 16.50/18.00 ms at intake and 16.65/17.40 ms on the candidate. The
candidate skips rebuilding unchanged resource row markup on edits to other
fields. The scripting reduction exceeded 20%; the interaction p95 reduction
was about 3.3%. These CDP timings do not quantify React Profiler commit cost
or retained heap after garbage collection.

A separate loopback probe used the repository's portal benchmark with
outbound browser requests disallowed, worker registration blocked for
the timing comparison and a synthetic WebAuthn authenticator. It alternated
five fresh contexts per build after one warmup. Routing disables the HTTP
cache in this probe. The dashboard return is a same-session navigation.

| Probe | Intake median (range), ms | Candidate median (range), ms |
| --- | ---: | ---: |
| Cold business login | 56 (52–65) | 52 (51–64) |
| Verified login to dashboard | 97 (95–98) | 111 (97–215) |
| Dashboard return | 109 (108–111) | 110 (107–114) |
| Technical login | 68 (55–71) | 68 (59–71) |
| Passkey to overview | 116 (114–117) | 115 (114–117) |
| People & Access first open / return | 50 / 49 | 51 / 49 |
| Material register before opening history | 633 (629–725) | 632 (627–634) |
| Material register through history opening | 742 (720–825) | 720 (717–742) |

The login-to-dashboard sample regressed in this probe and included a
215 ms candidate outlier. API counts stayed at seven during sign-in,
seven through technical first use and 18 through the collapsed material
register. Expansion added exactly one history read in each build.
These short independent samples do not establish a startup latency
improvement or the requested cross-view p95 target. Ordinary Chrome also
measured five cold login and five same-session dashboard visits on the
candidate with medians of 65 and 115 ms.

The document preview probe repeated 30 authorized open and Escape-close
cycles per build using identical synthetic records. Both builds created and
revoked exactly 30 Blob URLs during the loops, returned focus to View and
left zero live preview URLs. This resource counter covers the document
preview, with heap, timers and other panel lifecycle counts still open.

The stock selection probe resolved valid A and B requests behind a barrier
and then selected C. Intake left A and B in flight. The candidate canceled
both and rendered C. The separate unpaged picker and paged item register
continue to serve different shapes. Initial request count was not reduced
by the cancellation change.

### DB-01

The offboarding register joins clearance against the same authorized case
selection in one statement. The fixture used five clearance entries per
case, compared serialized responses by SHA-256, and counted SQL including
authentication. Each case size used five warmups and 20 reads per variant.

| Case count | SQL statements, intake → candidate | Median ms | p95 ms | Sample range ms |
| ---: | --- | --- | --- | --- |
| 1 | 6 → 6 | 4.386 → 4.872 | 5.562 → 5.248 | 3.935–7.401 → 4.067–5.601 |
| 25 | 30 → 6 | 8.987 → 5.234 | 28.237 → 5.651 | 8.457–36.113 → 5.061–5.668 |
| 100 | 105 → 6 | 23.690 → 9.474 | 25.679 → 10.730 | 21.915–102.186 → 8.389–11.403 |

`EXPLAIN (ANALYZE, BUFFERS)` on 100 cases showed the clearance sort
returning five rows in one loop with eight shared hits per representative
intake query. The batched sort returned 500 rows in one loop with ten hits.
Both samples had zero shared reads. Exact responses matched for all three
sizes. Single-row median rose by 0.486 ms. Retaining the batched statement
removes the page-size dependent round trips without an index or migration.
Separate transaction-span and matched workload probes for the other domains
remain open.

### PWA-01 and contextual help

A foreground upload received the real stale-revision HTTP 409 after its
IndexedDB claim had been replaced. Intake marked the draft conflicted from
the departed claim. The candidate preserved the saved draft, the replacement
claim and the original file, with zero resulting photos. The foreground and
worker both require a successful current-claim update before marking conflict.
The current database version, ownership, claim expiry and retry rules remain
compatible. The claim test uses a deterministic replacement. A separate
Chrome probe switched the actual intake and candidate production assets on
one loopback origin. It interrupted the new worker's install with a failed
shell asset, verified the previous controller and cached shell remained
active, and activated the candidate with two old tabs open. The queued file
survived both transitions. With the app tabs closed, standalone sync saved
exactly one report and one file. That probe passed in 9.3 s. The remaining
old/new asset combinations and other browser engines remain open.

| Finding | Candidate disposition |
| --- | --- |
| HLP-05 | Existing hover, inline guide, fallback, contrast-mode and geometry cases cover representative routes. A complete hydration layout-shift survey remains open. |
| HLP-06 | Inventory help maps every typed request action from the current projection. Supervisor submission help uses the returned submit action. Browser evidence includes reserve followed by issue. Per-action review, revision and scope-loss variants remain open. |
| HLP-07 | Quotation help distinguishes a permitted first attachment and withholds record help during refresh. Frozen payroll status copy uses the existing authorized snapshot surface. The complete attachment/payroll/offer/onboarding state matrix remains open. |
| HLP-11 | All five controlled builds showed no growth in the technical closure when adding guidance. The business addition and integrated closure costs are recorded above. |

Revert affected UI, guide or offline modules as a group with their existing
worker assets where relevant. Leave IndexedDB, queued payloads and dismissed
hints in place. Revert the offboarding SELECT and serializer change together;
no database schema rollback is involved.

## Focused audit follow-up

The clean intake on `main` and remote `main` were both
`8214ce5eff8c22bf620cb478ee2a515091ff54f0`. Rebuilding that source and the local
candidate with Node 24.19.0, Bun 1.4.5, and the existing
[production startup measurement](../frontend/scripts/measure-startup.mjs) gave
these static entry sizes. The technical closure has the same raw size.

| Entry | Intake raw / gzip bytes | Candidate raw / gzip bytes |
| --- | ---: | ---: |
| Business | 577,609 / 182,178 | 578,852 / 182,575 |
| Technical | 289,232 / 88,494 | 289,232 / 88,484 |

### Authenticated PostgreSQL register profiles

Run the [opt-in profile](../backend/tests/profile_registers.py) from `backend/`
with `.venv/bin/python -m pytest -q -s tests/profile_registers.py` on a fresh
disposable PostgreSQL database named `garrison_backend_test`, loopback object
storage, and `APP_ENV=test`. The database must be at Alembic head. The test seeds
two projects, 1,000 items, 3,000 movements, 800 material requests with approvals,
and 1,200 documents with 3,600 versions. Document fixtures include foreign and
financial records that the scoped role must never see.

On PostgreSQL 19.0 with Python 3.14.7, each read used three warmups and 20
measured samples. Counts include authorization. Queries on the five paginated
registers had the same counts at 1, 25, and 100 rows. Every repeat verified the
serialized response hash. The fixture also checks the expected project and
classification of scoped record rows.

| Request | Statements | Median / p95 at 100 rows or unpaged, ms |
| --- | ---: | ---: |
| Inventory locations | 5 | 5.20 / 6.37 |
| Low stock | 5 | 5.10 / 5.39 |
| Items | 5 | 7.40 / 9.45 |
| Movements | 7 | 10.72 / 31.72 |
| Material requests | 9 | 17.87 / 29.27 |
| Searched documents | 9 | 18.52 / 26.73 |
| Document versions | 8 | 5.03 / 5.61 |
| Approval inbox | 6 | 8.99 / 12.18 |
| Approval outbox | 7 | 8.38 / 8.95 |
| Dashboard | 8 | 11.63 / 15.45 |
| Project-scoped analytics | 5 | 7.51 / 8.19 |

The disposable run writes `register-profiles.json` under pytest's temporary
directory. It contains raw request samples, response hashes, transaction spans,
and `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` results for the actual reads. The
100-row document search plan returned 100 rows in one root loop with 132 shared
buffer hits and zero shared reads. Movement and inbox queries returned 100 rows
in one root loop with 50 and 22 shared hits respectively.

Five receipt, approval, and document-version writes had median request times of
11.72, 9.53, and 24.45 ms. Medians for the summed SQL spans to commit or rollback
request were 6.86, 5.32, and 18.80 ms. Median repeated requests took 7.02,
6.89, and 13.47 ms respectively. The receipt and upload repeats returned the
same records, and the approval repeat returned 409. Each new version made one
storage call with an open SQL transaction. Replaying the stored receipt made
none. The upload service holds the document lock to allocate the version and
publish the matching receipt with the record. The profile records both the
storage overlap and the open transaction so a future change can be compared
against exact-replay and durable version-count assertions.

A separate session held a stock row for 21.10 ms after the write reached its
locking statement. The locking statement took 21.47 ms and the write committed
exactly one quantity increase after release. The measurement includes statement
execution as well as the wait. Neither the bounded reads nor the current write
evidence justified changing an index, storage staging, or lock order.

### Layout and pipeline observations

A matched 390 px Chrome probe captured no-input layout-shift entries through
network settlement on 22 authorized director routes. The raw per-route sums
were 0.2337 to 0.1924 for Dashboard, 0.1398 to 0.0985 for Daily Report, and
0.0420 to 0.0006 for Materials. These are single lab navigation samples.
The deterministic readiness test isolates a 37 CSS px movement of the main
content at initial connection confirmation. Dashboard still has an
independent summary-loading shift.

Five successful hosted push runs had the same five check names. Recorded job
durations differed with the commits and selected browser work.

| CI run | Backend shard 1 | Backend shard 2 | Frontend job |
| --- | ---: | ---: | ---: |
| [46940155237](https://github.com/nirzaf/garrison-investments/actions/runs/46940155237) | 559 s | 896 s | 231 s |
| [46915950047](https://github.com/nirzaf/garrison-investments/actions/runs/46915950047) | 767 s | 1,119 s | 950 s |
| [46909003492](https://github.com/nirzaf/garrison-investments/actions/runs/46909003492) | 647 s | 1,588 s | 1,056 s |
| [46870452594](https://github.com/nirzaf/garrison-investments/actions/runs/46870452594) | 445 s | 1,167 s | 213 s |
| [46727375908](https://github.com/nirzaf/garrison-investments/actions/runs/46727375908) | 478 s | 1,047 s | 997 s |

The second backend shard was the longest job in each sample. Different test
inventories, browser selection and runner timings prevent a matched speed
claim. Workflows, dependency pins and shard assignment remain unchanged.
The current change selector requests all browser specs.

### Dashboard initial-summary follow-up, 3 December 2026

Three matched 390 px Chrome navigations used the authenticated director
fixture and measured no-input layout-shift entries through network settlement.
The comparison build from `b632e454` produced sums of 0.1924, 0.1980, and 0.1980.
The local dashboard follow-up produced zero in all three probes. A separate
delayed-summary regression confirms birthdays and anniversaries still fetch
in parallel. The sample describes cold dashboard navigation in this fixture.
It does not cover later changes to project lists, all roles, or production
field measurements.

The same-build measurement reported business startup closure growth from
182,570 to 182,590 gzip bytes and support closure growth from 88,482 to
88,497 gzip bytes. The support closure held at 289,232 raw bytes. The
comparison is a bundle-size observation. First-use and render timings for
other route families remain open.

## Shared register refresh on 4 December 2026

The intake was `076eb73a`. Matched production builds used Node 24 and Bun
1.4.5 with the existing lockfile. The same startup measurement script reported:

| Static JavaScript closure | Intake gzip bytes | Candidate gzip bytes |
| --- | ---: | ---: |
| Business | 183,528 | 183,514 |
| Technical support | 88,484 | 88,488 |

Both byte differences are below 0.02%. The changes adjust shared table
formatting and pagination announcements.

One isolated Chrome DevTools trace of the candidate login page measured LCP
at 357 ms and CLS at 0.01 on loopback with no CPU or network throttling.
This sample covers the public login surface. Representative mobile, authenticated
route, interaction latency, long-task, and repeated-navigation heap measurements
remain outstanding. The trace contains no production data.

The existing five-sample browser probe measured median time to the login email
field at 67 ms on intake and 64 ms on the candidate. Median time to the
dashboard heading was 115 ms on intake and 116 ms on the candidate. These
loopback samples were collected during separate test runs with different
parallel activity. Treat the navigation-to-element timings as descriptive
samples with uncontrolled background load.
