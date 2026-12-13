#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
cd -- "$(dirname -- "$0")"
state=/var/lib/piano-monitoring
install -d -m 700 "$state" "$state/backups" "$state/restore-qa" "$state/keys"
exec 9>"$state/backup.lock"
flock -n 9 || { echo 'Monitoring backup is busy.' >&2; exit 1; }
key=$state/keys/backup.key
compose=(docker --context default compose -f compose.yaml)
case "${1:-}" in
 backup)
    [[ -s "$key" ]] || openssl rand -hex 48 > "$key"
    stamp=$(date -u +%Y%m%dT%H%M%S%NZ)
    target=$state/backups/kuma-$stamp.tar.gpg
    vol=$(docker --context default volume inspect --format '{{.Mountpoint}}' piano-homelab-monitoring_monitoring_data)
    [[ -f "$vol/kuma.db" ]] || { echo 'Missing Kuma database.' >&2; exit 1; }
    running=$("${compose[@]}" ps -q --status running kuma)
    finish() {
        local code=$?
        if [[ -n "$running" ]]; then "${compose[@]}" up -d --wait --wait-timeout 120 kuma || code=1; fi
        exit "$code"
    }
    trap finish EXIT
    if [[ -n "$running" ]]; then "${compose[@]}" stop -t 45 kuma; fi
    tar -C "$vol" -cf - . | gpg --batch --pinentry-mode loopback --passphrase-file "$key" --symmetric --cipher-algo AES256 --output "$target.partial"
    mv -- "$target.partial" "$target"
    sha256sum "$target"
    ;;
 restore-qa)
    [[ ${2:-} =~ ^kuma-[0-9TZ]+\.tar\.gpg$ && -s "$state/backups/$2" && -s "$key" ]] || { echo 'Pass the encrypted backup basename.' >&2; exit 2; }
    out=$(mktemp -d "$state/restore-qa/drill.XXXXXXXX")
    gpg --batch --pinentry-mode loopback --passphrase-file "$key" --decrypt "$state/backups/$2" | tar --no-same-owner -xf - -C "$out"
    python3 - "$out" <<'PY'
import sqlite3, sys
from pathlib import Path
db = Path(sys.argv[1]) / "kuma.db"
with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
    assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    for name in ("monitor", "heartbeat", "user"):
        print(name, conn.execute("SELECT COUNT(*) FROM " + name).fetchone()[0])
print("Restored SQLite integrity OK:", db.parent)
PY
    ;;
 *) echo 'Usage: backup.sh backup | restore-qa ARCHIVE.tar.gpg' >&2; exit 2;;
esac
