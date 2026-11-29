# GARR-90 OPS-07 — isolated synthetic recovery verification

Date: 2026-11-29. All recorded times below are UTC.

**Status: Partially Verified for OPS-07 acceptance.** The authorized local
synthetic drill is **Verified**. Actual approved recovery objectives,
independent destination, protected HR key custody and operational restore
authorization remain **Blocked** dependencies for the operational exercise.
This does not block all software or unrelated beta iterations.

## Source, scope and authorization

- Existing Mac checkout: `main`, local checked-in HEAD
  `ab953a46bcb7fa32831af1b400618ba6fa907b44`. No remote freshness claim.
- Private archive and receipts:
  `/private/tmp/garr90-ops07-8hti1qhy/`; frozen source at `source/`.
  All 930 archived files were checked against that Git revision after execution;
  no source differences or extra files remained. Generated Python caches in
  the private copy were removed.
- The sole repository addition is this handoff. Incoming dirty and untracked
  files, including the shared ledger, were preserved. Index, refs, branch and
  HEAD were preserved. No fetch, staging, commit, push, deployment, Plane
  update, separate thread or publication occurred.
- Authorization covers fabricated data and newly owned disposable loopback
  fixtures only. No real backup, secret, HR/customer record, remote host, SSH
  connection or live destination was read or used.
- Fresh PostgreSQL 18.6 cluster, Redis and two temporary RustFS object stores.
  Object stores used the already cached image
  `sha256:ed9210d6411d77ffceb70d94b964a3cb7d225983368bc25bebe01e995293dcc2`,
  private internal Docker networking and temporary memory-backed storage.
  Object clients reached only loopback relays to those owned containers through
  local Docker exec. No image pull, external connection or external upload.
  No business worker, scheduler or mail sender was started.
- HR Fernet, backup encryption, backup authentication, JWT and service
  credentials were generated for this fixture. Key inputs were private and
  removed after verification. These are not evidence of real key custody,
  approved storage or substitute-operator access.

## Located requirements and recovery entry points

