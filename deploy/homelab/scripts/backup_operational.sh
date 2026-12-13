#!/usr/bin/env bash
# Run only inside the approved maintenance window for the selected service.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/../../.."
target=${1:-}
case "$target" in
    piano)
        source_dir="${PIANO_HOMELAB_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/ai-piano-studio-phase15c1}/backups"
        image=ai-piano-studio:homelab-15c1
        profile=server-auth-https
        ;;
    dev)
        source_dir=/var/lib/piano-studio-dev/backups
        image=ai-piano-studio:homelab-15c3-dev
        profile=server-auth-tunnel
        ;;
    *) echo 'Usage: backup_operational.sh {piano|dev}' >&2; exit 2 ;;
esac
sudo -v
base=/var/lib/piano-home-backups
sudo install -d -m 0700 "$base" "$base/$target" "$base/keys" "$base/restore-qa"
archive="home-lab-$target-$(date -u +%Y%m%dT%H%M%S%NZ).zip"
case "$target" in
    piano)
        # lab.sh refuses an active writer. The operator controls this outage.
        bash deploy/homelab/scripts/lab.sh backup "$archive"
        ;;
    dev)
        # The Dev wrapper checks shutdown under the operator lock.
        sudo python3 deploy/homelab/dev/dev.py backup "$archive"
        ;;
esac
# Encrypt the v5 ZIP and verify recovery using the correct image with network disabled.
sudo bash -s -- "$source_dir/$archive" "$base" "$target" "$image" "$profile" <<'ROOT'
set -euo pipefail
umask 077
plain=$1 base=$2 target=$3 image=$4 profile=$5
name=${plain##*/}
key=$base/keys/$target.key
exec 9>"$base/$target/.lock"
flock -x 9
if [[ ! -s "$key" ]]; then openssl rand -hex 48 > "$key.tmp"; mv -- "$key.tmp" "$key"; fi
[[ $(stat -c '%u:%a' "$plain") == 10001:600 && $(stat -c '%u:%a' "$key") == 0:600 ]]
enc=$base/$target/$name.gpg
work=$(mktemp -d "$base/restore-qa/$target.XXXXXXXX")
gpg_args=(--batch --pinentry-mode loopback --passphrase-file "$key")
gpg "${gpg_args[@]}" --symmetric --cipher-algo AES256 --output "$enc.partial" "$plain"
gpg "${gpg_args[@]}" --decrypt --output "$work/drill.zip" "$enc.partial"
cmp "$plain" "$work/drill.zip"
chown 10001:10001 "$work" "$work/drill.zip"
volume="piano-backup-qa-${name%.zip}"
engine=(docker --context default)
if "${engine[@]}" volume inspect "$volume" >/dev/null 2>&1; then
    echo "Restore drill volume already exists: $volume" >&2
    exit 1
fi
"${engine[@]}" volume create --label org.piano.purpose=restore "$volume" >/dev/null
"${engine[@]}" run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
    --user 10001:10001 --pull never --mount "type=bind,source=$work,target=/drill,readonly" \
    --mount "type=volume,source=$volume,target=/var/lib/piano-studio" \
    --entrypoint python "$image" -c '
import json
import sqlite3
from pathlib import Path
from backend.studio.auth_ops import restore

base = Path("/var/lib/piano-studio/restored")
restore(Path("/drill/drill.zip"), base, profile=__import__("sys").argv[1])
databases = list(base.rglob("*.sqlite3"))
assert databases
for path in databases:
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
with sqlite3.connect((base / "accounts.sqlite3").as_uri() + "?mode=ro", uri=True) as db:
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
print(json.dumps({"sqliteDatabases": len(databases), "freshSessions": True}))
' "$profile"
# Retain only the verified ciphertext and the isolated restore volume.
rm -- "$work/drill.zip"
chown root:root "$work"
mv -- "$enc.partial" "$enc"
sha256sum "$enc" | tee "$enc.sha256"
printf 'Restore volume %s\n' "$volume" | tee "${enc%.zip.gpg}.verified"
rm -- "$plain"
ROOT
