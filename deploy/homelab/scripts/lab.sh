#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
state="${PIANO_HOMELAB_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/ai-piano-studio-phase15c1}"
[[ "$state" == /* && "$state" != /mnt/* && "$state" != *$'\n'* ]] || { echo 'Use an absolute native Linux state path.' >&2; exit 2; }
engine=(sudo docker --context default)
management=("${engine[@]}" compose --env-file "$state/management.env" -f deploy/homelab/management/compose.yaml)
piano=("${engine[@]}" compose --env-file "$state/piano.env" -f compose.yaml -f compose.https.yaml -f deploy/homelab/piano/compose.override.yaml)
image=ai-piano-studio:homelab-15c1
data=piano-homelab-app_data
app_data=/var/lib/piano-studio
operator=("${engine[@]}" run --rm --network none --pull never -e PIANO_PROFILE=server-auth-https
          -e "PIANO_STUDIO_DATA=$app_data" --entrypoint python)
wait_tls() {
    local file="$1" url="$2" i
    for ((i=0; i<30; i++)); do
        if curl --noproxy localhost --cacert "$file" -fsS --max-time 3 "$url"; then
            printf '\n'
            return
        fi
        sleep 1
    done
    return 1
}
case "${1:-status}" in
    prepare)
        umask 077
        mkdir -p -- "$state"
        for name in management piano; do
            if [[ ! -d "$state/$name-tls" ]]; then
                bash scripts/tls_bundle.sh "$state/$name-tls"
            fi
        done
        sudo install -d -m 0700 -o 10001 -g 10001 "$state/backups"
        if ! sudo test -d "$state/piano-leaf"; then
            sudo install -d -m 0700 -o 10001 -g 10001 "$state/piano-leaf"
            for file in localhost.pem localhost.key proxy.token; do
                sudo install -m 0600 -o 10001 -g 10001 "$state/piano-tls/$file" "$state/piano-leaf/$file"
            done
        else
            # A maintenance cutover can leave the active leaf newer than the bootstrap copy.
            for file in localhost.pem localhost.key proxy.token; do
                sudo test -s "$state/piano-leaf/$file" || { echo "Incomplete active Piano bundle: $file" >&2; exit 1; }
            done
        fi
        printf 'PIANO_PORTAINER_PORT=9446\nPIANO_MANAGEMENT_TLS=%s/management-tls\n' "$state" > "$state/management.env"
        printf 'PIANO_TLS_HOST_PORT=9448\nPIANO_TLS_BUNDLE_PATH=%s/piano-leaf\n' "$state" > "$state/piano.env" ;;
    management-start)
        "${management[@]}" up -d
        wait_tls "$state/management-tls/ca.pem" https://localhost:9446/api/status ;;
    management-stop) "${management[@]}" stop ;;
    management-restart)
        "${management[@]}" restart
        wait_tls "$state/management-tls/ca.pem" https://localhost:9446/api/status ;;
    management-logs) "${management[@]}" logs --tail 100 ;;
    build) "${piano[@]}" build studio proxy ;;
    piano-start)
        "${piano[@]}" up -d --wait
        wait_tls "$state/piano-tls/ca.pem" https://localhost:9448/api/health ;;
    piano-stop) "${piano[@]}" stop ;;
    piano-restart)
        "${piano[@]}" restart
        wait_tls "$state/piano-tls/ca.pem" https://localhost:9448/api/health ;;
    piano-logs) "${piano[@]}" logs --tail 100 ;;
    status) "${management[@]}" ps -a; "${piano[@]}" ps -a ;;
    stats)
        readarray -t ids < <( "${management[@]}" ps -q; "${piano[@]}" ps -q )
        (( ${#ids[@]} > 0 )) || { echo 'No running Home Lab containers.'; exit 1; }
        "${engine[@]}" stats --no-stream "${ids[@]}" ;;
    backup)
        [[ "$#" == 2 && "$2" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}[.]zip$ ]] || { echo 'Pass a unique ZIP basename.' >&2; exit 2; }
        [[ -z "$("${piano[@]}" ps -q --status running studio)" ]] || { echo 'Stop the Piano project before v5 backup.' >&2; exit 1; }
        "${engine[@]}" volume inspect "$data" >/dev/null
        "${operator[@]}" --mount "type=volume,source=$data,target=$app_data" \
            --mount "type=bind,source=$state/backups,target=/backup" "$image" -m backend.studio.auth_ops backup --archive "/backup/$2"
        sudo sha256sum "$state/backups/$2" ;;
    restore)
        [[ "$#" == 3 && "$2" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}[.]zip$ && "$3" =~ ^piano-homelab-restore-[a-z0-9-]+$ ]] ||
            { echo 'Usage: lab.sh restore ARCHIVE.zip piano-homelab-restore-NAME' >&2; exit 2; }
        if "${engine[@]}" volume inspect "$3" >/dev/null 2>&1; then echo 'Choose a new volume.' >&2; exit 1; fi
        sudo test -f "$state/backups/$2"
        "${engine[@]}" volume create --label org.piano.purpose=restore "$3"
        "${operator[@]}" --mount "type=volume,source=$3,target=$app_data" \
            --mount "type=bind,source=$state/backups,target=/backup,readonly" \
            --mount "type=bind,source=$root/deploy/homelab/scripts/restore_volume.py,target=/app/restore_volume.py,readonly" "$image" \
            /app/restore_volume.py "/backup/$2" "$app_data"
        printf 'Restored and validated volume: %s\n' "$3" ;;
    *) echo 'Usage: lab.sh {prepare|management-start|management-stop|management-restart|management-logs|build|piano-start|piano-stop|piano-restart|piano-logs|status|stats|backup ZIP|restore ZIP VOLUME}' >&2; exit 2 ;;
esac
