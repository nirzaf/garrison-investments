# Import templates

Use the [portal import screen](../../frontend/src/pages/admin/ImportPage.tsx) at `/admin/imports` to download templates, preview CSV or XLSX files, and submit a batch. The screen and [import API](../../backend/app/api/v1/imports.py) require `users:manage`. Accounts with `inventory:manage` alone can use the Materials and Opening stock templates only.

The [import service](../../backend/app/services/import_service.py) also checks
the template's own permission. Suppliers require `suppliers:manage`. Materials
and opening stock require `inventory:manage`. Document metadata requires
`documents:manage`. Project and priced BOQ imports require
`projects:manage` and a director role. Queued imports recheck the submitting
account and template access when processing begins.

| Template | Records | Required references |
| --- | --- | --- |
| [Users](users.csv) | Accounts with an assigned role and temporary password | Role from the [permission reference](../ROLES_AND_PERMISSIONS.md) |
| [Projects](projects.csv) | Project details, schedule, and budget | |
| [Suppliers](suppliers.csv) | Supplier contact, tax, and compliance details | |
| [Materials](materials.csv) | Inventory catalog, cost, and reorder settings | Existing supplier by name |
| [Bill of quantities](boq.csv) | Project line items with quantities and rates | Existing project by code |
| [Opening stock](opening_stock.csv) | Positive stock quantities by location | Existing item and storage location by code |
| [Documents](documents.csv) | Document metadata for a project | Existing project by code. Upload actual files through the document library. |

Keep every template header, including columns that can have blank values. Put XLSX headers in the first row of the first worksheet. Use `YYYY-MM-DD` for dates. Keep real import files, especially user passwords, outside the repository.

From the repository root, run the [source validator](../../backend/scripts/validate_import_sources.py) with the backend environment from the [setup guide](../../README.md#getting-started). The first command checks the supplied templates. The second checks a specific file.

```bash
cd backend
.venv/bin/python scripts/validate_import_sources.py --check
.venv/bin/python scripts/validate_import_sources.py --source projects=/absolute/path/projects.csv --check
```

The CLI checks file structure and row values. The portal preview also checks references against the target database. Resolve preview errors before running the import, then review the batch status and summary for created and skipped records. The [import service](../../backend/app/services/import_service.py) defines field validation and duplicate handling.

If an import response is lost, retry with the file still selected or check Recent imports for the batch before selecting it again. The portal reuses the same submission key for the selected file and template. Selecting a file again or changing the template starts a new submission. API clients can retry either run endpoint with the same `Idempotency-Key`, template, filename and bytes to recover the existing batch.

Preview, execution and the source validator share the same field normalization.
Numeric fields reject non-finite values, overflow and excess precision. Extra
trailing zeroes are accepted when the value fits the field exactly. Imported
BOQ amounts use the same cent rounding as interactive BOQ entry. Portal
validation resolves the referenced records and requires a unique active
supplier for materials and an active destination for opening stock.

## Resource limits and bounded streaming

To bound memory and event-loop latency across web uploads, background Celery
workers, and `validate_import_sources.py`, the import parser enforces these
engineering defaults (publish-only limits, not separate client-approved SLAs):

- Maximum raw file size: `30 MiB` (`MAX_IMPORT_FILE_BYTES`, rejected with `IMPORT_FILE_TOO_LARGE` / HTTP 413)
- Maximum data rows per file (excluding header): `50,000` (`MAX_IMPORT_ROWS`)
- Maximum UTF-8 byte length per cell: `64 KiB` (`MAX_IMPORT_CELL_BYTES`)
- Retained validation error details per response/summary: first `1,000` errors (`MAX_IMPORT_RETAINED_ERRORS`) while reporting the full count in `total_error_count` and setting `errors_truncated: true` when exceeded
- Batched persistence chunk size within one atomic transaction: `500` rows (`IMPORT_BATCH_SIZE`)
- Concurrency cap per worker process: `2` active parser tasks (`MAX_CONCURRENT_IMPORT_PARSERS`), using `SpooledTemporaryFile` spools and bounded zlib decompression (`_bounded_zlib_decompress`).
