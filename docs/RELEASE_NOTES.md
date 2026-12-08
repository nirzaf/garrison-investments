# Garrisons CLI and MCP release notes

## CLI 1.1.0 · 2 December 2026

The published [v0.1.5 notes](https://github.com/nirzaf/garrison-investments/releases/tag/v0.1.5) cover portal commit `7203f00f0bf504d563d63b6090c848b8da51a5e0`. Its [CI](https://github.com/nirzaf/garrison-investments/actions/runs/45749108343) passed. The notes identify the matching [production deployment](https://github.com/nirzaf/garrison-investments/actions/runs/45749874396). The later [CLI verification on 29 November](https://github.com/nirzaf/garrison-investments/commit/7173e155436ac3986a14699e0cce5e7ef2f9cef0) covered HR leave commands. The available release history and checkout contain no separately published Garrisons CLI or MCP package. The local stdio adapter is the first Garrisons MCP implementation found in this inventory.

| Source | CLI version and registered commands | API contract | Garrisons MCP |
| --- | --- | --- | --- |
| Published `v0.1.5` | 1.0.0, 291 commands | 520 OpenAPI operations and 672 schemas | No registration located |
| Verified CLI reference `7173e155` | 1.0.0, 298 commands | 522 operations and 680 schemas | No registration located |
| Local `main` at intake, based on `a372f36fc0494c7d69ce896bf40f59b99c5e0d2a` | 1.0.0, 298 commands | 564 OpenAPI operations, 576 runtime HTTP pairs and 700 schemas | No registration located |
| Local candidate | 1.1.0, 325 commands (315 remote, 6 host and 4 local) | Same intake API contract | Seven business tools and two technical tools, including the shared `garrisons_session` name in both realms |

There are 44 added OpenAPI operations since `v0.1.5`, including 42 since the later CLI verification, and zero removals. The worktree already contained the recovery status API, recovery command planning and HR action projections when this work began. The 27 additions are remote client reads. The release keeps the existing CLI envelope `format_version: 1`, command names, write guards and server error handling. `projects list --include-own-planning` was added before this candidate. It uses the existing separate scope for a creator's own planning summaries.

Reproduce the inventory from `backend/` with `python -m scripts.garrisonctl capabilities --json`, the [operation registry test](../backend/tests/test_rbac_operation_parity.py) and MCP `tools/list` in each realm. [Current API contracts](openapi.json) · [CLI and MCP setup](CLI_ADMINISTRATION.md).

### Client parity

Routes below are relative to `/api/v1`. MCP uses the same server checks with a small metadata response. It keeps file bytes, pay, names and operational secrets out of tool responses. CLI downloads save files locally and emit verification metadata.

| Change and owning API | CLI | MCP or portal boundary |
| --- | --- | --- |
| `GET /support/recovery/sets` and the existing company command receipt | `support recovery status --output FILE`. `support company command show --command UUID --output FILE` still reads an authorized receipt. | `garrisons_recovery_status` lists signed-catalogue restore points and the runner stage for the sole operator. The exact destinations remain in the private CLI status file and portal. |
| Backup and isolated restore through `POST /support/company/commands/plan` and its existing proof/confirmation flow | Super Admin for initiation, exact review and passkey confirmation. The existing [host fallback](SHAREPOINT_ARCHIVE.md#backup-and-restore-runbook) applies if the portal is unavailable. | The existing CLI passkey handoff has no company recovery proof type. The adapter provides status only. The portal runner accepts only its approved isolated target. Live overwrite is unavailable through these clients. |
| `GET /hr/employee-data-quality` and `/hr/manager-account-review` | `hr employees data-quality` adds scoped issue codes and counts. `hr employees manager-account-review` was in the November 29 verification. | `garrisons_hr_data_quality_summary` returns counts only. Use the authorized CLI or portal to inspect specific employee or manager records and make corrections. |
| Leave review routing, revision and baseline changes on existing APIs | `hr leave reviews list/decide`, `hr leave requests fallback/refresh-route` and `hr leave baseline preview/apply` were already verified at `7173e155`. Their plan and replay safeguards apply. | `garrisons_hr_leave_review_status` returns the current route, revision and eligible actions. My HR owns the self-service leave type and cancellation form. |
| `OfferResponse.allowed_actions` and `GET /hr/offers/{id}/document/content` | `hr offers list/status` show supplied known actions. `hr offers download-pdf` saves the approved attachment. Existing draft, decision, reissue and conversion commands keep their preview and revision checks. | `garrisons_hr_offer_status` exposes the current version/actions. The draft design preview (`POST /hr/offers/{id}/pdf/preview`) stays in the HR editor. Older responses without actions continue to omit that field. |
| `GET /hr/documents/{id}/download/content`, `/hr/me/documents/{id}/download/content` and `/hr/me/policies/{id}/download/content` | `hr documents download` and `hr my-policy download` already use authenticated content. `hr me documents download` adds the linked employee's authorized file. | Policy acknowledgment and document actions stay in their existing CLI or portal workflows. Employee files and content are excluded from MCP. |
| `GET /hr/employees/{id}/letters/{id}/pdf`, `/hr/me/letters/{id}/pdf`, `/hr/me/payslips/{run_id}/pdf` and `/hr/site-attendance/report.pdf` | `hr letters pdf`, `hr me letters pdf`, `hr me payslips pdf` and `hr site-attendance pdf`. | Use the portal or private CLI files for document content. The payroll-run summary (`GET /hr/payroll/runs/{id}/summary.pdf`) stays behind its existing restricted policy. The worker's already published payslip remains available to its owner. |
| Document register, version availability and `GET /documents/{id}/download/content` | `documents list`, `documents show` and exact `documents download --version-id UUID`. The existing API still distinguishes archived and recovery-pending versions. | `garrisons_document_status` exposes version metadata. Classification review, ordinary upload/version replacement and approvals stay in the portal. Archive retrieval and reclaim retain their separate operator policy. |
| `GET /quotations`, `/quotations/{id}`, `/quotations/{id}/attachments` and `/quotations/{id}/attachments/{attachment_id}/content` | `quotations list`, `show`, `versions` and `download`. Editing remains governed by the returned record revision and `can_edit`. | `garrisons_quotation_status` and `garrisons_quotation_versions`. The current-file locator, current download and preview (`/download`, `/download/content`, `/preview`, `/preview/content`) are portal aliases. Select an exact attachment in the CLI. |
| Quotation `POST /quotations`, `PATCH /quotations/{id}`, `POST /quotations/{id}/attachment`, `/pdf/preview` and `/pdf/generate` | Use the quotation editor. | Composition, revision check, exact preview digest, pending save reconciliation and explicit publish are portal workflows. Neither client implements those write and retry flows. |
| `GET /quotations/{id}/record-summary.pdf`, `/projects/{id}/boq.pdf`, `/projects/{id}/status.pdf` and `/export/project-progress.pdf` | `quotations summary-pdf`, `projects boq-pdf`, `projects status-pdf` and `projects progress-pdf`. | Rendered PDFs stay in the portal or private CLI files. The existing `GET /export/management-summary` PDF is a remaining portal export gap. |
| `GET /finance/invoices/{id}/record.pdf` and `/finance/invoices/{id}/payments/{payment_id}/record.pdf` | `finance invoices record-pdf` and `finance payments record-pdf` use the existing read-only scope. | Rendered records stay in the portal or private CLI files. `GET /finance/invoices/{id}/attachment/content` is an existing original-file read that still uses the portal's attachment flow. Finance writes remain restricted. |
| `GET /inventory/movements/{id}/pdf`, `/inventory/registrations/{id}/pdf`, `/inventory/requests/{id}/pdf` and `/inventory/stock.pdf` | `inventory movements pdf`, `inventory registrations pdf`, `inventory requests pdf` and `inventory stock-pdf`. | Export files stay in the portal or private CLI files. Approval, reservation and fulfillment stay in the owning portal workflows. |
| `GET /reports/{id}/evidence.pdf`, `/supervisor-updates/{id}/pdf` and `/reports/project-options/{id}` | `reports evidence-pdf` and `reports supervisor-pdf` support explicit authorized photo IDs. | The project option belongs to the offline-capable report form. The retained approved PDF (`GET /reports/{id}/pdf`) remains in the portal because its first read can create the retained export. The server still validates the original recorded checksum. |
| `GET /photos/{id}/download/content`, `/photos/{id}/thumbnail/content` and `/suppliers/{id}/tds-document/content` | Use the portal's authenticated file controls. | Original photo, thumbnail and supplier TDS file delivery are remaining client read gaps. The rendered evidence commands can include authorized selected photos. The portal owns classification review and supplier attachment replacement. |

The published-to-current contract also adds or adjusts filters for the project register, HR leave and notifications, parameters for project creation and document/TDS uploads, and response fields for record actions, protected locators and technical availability. Existing CLI project membership writes supply the required revision. Case-bound technical operations keep their existing commands and handoffs. The portal owns notifications, new upload options and workflow screens without a client mapping. [Independent role decisions](BUSINESS-ROLE-DECISIONS.md) · [Role and scope contracts](ROLES_AND_PERMISSIONS.md).

### Compatibility and rollback

Use the matching server contract for new commands. On a server without a new route, the client reports the server failure. If recovery is disabled or a different operator signs in, the read fails through the portal's own authorization. Retry a failed status read explicitly. Use the portal's existing recovery retry for an interrupted backup operation. The MCP adapter uses a separately pinned Python SDK in a local virtual environment. To roll back, select the previous CLI source and remove the optional MCP registration from the client. No schema, role or runner changes are part of this client update. [SDK source](https://github.com/modelcontextprotocol/python-sdk).

### Local verification

Local and remote `main` were `a372f36fc0494c7d69ce896bf40f59b99c5e0d2a`. The client source, tests, registry and optional lock fingerprint is `84cb69b2a7c3cedebfcd868226995421fdea7ec78cb71ae4bdd005a5bcbf2ee4`. It hashes the sorted client delta paths and their file digests under `backend/`. The 52 incoming dirty paths were checkpointed. The API and TypeScript contracts, independent permission fixture, role grants, navigation and regular runtime locks matched intake byte-for-byte.

The tests used Python 3.14.7, MCP SDK 1.30.0, disposable PostgreSQL 19.0, Redis 8.10.1 and a loopback Moto 5.2.2 object store. Test mail stayed local. The checks below use the [disposable test prerequisites](../README.md#verification) and the optional MCP environment from the [CLI guide](CLI_ADMINISTRATION.md#local-mcp-tools).

```bash
cd backend
"$MCP_VENV/bin/python" -m pytest -q -rs \
  tests/test_authorization_matrix.py tests/test_documents.py tests/test_garrisonctl*.py \
  tests/test_hr_recruitment_existing_behavior.py tests/test_pdf_documents.py \
  tests/test_permissions.py tests/test_quotations.py tests/test_rbac_action_projections.py \
  tests/test_rbac_operation_parity.py tests/test_release_contract.py \
  tests/test_release_rollback.py tests/test_role_scope_guards.py tests/test_support_recovery_sets.py
```

The authenticated CLI and MCP checks used actual portal routes for the sole recovery operator, a monitoring-only operator, authorized document and quotation users, an unrelated actor, the HR Manager and the HR Executive Reader. They exercised declared tool arguments, retained bytes and digests, exclusive private output, `403` and concealed `404`, and explicit read retry after a synthetic `503`. Stdio initialization was exercised in a subprocess. The record-PDF unit cases verified route and checksum handling. The recovery API tests exercised exact confirmation and isolated-target progress with synthetic fixtures. This evidence is local and synthetic.

| Check | Result |
| --- | --- |
| Exact candidate selection above | Exit 0. 656 passed, zero failed and zero skipped in 153.64 seconds. The run reported 21 Celery task-queue deprecation warnings. |
| Backend static checks | `ruff check .` and `mypy .` exited 0. `uv pip check` passed in the optional environment. `garrisonctl --version` reported `1.1.0`. CLI help and the MCP argument parser ran successfully. |
| Contract checks | `APP_ENV=test .venv/bin/python scripts/export_openapi.py --check` and `bun run api:types:check` exited 0. The navigation mirrors matched. |
| Scope and release checks | Production Compose validation, shell syntax checks, relative documentation links, `graphify update .` and `git diff --check` passed during local verification. |

### Engineering candidate compatibility check

The local engineering candidate on `588432049b7e` retained CLI 1.1.0,
325 registered leaves, the generated API contract and both MCP realm
inventories. The eight separately pinned MCP tests passed, including the
stdio process. This candidate introduces no CLI or MCP contract update.
[Current execution receipts and remaining scenarios](role-parity-audit.md#engineering-completion-verification)

## Portal · 3 December 2026

Hostinger released `46e7e5123a76b6314dd057016f5d281b566abd23` at 22:27 Doha.
All five push jobs passed. The reports recorded 3,277 backend passes with
16 skips, 166 Vitest passes, and 152 Chrome passes with two skips for the
dedicated custody mode. Independent probes verified database readiness, the
login entry asset `/assets/index-BFTHTV9j.js`, service worker delivery, and
HTTP 401 with `AUTH_REQUIRED` for the review API without a session. [CI](https://github.com/nirzaf/garrison-investments/actions/runs/47181663072) · [Deployment](https://github.com/nirzaf/garrison-investments/actions/runs/47184862398).

The first push exposed a shared supervisor membership-call mismatch in
`test_business_role_transitions.py`. The correction preserved the prior
repository call and passed the 59-test focused rerun before the second push.
The release skill now includes that suite when shared authorization repository
calls change. [First push CI](https://github.com/nirzaf/garrison-investments/actions/runs/47177666320).

The successful CI took 17m07s with a two-second queue and 2,563 runner seconds.
The frontend job was the critical path at 17m02s, including 15m31s for Chrome.
Bun and pip cache hits were confirmed. The previous successful full 22-spec
push took 18m28s, with 15m15s for Chrome. These timings show run-to-run variation
and do not establish a repeatable speedup. [Comparable CI](https://github.com/nirzaf/garrison-investments/actions/runs/47158821145).

- **Site Progress Verification** gives Quantity Surveyors a project-first
  review queue with pending counts, filters, and paginated results. Notification
  links open one authorized submission in its project context.
- For new site progress with completed quantities or areas, the assigned Group
  Project Manager confirms after QS verification. Returns and rejections require
  reasons. The supervisor and QS receive the final decision. Existing reviewer
  assignments and non-QS workflows are preserved.
- Clients calling `GET /api/v1/supervisor-updates` as a QS with
  `review_only=true` must supply an assigned `project_id`. Responses add
  `supervisor_name` and `gpm_confirmation`. The existing final-review wire
  stage `engineer` and status `pending_engineer` also represent the GPM stage
  for snapshots marked for GPM confirmation. No migration or grant changes.

## Portal · 6 December 2026

JPEG photo previews and thumbnails now honor phone-camera EXIF orientation, so
portrait images display upright. The original upload, access checks, watermark,
and HEIC original-only behavior are unchanged. A synthetic orientation fixture
checks both generated variants.

## Portal · 8 December 2026

The dedicated **Inventory Catalogue Manager** role can search and maintain
catalogue item details without receiving stock, material-request, approval,
supplier-management, storage-location, financial, or general administration
access. Catalogue updates use revision checks and audit records; items with
inventory history cannot be archived or have their unit changed. Existing role
grants are unchanged, and no production account was assigned as part of this
release.
