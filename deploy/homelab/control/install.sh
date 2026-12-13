#!/bin/bash
# Execute the reviewed, hash-checked copy as root with the immutable Git revision as argument.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
[[ $EUID == 0 && -t 0 && ${SUDO_USER:-} =~ ^[a-z_][a-z0-9_-]*$ && $SUDO_USER != root && $1 =~ ^[a-f0-9]{40}$ ]]
repo='/mnt/d/work/AI-Piano-Studio'
base=/opt/totet-homelab
units=/etc/systemd/system
rule=/etc/sudoers.d/totet-control-center
[[ ! -L $base && $(stat -c '%u:%a' "$base") == 0:700 && $(cat "$base/checkpoint") == 61f785c* ]]
git_user=(runuser -u "$SUDO_USER" -- /usr/bin/git -C "$repo")
stage=$(mktemp -d /opt/.totet-control.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
for file in deploy/homelab/control/{maintenance,queue_check}.py deploy/homelab/scripts/{home_lab,lab,backup_operational}.sh; do
    install -d -m 0700 "$stage/$(dirname "$file")"
    "${git_user[@]}" show "$1:$file" > "$stage/$file"
done
# Existing executable inputs come only from the protected core snapshot.
install -d -m 0700 "$base/deploy/homelab/control" "$base/deploy/homelab/scripts" "$base/backup-state"
install -d -o 10001 -g 10001 -m 0700 "$base/backup-state/backups"
printf 'PIANO_TLS_HOST_PORT=9448\nPIANO_TLS_BUNDLE_PATH=%s/piano-tls\n' "$base" > "$base/backup-state/piano.env"
for file in deploy/homelab/control/{maintenance,queue_check}.py deploy/homelab/scripts/{home_lab,lab,backup_operational}.sh; do
    install -m 0600 "$stage/$file" "$base/$file"
done
actions=(metrics stop close-demo restart-piano restart-kuma restart-portainer backup-piano backup-dev)
commands=()
files=()
for action in "${actions[@]}"; do
    name=totet-control-$action.service
    [[ ! -L "$units/$name" && ! -e "$units/$name.d" && ! -L "$units/$name.d" ]]
    cat > "$stage/$name" <<EOF
[Unit]
Description=TOTET Control Center $action
After=docker.service
[Service]
Type=oneshot
WorkingDirectory=$base
UMask=0077
NoNewPrivileges=yes
Environment=HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin DOCKER_CONFIG=$base/docker
ExecStartPre=/usr/bin/install -d -m 0755 /run/totet-homelab
ExecStart=/usr/bin/python3 -IB $base/deploy/homelab/control/maintenance.py $action
TimeoutStartSec=35min
EOF
    files+=("$stage/$name")
    commands+=("/usr/bin/systemctl start $name")
done
printf '%s ALL=(root) NOPASSWD: ' "$SUDO_USER" > "$stage/rule"
printf '%s, ' "${commands[@]}" | sed 's/, $//' >> "$stage/rule"
echo >> "$stage/rule"
visudo -cf "$stage/rule"
systemd-analyze verify "${files[@]}"
for file in "${files[@]}"; do install -m 0644 "$file" "$units/"; done
systemctl daemon-reload
install -m 0440 "$stage/rule" "$rule"
visudo -c
echo 'Control Center units installed.'
