#!/bin/bash
# Run once with interactive sudo from the reviewed repository, after committing the launcher.
set -euo pipefail
umask 077
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset CDPATH
[[ $EUID == 0 && ${SUDO_USER:-} =~ ^[a-z_][a-z0-9_-]*$ && $SUDO_USER != root && -t 0 ]]
repo=/mnt/d/work/AI-Piano-Studio
snapshot=/opt/totet-homelab
units=/etc/systemd/system
rule=/etc/sudoers.d/totet-homelab
operator_home=$(getent passwd "$SUDO_USER" | cut -d: -f6)
state="$operator_home/.local/share/ai-piano-studio-phase15c1"
git_user=(runuser -u "$SUDO_USER" -- /usr/bin/git -C "$repo")
commit=$("${git_user[@]}" rev-parse HEAD)
"${git_user[@]}" merge-base --is-ancestor dcf91ad "$commit"
echo "Install launcher snapshot from $commit for $SUDO_USER"
# /opt and the systemd/sudoers parents belong to root. Refuse existing installs.
for dir in /opt "$units" /etc/sudoers.d; do
    [[ ! -L "$dir" && $(stat -c '%u:%a' "$dir") == 0:755 ]] ||
        [[ "$dir" == /etc/sudoers.d && ! -L "$dir" && $(stat -c '%u:%a' "$dir") == 0:750 ]]
done
[[ ! -e "$snapshot" && ! -L "$snapshot" && ! -e "$rule" && ! -L "$rule" ]]
for name in core status probe public close; do
    unit="$units/totet-homelab-$name.service"
    [[ ! -e "$unit" && ! -L "$unit" && ! -e "$unit.d" && ! -L "$unit.d" ]]
done
staging=$(mktemp -d /opt/.totet-homelab.XXXXXXXX)
trap 'rm -rf -- "$staging"' EXIT
for file in compose.yaml compose.https.yaml deploy/Caddyfile.staging scripts/caddy_staging.sh \
    deploy/homelab/{management/compose.yaml,piano/compose.override.yaml,monitoring/compose.yaml} \
    deploy/homelab/monitoring/{probe,backup_health}.py deploy/homelab/launcher/operations.py \
    deploy/homelab/dev/{dev,network_check}.py deploy/homelab/dev/compose.yaml \
    deploy/homelab/dev/proxy/{Caddyfile.public,Caddyfile.maintenance,Caddyfile.local,global.caddy,common.caddy,caddy.sh} \
    backend/studio/tunnel_policy.py; do
    install -d -m 0700 "$staging/$(dirname "$file")"
    "${git_user[@]}" show "$commit:$file" > "$staging/$file"
done
install -d -m 0700 "$staging/tests"
# The historical evidence lives in a local artifact. Reproduce only the approved relay origin.
printf '{"candidateUrl":"https://192.0.2.249:9444"}\n' > "$staging/tests/phase15b-lan-tls.json"
chmod 0444 "$staging/deploy/Caddyfile.staging" "$staging/scripts/caddy_staging.sh" \
    "$staging/deploy/homelab/monitoring/backup_health.py" "$staging/deploy/homelab/dev/proxy/"*
chmod 0555 "$staging/deploy/homelab/dev/proxy"
for file in phase15a-trust/ca.pem phase15b-trust/ca-lan.pem phase15c1-trust/piano.pem phase15c1-trust/management.pem; do
    install -d -m 0700 "$staging/.release-build/$(dirname "$file")"
    runuser -u "$SUDO_USER" -- /usr/bin/cat "$repo/.release-build/$file" > "$staging/.release-build/$file"
    openssl x509 -in "$staging/.release-build/$file" -noout
