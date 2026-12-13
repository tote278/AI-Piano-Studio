#!/usr/bin/env bash
# Run as the Ubuntu operator from a reviewed, committed checkout in an interactive terminal.
set -euo pipefail
umask 077
cd -- "$(dirname "$0")/../../.."
[[ $EUID != 0 && -t 0 && $# == 1 && $1 =~ ^[a-f0-9]{40}$ ]]
rev=$1
git merge-base --is-ancestor daca1a8 "$rev"
base=/opt/totet-homelab
state=/var/lib/piano-studio-dev
rollback=/var/lib/totet-phase16-rollback/${rev:0:12}
old=ai-piano-studio:homelab-15c3-dev
new=ai-piano-studio:phase16-${rev:0:12}
engine=(sudo /usr/bin/docker --context default)
files=(deploy/homelab/dev/dev.py deploy/homelab/dev/compose.yaml backend/studio/tunnel_policy.py)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
git archive "$rev" | tar --no-same-owner --same-permissions -xf - -C "$stage"
# The outer directory stays private. Files copied into the image must be readable by UID 10001.
chmod -R a+rX "$stage/backend" "$stage/ai" "$stage/models" "$stage/scripts" "$stage/vendor"
sudo -v
sudo test -d "$base"
if sudo test -e "$rollback"; then echo "Rollback directory already present; review prior rollout."; exit 2; fi
for f in "${files[@]}"; do
    printf '%s previous SHA256: ' "$f"
    sudo sha256sum "$base/$f"
done
"${engine[@]}" build --pull=false -t "$new" "$stage"
# Candidate gets a disposable data tree, no network and no production mounts.
"${engine[@]}" run --rm -i --network none --read-only --tmpfs /tmp:rw,nosuid,nodev,mode=1777 \
    --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 1536m --pids-limit 128 \
    --entrypoint python "$new" - < "$stage/tests/phase16_dev.py"
old_id=$("${engine[@]}" image inspect -f '{{.Id}}' "$old")
sudo install -d -m 0700 "$rollback"
printf '%s\n' "$old_id" | sudo tee "$rollback/image" >/dev/null
"${engine[@]}" tag "$old_id" "ai-piano-studio:before-phase16-${rev:0:12}"
for f in "${files[@]}"; do sudo cp --parents "$base/$f" "$rollback"; done
if sudo test -f "$state/registration-enabled"; then sudo cp -p "$state/registration-enabled" "$rollback/registration-enabled"; fi
# Acquire the official maintenance fence and verify v5 restore before migrating production data.
sudo -n /usr/bin/systemctl start totet-control-close-demo.service
sudo -n /usr/bin/systemctl start totet-control-backup-dev.service
restore_previous() {
    echo "Rollout interrupted. Restoring previous Dev definition and image; public gate stays closed."
    sudo /usr/bin/systemctl stop totet-homelab-public.service || true
    sudo -n /usr/bin/systemctl start totet-control-close-demo.service || true
    for f in "${files[@]}"; do sudo install -m 0600 "$rollback$base/$f" "$base/$f"; done
    if sudo test -f "$rollback/registration-enabled"; then
        sudo install -m 0600 "$rollback/registration-enabled" "$state/registration-enabled"
    else
        sudo rm -f "$state/registration-enabled"
    fi
    "${engine[@]}" tag "$old_id" "$old"
}
trap 'restore_previous' ERR
for f in "${files[@]}"; do sudo install -m 0600 "$stage/$f" "$base/$f"; done
"${engine[@]}" tag "$new" "$old"
sudo install -m 0600 /dev/null "$state/registration-enabled"
python3 -IB deploy/homelab/control/host.py public
trap - ERR
echo "Phase 16 public rollout verified. Rollback information: $rollback"
