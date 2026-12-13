#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
authority="${2:-}"
if [[ ! "$authority" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.){2}ts\.net:10446$ ]]; then
    echo 'Pass the exact Tailscale DNS name with port 10446.' >&2
    exit 2
fi
umask 077
base="${XDG_DATA_HOME:-$HOME/.local/share}"
state="$base/ai-piano-studio-phase15c2/bridge"
caddy="${PIANO_MGMT_CADDY:-$base/ai-piano-studio-phase15a/tools/caddy}"
config="$root/deploy/homelab/management/Caddyfile.tailnet"
pidfile="$state/caddy.pid"
log="$state/caddy.log"
export PIANO_MGMT_AUTHORITY="$authority"
export PIANO_MGMT_CA="${PIANO_MGMT_CA:-$base/ai-piano-studio-phase15c1/management-tls/ca.pem}"
export XDG_DATA_HOME="$state/caddy-data" XDG_CONFIG_HOME="$state/caddy-config"

running() {
    [[ -s "$pidfile" ]] || return 1
    read -r pid < "$pidfile" || [[ -n "${pid:-}" ]] || return 1
    [[ "$pid" =~ ^[0-9]+$ && -r "/proc/$pid/cmdline" ]] || return 1
    mapfile -d '' -t args < "/proc/$pid/cmdline"
    [[ "${args[0]:-}" == "$caddy" && "${args[1]:-}" == run &&
       "${args[3]:-}" == "$config" && "${args[7]:-}" == "$pidfile" ]]
}

health() {
    curl --noproxy localhost --cacert "$PIANO_MGMT_CA" -fsS --max-time 4 -o /dev/null https://localhost:9446/api/status
    curl --noproxy 127.0.0.1 -fsS --max-time 4 -o /dev/null -H "Host: $authority" \
        http://127.0.0.1:9456/api/status
    printf '%s\n' 'Portainer verified over local TLS; bridge healthy at 127.0.0.1:9456.'
}

case "${1:-status}" in
    start)
        mkdir -p -- "$state"
        exec 9>"$state/lock"
        flock -x 9
        if running; then health; exit; fi
        if [[ -n "$(ss -H -ltn 'sport = :9456')" ]]; then
            echo 'Bridge port already in use.' >&2; exit 1
        fi
        "$caddy" validate --config "$config" --adapter caddyfile
        nohup "$caddy" run --config "$config" --adapter caddyfile --pidfile "$pidfile" \
            </dev/null >"$log" 2>&1 9>&- &
        for ((i=0;i<25;i++)); do
            if running && health 2>/dev/null; then exit 0; fi
            sleep .2
        done
        echo 'Bridge did not reach health.' >&2
        exit 1 ;;
    status) running && health ;;
    logs) tail -n 35 -- "$log" ;;
    stop)
        if running; then
            kill -TERM "$pid"
            for ((i=0;i<30;i++)); do
                if ! running; then exit 0; fi
                sleep .2
            done
            echo 'Bridge has not stopped yet.' >&2; exit 1
        fi ;;
    *) echo 'Usage: remote_bridge.sh {start|status|logs|stop} EXACT_HOST:10446' >&2; exit 2 ;;
esac
