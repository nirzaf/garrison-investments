#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077

base=/opt/garrison-portal
state="$base/deploy"
recovery="$base/recovery/scheduled"
project=garrison-portal

die() { printf '%s\n' "$*" >&2; exit 1; }

private_file() {
  [[ "$1" == /* && -f "$1" && ! -L "$1" && "$(stat -c %u "$1")" == 0 ]] ||
    die 'Recovery inputs must be absolute root-owned regular files.'
  local mode
  mode=$(stat -c %a "$1")
  (( (8#$mode & 077) == 0 )) || die 'Recovery inputs require owner-only permissions.'
}

protected_directory() {
  local directory=$1 forbidden=$2 mode
  [[ -d "$directory" && ! -L "$directory" && "$(stat -c %u "$directory")" == 0 ]] || return 1
  mode=$(stat -c %a "$directory") || return 1
  (( (8#$mode & forbidden) == 0 ))
}

mode=${1:-scheduled}
[[ "$mode" == scheduled || "$mode" == --manual || "$mode" == --catalog ]] ||
  die 'Choose the scheduled runner, --manual, or --catalog.'
(( $# <= 1 )) || die 'Unexpected recovery arguments.'
if [[ "$mode" == --manual || "$mode" == --catalog ]]; then
  # The sudo fallback uses the same root-owned inputs as the installed service.
  scheduler_env=/etc/garrison-recovery/scheduler.env
  private_file "$scheduler_env"
  while IFS= read -r assignment || [[ -n "$assignment" ]]; do
    [[ -z "$assignment" || "$assignment" == \#* ]] && continue
    [[ "$assignment" =~ ^(RECOVERY_[A-Z0-9_]+|BACKUP_AUTH_KEY_(FILE|ID)|BACKUP_ENCRYPTION_KEY_HOST_FILE)=.+$ ]] ||
      die 'Use explicit recovery assignments in the scheduler environment.'
    export "${assignment?}"
  done < "$scheduler_env"
fi
portal=${RECOVERY_PORTAL_CONTROL_DIR:-}
operator=${RECOVERY_PORTAL_OPERATOR_ID:-}
wake=0
if [[ -n "$portal" ]]; then
  if [[ "$portal" != /* ]] || ! protected_directory "$portal" 022 ||
    ! protected_directory "$portal/inbox" 022 || ! protected_directory "$portal/status" 022; then
    die 'The recovery portal control directories must be protected.'
  fi
  if [[ "$mode" == scheduled && ( -e "$portal/inbox/wake" || -L "$portal/inbox/wake" ) ]]; then
    # The signal has no authority or command data.
    rm -f -- "$portal/inbox/wake"
    wake=1
  fi
elif [[ "$mode" == --catalog ]]; then
  die 'Configure the recovery portal status directory first.'
fi

policy=${RECOVERY_POLICY:?Set the approved recovery policy file path.}
template=${RECOVERY_CAPTURE_TEMPLATE:?Set the approved capture inventory path.}
configuration=${RECOVERY_CONFIGURATION_ROOT:?Set the dedicated nonsecret configuration directory.}
capture_env=${RECOVERY_CAPTURE_ENV:?Set the dedicated capture credentials file path.}
publisher_env=${RECOVERY_PUBLISH_ENV:?Set the dedicated publisher credentials file path.}
sharepoint_config=${RECOVERY_SHAREPOINT_CONFIG_HOST_FILE:-}
sharepoint_secret=${RECOVERY_SHAREPOINT_CLIENT_SECRET_HOST_FILE:-}
capture_window=${RECOVERY_CAPTURE_WINDOW_UTC:-}
auth_key=${BACKUP_AUTH_KEY_FILE:?Set the restricted authentication key file path.}
backup_password_file=${BACKUP_ENCRYPTION_KEY_HOST_FILE:?Set the root-only backup-encryption file path.}
key_id=${BACKUP_AUTH_KEY_ID:?Set the approved authentication key identifier.}
[[ "$key_id" =~ ^[a-zA-Z0-9_.-]{1,80}$ ]] || die 'Invalid authentication key ID.'
[[ "$configuration" == /* && -d "$configuration" && ! -L "$configuration" &&
   "$(stat -c %u "$configuration")" == 0 ]] || die 'Configuration requires a root-owned directory.'
configuration=$(realpath -e -- "$configuration")
[[ "$configuration" != / ]] || die 'Configuration requires a dedicated directory.'
for input in "$policy" "$template" "$capture_env" "$publisher_env" "$auth_key" "$backup_password_file"; do
  private_file "$input"
  [[ "$(realpath -e -- "$input")" != "$configuration/"* ]] ||
    die 'Keep recovery control files and credentials outside the configuration directory.'
done
[[ "$capture_env" != "$publisher_env" ]] || die 'Capture and publisher need separate credentials.'
[[ "$(stat -c %s "$auth_key")" == 32 ]] || die 'Authentication key must be exactly 32 bytes.'
publisher=(--env-file "$publisher_env")
policy_preflight=(--network none)
policy_arguments=(--policy /policy.json)
if [[ -n "$sharepoint_config" || -n "$sharepoint_secret" ]]; then
  utc_minute='([01][0-9]|2[0-3]):[0-5][0-9]'
  [[ "$capture_window" =~ ^${utc_minute}-${utc_minute}$ ]] ||
    die 'Set the approved SharePoint capture window as HH:MM-HH:MM UTC.'
  window_start=${capture_window%-*}
  window_end=${capture_window#*-}
  [[ "$window_start" < "$window_end" ]] || die 'Use a nonempty capture window within one UTC day.'
  for input in "$sharepoint_config" "$sharepoint_secret"; do
    private_file "$input"
    [[ "$(stat -c %a "$input")" == 600 && "$input" != *:* &&
       "$(realpath -e -- "$input")" != "$configuration/"* ]] ||
      die 'SharePoint connection files require mode 0600 outside the configuration directory.'
  done
  [[ "$sharepoint_config" != "$sharepoint_secret" ]] || die 'SharePoint needs separate connection and credential files.'
  publisher+=(-v "$sharepoint_config:/run/secrets/sharepoint-recovery.json:ro"
    -v "$sharepoint_secret:/run/secrets/sharepoint-recovery-client:ro")
  policy_preflight=("${publisher[@]}")
  policy_arguments+=(--verify-destination)
fi
reader_env=${RECOVERY_PORTAL_READER_ENV:-}
reader_config=${RECOVERY_PORTAL_READER_CONFIG:-}
reader_secret=${RECOVERY_PORTAL_READER_SECRET:-}
restore_env=${RECOVERY_PORTAL_RESTORE_ENV:-}
restore_container=${RECOVERY_PORTAL_RESTORE_CONTAINER:-}
archive_config=${RECOVERY_ARCHIVE_READ_CONFIG_HOST_FILE:-}
archive_secret=${RECOVERY_ARCHIVE_CLIENT_SECRET_HOST_FILE:-}
for input in "$reader_env" "$reader_config" "$reader_secret" "$restore_env" \
  "$archive_config" "$archive_secret"; do
  if [[ -n "$input" ]]; then
    private_file "$input"
    [[ "$input" != *:* && "$(realpath -e -- "$input")" != "$configuration/"* ]] ||
      die 'Keep runner credentials outside captured configuration.'
  fi
done
python3 - "$policy" "$capture_env" "$publisher_env" "$sharepoint_config" \
  "$reader_env" "$reader_config" "$reader_secret" "$restore_env" <<'PY'
import json
import re
import sys
from pathlib import Path

error = "Capture and publisher credential inputs must be explicit and isolated."

def assignments(path):
    entries = {}
    with Path(path).open(encoding="utf-8-sig", newline="\n") as environment:
        lines = environment.read().split("\n")
    for raw in lines:
        line = raw.lstrip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or name in entries:
            sys.exit(error)
        entries[name] = value
    return entries

policy, capture_path, publish_path, sharepoint_config, reader_env, reader, reader_secret, restore = sys.argv[1:]
capture, publish = (assignments(path) for path in (capture_path, publish_path))
source = {"DATABASE_URL", "MINIO_ENDPOINT", "MINIO_BUCKET", "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD",
          "BACKUP_ENCRYPTION_KEY_FILE"}
legacy = {"BACKUP_ENCRYPTION_PASSWORD", "BACKUP_ENCRYPTION_KEY_HOST_FILE"}
destination = {"DR_BACKUP_ENDPOINT", "DR_BACKUP_BUCKET", "DR_BACKUP_PREFIX", "DR_BACKUP_SECURE",
               "DR_BACKUP_ACCESS_KEY", "DR_BACKUP_SECRET_KEY"}
sharepoint_setting = "SHAREPOINT_RECOVERY_CONFIG_FILE"
source_only = source | legacy | {"BACKUP_GRAFANA_DATABASE_URL", "MINIO_SECURE",
                                "SHAREPOINT_ARCHIVE_READ_CONFIG_FILE"}
try:
    destination_identity = json.loads(Path(policy).read_text()).get("destination_identity", {})
    is_sharepoint = destination_identity.get("transport") == "sharepoint"
except (AttributeError, OSError, TypeError, ValueError):
    sys.exit(error)
if (
    not all(capture.get(name, "").strip() for name in source)
    or capture.get("BACKUP_ENCRYPTION_KEY_FILE") != "/run/secrets/backup_encryption_key"
    or source_only & publish.keys()
    or destination & capture.keys()
    or sharepoint_setting in capture
    or is_sharepoint != bool(sharepoint_config)
):
    sys.exit(error)
if is_sharepoint:
    try:
        secret_file = json.loads(Path(sharepoint_config).read_text()).get("client_secret_file")
    except (AttributeError, OSError, ValueError):
        sys.exit(error)
    if (
        destination & publish.keys()
        or publish.get(sharepoint_setting) != "/run/secrets/sharepoint-recovery.json"
        or secret_file != "/run/secrets/sharepoint-recovery-client"
    ):
        sys.exit(error)
elif sharepoint_setting in publish or not all(publish.get(name, "").strip() for name in destination):
    sys.exit(error)
if any((reader_env, reader, reader_secret)):
    if not all((reader_env, reader, reader_secret, sharepoint_config)):
        sys.exit(error)
    try:
        remote_reader = json.loads(Path(reader).read_text())
        remote_writer = json.loads(Path(sharepoint_config).read_text())
        if (remote_reader["client_id"] == remote_writer["client_id"]
                or remote_reader["client_secret_file"] != "/run/secrets/sharepoint-recovery-client"
                or assignments(reader_env) != {
                    sharepoint_setting: "/run/secrets/sharepoint-recovery.json"}):
            sys.exit(error)
    except (KeyError, OSError, TypeError, ValueError):
        sys.exit(error)
if restore:
    keys = {"RESTORE_DATABASE_URL", "RESTORE_GRAFANA_DATABASE_URL", "RESTORE_OBJECT_ENDPOINT",
            "RESTORE_OBJECT_BUCKET", "RESTORE_OBJECT_ACCESS_KEY", "RESTORE_OBJECT_SECRET_KEY"}
    if assignments(restore).keys() - keys:
        sys.exit(error)
PY

exec 9>>"$state/deploy.lock"
flock -n 9 || die 'The deployment or maintenance lock is held.'
release=$(readlink -f "$state/current")
[[ "$release" == "$base/releases/"* && -f "$release/SOURCE_COMMIT" ]] ||
  die 'The active release identity is unavailable.'
sha=$(cat "$release/SOURCE_COMMIT")
[[ "$sha" =~ ^[a-f0-9]{40}$ ]] || die 'Invalid active release SHA.'
backend="$project-backend-1"
image=$(docker inspect --format '{{.Image}}' "$backend")
[[ "$image" =~ ^sha256:[a-f0-9]{64}$ ]] || die 'Active backend image identity is unavailable.'
protected_directory "$base" 022 || die 'Recovery requires a protected root-owned portal directory.'
recovery_parent=${recovery%/*}
if [[ ! -e "$recovery_parent" && ! -L "$recovery_parent" ]]; then mkdir -m 0700 -- "$recovery_parent"; fi
protected_directory "$recovery_parent" 022 || die 'Recovery requires a protected root-owned directory.'
if [[ ! -e "$recovery" && ! -L "$recovery" ]]; then mkdir -m 0700 -- "$recovery"; fi
protected_directory "$recovery" 077 || die 'Scheduled recovery requires an owner-only root directory.'

# Use one owned slot. A publication failure must not allocate another full set.
run="$recovery/.scheduled-capture"
started_at=$(date -u +%FT%TZ)
phase=preflight
# Bound status reporting even when the policy limits are unavailable.
status_timeout=60
resume_budget_seconds=90
created=0
paused=0
writers=()
common=(-v "$policy:/policy.json:ro" -v "$auth_key:/recovery-key:ro"
  -e BACKUP_AUTH_KEY_FILE=/recovery-key -e "BACKUP_AUTH_KEY_ID=$key_id")
capture_secret=(-v "$backup_password_file:/run/secrets/backup_encryption_key:ro")
portal_command=
portal_stage=preflight

network_for_capture() {
  local network
  network=$(docker inspect --format '{{range $name, $value := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$project-postgres-1")
  [[ "$network" =~ ^[a-zA-Z0-9_-]+$ ]] || die 'Expected one private database network.'
  printf '%s\n' "$network"
}

set_reader() {
  [[ -n "$reader_config" && -n "$reader_secret" && -n "$reader_env" ]] ||
    die 'Configure the separate SharePoint reader first.'
  reader=(--env-file "$reader_env" -v "$reader_config:/run/secrets/sharepoint-recovery.json:ro"
    -v "$reader_secret:/run/secrets/sharepoint-recovery-client:ro")
  restore_target=("${common[@]}")
  if [[ -n "$restore_env" ]]; then
    [[ "$restore_container" =~ ^[a-zA-Z0-9_.-]+$ ]] ||
      die 'Configure the isolated restore environment first.'
    target_id=$(docker inspect --format '{{.Id}}' "$restore_container")
    [[ "$target_id" =~ ^[a-f0-9]{64}$ ]] || die 'The isolated restore environment is unavailable.'
    restore_target+=(--env-file "$restore_env" -e "RECOVERY_ISOLATED_TARGET_ID=$target_id")
  fi
}

refresh_catalog() {
  set_reader
  timeout 75 docker run --rm "${reader[@]}" "${restore_target[@]}" \
    -v "$portal/status:/status" "$image" \
    python -m scripts.recovery_operation catalog --policy /policy.json --output /status/catalog.json
}

progress() {
  [[ -n "$portal_command" ]] || return 0
  portal_stage=$1
  python3 - "$portal/status" "$portal_command" "$portal_stage" "${2:-0}" <<'PY'
import json, sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

directory, command, stage, failed = sys.argv[1:]
with NamedTemporaryFile(mode="w", dir=directory, delete=False) as stream:
    json.dump(dict(command_id=command, stage=stage, failed=failed != "0",
                   updated_at=datetime.now(UTC).isoformat()), stream)
temporary = Path(stream.name)
temporary.chmod(0o644)
temporary.replace(Path(directory) / "progress.json")
PY
}

finish_portal() {
  local status=$1
  progress "$portal_stage" "$status" || status=1
  if [[ -n "$portal_command" ]]; then
    local result=("$portal_command" "$portal_stage")
    if (( status != 0 )); then result+=(--failed); fi
    timeout 30 docker run --rm --network "$network" --env-file "$capture_env" "$image" \
      python -m scripts.recovery_operation finish "${result[@]}" || status=1
  fi
  return "$status"
}

if [[ "$mode" == --catalog ]]; then
  refresh_catalog
  exit 0
fi

if (( wake )) || [[ "$mode" == --manual ]]; then
  policy_digest=$(timeout 30 docker run --rm --network none -v "$policy:/policy.json:ro" "$image" \
    python -m scripts.recovery_operation policy --policy /policy.json)
  [[ "$policy_digest" =~ ^[0-9a-f]{64}$ && -n "$sharepoint_config" ]] ||
    die 'Manual recovery requires an approved sole-operator SharePoint policy.'
fi
if (( wake )); then
  [[ "$operator" =~ ^[0-9a-f-]{36}$ ]] || die 'Configure the exact sole recovery operator.'
  network=$(network_for_capture)
  selection=$(timeout 30 docker run --rm --network "$network" --env-file "$capture_env" "$image" \
    python -m scripts.recovery_operation claim "$operator")
  [[ -n "$selection" ]] || exit 0
  read -r portal_command action expected_target restore_set restore_manifest extra <<< "$selection"
  [[ "$portal_command" =~ ^[0-9a-f-]{36}$ && "$expected_target" =~ ^[0-9a-f]{64}$ &&
    -z "$extra" ]] || die 'Invalid approved recovery command.'
  trap 'status=$?; finish_portal "$status" || status=1; exit "$status"' EXIT
  progress preflight
  if [[ "$action" == restore ]]; then
    [[ "$restore_set" =~ ^[0-9a-f]{32}$ && "$restore_manifest" =~ ^[0-9a-f]{64}$ ]] ||
      die 'The approved restore point is invalid.'
    set_reader
    [[ -n "$restore_env" ]] || die 'The isolated restore destination is unavailable.'
    target_network=$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$target_id")
    [[ "$(docker inspect --format '{{.State.Running}}' "$target_id")" == true &&
       "$target_network" != host && "$target_network" != container:* ]] ||
      die 'The restore namespace must be isolated.'
    target_links=$(docker inspect --format '{{range $name, $value := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$target_id")
    source_links=$(docker inspect --format '{{range $name, $value := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$project-postgres-1" "$project-minio-1")
    for link in $target_links; do
      if printf '%s\n' "$source_links" | grep -Fxq "$link"; then
        die 'The restore namespace can reach original services.'
      fi
    done
    progress restore
    timeout 3600 docker run --rm --network "container:$target_id" \
      "${reader[@]}" "${restore_target[@]}" "${capture_secret[@]}" \
      -e BACKUP_ENCRYPTION_KEY_FILE=/run/secrets/backup_encryption_key \
      -v "$recovery:/receipts" "$image" \
      python -m scripts.recovery_operation restore --policy /policy.json \
      --output "/receipts/restore-$portal_command" --set-id "$restore_set" \
      --manifest-sha256 "$restore_manifest" --target-sha256 "$expected_target"
    progress verified
    exit 0
  fi
  [[ "$action" == backup && "$expected_target" == "$policy_digest" ]] ||
    die 'The approved publication destination has changed.'
  mode=--manual
fi

remove_run() {
  protected_directory "$run" 077 && rm -rf -- "$run"
}
resume_writers() {
  if (( paused && ${#writers[@]} )); then
    local service writer status failed=0 end=$((SECONDS + resume_budget_seconds))
    local started=() pending=()
    for service in backend grafana celery_worker celery_beat nginx; do
      writer="$project-$service-1"
      if ! printf '%s\n' "${writers[@]}" | grep -Fxq "$writer"; then continue; fi
      if timeout 10 docker start "$writer" >/dev/null; then
        started+=("$writer")
      else
        failed=1
      fi
    done
    while (( ${#started[@]} )); do
      pending=()
      for writer in "${started[@]}"; do
        status=$(timeout 5 docker inspect --format '{{if .State.Running}}{{if .State.Health}}{{.State.Health.Status}}{{else}}running{{end}}{{else}}stopped{{end}}' "$writer") || status=unavailable
        case "$status" in
          healthy|running) ;;
          starting) pending+=("$writer") ;;
          *) failed=1 ;;
        esac
      done
      (( ${#pending[@]} )) || break
      (( SECONDS < end )) || return 1
      started=("${pending[@]}")
      sleep 1
    done
    (( failed == 0 )) || return 1
  fi
  paused=0
}
finish() {
  local status=$?
  trap - EXIT
  if ! resume_writers; then
    phase=resume
    portal_stage=resume
    status=1
  elif (( created )) && [[ -d "$run" && ! -e "$run/set/manifest.json" && ! -L "$run/set/manifest.json" ]]; then
    if ! remove_run; then
      phase=cleanup
      status=1
    fi
  fi
  if (( created )) && protected_directory "$run/archive" 077; then
    rm -rf -- "$run/archive"
  fi
  attempt=last-attempt.json
  if [[ "$mode" == --manual ]]; then attempt=last-manual-attempt.json; fi
  python3 - "$recovery" "$sha" "$started_at" "$phase" "$status" "$attempt" <<'PY'
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

root, sha, started_at, phase, exit_status, attempt = sys.argv[1:]
record = {
    "source_sha": sha,
    "started_at_utc": started_at,
    "completed_at_utc": datetime.now(UTC).isoformat(),
    "phase": phase,
    "outcome": "pass" if exit_status == "0" else "fail",
}
with NamedTemporaryFile(mode="w", dir=root, prefix=".attempt-", delete=False) as output:
    json.dump(record, output, sort_keys=True)
Path(output.name).replace(Path(root) / attempt)
PY
  if [[ "$mode" == scheduled ]] && ! timeout "$status_timeout" docker run --rm "${publisher[@]}" \
    "${common[@]}" -v "$recovery/last-attempt.json:/receipts/last-attempt.json:ro" \
    -v "$template:/capture-inventory.json:ro" "$image" \
    python -m scripts.backup_set publish-attempt /receipts/last-attempt.json \
    --policy /policy.json --inventory /capture-inventory.json; then
    printf '%s\n' 'Scheduled recovery attempt was recorded locally but status publication failed.' >&2
    (( status != 0 )) || status=1
  fi
  if [[ -n "$portal_command" ]]; then
    finish_portal "$status" || status=1
  fi
  exit "$status"
}
trap finish EXIT
trap 'exit 1' INT TERM

limits=$(timeout 30 docker run --rm "${policy_preflight[@]}" -v "$policy:/policy.json:ro" "$image" \
  python -m scripts.backup_set policy-check "${policy_arguments[@]}") &&
  [[ "$limits" =~ ^([1-9][0-9]*)\ ([1-9][0-9]*)$ ]] ||
  die 'Approved recovery time limits could not be read.'
pause_seconds=${BASH_REMATCH[1]}
publish_minutes=${BASH_REMATCH[2]}
status_timeout=$((publish_minutes * 60))
capture_seconds=$pause_seconds
if [[ -n "$sharepoint_config" ]]; then
  capture_seconds=$((pause_seconds - resume_budget_seconds))
  (( capture_seconds > 0 )) || die 'The approved pause must leave time for writer recovery.'
fi
phase=spool

publish_capture() {
  protected_directory "$run/set" 077 || die 'Pending recovery set is not a private directory.'
  private_file "$run/set/manifest.json"
  phase=publication
  progress upload
  timeout "$((publish_minutes * 60))" docker run --rm "${publisher[@]}" \
    "${common[@]}" -v "$run/set:/capture:ro" -v "$recovery:/receipts" "$image" \
    python -m scripts.backup_set publish /capture --policy /policy.json \
    --receipt /receipts/latest-success.json
  phase=cleanup
  remove_run || die 'Published recovery workspace could not be removed safely.'
  phase=complete
  progress published
  if [[ -n "$portal" ]]; then
    if ! (refresh_catalog); then
      printf '%s\n' 'Set published. Recovery catalog refresh failed.' >&2
    fi
  fi
}

if [[ -e "$run" || -L "$run" ]]; then
  protected_directory "$run" 077 || die 'Pending recovery workspace is not a private directory.'
  private_file "$run/attempt"
  [[ -f "$run/writers-resumed" && ! -L "$run/writers-resumed" ]] ||
    die 'Pending recovery workspace requires operator review before reuse.'
  private_file "$run/writers-resumed"
  read -r capture_sha capture_image capture_started extra < "$run/attempt"
  [[ "$capture_sha" == "$sha" && "$capture_image" == "$image" && -z "$extra" &&
     "$capture_started" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] ||
    die 'Pending recovery capture differs from the active release or has invalid metadata.'
  # The receipt covers the original snapshot and its eventual verified publication.
  started_at=$capture_started
  publish_capture
  exit 0
fi

network=$(network_for_capture)
mkdir -m 0700 -- "$run"
created=1
printf '%s %s %s\n' "$sha" "$image" "$started_at" > "$run/attempt"

for service in nginx celery_beat celery_worker backend grafana; do
  writer="$project-$service-1"
  running=$(docker inspect --format '{{.State.Running}}' "$writer")
  [[ "$running" == false || "$running" == true ]] || die 'Writer state is unavailable.'
  if [[ "$running" == true ]]; then writers+=("$writer"); fi
done
check_capture_inventory() {
  python3 - "$template" "$sha" "$image" "$@" <<'PY'
import json
import sys
from pathlib import Path

template, sha, image, *receipt = sys.argv[1:]
with open(template, encoding="utf-8") as source:
    capture = json.load(source)
if capture.get("source_sha") != sha or capture.get("image_digests", {}).get("backend") != image:
    sys.exit("Capture inventory differs from the active release or backend image.")
if receipt:
    output, paused_at = receipt
    capture.update(quiescence_started_at_utc=paused_at, writers_paused=True)
    Path(output).write_text(json.dumps(capture), encoding="utf-8")
PY
}

phase=preflight
check_capture_inventory
archive_stage=(--configuration-root /configuration)
if [[ "$mode" == --manual ]]; then
  archive_reader=(-v "$policy:/policy.json:ro")
  if [[ -n "$archive_config" || -n "$archive_secret" ]]; then
    [[ -n "$archive_config" && -n "$archive_secret" ]] ||
      die 'Archive staging requires both scoped reader files.'
    archive_reader+=(-v "$archive_config:/run/secrets/archive-reader.json:ro"
      -v "$archive_secret:/run/secrets/archive-reader-client:ro"
      -e SHAREPOINT_ARCHIVE_READ_CONFIG_FILE=/run/secrets/archive-reader.json)
  fi
  timeout "$status_timeout" docker run --rm --network "$network" --env-file "$capture_env" \
    "${archive_reader[@]}" -v "$run:/capture" "$image" \
    python -m scripts.backup_set stage-archive --policy /policy.json --destination /capture/archive
  archive_stage+=(--archive-stage /capture/archive)
fi
paused_at=$(date -u +%FT%TZ)
if [[ -n "$sharepoint_config" && "$mode" == scheduled ]]; then
  utc_clock=${paused_at#*T}
  utc_clock=${utc_clock%Z}
  if [[ ! "$utc_clock" =~ ^${utc_minute}:[0-5][0-9]$ ||
        "$utc_clock" < "$window_start:00" || "$utc_clock" > "$window_end:00" ]]; then
    die 'The approved SharePoint writer-pause window is closed.'
  fi
fi
phase=quiescence
progress capture
pause_started=$SECONDS
paused=1
if (( ${#writers[@]} )); then
  timeout "$capture_seconds" docker stop "${writers[@]}" >/dev/null
fi
for writer in "${writers[@]}"; do
  [[ "$(docker inspect --format '{{.State.Running}}' "$writer")" == false ]] ||
    die 'A recovery writer is still running.'
done
check_capture_inventory "$run/capture-receipt.json" "$paused_at"
remaining=$((capture_seconds - (SECONDS - pause_started)))
(( remaining > 0 )) || die 'The capture pause limit was exceeded.'
phase=capture
timeout "$remaining" docker run --rm --network "$network" --env-file "$capture_env" \
  "${common[@]}" "${capture_secret[@]}" -v "$run:/capture" \
  -v "$configuration:/configuration:ro" "$image" \
  python -m scripts.backup_set capture --destination /capture/set --source-sha "$sha" \
  --policy /policy.json --capture-receipt /capture/capture-receipt.json \
  --consistency-note "Deployment lock and writer pause at $paused_at" \
  "${archive_stage[@]}"
phase=resume
progress resume
resume_writers || die 'Previously running writers could not be resumed.'
(( SECONDS - pause_started <= pause_seconds )) || die 'The approved capture pause was exceeded.'
: > "$run/writers-resumed"
if [[ -d "$run/archive" ]]; then
  protected_directory "$run/archive" 077 || die 'The archive stage is not private.'
  rm -rf -- "$run/archive"
fi
publish_capture
