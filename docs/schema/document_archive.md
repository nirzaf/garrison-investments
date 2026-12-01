# Document version archive catalogue

The additive Alembic revision [202605310121](../../backend/alembic/versions/202605310121_document_archive.py) adds the [catalogue and events](../../backend/app/models/document_archive.py). Each row is unique to one exact historical document version and binds its original source identity and its restricted destination identity. Catalogue availability is independent of the parent document’s business status and the version’s approval history.

| State | Portal availability |
| --- | --- |
| No row, copying, copy failed, verified copy, restored live | Live |
| Reclaim pending, rehydrating | Recovery pending |
| Archived only | Archived |

The catalogue constrains the document/version relationship, verified byte evidence and destination identity. Append-only events retain prior verification and operation receipts. Access control runs before availability is disclosed, and the application continues to serve live bytes on the authenticated MinIO path. An archived or pending selected version returns a safe unavailable response for the authorized record. Ordinary downloads never contact Microsoft Graph.

The copy-only runner leaves all original keys intact. Authenticated recovery captures an encrypted inventory for archive-only versions from the same database snapshot as the reference closure, then restores the original bytes and verifies the inventory against the restored catalogue. Transitional source availability blocks capture until resolved. See the [operator runbook](../SHAREPOINT_ARCHIVE.md).
