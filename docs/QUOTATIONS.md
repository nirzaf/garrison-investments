# Quotation Register

Open **Quotations** in the portal to record a quotation already issued to a
client. Search by quotation number or client name, filter by status, or apply an
inclusive issued-date range. Either date may be left blank. Counts use the
current search and date range across all visible statuses. The selected status
controls which records appear and the pagination total. Open
a description in the register to read its full text.

## Access

| Role | Read and download | Create, edit, attach and generate PDFs |
| --- | --- | --- |
| Group Project Manager | Own records | Own records |
| MEP Project Manager (Site Engineer mapping) | Own records | Own records |
| Managing Director and Operations Director | Company-wide | |
| All other roles | | |

The writer mapping follows the client request. Owner-only writer access and
company-wide director read access are implementation decisions. The register
uses free-text client names and works independently of project assignments,
finance and the document library. [Business role decisions](BUSINESS-ROLE-DECISIONS.md#quotation-register)

## Record an issued quotation

1. Select **Add quotation** and enter the number as printed, the client name,
   description, issue date and amount. Outer whitespace is trimmed. The number
   is unique across the company regardless of case.
2. Enter a date on or before today in the portal's business timezone. Enter a
   nonnegative amount with up to 12 integer digits and two decimal places. The
   portal stores the configured business currency when the record is created.
3. Choose **Pending**, **Accepted** or **Rejected**. New records default to
   **Pending**. The owner can change the status as the client decision changes.
4. Optionally select a PDF up to 60 MiB. The portal checks the PDF extension,
   declared file type and signature. A file may also be attached or replaced
   later through its own action.

## Compose and review PDF versions

On a saved quotation you can edit, select **Compose PDF**. Enter ordered
items, units, quantities, rates and explicit discounts, then enter the explicit
tax amount. Use zero when the entered discount or tax is zero. Preview the
itemization and verify it against the saved amount before confirming
**Generate and save PDF**. The save keeps a new attachment version and
leaves the quotation's existing date and client-response status intact.

Open **PDF history** for the record summary and individual uploaded or
generated versions. Directors can view and download records within company
scope. Keep the tab open after an interrupted PDF save. Once reconnected, the
portal checks access and looks for the saved version. If the result is still
unconfirmed, **Retry the same save** submits the original request with its
original key. [Business PDF access and recovery](PDF_DOCUMENTS.md)

If a save or upload response is interrupted, retry the same submission. The
portal reuses its request key and returns the current record for an exact
retry. If someone changed the record in the meantime, use **Reload latest
quotation** after reviewing any unsaved input. Downloads use authenticated API
requests. Select **Preview PDF** and then **Open PDF preview** to open
the current file in the browser's PDF viewer. If a retained file is reported
unavailable, contact support so they can recover the exact object. The
register requires an online connection.

PDF progress measures bytes sent. Wait for the save confirmation. Canceling
an upload leaves the form and file ready for an exact retry, since the server
may have saved it. Selecting a PDF with the same bytes as the current file
leaves the current revision as it was.

The register tracks quotations and client responses. It has no quotation
generation, approval, posting, deletion or PDF removal workflow.

## Storage, audit and recovery

Replacement retains the previous PDF and its database reference. The register
offers the latest version for download. Audit events record the actor, record
revision, changed field names and relevant attachment IDs and versions. A
download event records link issuance. The recovery set inventories all PDF
versions. Use forward recovery for real quotation data and retain references
alongside the objects they identify. [Quotation schema and recovery](schema/quotations.md)

## Verification

Use disposable PostgreSQL and S3-compatible storage for the quotation tests.
Run `pytest -q tests/test_quotations.py tests/test_permissions.py
tests/test_backup_set.py tests/test_openapi_contract.py` in the backend and
`bun run test:browser e2e/quotations.e2e.ts e2e/role-navigation.e2e.ts` in
the frontend. See the [verification setup](../README.md#verification).
