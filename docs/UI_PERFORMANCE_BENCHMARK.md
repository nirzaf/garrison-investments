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
