# Business PDFs

The portal prepares PDFs on demand from records the current account can read.
Use the document controls in the owning view. A preview opens an authenticated
browser copy. **Generate and save PDF** saves a new quotation attachment version
after a separate confirmation.

## Document inventory

All paths are under `/api/v1`.

| Document | Endpoint | Source and access | Retention |
| --- | --- | --- | --- |
| Official daily report | `GET /reports/{report_id}/pdf` | Approved report and the existing export eligibility. Includes the authorized project name and code. | One canonical ready export for new generation. Historical bytes and references are preserved. |
| Daily report evidence copy | `GET /reports/{report_id}/evidence.pdf` | Approved report and the existing export eligibility. Optional repeated `photo_id` values select currently readable report photos or exact linked supervisor submission evidence. | Private request only. |
| Supervisor site progress | `GET /supervisor-updates/{update_id}/pdf` | Exact visible update, submitted revision and authorized review history. Optional selected photos use the existing update and classification checks. Supply `project_id` when the existing submit-only reader requires it. | Private request only. |
| Quotation record summary | `GET /quotations/{quotation_id}/record-summary.pdf` | Own quotations for GPM/MEP and current company read scope for directors. Prints the saved aggregate amount and describes the output as a record summary. | Private request only. |
| Itemized quotation preview | `POST /quotations/{quotation_id}/pdf/preview` | Own GPM/MEP quotation with the current revision and explicit itemization. Returns the source digest in `X-Document-Digest`. | Private request only. Preview is marked **PREVIEW — NOT ISSUED**. |
| Save itemized quotation PDF | `POST /quotations/{quotation_id}/pdf/generate` | Own GPM/MEP quotation, matching revision and preview digest, and required `Idempotency-Key`. | Creates one immutable attachment version. Exact replay returns that version. |
| Quotation PDF history | `GET /quotations/{quotation_id}/attachments` and `GET /quotations/{quotation_id}/attachments/{attachment_id}/content` | Current quotation view scope, with the exact attachment nested under the quotation. Listing max 50 per page. Content supports one byte range. | Both uploaded and generated versions are retained. The legacy download and preview still select the latest. |
| Invoice record | `GET /finance/invoices/{invoice_id}/record.pdf` | Existing financial read and current project access. Exact projected invoice amounts and status. | Private request only. |
| Payment record | `GET /finance/invoices/{invoice_id}/payments/{payment_id}/record.pdf` | Exact visible payment on the authorized invoice. | Private request only. Marked **NOT PROOF OF BANK SETTLEMENT**. |
| Published payslip | `GET /hr/me/payslips/{run_id}/pdf` | Linked employee's own digest-verified publication from an approved run and locked period. | Private request only. No plaintext HR object is created. |
| Issued HR letter | `GET /hr/me/letters/{letter_id}/pdf` and `GET /hr/employees/{employee_id}/letters/{letter_id}/pdf` | Linked employee or already authorized staff. Only issued content is printed. The staff route retains compensation-sensitive filtering. | Private request only. Uses the retained encrypted subject and body. |
| Draft offer | `POST /hr/offers/{offer_id}/pdf/preview` | Recruitment management, document management and sensitive employee access, exact saved draft version and current candidate application. | Private request only. The approved, pinned candidate file and independent review workflow continue separately. |
| Payroll snapshot summary | `GET /hr/payroll/runs/{run_id}/summary.pdf` | Existing sensitive payroll read, approved digest-verified snapshot. Prints frozen totals and publication/closure timestamps. | Private request only. No per-employee or bank data. |
| BOQ and project status | `GET /projects/{project_id}/boq.pdf` and `GET /projects/{project_id}/status.pdf` | Exact project detail and timeline access. BOQ rates and financial status totals require the corresponding existing financial projection. | Private request only. |
| Material request | `GET /inventory/requests/{request_id}/pdf` | Scoped request and current submission history. Draft access is owner-only. | Private request only. |
| Stock movement record | `GET /inventory/movements/{movement_id}/pdf` | Exact currently visible committed movement. Receipt and issue labels follow its actual movement type. | Private request only. |
| Inventory registration | `GET /inventory/registrations/{registration_id}/pdf` | Exact visible registration and permitted history. | Private request only. |
| Stock page | `GET /inventory/stock.pdf` | Current catalogue search and page at one visible `location_id`. Includes location balances for up to 200 displayed items. | Private request only. |
| Site attendance | `GET /hr/site-attendance/report.pdf` | Existing attendance and completeness rules for an explicit project and work date. Includes the current page of up to 100 recorded entries. | Private request only. |
| Management and project analytics | `GET /export/management-summary` and `GET /export/project-progress.pdf` | Existing management scope, project/date/location/department filters, and financial or inventory visibility where applicable. | Private request only. XLSX exports remain available. |
| Aggregate HR summary | `GET /hr/reports/summary.pdf` | Current HR report permission and aggregate summary filters. | Private request only. XLSX and CSV remain available. |