The Section 2 references were checked in the frozen revision:
`docs/HR_COMPLETION_LEDGER.md`,
[operations runbook](../OPERATIONS_AND_DEPLOYMENT.md#independent-database-and-file-recovery-drill),
[post-release actions](../POST_RELEASE_ACTIONS.md#optional-owner-decision-register)
and [HR recovery checker](../../backend/scripts/verify_hr_recovery.py).
The ledger baseline records OPS-07 as `BLOCKED_AUTHORIZATION`; it was not
edited. The runbook and post-release register describe outstanding owner
recovery decisions. Those checked-in statements are not live-state or approval
evidence.

Actual recovery used [backup_set.py](../../backend/scripts/backup_set.py),
its existing [backup functions](../../backend/scripts/backup.py) and
[restore_dry_run.py](../../backend/scripts/restore_dry_run.py).
The restore requires separate loopback databases named
`garrison_restore_test_*`, rejects existing user objects, and requires a new
loopback `garrison-restore-test-*` bucket. Those guards remained enabled.

The fixture policy used `SAME-HOST-LOCAL-BACKUP` and `--local-only`.
Both failure domains explicitly identify the same Mac. Required policy fields,
custodian labels, approval reference and positive objective numbers were
synthetic test inputs; they are not actual approvals. No independent
publication/fetch, retention deletion or production maintenance was run.

## Checks actually executed

Commands ran from the frozen `source/backend/`, using the existing Mac Python
environment for dependencies. Environment inputs were replaced with generated
fixture inputs; no original `.env` was loaded. Scratch orchestration stayed
outside the repository. The following records executed entry points; services
and keys have since been removed.

| Check | Observed result |
| --- | --- |
| `python -m alembic upgrade head` | Passed against the fresh source fixture; sole observed head `202605310116`. |
| `python -m pytest -q -rs tests/test_verify_hr_recovery.py tests/test_backup_set.py tests/test_authenticated_backup_set.py`, with private cache, temporary directory and JUnit output | **53 passed, 0 failed, 0 skipped**, 1.22 s pytest time. One Celery `queue` attribute deprecation warning. |
| `python -m scripts.backup_set --local-only capture … --policy … --capture-receipt … --configuration-root …` | Exit 0; real PostgreSQL snapshot/dump, encrypted artifacts and authenticated format 2 manifest; 4 referenced objects. |
| `python -m scripts.backup_set --local-only verify … --policy … --require-authenticated` | Exit 0; signature, inventory, sizes and hashes accepted. |
| `python -m scripts.backup_set --local-only restore … --policy … --require-authenticated --receipt … --signed-receipt … --configuration-destination …` | Exit 0 into the new empty target database and new bucket. Application database, 4 objects and 1 nonsecret synthetic configuration file restored. No Grafana database included. |
| Independently verify the generated signed restore receipt | Passed with the generated authentication key before its deletion; signed scope is `same-host-local`. |
| Full table comparison before restored application startup | All **156 public tables / 567 rows** matched source counts and SHA-256 fingerprints of ordered complete row JSON. Bounded to 500 tables and 1,000 rows per table; no bound exceeded. |
| Schema comparison | Head matched; complete schema matched the independently reparsed source schema, as detailed below. |
| Real restored `/health/readiness` | HTTP 200, `{"database":"connected","status":"ready"}`, observed at `09:47:39.373200Z`. This endpoint checks database readiness. |

Three existing synthetic workflows in
[test_hr.py](../../backend/tests/test_hr.py) were also awaited directly to
create and assert source evidence:
`test_policy_editions_keep_exact_versions_and_employee_receipts`,
`test_candidate_correspondence_is_frozen_independent_and_recruitment_scoped`
and `test_hr_h_leave_ledger_self_approval_block_and_reversal`.
All passed; they are additional fixture/workflow assertions, not three more
pytest results. The policy test's date fixture was scoped and restored.
The role-permission catalogue was unchanged.

Additional personnel versions and the encrypted identifier were created through
the existing source APIs, with the required employee revision and independent
document reviewer. Payroll period/run/line/closure/correction rows were minimal,
schema-valid **fabricated database fixtures**. They prove recovery of frozen
bytes and decryption, not payroll calculation, authorized financial decisions
or payroll workflow acceptance. No business payroll permission or policy was
activated.

### Schema and retained data evidence

Raw schema dump text initially differed on 66 expression lines: 62 CHECK array
casts, 3 partial-index array casts, and 1 CHECK Boolean grouping. The exact
source schema dump was loaded into a third new empty disposable database and
dumped again with the same PostgreSQL client/server. Its complete output
matched the restored schema byte-for-byte after removing only pg_dump's random
`\restrict` / `\unrestrict` tokens. No constraint, index, trigger or other
definition was excluded from comparison.

Canonical schema SHA-256:
`e01b5fd1727d097cedb55c2fa77528462af7112cd2045f778a978ce39cb63a63`.

Recovered source evidence included 4 leave-ledger rows, 4 leave requests,
4 HR document-version rows, 2 policy acknowledgements, 2 candidate
correspondence rows, and one fabricated payroll run, line, closure and
correction. After live reads, all **71 HR tables** still matched their source
fingerprints. All **336 original audit rows** were retained as complete rows;
the restored audit table had 383 rows after startup/authentication/readback.
`LOG_PURGE_ENABLED=false`; no purge ran.

The fabricated frozen payroll snapshot/correction digests were preserved.
The snapshot, three encrypted line values and correction decrypted using the
generated HR key. These checks used fabricated data only and did not exercise
business payroll API permissions.

### Actual restored HR readback

The checked-in command ran over real HTTP against the restored FastAPI
application:

```text
python -m scripts.verify_hr_recovery \
  --api http://127.0.0.1:65208 --objects http://127.0.0.1:65206 \
  --plan <private-owner-only-readback-plan>
```

Fixture accounts logged in through the existing login/OTP test flow. Tokens
were supplied privately to the checker. No dependency or authorization
override was installed. Exit 0, empty stderr:

```json
{"approved_correspondence_verified":1,"identity_values_verified":1,"independent_accounts_verified":3,"personnel_file_versions_verified":2,"policy_receipts_and_files_verified":2}
```

This exercised identifier decryption/hash, exact personnel versions 1 and 2,
previous/current policy editions with their pinned versions and acknowledged
receipts, approved encrypted correspondence/digest, and three distinct accounts.
The checker's five forbidden-record probes returned accepted 403/404 denials.
All four signed file downloads stayed on the specified loopback object origin
and matched the planned SHA-256 checksums.

All four captured objects had non-null source S3 version IDs, independently
stat-checked against the manifest. Application document-version identities and
file bytes survived restoration. **Provider version IDs were recorded in the
source manifest, not recreated in the new target bucket.** This is not proof
of restoring a provider's complete historical version chain.

### Failure checks and corrected local blockers

- Wrong backup-authentication key: actual verify CLI exited 1 with manifest
  authentication failure.
- Corrupted encrypted artifact in an owned copy: verify CLI exited 1 on
  size/SHA-256 mismatch; original set retained.
- Wrong backup-decryption key: restore CLI exited 1 against a separate new
  negative-test target. Subsequent checks confirmed no user objects, no new
  bucket and no successful restore receipt.
- A separate loopback restored app using a different generated HR key still
  had database readiness 200; actual HR readback exited 1 with
  `HR key readback failed with HTTP 503.` Correct-key readback passed.
- Docker internal networking did not publish the requested host ports.
  Loopback-only local-exec relays resolved access while retaining the isolated
  network. No external network was added.
- Private fixture setup initially omitted required revision/period-code
  fields. These harness inputs were corrected without changing source or
  repeating completed source workflows. The post-restore wrapper initially
  stopped on strict raw schema-text equality; the independent schema
  roundtrip resolved that diagnostic.
- A readback wrapper's subsequent audit diagnostic initially used the wrong
  table name. It exited 1 **after both live checker outcomes had succeeded**.
  The diagnostic was corrected to the located `ActivityLog.__tablename__`
  (`activity_log`) and completed separately. The successful restore and live
  checker were not replayed. Original wrapper failures are not reported as
  passing runs.

## Restore receipt and timing limits

| Receipt field | Observed value |
| --- | --- |
| Synthetic backup set | `5130612eb042483ea143538cc1d4e2bc` |
| Manifest SHA-256 | `8e4922825ab344e830bab63c2e256a1f2fe63c9db5358ba5b57b12a77f979711` |
| Snapshot | `2026-11-29T09:42:13.355699Z` |
| Restore started | `2026-11-29T09:42:17.119142Z` |
| Database restored | `2026-11-29T09:42:17.693616Z` |
| Objects verified | `2026-11-29T09:42:18.029427Z` |
| Internal database phase | **0.574474 s** |
| Internal artifact restore through object verification | **0.910285 s** |
| Whole restore CLI wall time | **1.546578 s** |
| Snapshot age at artifact verification | **4.673728 s**, synthetic snapshot age, not an approved RPO |
| Successful readback stdout captured | `09:46:25.248225Z`; **248.129083 s** after restore start, using the receipt file's write timestamp; includes operator/harness diagnostic gaps, not a separately timed readback subprocess |
| Unsigned restore receipt SHA-256 | `93b265507c976d9f9f78028feb63eb1cd9947338c80032d678c9e5c7b5485e15` |
| Ephemerally signed restore receipt SHA-256 | `1b9e1ea994b66fc737f7f8aa179991c33d874fdd2f977482dde7a97d7d4d5002` |

The CLI's signed receipt floors elapsed artifact time to integer minutes and
therefore contains `rto_minutes: 0`. This does **not** establish zero RTO.
None of these intervals establishes actual approved RPO/RTO, recovery at
operational scale, detection/authorization/key-retrieval latency or off-host
recovery. No real outage, backup cadence or tolerated data loss was measured.

Private receipts include `recovery-tests.xml`, `restore-receipt.json`,
`signed-restore-receipt.json`, `drill-summary.json`,
`schema-verification.json`, `object-verification.json`,
`readback-summary.json`, `frozen-source-verification.json`,
`cleanup-receipt.json`, `cleanup-verification.json` and
`final-preservation.json`. They remain local temporary evidence, not approved
or durable recovery storage. Keys and synthetic login credentials were removed;
no key/record contents are included here.

## Section 3 / Section 5.1 remaining acceptance

| Required operational gate | Evidence still needed |
| --- | --- |
| Actual approved positive RPO/RTO and retained scope | Authenticated owner decision and provenance bound to the real policy; compare actual measured recovery and freshness with those objectives. Synthetic policy numbers do not satisfy this. |
| Independent destination/failure domains and versions | Authorized destination identity/access and retained object inventory, with a timed database/object restoration outside the source failure domain. Two stores on this Mac do not satisfy independence. |
| Protected HR encryption-key custody/decryption | Approved custodians, retrieval/continuity procedure and authorized operator demonstration using the actual permitted custody mechanism. Generated fixture keys prove only software decryption and rejection behavior. |
| Backup-set and restore authorization | Explicit approval for the exact real or separately authorized backup set, operators, isolated destination and retained evidence. This request authorizes the fabricated local set only. |
| Full operational data/readiness evidence | Required leave/approval history, frozen payroll/corrections, file versions/checksums, readiness and measured end-to-end objectives for that approved set and environment. The local samples establish only the synthetic slice above. |

No production restore or rollback is authorized or required by this receipt.
Continue the operational drill only after those exact inputs and authorizations
are supplied through their approved channels. Retain the beta/optional formal
acceptance distinction in the [beta release policy](../BETA_RELEASE_POLICY.md#status-and-scope).

## Cleanup and preservation

Both label-verified owned containers and their dedicated network were removed.
The owned API processes, relays, Redis and PostgreSQL were stopped; the
disposable cluster and generated key/credential inputs were removed. All six
allocated loopback ports were confirmed closed. No service, volume, data or
audit history present before the drill was removed.

Final preservation checks compare incoming file contents/modes, index bytes,
local refs, HEAD and branch with the initial private snapshot. Only this
unstaged handoff path was added. Relative documentation links/anchors and
whitespace were checked. No UI changed; no browser verification or full
application/release acceptance is claimed.
