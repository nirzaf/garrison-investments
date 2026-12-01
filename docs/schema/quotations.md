# Quotation tables and recovery

Revision `202605310117` adds the tables and indexes with no data backfill.
The older release can run alongside this additive schema for forward recovery
subject to the production launcher's compatibility checks.
[Alembic revision](../../backend/alembic/versions/202605310117_quotation_register.py)

| Table | Constraints and indexes |
| --- | --- |
| `quotations` | UUID identity, original display number and company-wide unique index on `lower(btrim(quotation_number))`. Required client, description, date, numeric amount, currency, status, owner and last editor. Owner and editor restrict account deletion. The service increments the revision for material edits and PDF additions. Owner/date/ID and date/ID indexes support consistent paging. |
| `quotation_attachments` | UUID identity, unique object key and version per quotation, PDF MIME type, 1–60 MiB size, SHA-256, uploader, timestamp and retry fingerprint. The highest version is current. Foreign keys restrict parent or uploader deletion. |

The storage key is generated on the server. Backup capture and restore
verification enumerate every committed version when the attachment table
exists. A missing referenced object causes capture to fail. If the table is
absent on a pre-migration schema, enumeration continues for the other stores.
[Backup enumeration](../../backend/scripts/backup_set.py) ·
[Quotation models](../../backend/app/models/quotation.py)

Revision `202605310119` adds attachment provenance. Existing and legacy
writer rows default to `uploaded`. Generated rows require a positive source
revision, 64-character lowercase digest, template version, generation timestamp
and JSON object snapshot limited to 1 MiB. Uploaded versions have null
generation fields. The snapshot stays internal and the existing key remains
immutable. Roll back the application with the additive schema in place.
[Provenance migration](../../backend/alembic/versions/202605310119_quotation_pdf_provenance.py)

Use the [forward beta migration procedure](../OPERATIONS_AND_DEPLOYMENT.md#fast-beta-release-path)
and the [backup and restore procedure](../OPERATIONS_AND_DEPLOYMENT.md#3-operations-backup-restore).
The migration downgrade drops both tables and is intended for disposable
rehearsals. Keep real quotation data and PDFs together during recovery.

Uploads are validated and hashed in bounded chunks from the multipart spool,
then streamed to the existing bucket. Replacement compares the current file
size and digest. Identical bytes leave the current version and revision as
they were. Download and preview verify current object availability, size and
media type before issuing a signed link.