done
install -d -m 0700 "$staging/docker" "$staging"/{management-tls,piano-tls}
for service in management piano; do
    source="$state/management-tls"
    uid=0
    if [[ $service == piano ]]; then source="$state/piano-leaf"; uid=10001; fi
    for ext in pem key; do
        # Read only the known leaf pair. Root CA keys never enter the runtime snapshot.
        [[ -f "$source/localhost.$ext" && ! -L "$source/localhost.$ext" ]]
        install -o "$uid" -g "$uid" -m 0400 "$source/localhost.$ext" "$staging/$service-tls/"
    done
    openssl verify -CAfile "$staging/.release-build/phase15c1-trust/$service.pem" \
        -purpose sslserver -verify_hostname localhost "$staging/$service-tls/localhost.pem"
    cmp <(openssl x509 -pubkey -noout -in "$staging/$service-tls/localhost.pem") \
        <(openssl pkey -pubout -in "$staging/$service-tls/localhost.key")
done
install -o 10001 -g 10001 -m 0400 "$state/piano-leaf/proxy.token" "$staging/piano-tls/"
# Existing Studio reads its proof mount when booting. A partially missing stack must use the same proof.
[[ $(wc -c < "$staging/piano-tls/proxy.token") -le 66 ]]
grep -qEx '[a-f0-9]{64}' "$staging/piano-tls/proxy.token"
printf '%s\n' "$commit" > "$staging/checkpoint"
for name in core status probe public close; do
    action=$name
    [[ $name != core ]] || action=start
    {
        echo '[Unit]'
        echo "Description=TOTET Home Lab $name"
        echo 'After=docker.service'
        echo '[Service]'
        echo "WorkingDirectory=$snapshot"
        echo 'UMask=0077'
        echo 'NoNewPrivileges=yes'
        echo "Environment=PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root DOCKER_CONFIG=$snapshot/docker"
        if [[ $name == probe ]]; then
            echo 'Type=simple'
            echo 'ProtectSystem=strict'
            echo 'ProtectHome=yes'
            echo 'PrivateTmp=yes'
            echo 'ReadWritePaths=/var/lib/piano-monitoring/health'
            echo 'Restart=on-failure'
            echo "ExecStart=/usr/bin/python3 -IB $snapshot/deploy/homelab/monitoring/probe.py run"
        else
            echo 'ExecStartPre=/usr/bin/install -d -m 0755 /run/totet-homelab'
            if [[ $name == public ]]; then
                echo 'Type=exec'
                echo 'StandardInput=data'
                echo 'StandardInputText=OPEN PIANO DEMO'
                echo 'TimeoutStopSec=75'
            else
                echo 'Type=oneshot'
                echo 'TimeoutStartSec=240'
            fi
            echo "ExecStart=/usr/bin/python3 -IB $snapshot/deploy/homelab/launcher/operations.py $action"
        fi
    } > "$staging/totet-homelab-$name.service"
done
printf '%s ALL=(root) NOPASSWD: /usr/bin/systemctl start totet-homelab-core.service, /usr/bin/systemctl start totet-homelab-status.service, /usr/bin/systemctl start totet-homelab-public.service, /usr/bin/systemctl start totet-homelab-close.service\n' "$SUDO_USER" > "$staging/sudoers"
visudo -cf "$staging/sudoers"
# Confirm executables, Docker CLI discovery and existing root state cannot be replaced by the operator.
for file in /usr/bin/{docker,systemctl,python3,ip,openssl,install} /usr/libexec/docker/cli-plugins/docker-compose \
    /var/lib/piano-monitoring /var/lib/piano-monitoring/health /var/lib/piano-studio-dev /etc/docker; do
    real=$(realpath -e "$file")
    while [[ "$real" != / ]]; do
        mode=$(stat -c %a "$real")
        [[ $(stat -c %u "$real") == 0 && $((8#$mode & 022)) == 0 ]]
        real=$(dirname "$real")
    done
done
# Use a fresh directory with an immutable parent before delegating any actions.
mv -T "$staging" "$snapshot"
for name in core status probe public close; do
    install -m 0644 "$snapshot/totet-homelab-$name.service" "$units/"
done
systemd-analyze verify "$units"/totet-homelab-{core,status,probe,public,close}.service
systemctl daemon-reload
install -m 0440 "$snapshot/sudoers" "$rule"
if ! visudo -c; then
    rm -f -- "$rule"
    exit 1
fi
echo 'Installed root-owned launcher and exact sudoers commands.'
