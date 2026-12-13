#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/../../.."
d=(sudo docker --context default)
m=("${d[@]}" compose -f deploy/homelab/monitoring/compose.yaml)
probe=$PWD/deploy/homelab/monitoring/probe.py
lab=deploy/homelab/scripts/lab.sh
start_probe() {
    runtime=/var/lib/piano-monitoring/runtime
    sudo install -d -m 0700 /var/lib/piano-monitoring "$runtime"
    sudo install -d -m 0755 /var/lib/piano-monitoring/health
    for file in deploy/homelab/monitoring/{probe,backup_health}.py deploy/homelab/scripts/tls_maintenance.py deploy/homelab/dev/dev.py backend/studio/tunnel_policy.py \
        tests/phase15b-lan-tls.json .release-build/phase15{a-trust/ca,b-trust/ca-lan,c1-trust/piano,c1-trust/management}.pem; do
        sudo install -D -m 0600 "$file" "$runtime/$file"
    done
    if systemctl is-active --quiet piano-kuma-probe; then sudo systemctl stop piano-kuma-probe; fi
    sudo systemd-run --unit=piano-kuma-probe --collect --property=Restart=on-failure --property=NoNewPrivileges=yes \
        --property=ProtectSystem=strict --property=ProtectHome=yes --property=PrivateTmp=yes \
        --property=ReadWritePaths=/var/lib/piano-monitoring/health \
        /usr/bin/python3 -IB "$runtime/deploy/homelab/monitoring/probe.py" run
}
case "${1:-status}" in
 start-management) exec bash "$lab" management-start ;;
 start-piano) exec bash "$lab" piano-start ;;
 start-monitoring) start_probe; "${m[@]}" up -d --wait ;;
 reload-probe) start_probe ;;
 stop-monitoring)
    if systemctl is-active --quiet piano-kuma-probe; then sudo systemctl stop piano-kuma-probe; fi
    "${m[@]}" stop ;;
 logs) "${m[@]}" logs --tail 80 | sed -E 's@/api/push/[^ ?]+@/api/push/[redacted]@g' ;;
 status|doctor|resource-summary)
    "${d[@]}" version --format 'Engine {{.Server.Version}}'
    "${d[@]}" compose version
    "${d[@]}" ps -a --format '{{.Names}} {{.Status}} {{.Ports}}'
    printf 'Running: '; "${d[@]}" ps -q | wc -l
    printf 'Stopped (exited): '; "${d[@]}" ps -aq --filter status=exited | wc -l
    printf 'Total (including stopped): '; "${d[@]}" ps -aq | wc -l
    printf 'Probe: '; systemctl is-active piano-kuma-probe || true
    if sudo test -s /var/lib/piano-monitoring/push.json; then echo 'Push configuration present'; else echo 'Push configuration pending'; fi
    sudo python3 -B "$probe" status
    if [[ "${1:-status}" != status ]]; then
        "${d[@]}" stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}'
        "${d[@]}" system df -v
        df -h /
        for name in piano-homelab-app-studio-1 piano-studio-dev-studio-dev-1; do
            if [[ $("${d[@]}" inspect --format '{{.State.Running}}' "$name" 2>/dev/null) == true ]]; then
                "${d[@]}" exec "$name" python -m backend.studio.server status
            fi
        done
        sudo python3 -IB deploy/homelab/monitoring/resource_summary.py
        ts='/mnt/c/Program Files/Tailscale/tailscale.exe'
        if [[ -f "$ts" ]]; then
            "$ts" status --json | python3 -c 'import json, sys; node = json.load(sys.stdin); print("Tailscale", node["BackendState"], "online", node["Self"]["Online"])'
            "$ts" serve status
            "$ts" funnel status
        fi
        ss -lnt
    fi ;;
 backup-plan) cat HOMELAB_BACKUP_RUNBOOK.md ;;
 backup-piano) exec bash deploy/homelab/scripts/backup_operational.sh piano ;;
 backup-dev) exec bash deploy/homelab/scripts/backup_operational.sh dev ;;
 backup-monitoring) exec sudo bash deploy/homelab/monitoring/backup.sh backup ;;
 restore-monitoring-qa) exec sudo bash deploy/homelab/monitoring/backup.sh restore-qa "${2:?archive basename}" ;;
 configure-monitoring) shift; exec "$HOME/.local/share/ai-piano-studio-phase15b/browser-qa/bin/python" deploy/homelab/monitoring/configure.py "$@" ;;
 *) echo 'Use status, doctor, resource-summary, start-management, start-piano, start-monitoring, reload-probe, stop-monitoring, logs, configure-monitoring, backup-plan, backup-piano, backup-dev, backup-monitoring or restore-monitoring-qa.' >&2; exit 2 ;;
esac
