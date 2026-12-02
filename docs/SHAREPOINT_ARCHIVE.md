# SharePoint file archive and recovery

The selected site is [Garrisons Backups](https://egsbest.sharepoint.com/sites/garrisons-backups). Use the dedicated **Recovery Backups** library for independent recovery sets. The site also has a general-purpose Documents library. Set up a separate **File Archive** library and app before starting the copy-only archive pilot.

| Phase | Evidence required before proceeding |
| --- | --- |
| Local development | Disposable PostgreSQL and object storage, synthetic files, fake Microsoft Graph. |
| Copy-only pilot | Administrator-approved File Archive library, approved quota and hold register, named operator and records owner, verified app-only permissions and an independently signed plan. |
| Independent recovery pilot | Administrator-approved Recovery Backups library, separate publisher and reader apps, approved D-29 custody, authenticated format-2 publication and a successful isolated restore. |
| Manual reclaim | Separate maintenance and destructive authorization. The current runner rejects reclaim and rehydration commands. Source versions remain in MinIO throughout the pilot. |

## Administrator setup

1. In SharePoint, designate the root or dedicated folder in the approved library. Verify the effective library audience, inherited group membership and external-sharing exposure. Confirm retention, legal holds, quota and maximum file size before transferring any bytes. [SharePoint site sharing settings](https://learn.microsoft.com/en-us/sharepoint/change-external-sharing-site)
2. In Microsoft Entra **App registrations**, create a single-tenant app for each library in use. Under **API permissions**, add **Microsoft Graph → Application permissions → `Lists.SelectedOperations.Selected`** and have an administrator grant consent. An administrator must also assign each app `write` on its own library through the approved list-permission process. Grant dedicated read-only runners only `read` where needed. Microsoft documents list-permission creation as a beta Graph API. [Register an application](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app) · [Selected permissions](https://learn.microsoft.com/en-us/graph/permissions-selected-overview) · [Create a list permission](https://learn.microsoft.com/en-us/graph/api/list-post-permissions?view=graph-rest-beta)
3. Record the tenant and application IDs, canonical site ID, library list and drive IDs, destination folder ID and approved HTTPS transfer hosts. Keep each client secret in a separate private file on the approved runner. Use the custody and policy requirements for the selected phase.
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

Keep the format-2 authentication and encryption keys separate from the publisher, reader and captured configuration. The format requires `application.sql.gz.enc`, and the existing runner requires `BACKUP_ENCRYPTION_KEY_FILE`. Provider encryption protects storage at rest. Storage encryption alone is outside the approved format and does not restrict what a permitted library reader can download. Keep any readable-backup experiment synthetic until the data-handling policy and exact library audience are approved. [Microsoft 365 encryption for SharePoint and OneDrive](https://learn.microsoft.com/en-us/purview/data-encryption-in-odb-and-spo)

The portal uses file-backed keys from the approved runner, so Fazrin enters no encryption phrase during routine operations. Keep versioned verification and decryption keys, the scoped reader and the matching policy in approved sole-operator custody outside the VPS. Exercise retrieval and restore with the VPS unavailable. Historical sets remain restorable with their matching policy and keys.

The capture includes the approved databases, approved configuration and retained object keys. For archive-only versions, the runner stages verified bytes with the separate [File Archive reader](../backend/scripts/backup_set_archive.py) before pausing writers and binds the stage to the capture snapshot. It seals the inventory and files into the same encrypted set. The publisher writes the signed completion marker after readback. The separate reader lists authenticated completion markers and checks the selected manifest and every artifact again during restore.

### Backup and restore runbook

1. Confirm the exact running release, release-bound capture inventory, database and retained-file scope, allowed library audience, legal holds, quota and off-host keys. Configure only the approved sole operator in the portal and host runner. Set up an empty, isolated restore database and object store with the original services unreachable.
2. In **Super Admin → Recovery → Backup & Restore**, choose **Back up now**, review the SharePoint destination and confirm with the existing passkey. Wait for local capture, writer recovery, upload and signed publication. On an interrupted upload, retry from the same button. The runner resumes the pending set under the existing host lock and retains completed sets.
3. Choose the verified SharePoint set and **Restore a backup**. Review the exact set ID, manifest digest and isolated target. Cancel to leave the target untouched, or confirm with the passkey. Record the signed restore receipt, verified database heads, object digests and end-to-end times. The portal supports isolated targets only.
4. For the first production run, rehearse with synthetic data before authorizing access or transfer. After the first approved production set is published and independently restored, activate the schedule separately within the approved UTC window.

The sole operator can read the same catalogue and status through `garrisonctl support recovery status` or the local MCP tool `garrisons_recovery_status`. Use the existing Super Admin passkey flow to initiate and confirm either action. [CLI and MCP setup](CLI_ADMINISTRATION.md#local-mcp-tools).

If the portal is unavailable, Fazrin can run the two fallback commands from the approved operator environments. The installed backup command reads the root-owned scheduler configuration. The restore command runs in the isolated environment with the off-host policy, reader and keys. It prompts for the exact set and target.

```sh
sudo /usr/local/sbin/garrison-capture-recovery-set --manual
python -m scripts.recovery_operation restore --policy "$RECOVERY_POLICY" --output "$NEW_PRIVATE_DIRECTORY" --set-id "$VERIFIED_SET_ID" --manifest-sha256 "$VERIFIED_MANIFEST_SHA256"
```

Use the existing `backup-set.service` with the optional [wake path](../deploy/backup-set.path) and [Compose fragment](../deploy/recovery-portal.compose.yml). The app mounts the runner's status read-only and writes a fixed wake marker. The runner takes authorization only from a committed, one-use passkey command. Keep the protected operator ID, paths and key files in the host configuration. Restrict the manual fallback through the existing host operator controls. Use plain `KEY=VALUE` assignments in the root-owned `scheduler.env`.

Use `/etc/garrison-recovery/portal` as `RECOVERY_PORTAL_CONTROL_DIR` with root-controlled `status` and `inbox` directories. Apply the same approved operator ID to `SUPPORT_RECOVERY_OPERATOR_ID` and `RECOVERY_PORTAL_OPERATOR_ID`. Bind `RECOVERY_PORTAL_READER_ENV`, `RECOVERY_PORTAL_READER_CONFIG` and `RECOVERY_PORTAL_READER_SECRET` to the separate reader. Configure the approved empty target with `RECOVERY_PORTAL_RESTORE_ENV` and `RECOVERY_PORTAL_RESTORE_CONTAINER`. Initialize the catalog with the host runner's `--catalog` setup mode. If the runner dies after recording a claim, inspect its receipt, the writer state and target before reconciling. The portal withholds another confirmation until the claim is resolved.

### Scheduled SharePoint publication

Use the existing [independent backup service and timer](OPERATIONS_AND_DEPLOYMENT.md#independent-database-and-file-recovery-drill) with an approved production D-29 policy, matching active-release capture inventory and a private, dedicated folder in Recovery Backups. Confirm site sharing, library access, retention and capacity before the first production transfer. Set `RECOVERY_CAPTURE_WINDOW_UTC` in the scheduler environment to the approved start window as `HH:MM-HH:MM`. Both endpoints must fall within one UTC day. `00:00-00:05` permits starting from `00:00:00` through `00:05:00` UTC. Set `Persistent=false` in a timer drop-in when the policy limits automatic runs to the approved window, and verify the effective setting on the VPS. The current scheduled wrapper captures live source objects. When a set requires archive-only bytes, use the on-demand backup in the runbook above.

In the root-owned scheduler environment, set `RECOVERY_SHAREPOINT_CONFIG_HOST_FILE` and `RECOVERY_SHAREPOINT_CLIENT_SECRET_HOST_FILE` to distinct, root-owned mode-0600 files outside `RECOVERY_CONFIGURATION_ROOT`. Set the connection JSON's `client_secret_file` to `/run/secrets/sharepoint-recovery-client`. In the separate `RECOVERY_PUBLISH_ENV` file, set `SHAREPOINT_RECOVERY_CONFIG_FILE=/run/secrets/sharepoint-recovery.json`. Use the selected-library publisher identity and keep the `DR_BACKUP_*` and source credential settings out of this publisher file. The wrapper mounts the Graph files read-only for destination preflight, publication and attempt reporting. The capture container uses its own source credentials and encryption key.

The preflight checks the approved policy and Graph destination before pausing writers. Refresh the reviewed capture inventory for each active release before running the scheduler. An inventory for a different release or backend image fails before writer interruption. The wrapper checks the current UTC time immediately before stopping writers and reserves 90 seconds of the approved pause budget for recovery. After writers resume, it publishes verified artifacts or retries the same pending set. Retrying publication can proceed outside the capture window because it leaves writers running.

The scheduler publishes each signed attempt receipt as a create-only item under the reserved `00000000000000000000000000000000` folder of the approved destination. The receipt filename binds its UTC completion timestamp and SHA-256. The independent monitor reads the latest attempt using its approved read-only connection. Set `require_scheduled_attempt` to `true` in the SharePoint backup check after a successful first run and verified isolated restore. Monitor freshness advances on a complete, signed backup set. Unattended retention and deletion remain outside the SharePoint runner. Monitor quota and arrange reviewed retention with the records owner.

Follow the first-run checks in the runbook before enabling the generated timer, then confirm its next UTC occurrence. To suspend the schedule, disable and stop `backup-set.timer` and let any in-flight `backup-set.service` recover its writers under the existing lock. Retain completed sets, receipts, keys and pending recovery workspaces.

### Neon database restore targets

An independent SharePoint policy can specify `neon_restore` with the exact direct endpoint `host`, restore `role`, `postgres_major`, `application_database`, and `grafana_database` when Grafana is in scope. Bind these settings to a dedicated restore project and branch before capture. Use empty `garrison_restore_test_*` databases and confirm the required PostgreSQL extensions. Keep the direct credentials in the approved restore environment and set `sslmode=verify-full&sslrootcert=system` on each restore URL. The runner verifies the approved server and role, authenticates the backup, checks the target major and emptiness before writing, and compares recovered schema heads and object references. Use the isolated loopback bucket for the file portion of the drill.

## Rollback and activation evidence

For the copy-only pilot, revert the application and leave the additive catalogue, receipts and source objects intact. If a future authorized reclaim changes source availability, a rollback to an older reader will require restoring every affected original key and independently verifying the complete reference inventory before activation.

For Backup & Restore, let the current runner finish, then disable the optional wake path and remove the portal Compose fragment. Preserve revision 122, command history, encrypted sets, keys and receipts during application rollback. Schedule controls remain with the existing timer.

A connector listing proves only which libraries were visible to its signed-in identity. Record actual privacy, app-only permissions, quota, successful copy/readback and an independent restore before activating the respective phase. Synthetic Graph tests establish local behavior. Reclaim and reclaimed disk bytes are zero for this implementation.

## Production intake on 2 December 2026

| Check | Observed |
| --- | --- |
| Deployed release | Host source and passing [deployment for `a372f36`](https://github.com/nirzaf/garrison-investments/actions/runs/46873718213) agreed. Readiness returned HTTP 200 with the database connected. The deployed release contains the capture wrapper. The installed recovery runner, timer, scheduler configuration, active policy and release-bound capture inventory were absent. The scheduled capture window remains 00:00–00:05 UTC (03:00–03:05 Qatar). |
| Manual backup at 05:47:46 UTC | Exit 0 on the earlier source SHA `a348855`. The application and Grafana database dumps were encrypted and verified in private production object storage. The receipt records `sharepoint_publication=false`. It covers database dumps only. |
| SharePoint preflight | Upload was false. The site-group membership read returned HTTP 401 and the allowlist, off-host key custody and hold inventory remained unverified. The production Recovery Backups folder contained zero files at inspection. Earlier synthetic publications used separate folders. |
| Effective library audience | The production folder listed the SharePoint Owners, Members and Visitors grants, a separate Microsoft 365 Owner-group principal, and distinct writer and reader apps. The authorized Graph owner/member read found two internal accounts in the last group and zero guests there. The item listing returned no organization-wide or anonymous links. Remaining SharePoint group memberships and the effective external-sharing setting were unavailable to the current identity. The permitted production audience remains unverified. [Microsoft Graph group owners](https://learn.microsoft.com/graph/api/group-list-owners) |
| Legal holds and custody | No authorized Purview inventory was available. Actual holds remain unknown and the pending policy's hold field is unset. Verify the exact source and destination locations against the current hold inventory and demonstrate independent sole-custodian key retrieval before authorizing a production set. [Microsoft Purview case holds](https://learn.microsoft.com/en-us/purview/edisc-hold-manage) |

## Local verification

### Backup & Restore portal on 2 December 2026

The local candidate is based on `main` at `a372f36fc0494c7d69ce896bf40f59b99c5e0d2a`. The 30 incoming edited paths were checkpointed. The recovery source, test and generated-contract fingerprint is `63761c147e94b0d0ed496c3bedd29fcde3d74c3f8fdeca6a9d15714c8b912c4f`. It hashes sorted recovery delta paths and file hashes, excluding these verification notes and the schema guide.

| Check | Observed result |
| --- | --- |
| Disposable backend selection below | Exit 0, 290 passed, 0 failed, 0 skipped in 174.24 s. The direct API denied the other operator before a wake. A stale selection and a second passkey confirmation could not start a duplicate. The host claim rechecked the grant and bound session. |
| Targeted Chrome on the production build | Ordinary run exit 0, 5 passed and 2 custody skips in 35.2 s. Dedicated single-owner run exit 0, both skipped cases passed in 24.4 s. The 390 px recovery scenario canceled a reviewed restore, exercised both actions, deduplicated confirmation clicks and showed an upload failure followed by successful publication and restore. A monitoring-only session issued zero recovery-operation reads. |
| Disposable capture and restore | Exit 0. PostgreSQL 19, separate object stores and a simulated Graph destination exercised one archive-only PDF, one live PDF, the application and Grafana databases and approved configuration. An interrupted upload resumed the same set with 11 unique artifact writes and no writes on completed-set replay. Both original service sockets were closed before fetch. Readback verified the signed completion and both exact digests, the app schema and the Grafana row. The signed restore and its configuration matched in a 4.5 s disposable drill. |
| Capture wrapper and migration | The wrapper exercised the owner fallback outside the scheduled window, denied preflight, writer recovery, immutable retry and rejection of a shared restore network. Fresh migration and `202605310121` to `202605310122` passed. The populated upgrade preserved an existing command and audit event byte-for-byte. |
| Static checks | Frozen Bun install, ESLint, generated API checks, production build, 165 Vitest passes, Ruff, mypy, both Compose configurations, Bash/ShellCheck, navigation mirrors and Graphify passed. |

The targeted backend selection ran from `backend/` with disposable PostgreSQL, Redis and object storage.

```sh
.venv/bin/pytest -q -rs tests/test_support_recovery_sets.py tests/test_support_company_admin.py \
  tests/test_support_custody.py tests/test_support_identity.py tests/test_support_oversight.py \
  tests/test_rbac_operation_parity.py tests/test_capture_recovery_wrapper.py \
  tests/test_sharepoint_recovery.py tests/test_authenticated_backup_set.py \
  tests/test_document_archive.py tests/test_release_rollback.py tests/test_browser_test_selection.py
```

The ordinary browser run used `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=1 e2e/support-company-control.e2e.ts e2e/support-identity.e2e.ts`. The dedicated database run added `SUPPORT_CUSTODY_MODE=single_owner`, the fixture's recovery operator ID and control directory, and the filter `-g 'sole recovery operator|single owner confirms a protected account action'`. An earlier combined run collided on the synthetic custody bootstrap row. The recovery fixture now clears its own row in teardown and both cases passed together.

The production library transfer, final access and hold evidence, off-host key retrieval and installed systemd wake path remain activation checks. The local harness exercised the wrapper and authorization with disposable inputs.

### Earlier archive and scheduler receipts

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