## Commercial and document rules

- Item gross is quantity × rate rounded to two decimals using half-up rounding.
  Subtract the explicit line discounts and add the explicit tax amount once.
  The final total must equal the saved quotation amount in its stored currency.
  Generate only after previewing the same source. A save preserves the saved
  status, amount and date, and sends no client mail.
- Retained quotation history labels uploads and generated versions. Generated
  versions store the source revision, preview digest, template version and
  generation time. The frozen composition remains internal. Uploaded versions
  have no generation metadata. [Quotation schema](schema/quotations.md)
- Invoice and payment documents record existing financial data. The records
  lack a stored currency code, so the PDF identifies the missing currency and
  labels the current business display currency separately. Customer tax
  issuance, payment execution and bank settlement certification remain
  outside these workflows.
- The renderer uses `garrisons-print-v1`, the existing company display name,
  ReportLab’s standard Helvetica print fonts and A4 pages. Long tables repeat
  their headings. Text is escaped and wrapped. Characters outside the
  supported font repertoire produce `PDF_UNSUPPORTED_TEXT`.
- One generation accepts up to 1,000 rows, 100,000 text characters, 100 pages,
  and 20 MiB of output. Select up to 20 distinct authorized thumbnails, each
  up to 1 MiB and 2,048 pixels per side with at most four million decoded
  pixels. Narrow the existing filters if a document exceeds a limit.
- The on-demand renderer runs at most two jobs per API process. Queue wait
  is five seconds and the render wait is 30 seconds. A timed-out render
  retains its slot until it settles. `PDF_GENERATION_BUSY` includes a
  five-second `Retry-After`. `PDF_SOURCE_CHANGED` requires a fresh preview or
  refresh before retry.

## Access and recovery

Generated report and quotation PDFs remain part of the existing storage and backup inventory. The [SharePoint file archive pilot](SHAREPOINT_ARCHIVE.md) is limited to eligible superseded Document Library PDFs.

New generated documents are delivered with private, no-store headers and
SHA-256 identification. The service rechecks the current account and source
before delivery and on each chunk. The portal aborts pending requests and
releases temporary previews on scope changes or close. Bytes already delivered
or saved by the user remain outside portal control. PDF requests require a live
authorized session. The service worker continues to exclude protected routes
from its caches.

The approved daily report worker retains its existing outbox and mail flow.
It stages new bytes before locking the report and publishes one ready version.
The export stores its generation SHA-256. Downloads compare the bytes to that
checksum and return `FILE_OBJECT_INVALID` when it differs.
If a retained report object is missing, its original reference is preserved
and the download returns `FILE_OBJECT_MISSING`. Restore the exact original
from a verified backup. Evidence copies are produced separately.

Migration `202605310119` extends quotation attachments additively. Preserve the
schema, retained objects and idempotency receipts during a verified application
rollback. The previous uploader can still write on the new schema. Use the
existing backup enumeration to recover every attachment version and ready
report export, and verify hashes when restoring them. [Release and recovery runbook](OPERATIONS_AND_DEPLOYMENT.md)

Migration `202605310120` also recovers original report checksums when a single
export can be paired with a single generation audit event that recorded a valid
checksum. Older exports without recorded provenance keep their existing bounded
download checks and omit the canonical SHA-256 header.
[Report export schema](schema/report_exports.md)

## Local verification

- Baseline `9fc93292a77253aa935da6387c7b37b9e6a4a117`. Local verification uses
  isolated PostgreSQL 19, Redis and synthetic S3-compatible storage. ReportLab
  5.1.0, Python 3.14.7, Bun 1.4.5 and Node 24.19.0 match the local measurements.
- The service inventory contains 575 HTTP method/path entries, with 22
  additions mapped to named local authorization tests. Use the
  [operation manifest](../backend/tests/rbac_operation_cases.json) and
  [API specification](openapi.json) for exact paths and error shapes.
- Baseline testing reproduced two ready export rows pointing to the same
  deterministic object key when the retained report bytes disappeared. The new
  test exercises two concurrent authorized PDF reads, one ready row, identical
  bytes, and a recovery error after removing only the synthetic object.
- Startup measurement after the evidence controls were deferred to explicit
  expansion measured 179,302 B → 182,017 B gzip for the business startup
  closure, an increase of 2,715 B. The support closure measured 88,343 B →
  88,382 B gzip. The business/support entry split remains in place. Five
  alternating Chrome trials showed equal median startup API request counts.
