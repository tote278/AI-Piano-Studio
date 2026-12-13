#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
compose=(docker compose -p piano-studio-server-local -f compose.yaml)
if [[ "${PIANO_USE_PROXY:-0}" == 1 ]]; then compose+=(-f compose.proxy.yaml); fi
case "${1:-status}" in
    build) exec "${compose[@]}" build ;;
    start) exec "${compose[@]}" up -d --wait ;;
    stop) exec "${compose[@]}" stop ;;
    restart) exec "${compose[@]}" restart ;;
    status) exec "${compose[@]}" ps ;;
    logs) exec "${compose[@]}" logs -f --tail 60 ;;
    backup|restore)
        # Use the web API through the actual published endpoint. Data stays in its volume.
        [[ "$#" == 2 ]] || { echo 'Specify a backup ZIP path.' >&2; exit 2; }
        service=studio; internal=8765
        if [[ "${PIANO_USE_PROXY:-0}" == 1 ]]; then service=proxy; internal=8080; fi
        address=$("${compose[@]}" port "$service" "$internal")
        [[ "$address" =~ ^127\.0\.0\.1:[0-9]+$ ]] || { echo 'Expected loopback publish.' >&2; exit 1; }
        if [[ "$1" == backup ]]; then
            set -C
            curl --fail --noproxy '*' -sS -H 'X-Studio-Library: 1' --data '' "http://$address/api/data/backup" >"$2"
        else
            curl --fail --noproxy '*' -sS -H 'X-Studio-Library: 1' --data-binary "@$2" "http://$address/api/data/restore"
        fi ;;
    *) echo "Usage: $0 {build|start|stop|restart|status|logs|backup ZIP|restore ZIP}" >&2; exit 2 ;;
esac
