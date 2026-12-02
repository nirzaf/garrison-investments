# SharePoint file archive and recovery

The selected site is [Garrisons Backups](https://egsbest.sharepoint.com/sites/garrisons-backups). The site library check returned the default Documents library to the signed-in account. Start with the dedicated **Recovery Backups** library for off-host backups of live objects. Set up a separate **File Archive** library and app before starting the copy-only archive pilot.

| Phase | Evidence required before proceeding |
| --- | --- |
| Local development | Disposable PostgreSQL and object storage, synthetic files, fake Microsoft Graph. |
| Copy-only pilot | Administrator-approved File Archive library, approved quota and hold register, named operator and records owner, verified app-only permissions and an independently signed plan. |
| Independent recovery pilot | Administrator-approved Recovery Backups library, separate app identity and custodians, approved D-29 recovery policy, authenticated format-2 publication and a successful isolated restore. |
| Manual reclaim | Separate maintenance and destructive authorization. The current runner rejects reclaim and rehydration commands. Source versions remain in MinIO throughout the pilot. |

## Administrator setup

1. In SharePoint, create the private library and designate its root or a dedicated folder for the runner. In the SharePoint admin center, set the site's external sharing to **Only people in your organization**. Restrict library access to approved operators and custodians. Confirm retention, legal holds, available quota and maximum file size before transferring any bytes. [SharePoint site sharing settings](https://learn.microsoft.com/en-us/sharepoint/change-external-sharing-site)
2. In Microsoft Entra **App registrations**, create a single-tenant app for each library in use. Under **API permissions**, add **Microsoft Graph → Application permissions → `Lists.SelectedOperations.Selected`** and have an administrator grant consent. An administrator must also assign each app `write` on its own library through the approved list-permission process. Grant dedicated read-only runners only `read` where needed. Microsoft documents list-permission creation as a beta Graph API. [Register an application](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app) · [Selected permissions](https://learn.microsoft.com/en-us/graph/permissions-selected-overview) · [Create a list permission](https://learn.microsoft.com/en-us/graph/api/list-post-permissions?view=graph-rest-beta)
3. Record the Entra tenant and application (client) IDs, the canonical Graph site ID, the library's list and drive IDs, and the destination folder's drive-item ID. Record the approved exact HTTPS transfer hosts. Keep a client secret for each app in its own private file on the approved runner. Have the records owner and recovery custodians approve the source environment, policy revision, retention, and recovery-point and recovery-time objectives.
4. Test app-only upload sessions, checksum-verified download and an isolated restore with synthetic data. Test cross-library, unrelated-site, revoked-grant and wrong-tenant denials. Microsoft's upload-session permission table lists broader application permissions. If the narrow grant fails, stop and record `BLOCKED_DESTINATION_PERMISSION`. [Upload sessions](https://learn.microsoft.com/en-us/graph/api/driveitem-createuploadsession?view=graph-rest-1.0) · [Content downloads](https://learn.microsoft.com/en-us/graph/api/driveitem-get-content?view=graph-rest-1.0)

Keep tenant approvals, file-backed client secrets and signing/encryption keys in private custody. Use separate application credentials for the two libraries and keep them out of normal portal and worker environments. Rotate a client secret by replacing the operator-owned private file, validating with the least-privilege operator runner, and retiring the old secret after validation. Recovery authentication and encryption keys have separate custody from provider credentials. Preserve old decryption and verification keys according to recovery retention.

## Copy-only file archive

Use the [operator runtime schema](../backend/scripts/document_archive.py) and [policy and approval schemas](../backend/app/services/document_archive.py). The installed operator command must run from a root-controlled launcher, with a fixed configuration path, an allowlisted operator, sudo environment reset and no caller-supplied environment or settings. Installation requires a separate host change.

The runtime file is mode 0600 and points to the private policy, hold register, independent approval public key, receipt private key and Graph credential file. It also holds the approved client ID, exact transfer host allowlist and mode 0700 spool directory. The following template uses blank values for private inputs.

```json
{
  "source_release_sha": "",
  "policy_file": "",
  "hold_register_file": "",
  "approval_public_key_file": "",
  "receipt_private_key_file": "",
  "graph_client_id": "",
  "graph_secret_file": "",
  "graph_allowed_hosts": [],
  "private_spool_directory": ""
}
```

From the approved backend operator environment, use the following command forms. Supply the private paths approved for the runner.

```sh
python -m scripts.document_archive --config /approved/runtime.json inventory
python -m scripts.document_archive --config /approved/runtime.json plan --output approved-plan.json
python -m scripts.document_archive --config /approved/runtime.json copy --plan /approved/approved-plan.json --approval /approved/copy-approval.json
python -m scripts.document_archive --config /approved/runtime.json reconcile --plan /approved/approved-plan.json --approval /approved/copy-approval.json
python -m scripts.document_archive --config /approved/runtime.json plan --retrieve-version VERSION_UUID --output retrieval-plan.json
python -m scripts.document_archive --config /approved/runtime.json retrieve --plan /approved/retrieval-plan.json --approval /approved/retrieval-approval.json --version VERSION_UUID
```

Inventory reads database metadata and reports estimated bytes by eligibility reason. Selection requires a superseded operational PDF from the approved project, older than the strict 12-calendar-month cutoff. Active, restricted, held, shared-key and referenced versions remain in primary storage. Inventory and plan can be tested with `--disposable` using a freshly migrated loopback database and an isolated bucket approved by the existing restore guards.

The independent records owner signs the canonical approval for the exact plan digest and authorized UTC window using the configured Ed25519 key. Copy revalidates eligibility, creates a stable destination name, reads back the complete bytes and compares size, SHA-256 and identity before recording verification. Lost upload responses can be reconciled under the same approved plan. A differing remote file stops reconciliation. Retrieval takes the newly signed one-version retrieval plan, its recipient approval and the private spool. Retain the original receipt verification key material under approved custody for older copies. See [catalogue invariants](schema/document_archive.md).

## Independent recovery sets

Use the existing signed format-2 tooling with a D-29 policy. The policy embeds a destination identity whose `transport` is `sharepoint`; `tenant_id`, `site_id`, `list_id`, `drive_id` and `root_item_id` are the approved Recovery Backups identities. The single-segment `prefix` is the logical namespace bound to the policy and its designated folder. The separate S3 policy keeps its existing format.

When the system owner approves single-operator custody, set `custody_mode` to `single_operator` in the independent SharePoint policy. Set `operator` to the designated recovery operator, put that same operator alone in `key_custodians`, and omit `substitute_operator`. An ordinary policy requires a distinct substitute and at least two key custodians. The single operator must be able to retrieve both recovery keys from approved off-host custody and exercise the approved isolated restore environment. Provision the scoped SharePoint publisher and reader as separate application identities.

Set `SHAREPOINT_RECOVERY_CONFIG_FILE` to the absolute path of a mode 0600 JSON file owned by the recovery runner. Encode the JSON on one line. Supply the private values through the approved custody process.

```json
{
  "destination_identity": {
    "transport": "sharepoint",
    "tenant_id": "",
    "site_id": "",
    "list_id": "",
    "drive_id": "",
    "root_item_id": "",
    "prefix": ""
  },
  "policy_sha256": "",
  "client_id": "",
  "client_secret_file": "",
  "allowed_hosts": [],
  "maximum_artifact_bytes": 0
}
```

Set `BACKUP_AUTH_KEY_FILE`, `BACKUP_AUTH_KEY_ID` and `BACKUP_ENCRYPTION_KEY_FILE` from existing separate key custody. Keep keys and credentials out of captured configuration. When archive-only bytes require staging, use a private one-line `SHAREPOINT_ARCHIVE_READ_CONFIG_FILE` matching [ArchiveReadConnection](../backend/scripts/backup_set_archive.py). It binds the recovery policy digest, approved archive policy digests, archive library identities, separate credential file and time/byte limits. Stage before the approved writer pause and rebind the stage to the exact capture snapshot.

```sh
python -m scripts.backup_set policy-check --policy /approved/recovery-policy.json
python -m scripts.backup_set stage-archive --policy /approved/recovery-policy.json --destination /private/spool/archive-stage
python -m scripts.backup_set capture --destination /private/spool/new-capture --source-sha FULL_SHA --consistency-note "Approved writer pause" --policy /approved/recovery-policy.json --capture-receipt /approved/capture-receipt.json --configuration-root /approved/inventory --archive-stage /private/spool/archive-stage
python -m scripts.backup_set verify /private/spool/new-capture --policy /approved/recovery-policy.json --require-authenticated
python -m scripts.backup_set publish /private/spool/new-capture --policy /approved/recovery-policy.json --receipt /private/spool/publication.json
python -m scripts.backup_set fetch SET_ID --policy /approved/recovery-policy.json --destination /private/spool/new-fetch
python -m scripts.backup_set restore /private/spool/new-fetch --policy /approved/recovery-policy.json --require-authenticated --configuration-destination /private/spool/new-config-restore --signed-receipt /private/spool/restore-drill.json
```

For an all-live capture, omit `stage-archive` and `--archive-stage`. Follow the [isolated recovery drill](OPERATIONS_AND_DEPLOYMENT.md#independent-database-and-file-recovery-drill) for restore endpoints, required services and key handling. Remove access to the original database, original object storage and File Archive during the restore test. Compare exact schema heads, database-to-object coverage, sizes and digests. Record end-to-end duration and the captured snapshot age against approved objectives.

The capture includes every existing retained object and the original keys. Archive-only bytes are included as encrypted artifacts, with an encrypted, authenticated inventory. Budget quota for those bytes in both libraries. Each remote set reserves an immutable manifest identity and writes the signed completion receipt after readback. A missing completion receipt, digest mismatch or scope mismatch stops fetch. Retry the same set after investigating an interruption. The SharePoint runner supports scheduled publication. SharePoint retention operations remain unsupported.

### Scheduled SharePoint publication

Use the existing [independent backup service and timer](OPERATIONS_AND_DEPLOYMENT.md#independent-database-and-file-recovery-drill) with an approved production D-29 policy, matching active-release capture inventory and a private, dedicated folder in Recovery Backups. Confirm site sharing, library access, retention and capacity before the first production transfer. Set `RECOVERY_CAPTURE_WINDOW_UTC` in the scheduler environment to the approved start window as `HH:MM-HH:MM`. Both endpoints must fall within one UTC day. `00:00-00:05` permits starting from `00:00:00` through `00:05:00` UTC. Set `Persistent=false` in a timer drop-in when the policy limits automatic runs to the approved window, and verify the effective setting on the VPS. The current scheduled wrapper captures live source objects. When a set requires archive-only bytes, use the approved manual staging and capture procedure above.

In the root-owned scheduler environment, set `RECOVERY_SHAREPOINT_CONFIG_HOST_FILE` and `RECOVERY_SHAREPOINT_CLIENT_SECRET_HOST_FILE` to distinct, root-owned mode-0600 files outside `RECOVERY_CONFIGURATION_ROOT`. Set the connection JSON's `client_secret_file` to `/run/secrets/sharepoint-recovery-client`. In the separate `RECOVERY_PUBLISH_ENV` file, set `SHAREPOINT_RECOVERY_CONFIG_FILE=/run/secrets/sharepoint-recovery.json`. Use the selected-library publisher identity and keep the `DR_BACKUP_*` and source credential settings out of this publisher file. The wrapper mounts the Graph files read-only for destination preflight, publication and attempt reporting. The capture container uses its own source credentials and encryption key.

The preflight checks the approved policy and Graph destination before pausing writers. Refresh the reviewed capture inventory for each active release before running the scheduler. An inventory for a different release or backend image fails before writer interruption. The wrapper checks the current UTC time immediately before stopping writers and reserves 90 seconds of the approved pause budget for recovery. After writers resume, it publishes verified artifacts or retries the same pending set. Retrying publication can proceed outside the capture window because it leaves writers running.

The scheduler publishes each signed attempt receipt as a create-only item under the reserved `00000000000000000000000000000000` folder of the approved destination. The receipt filename binds its UTC completion timestamp and SHA-256. The independent monitor reads the latest attempt using its approved read-only connection. Set `require_scheduled_attempt` to `true` in the SharePoint backup check after a successful first run and verified isolated restore. Monitor freshness advances on a complete, signed backup set. Unattended retention and deletion remain outside the SharePoint runner. Monitor quota and arrange reviewed retention with the records owner.

Run the service manually in the approved window before enabling the timer. Record the set ID, capture and completion times, publication receipt, writer recovery and production readiness. Fetch that exact set from SharePoint using the separate reader and restore it into new isolated PostgreSQL and object storage. Enable the generated timer after the drill passes and confirm its next UTC occurrence. To suspend the schedule, disable and stop `backup-set.timer` and let any in-flight `backup-set.service` recover its writers under the existing lock. Retain completed sets, receipts, keys and pending recovery workspaces.

### Neon database restore targets

An independent SharePoint policy can specify `neon_restore` with the exact direct endpoint `host`, restore `role`, `postgres_major`, `application_database`, and `grafana_database` when Grafana is in scope. Bind these settings to a dedicated restore project and branch before capture. Use empty `garrison_restore_test_*` databases and confirm the required PostgreSQL extensions. Keep the direct credentials in the approved restore environment and set `sslmode=verify-full&sslrootcert=system` on each restore URL. The runner verifies the approved server and role, authenticates the backup, checks the target major and emptiness before writing, and compares recovered schema heads and object references. Use the isolated loopback bucket for the file portion of the drill.

## Rollback and activation evidence

For the copy-only pilot, revert the application and leave the additive catalogue, receipts and source objects intact. If a future authorized reclaim changes source availability, a rollback to an older reader will require restoring every affected original key and independently verifying the complete reference inventory before activation.

A connector listing proves only which libraries were visible to its signed-in identity. Record actual privacy, app-only permissions, quota, successful copy/readback and an independent restore before activating the respective phase. Synthetic Graph tests establish local behavior. Reclaim and reclaimed disk bytes are zero for this implementation.

## Local verification

The clean local and remote baseline was `ac0dc95c705aac38cb451714a198042cb45f2b95`, with Alembic head `202605310120`. The local checkpoint SHA-256 was `e4497278c61fe6a430ca4277b70ae43748f0e947dae9398b7694ffe069d2e743`. The release evidence correction later advanced the base to `eee4aa7cc3766a8c34229b7da4adc69752dc49e2`. It does not include archive changes.

- PostgreSQL 19 and loopback object storage exercised a new authenticated backup with one live PDF and one archive-only PDF. A disposable Graph substitute supplied the archive and recovery stores. The rehearsal staged the archived PDF, captured the database and both PDFs, published and fetched the encrypted set, then restored to a new loopback database and bucket with original provider access disabled. The restored database catalogue and both original object checksums matched. One run took 72 ms for staging, 339 ms for capture, 2 ms for fake publication, 1 ms for fake fetch and 865 ms for restore. The end-to-end measurement was 1,279 ms. The sample has no bearing on approved production recovery objectives.
- Five alternating warmed ASGI requests on the same disposable fixture compared the baseline and candidate. For a one-row register page, baseline latencies were 8.52, 9.03, 7.28, 9.64 and 11.28 ms with six SQL statements. Candidate latencies were 8.56, 9.18, 11.93, 10.51 and 10.18 ms with seven statements. For 25 rows, baseline latencies were 10.82, 12.14, 10.75, 12.82 and 14.39 ms with seven statements. Candidate latencies were 11.40, 15.15, 13.09, 12.00 and 11.52 ms with eight statements. Each page gained one batched query.
- An authorized 37-byte PDF open took 25.15, 20.41, 19.57, 19.06 and 19.23 ms at baseline, and 22.98, 22.65, 20.02, 19.87 and 19.74 ms in the candidate. SQL statements rose from 20 to 24, including the indexed availability checks across authorization and delivery. The timing ranges overlap, so the comparison is inconclusive for latency. There were zero Graph calls in these portal requests.
- Five 12 MiB loopback object reads including HEAD, conditional GET, SHA-256 and final HEAD took 34.97, 27.00, 26.69, 26.71 and 26.35 ms. Peak traced Python allocations were 2,472,248, 2,374,805, 2,373,417, 2,373,361 and 2,373,074 bytes. Every read verified exact bytes. Source changes and reclaimed bytes were zero.
- Five 12 MiB Graph transport trials used the real client and a disk-backed fake provider streaming in 1 MiB blocks on Apple M4 Pro, Python 3.14.7 and httpx 0.28.1. Upload with readback took 23.141, 22.795, 15.018, 15.822 and 14.040 ms. A separate download to the spool took 15.633, 15.144, 7.976, 7.615 and 7.371 ms. Combined median time was 23.436 ms with about 2.01 MiB median peak traced Python allocations. Each origin, mock storage copy and separate download used 12 MiB of disk. Those timings measure local code and disk only. Host RSS, tenant transfer rate and quota remain unmeasured.

The 597-test backend selection passed against fresh disposable services. It covered the Graph and archive runners, signed backup formats, recovery, receipt monitoring, document and protected file access, scope and authorization, upload reliability, PDF generation, and release contracts. Alembic upgraded a fresh database and a populated revision-120 database to `202605310121`. Exact existing parent and version rows survived the populated upgrade, and the two archive tables started empty.

From `frontend/`, `bun install --frozen-lockfile`, `bun run lint`, `bun run api:types:check`, `bun run test`, `bun run build` and browser collection succeeded. Vitest passed 165 tests. A five-spec Chrome run passed 64 tests, including protected stale-locator handling, active preview keyboard interaction and archive badge bounds at 320, 375, 768 and 1440 pixels in light and dark modes. The final ordinary Chrome run passed 141 with one custody-mode case skipped. That case passed in its separate run. The original ordinary run recorded one HR policy publication timeout, which passed in the focused and final ordinary runs without changes to that flow.

Ruff, mypy, OpenAPI comparison, Compose configuration, launcher syntax, portal navigation comparison and Graphify update passed. Graphify rebuilt the code graph and skipped the optional HTML visualization because it exceeded the installed size limit.

The final `backend/.venv/bin/pytest -q -rs` run finished with 3,178 passed, zero failed and six skips in 20m 35s. The skips were five historical Docker forward-097 cases and one explicit Docker maintenance-ingress case. The independently collected archive and recovery tests ran. An earlier interrupted run exposed a missing destination identity in the monitor test fixture. That fixture was aligned with the validated policy shape before the final run.

The SharePoint scheduler candidate based on `a348855` passed 401 targeted tests across the capture wrapper, Graph transport, recovery, monitor and release checks. A synthetic set in a dedicated test folder of Recovery Backups published and fetched under the scoped app identity. Graph returned the latest signed receipt and retained two unique attempts after a retry. With the original test services offline, restore into new PostgreSQL and object-storage fixtures matched schema `202605310121`, two document rows and both PDF digests. The snapshot-to-publication verification took 64.659 seconds and the successful isolated restore took 1.488 seconds. The first restore attempt hit a connection error and was retried with a new target after authenticated PostgreSQL readiness. This evidence covers the disposable fixture. Production scheduling requires the approved production D-29 inputs.