- Five alternating render trials used the same synthetic inputs in fresh
  processes. The table reports medians and ranges in milliseconds. The
  wrapping and repeated headers increase render time. These samples exclude
  API and storage time.

  | Document and workload | Baseline median (range) | Candidate median (range) |
  | --- | ---: | ---: |
  | Daily report with 55 material rows | 5.858 (5.534–5.870) | 20.884 (20.583–21.219) |
  | Management summary with 24 projects and 55 materials | 3.574 (3.347–3.812) | 17.240 (16.903–17.797) |
  | HR summary with 15 metrics | 0.998 (0.886–1.208) | 2.752 (2.661–2.906) |

- A separate renderer probe completed a 1,000-row document in 196.71 ms
  and eight concurrent 1,000-row requests in 1.70 seconds at the last
  completion. A 100-row document with 20 small synthetic photos took
  34.09 ms. These are local measurements of synthetic inputs.
- Five isolated authorized quotation summary API batches at 1, 4, and 8
  concurrent requests took median wall times of 17.58, 43.35, and 87.42 ms.
  Each batch issued 11 PostgreSQL statements per request. All requests
  returned HTTP 200 from the restored disposable fixture.
- The new provenance migration ran on a fresh database and on a populated
  predecessor. The old upload kept its quotation ID, version, SHA-256,
  record revision and idempotency receipt. Running the previous binary
  against the migrated database produced a successful upload and download.
  The pinned Linux backend and frontend images built locally, and an
  authenticated quotation summary read in the backend image returned valid
  2,135-byte PDF content with a verified response hash.
- The focused PDF, quotation, HR, finance, project, attendance, inventory,
  registration, reporting, browser selection, operation inventory and backup
  checks passed 487 tests. The frontend passed all 164 Vitest tests. The
  generated-quotation Chrome test exercises the action on 320, 375, 390, 768,
  1024 and 1440 CSS pixels. At 390 pixels, touch and keyboard checks in light
  and dark verified 44-pixel controls and return of focus to the preview button.

The sample review extracted and inspected 36 pages from 26 synthetic
documents, including all implemented templates and multi-page report,
analytics and supervisor evidence examples. The disposable capture and
restore verified seven object checksums. The older upload, generated
quotation version and ready report kept their original hashes. The restored
quotation downloads returned the original bytes to the owner and HTTP 404 to
an unrelated account. The exercise used the legacy checksum-only backup
format. Production recovery and business print sign-off still require the
approved acceptance procedure.

Check the current candidate's CI, exact deployment receipt, and public
readiness separately from these synthetic checks.

### Local engineering completion candidate

[The renderer](../backend/app/services/pdf_rendering.py) reuses validated
paragraph markup for repeated text within one table, with a 128-entry bound.
ReportLab still creates and lays out each cell using the existing style.
Five alternating pure-render trials per fixture used the same source settings
and deterministic output. All 20 pairs matched by SHA-256.

| Synthetic input | Pages / bytes | Intake median (range), ms | Candidate median (range), ms | Peak traced Python allocations, intake → candidate |
| --- | ---: | ---: | ---: | ---: |
| One row | 1 / 2,301 | 1.681 (1.646–1.849) | 1.704 (1.657–1.733) | 382,782 → 382,278 bytes |
| 100 rows | 6 / 11,513 | 38.419 (38.135–39.065) | 37.570 (36.981–37.928) | 1,895,397 → 1,882,016 bytes |
| 1,000 rows | 51 / 94,420 | 468.058 (465.905–480.552) | 458.633 (455.692–498.534) | 18,583,702 → 18,479,046 bytes |
| Portrait and landscape evidence | 2 / 5,025 | 4.373 (4.154–4.404) | 4.432 (4.302–4.709) | 651,194 → 650,247 bytes |

The allocation samples ran separately with one tracing run per fixture.
Text checks confirmed repeated headers, exact decimal precision and missing
values. Raster review covered a page of the 51-page fixture and the evidence
pages. The 100-row speed difference was small but consistent across these
samples. Single-row and evidence medians were slightly higher, and the
1,000-row ranges overlap.

