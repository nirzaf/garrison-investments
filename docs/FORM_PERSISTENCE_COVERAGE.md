# Form persistence coverage

This is a partial inventory, not certification of portal-wide recovery. **One** business form uses the shared adapter. The total number of eligible forms has not been established; counting JSX files or `<form>` elements would miss inline editors and conditional workflows.

| Route and form | Classification | Identity and editable state | Save and clear | Verification |
| --- | --- | --- | --- | --- |
| `/projects` – [New project](../frontend/src/pages/projects/ProjectCreateForm.tsx) | Shared adapter | `project-create`; create context partitioned by planning-only and financial capabilities; UUID per independent draft. [Field allowlist](../frontend/src/pages/projects/projectDraftAdapter.ts). | Local save after committed IndexedDB transaction. Server acknowledgment clears only the captured revision. Cancel retains the draft; Discard requires confirmation. | [Project setup journeys](../frontend/e2e/project-setup.e2e.ts), [field exclusions](../frontend/src/pages/projects/ProjectCreateForm.test.tsx) |
| `/reports/daily` – Daily Report | Existing specialized | Existing owner, local draft ID, report revision and queued evidence in the [report queue](../frontend/src/api/offlineQueue.ts). | Existing report synchronization and receipts; no generic copy. | [Offline isolation](../frontend/e2e/offline-isolation.e2e.ts) |
| `/reports/supervisor-update` – Supervisor Update | Existing specialized | Existing working, recovery and pending-evidence slots. | Existing foreground recovery and server acknowledgment. | [Supervisor draft journeys](../frontend/e2e/supervisor-draft.e2e.ts) |

## Project setup fields

- Strings: project name, client, contract number, location, status, scope and description. Start and target end dates stay calendar-date strings. Budget is available only in the financial context.
- Milestones: ordered rows with local row ID, name, discipline, planned start and end dates and numeric sort order. BOQ rows retain local row and milestone IDs, code, description, discipline, phase, unit, quantity and rate. Quantity and rate remain editable strings, including incomplete decimals. Nonfinancial contexts cannot restore BOQ rows.
- Pending create: local attempt UUID, editable values used to rebuild the request and limited retry-policy fields. No authentication tokens, raw HTTP responses, hidden financial values, arbitrary DOM fields or project attachments. No background project creation.
- A new blank form does not create a stored draft. Users explicitly choose a saved version or start a new draft. Sign-out purges drafts for the departing owner. Clearing browser data or losing the device removes local recovery; a save is not durable until IndexedDB commits it.

The catalogue, requests, documents, suppliers, quotations, attendance, imports, task editors and remaining business and support forms still need per-form classification. They must not be reported as covered by this increment.