The [renderer tests](../backend/tests/test_pdf_rendering.py) occupy both
render slots, submit six more requests and assert the existing busy contract.
The focused run also includes authorized document and photo delivery, report,
quotation and archive/restore regressions. The complete per-adapter raster,
end-to-end render latency and revocation matrix remains open. This change
keeps `garrisons-print-v1`, limits, hashes and already-issued bytes. Reverting
the formatter and compatible tests requires no regeneration or restoration
of retained files. [Candidate checks](role-parity-audit.md#engineering-completion-verification)

## Focused audit follow-up

The [authorized delivery fixtures](../backend/tests/test_pdf_documents.py)
produced seven synthetic documents for raster review. The review inspected both
pages of the official daily report and evidence copy, plus one-page invoice,
payment, BOQ, project status and project-progress documents. Headings, tables,
financial disclaimers, footers and page numbering were visible in the reviewed
pages. The fixtures assert retained-report identity, classified and scoped
content, and loss of project membership while rendering.

The shared renderer was also exercised with synthetic 1-, 100-, and 1,000-row
tables and mixed portrait and landscape evidence. The table outputs had 1, 6,
and 51 pages and measured 2,301, 11,513, and 94,420 bytes respectively. The
first and last pages retained their table headers and final values. The
two-page evidence fixture measured 5,025 bytes. Five alternating intake and
candidate trials warmed the renderer before each sample. All samples within
each fixture had identical SHA-256 digests across both builds.

| Renderer fixture | Intake median (range), ms | Candidate median (range), ms | Candidate peak Python allocations |
| --- | ---: | ---: | ---: |
| 1 row | 1.73 (1.64–2.04) | 1.67 (1.65–1.86) | 381,922 bytes |
| 100 rows | 38.28 (37.81–39.72) | 39.86 (38.24–55.66) | 1,891,364 bytes |
| 1,000 rows | 499.25 (462.94–501.64) | 485.39 (454.90–497.59) | 18,486,478 bytes |
| Two-page evidence | 4.72 (4.34–5.00) | 4.80 (4.51–6.05) | 650,882 bytes |

The peak allocation sample was measured separately from elapsed time.
The observed intervals overlap. The renderer has no source changes.

The [renderer capacity test](../backend/tests/test_pdf_rendering.py) holds both
render slots during cancellation and after a caller timeout. All six queued
requests return the existing 503 with `PDF_GENERATION_BUSY` and `Retry-After`.
The abandoned streams close when their workers settle and a new request
successfully acquires capacity. Application rendering, templates, and retained
bytes have no changes in this pass. A per-template visual and timing matrix
remains open for adapters beyond these samples.

Authenticated ASGI request timing was recorded separately under synthetic
fixtures. The observations include 15.67–35.44 ms for invoice records,
12.88–13.85 ms for nested payment records, 73.02–84.39 ms for the canonical
daily report, and 20.71 ms for the report evidence copy. These timings
include request authorization and handler work. The sample sizes are one
or two per route, so they do not estimate production tail latency.

In a supplemental pass, the existing inventory, HR, site-attendance, and
quotation integration cases plus scoped supervisor and analytics fixtures
produced 16 more raster examples. These span management, supervisor progress,
HR summary, draft offer, staff and employee issued letter, published payslip,
payroll snapshot, attendance, stock and movement, material request,
registration, and quotation summary, preview, and retained generated content.
The review checked headers, footer placement, visible quantities, and the
preview and issued-document markings. The site-attendance sample has very
narrow wrapped headers and still needs readability review with larger datasets.
The full long-text, maximum-row, and per-adapter delivery stress matrix remains
open. Captures used existing synthetic authorization and verified any returned
document checksum before rasterizing the bytes.

### Attendance and streamed delivery follow-up, 3 December 2026

The site-attendance table gives its Attendance, Overtime, and Revision
columns enough space to keep each heading readable. The
[site-attendance tests](../backend/tests/test_site_attendance.py)
assert those headings print unbroken for the two existing authorized
reviewer roles. The binding and stored attendance data are unchanged.

The [project BOQ stream cases](../backend/tests/test_pdf_documents.py)
change project membership or the source snapshot after production of the
first chunk at the response iterator. Both cases interrupt the transfer
before the iterator emits another chunk and preserve the existing audit
record for transfer initiation. The cases use synthetic data and do not
change delivery limits or cache headers.

A separate authenticated BOQ probe used a managing director, a synthetic
100-line priced BOQ, and disposable PostgreSQL 19. It called the actual ASGI
route in one process on a Mac16,11 running macOS 27.2.1. After two warm-up
requests, each concurrency level ran five batches. The observer measured the
existing render call without adjusting its slots or timeouts. Every response
contained the 100 expected item codes, matched its SHA-256 header, and carried
`private, no-store`. The 55 measured requests and two warm-ups produced 57
delivery audit records. Output was approximately 14.8 kB per request.

| Concurrent requests | Samples | Total median / p95 (ms) | Render median (ms) | Slot wait and dispatch median (ms) | Requests/s |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 63.02 / 181.84 | 44.78 | 0.10 | 11.44 |
| 2 | 10 | 112.66 / 138.58 | 72.22 | 8.32 | 16.60 |
| 8 | 40 | 497.42 / 570.77 | 79.98 | 53.20 | 15.27 |

These nearest-rank p95s describe the sampled batches. The probe shared the
machine with other local tests and measured one adapter with no image or
object-store I/O. Heap profiling and broader adapter capacity remain open.
